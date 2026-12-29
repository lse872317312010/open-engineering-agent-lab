"""Yan 10.3390/electronics13040699, Eqs. (1), (14)–(16), §§4.1, 4.3, Tables 1–2.

A prescribed path tests what the positive-q axis fits leave undetermined.
The two completions are hypotheses, not fitted parameters or an integrated plant.
"""

import math
from copy import deepcopy
from itertools import product

import numpy as np
from numpy.polynomial import Polynomial
from numpy.polynomial.polynomial import polyder, polyval2d

from experiments.track_f_engineering.magnet import _parameters
from oeal.foc import average_svpwm, decoupling_voltage
from oeal.models import PMSMState, electromagnetic_torque
from oeal.transforms import inverse_park

CASE = {"case_id": "1", "motor": "1", "rpm": "rpm", "direction": "1", "map": "1"}
UNITS = {
    "flux": {
        **CASE, "edge": "1", "tick": "1", "time_s": "s", "id_a": "A", "iq_a": "A",
        "did_a_s": "A/s", "diq_a_s": "A/s", "flux_d_wb": "Wb", "flux_q_wb": "Wb",
        "jdd_h": "H", "jdq_h": "H", "jqd_h": "H", "jqq_h": "H", "torque_nm": "N*m",
        "vd_v": "V", "vq_v": "V", "required_v": "V", "limit_v": "V", "limited_v": "V",
        "duty_a": "1", "duty_b": "1", "duty_c": "1", "voltage_ok": "1",
        "field_power_w": "W", "co_power_w": "W",
    },
    "work": {
        **CASE, "field_work_j": "J", "co_work_j": "J", "peak_sample_v": "V",
        "peak_bound_v": "V", "limit_v": "V", "voltage_ok": "1", "reciprocal": "1",
    },
}
VERTICES = [[0., .5], [0., .75], [-.5, .75], [-.5, .5], [0., .5]]
TICKS = 120


def _inputs():
    from experiments.track_f.audit import bound_inputs

    data = _parameters()
    source = bound_inputs("yan")[2]
    for m in data["motors"]:
        # Gershgorin over the entire rectangle for both reciprocal maps.
        # Jdd >= Ld, Jqq decreases with q, |Jdq| <= 9 |d| / 8.
        q = .75*m["rated_a"]
        lo, hi = m["approx_common_iq_support_a"]
        jqq = m["c_h"]+2*m["b_h_per_a"]*q+3*m["a_h_per_a2"]*q*q
        floor = min(m["ld_h"], jqq) - 9*abs(m["d_wb_per_a"])/8
        peak = max(math.hypot(*xy) for xy in VERTICES)*m["rated_a"]
        if not (lo <= .5*m["rated_a"] < q <= hi and floor > 0 and peak <= m["rated_a"]):
            raise ValueError("outside supported reciprocal rectangle")
        m["jacobian_floor_h"] = floor
        m["path_peak_a"] = peak
    return dict(
        motors=data["motors"], input_sha256=data["input_sha256"],
        followup_sha256=data["followup_sha256"], sample_s=source["rig_sample_s"],
        vertices_per_rated_a=VERTICES, ticks_per_edge=TICKS,
        maps={"0": "朴素延拓，反例", "1": "互易 A", "2": "互易 B"},
        axis="λd(0,q)=g=e+dq, λq(0,q)=qf=q(c+bq+a q²), q>0",
        axis_hypothesis="Jdd(0,q)=Ld, Jdq(0,q)=Jqd(0,q)=d, Jqq(0,q)=f+q f′",
        naive="λd=g+Ld x, λq=qf, Jdq=d, Jqd=0",
        coenergy_per_1p5="A = a q^4/4 + b q^3/3 + c q²/2 + x(e+d q) + Ld x²/2, "
                        "B = A + d q x³/(6 Ir²), x=id, q=iq, Ir=rated_a",
        torque_change_nm="T_A−T_0=−1.5 p d x², T_B−T_A=1.5 p d x²(3q²−x²)/(6 Ir²)",
        direction="1 逆时针，−1 顺时针。field_work_j=1.5 ∮i·dλ，co_work_j=1.5 ∮λ·di",
        inverter="θe(0)=0。理想平均 SVPWM 沿圆形电压边界径向限幅，记录节点上的居中占空比。",
    )


def _cases(params):
    n = 0
    for motor, m in enumerate(params["motors"], 1):
        for rpm, direction, mode in product((0, m["rated_rpm"]), (1, -1), range(3)):
            n += 1
            yield m, dict(case_id=n, motor=motor, rpm=rpm, direction=direction, map=mode)


def _probe(f, m, case, edge, tick, t, x, q, dx, dq):
    from experiments.track_f.yan.model import _TorquePoint

    # The point adapter uses secants only for OEAL torque and rotational EMF.
    # Along the prescribed path use the full flux Jacobian for d(lambda)/dt.
    cross = f.d if case["map"] else 0.
    k = f.d/(6*f.limit**2) if case["map"] == 2 else 0.
    ld, lq = f.ld+3*k*q*x, f.lq(q)+(cross*x+k*x**3)/q
    point = _TorquePoint(f.p, ld, lq, f.flux(q))
    fd, fq = ld*x+f.flux(q), lq*q
    dd, ddq = f.ld+6*k*q*x, f.d+3*k*x*x
    qd, qq = cross+3*k*x*x, f.lq(q)+q*(2*f.a*q+f.b)
    w = case["rpm"]*math.pi/30
    state = PMSMState(x, q, w, w*t)
    torque = electromagnetic_torque(state, point)
    bd, bq = decoupling_voltage(point, state)
    r, dc = m["nominal_r_ohm"], m["dc_link_v"]
    vd, vq = r*x+bd+dd*dx+ddq*dq, r*q+bq+qd*dx+qq*dq
    v, limit = math.hypot(vd, vq), dc/math.sqrt(3)
    a, b, duties = average_svpwm(*inverse_park(vd, vq, f.p*w*t), dc)
    power = 1.5*(x*vd+q*vq-r*(x*x+q*q))-w*torque
    values = (*case.values(), edge, tick, t, x, q, dx, dq, fd, fq, dd, ddq, qd, qq,
              torque, vd, vq, v, limit, math.hypot(a, b), *duties, int(v <= limit),
              power, 1.5*(fd*dx+fq*dq))
    return dict(zip(UNITS["flux"], values, strict=True))


def _metrics(traces):
    flux, work = traces["flux"], traces["work"]
    fields = ("flux_d_wb", "flux_q_wb", "jdd_h", "jdq_h", "jqd_h", "jqq_h")
    # Each triple traverses the very same directed loop at the same speed.
    pairs = list(zip(*([r for r in flux if r["map"] == k] for k in (1, 2)), strict=True))
    passed = {w["case_id"] for w in work if w["voltage_ok"]}
    matched = [(a, b) for a, b in pairs if a["case_id"] in passed and b["case_id"] in passed]
    return dict(
        loops=len(work), samples=len(flux),
        naive_abs_field_work_j=[abs(w["field_work_j"]) for w in work
                                if not w["map"] and not w["rpm"] and w["direction"] == 1],
        reciprocal_work_residual_j=max(abs(w["field_work_j"]) for w in work if w["map"]),
        axis_mismatches=sum(any(x[k] != y[k] for k in fields) for x, y in pairs if x["id_a"] == 0),
        max_torque_gap_nm=max(abs(x["torque_nm"]-y["torque_nm"]) for x, y in pairs),
        max_voltage_gap_v=max(math.hypot(x["vd_v"]-y["vd_v"], x["vq_v"]-y["vq_v"])
                              for x, y in pairs),
        paired_voltage_ok_samples=len(matched),
        paired_torque_gap_nm=max(abs(x["torque_nm"]-y["torque_nm"]) for x, y in matched),
        paired_voltage_gap_v=max(math.hypot(x["vd_v"]-y["vd_v"], x["vq_v"]-y["vq_v"])
                                 for x, y in matched),
        local_gate_disagreements=sum(x["voltage_ok"] != y["voltage_ok"] for x, y in pairs),
        feasible_reciprocal_loops=sum(w["voltage_ok"] for w in work if w["map"]),
    )


def _ideal_hexagonal_request(vd, vq, theta_e, dc):
    """Unclipped balanced phase requests, with freely chosen common mode.

    This is instantaneous ideal average two-level inverter feasibility, not
    the circular limiter used by OEAL or a claim about dynamic tracking.
    """
    alpha, beta = inverse_park(vd, vq, theta_e)
    phases = (alpha, (-alpha + math.sqrt(3)*beta)/2, (-alpha - math.sqrt(3)*beta)/2)
    span = max(phases) - min(phases)
    common = -(max(phases) + min(phases))/2
    duties = [.5 + (v + common)/dc for v in phases]
    return dict(required_dc_v=float(span), feasible=bool(span <= dc),
                duties=list(map(float, duties)))


def _precision(m, rows):
    """Half a final printed unit, in SI. Only the left derivative at the existing corner."""
    half = dict(a_h_per_a2=5e-9, b_h_per_a=5e-8, c_h=5e-6, d_wb_per_a=5e-6,
                e_wb=5e-5, ld_h=5e-6, nominal_r_ohm=5e-3)
    hits = [r for r in rows if r["case_id"] in (11, 12) and r["edge"] == 0 and r["tick"] == 120]
    radius = np.array(list(half.values()))
    bounds = {}
    for name, row in zip(("A", "B"), hits, strict=True):
        x, q, dx = row["id_a"], row["iq_a"], row["did_a_s"]
        if (x, q, dx, row["diq_a_s"]) != (-6, 6, -500, 0):
            raise ValueError("wrong left-sided precision probe")
        w = m["pole_pairs"]*row["rpm"]*math.pi/30
        b = (name == "B")/m["rated_a"]**2
        # v = v0 + S δ exactly at fixed (i, di/dt, rpm). For each column of S
        # the sign of d(||v||²/2)/dδ is fixed if the following box test passes.
        s = np.array([[-w*q**3, -w*q*q, -w*q, -w*(x+b*x**3/6)+b*q*x*dx, 0, dx, x],
                      [0., 0., 0., (w*q+dx)*(1+b*x*x/2), w, w*x, q]])
        v = np.array([row["vd_v"], row["vq_v"]])
        grad = s.T @ v
        if np.any(abs(grad) <= abs(s).T @ (abs(s) @ radius)):
            raise ValueError("voltage norm monotonicity not established")
        step = s @ (radius*np.sign(grad))
        lo, hi = math.hypot(*(v-step))-1e-10, math.hypot(*(v+step))+1e-10
        low, high = math.sqrt(3)*lo, math.sqrt(3)*hi
        status = "pass_all" if high <= m["dc_link_v"] else (
            "fail_all" if low > m["dc_link_v"] else "indeterminate")
        # Existing circular result stays unchanged. The ideal hexagon is
        # angle-dependent: the same request may be admitted at this angle.
        theta_e = w*row["time_s"]
        hexagon = _ideal_hexagonal_request(*v, theta_e, m["dc_link_v"])
        hexagon["theta_e_rad"] = theta_e
        # Affine phase-pair requests: their absolute maximum over a box
        # occurs at vertices, so this is a conservative upper enclosure.
        hexagon["max_required_dc_v_over_print_box"] = max(
            _ideal_hexagonal_request(*(v+s@(radius*np.array(signs))), theta_e,
                                      m["dc_link_v"])["required_dc_v"]
            for signs in product((-1, 1), repeat=len(radius))
        ) + 1e-10
        bounds[name] = dict(case_id=row["case_id"], required_v=[lo, hi], status=status,
                            ideal_hexagon_local=hexagon,
                            critical_dc_v=[low, high], dq_sensitivity_v_per_si=dict(
                                zip(half, s.T.tolist(), strict=True)))
    return dict(
        definition="仅取电机 1 边 0 第 120 拍左极限。七项独立按印数末位半单位闭区间扰动，"
                   "转速、额定电流、指令及 200 V 母线固定。数值界外扩 1e−10 V，不代表测量精度。",
        condition="OEAL 圆形限幅策略以 Vdc ≥ √3‖v‖ 判定。"
                  "保证 A 通过且 B 拒绝的圆门槛母线区间左闭右开。"
                  "论文静态模型取常数 Ld，f 和 g 不依赖 id。A 和 B 均为条件补全。",
        half_step_si=half, completions=bounds,
        opposed_at_nominal_dc=(bounds["A"]["status"], bounds["B"]["status"])
        == ("pass_all", "fail_all"),
        opposed_dc_v=[bounds["A"]["critical_dc_v"][1], bounds["B"]["critical_dc_v"][0]],
    )


def _report(params, traces):
    return dict(
        scope="正 iq 区间的磁共能存在性与不可辨识性。两种补全保持零 id 处相同的磁链和微分矩阵。",
        protocol="两台电机按额定相峰值归一化，静止和额定转速下正反绕行同一矩形。"
                 "每边 120×100 μs，四个等距积分节点，角点分别保留左右导数。"
                 "电压按完整磁链导数计算，以 OEAL 圆形限幅 Vdc/√3 判定。能量使用限幅前的请求电压。",
        limitations=[
            "朴素延拓违反无磁滞互易性。该反例不否定原有一维拟合或静态转矩公式。",
            "原轴条件取自正 iq 拟合。零 id 处沿用辨识 Ld 是假设，交叉导数相等来自互易要求。",
            "若要求全域 Jdd 恒等于辨识 Ld，则排除 B。B 的三次项是工程反例，未拟合新系数。",
            "规定路径与 120 个周期均为工程选择。扣除电阻铜损，未模拟磁滞、铁损或电流跟踪。",
            "圆形限幅是全相位保守充分条件，不是任意相位下理想平均 SVPWM 必要条件。"
            "圆超限只说明该限幅器拒绝，并不排除六边形内的请求；限幅后的占空比不代表跟踪。",
            "实际电角 θe 用机械角乘极对数（约定初始 θe=0）。"
            "平衡逆 Park/Clarke 的未限幅相电压允许公共模式平移，理想瞬时可行当且仅当"
            " max(vabc)−min(vabc)≤Vdc；不含死区、开关时序或动态跟踪。",
            "转矩和功只描述请求。缺少轴负载、动态磁图和机械限制，无法判断实际转矩可达性。",
        ],
        parameters=params, metrics=_metrics(traces), units=UNITS,
        precision_gate=_precision(params["motors"][0], traces["flux"]),
    )


def run():
    from experiments.track_f.yan.model import Fit

    params = _inputs()
    dt = params["sample_s"]
    traces = {"flux": [], "work": []}
    for m, case in _cases(params):
        f = Fit.read(m)
        vertices = np.array(VERTICES[::case["direction"]])*f.limit
        work = np.zeros(2)
        peak = upper = 0.
        for edge, (start, stop) in enumerate(zip(vertices[:-1], vertices[1:], strict=True)):
            rate = (stop-start)/(TICKS*dt)
            rows = []
            for j, xy in enumerate(np.linspace(start, stop, 4)):
                tick = edge*TICKS+j*TICKS//3
                rows.append(_probe(f, m, case, edge, tick, tick*dt,
                                   *map(float, xy), *map(float, rate)))
            traces["flux"].extend(rows)
            # Simpson 3/8 is exact on the two cubic integrands of each straight edge.
            work += TICKS*dt/8 * (np.array([1, 3, 3, 1]) @ np.array(
                [[r["field_power_w"], r["co_power_w"]] for r in rows]))
            # The convex hull of the cubic Bernstein controls bounds the full voltage arc.
            v = np.array([[r["vd_v"], r["vq_v"]] for r in rows])
            inner = np.array([[-5, 18, -9, 2], [2, -9, 18, -5]]) @ v / 6
            peak = max(peak, *(r["required_v"] for r in rows))
            upper = max(upper, peak, *np.linalg.norm(inner, axis=1))
        limit = rows[0]["limit_v"]
        if peak <= limit < upper:
            raise ValueError("inconclusive continuous voltage enclosure")
        traces["work"].append(case | dict(
            field_work_j=float(work[0]), co_work_j=float(work[1]), peak_sample_v=peak,
            peak_bound_v=float(upper), limit_v=limit, voltage_ok=int(upper <= limit),
            reciprocal=int(case["map"] != 0)))
    return traces, deepcopy(_report(params, traces))



def _surface(m, mode):
    """Independent bivariate coenergy coefficients in ascending powers of id and iq."""
    c = np.zeros((4, 5))
    c[0, 2:] = m["c_h"]/2, m["b_h_per_a"]/3, m["a_h_per_a2"]/4
    c[1, :2] = m["e_wb"], m["d_wb_per_a"]
    c[2, 0] = m["ld_h"]/2
    if mode == 2:
        c[3, 1] = m["d_wb_per_a"]/(6*m["rated_a"]**2)
    d, q = polyder(c, axis=0), polyder(c, axis=1)
    if not mode:
        q[1, 0] = 0  # Deliberately suppress the reciprocal term in the naive extension.
    return [c, d, q, *(polyder(f, axis=i) for f in (d, q) for i in (0, 1))]


def _vertices(m, gate):
    """Recompute the voltage from coenergy at each vertex without the sensitivity matrix."""
    half = gate["half_step_si"]
    w = math.radians(6*m["rated_rpm"])*m["pole_pairs"]
    for mode, name in enumerate(("A", "B"), 1):
        values, spans = [], []
        angle = w*TICKS*1e-4
        for signs in product((-1, 1), repeat=len(half)):
            trial = m | {k: m[k]+sg*half[k] for k, sg in zip(half, signs, strict=True)}
            _, fd, fq, dd, _, qd, _ = (polyval2d(-6., 6., c) for c in _surface(trial, mode))
            drop = 6*trial["nominal_r_ohm"]
            voltage = complex(-drop-w*fq-500*dd, drop+w*fd-500*qd)
            values.append(abs(voltage))
            abc = [(voltage*np.exp(1j*(angle-j*2*math.pi/3))).real for j in range(3)]
            spans.append(max(abc)-min(abc))
        lo, hi = gate["completions"][name]["required_v"]
        if not (0 <= min(values)-lo < 2e-10 and 0 <= hi-max(values) < 2e-10):
            raise ValueError("print precision vertex mismatch")
        hexagon = gate["completions"][name]["ideal_hexagon_local"]
        upper = hexagon["max_required_dc_v_over_print_box"]
        if not (abs(hexagon["theta_e_rad"]-angle) < 1e-12
                and 0 <= upper-max(spans) < 2e-10):
            raise ValueError("ideal hexagon vertex mismatch")
    return len(values)


def verify(traces, report):
    """Differentiate the potential, integrate exact edge polynomials and find voltage extrema."""
    params = _inputs()
    cases = list(_cases(params))
    if set(traces) != set(UNITS):
        raise ValueError("wrong magnetic streams")
    for name, units in UNITS.items():
        rows = traces[name]
        if (len(rows) != len(cases)*(16 if name == "flux" else 1)
                or any(list(r) != list(units) or not all(map(math.isfinite, r.values()))
                       for r in rows)):
            raise ValueError("missing or malformed magnetic samples")
    if report != _report(params, traces):
        raise ValueError("changed magnetic protocol, parameters or metrics")
    dt = params["sample_s"]
    residual = {}

    def compare(name, row, expected):
        for key, unit in UNITS[name].items():
            error = abs(row[key]-expected[key])
            residual[unit] = max(residual.get(unit, 0.), float(error))
            tolerance = 0 if unit == "1" and not key.startswith("duty") else 1e-10
            if error > tolerance:
                raise ValueError(f"independent magnetic mismatch in {key}")

    for idx, (m, case) in enumerate(cases):
        ir, p, dc = m["rated_a"], m["pole_pairs"], m["dc_link_v"]
        r, w = m["nominal_r_ohm"], math.radians(6*case["rpm"])
        limit = math.sqrt(dc**2/3)
        surfaces = _surface(m, case["map"])
        work, peak = 0., 0.
        corners = [(ir*x, ir*q) for x, q in VERTICES[::case["direction"]]]
        for edge in range(4):
            ends = zip(corners[edge], corners[edge+1], strict=True)
            x, q = (Polynomial((a, b-a)) for a, b in ends)
            duration = TICKS*dt
            pot, fd, fq, *jac = [
                sum((c[i, j]*x**int(i)*q**int(j) for i, j in zip(*np.nonzero(c), strict=True)),
                    Polynomial([0.]))
                for c in surfaces]
            vd = r*x-p*w*fq+fd.deriv()/duration
            vq = r*q+p*w*fd+fq.deriv()/duration
            torque = 1.5*p*(q*fd-x*fq)
            co = 1.5*(fd*x.deriv()+fq*q.deriv())
            field = 1.5*(x*fd.deriv()+q*fq.deriv())
            work += field.integ()(1.)
            if case["map"]:
                stored = 1.5*(x*fd+q*fq-pot)
                if max(abs((stored.deriv()-field).coef)) > 1e-11:
                    raise ValueError("coenergy duality failed")
            # All extrema, including both one-sided values at every corner.
            squared = vd*vd+vq*vq
            roots = squared.deriv().roots()
            probes = [0., 1., *(z.real for z in roots if abs(z.imag) < 1e-9 and 0 < z.real < 1)]
            peak = max(peak, math.sqrt(max(squared(t) for t in probes)))
            for k, u in enumerate((0., 1/3, 2/3, 1.)):
                tick = TICKS*edge + k*TICKS//3
                v = complex(vd(u), vq(u))
                angle = p*w*tick*dt
                amp = min(limit, abs(v))
                abc = [(v*np.exp(1j*(angle-j*2*math.pi/3))).real*amp/abs(v) for j in range(3)]
                duties = [.5+(a-(min(abc)+max(abc))/2)/dc for a in abc]
                if case["map"]:
                    h = np.array([f(u) for f in jac]).reshape(2, 2)
                    if np.linalg.eigvalsh(h)[0] < m["jacobian_floor_h"]-1e-14:
                        raise ValueError("differential inductance floor violated")
                row = traces["flux"][16*idx+4*edge+k]
                compare("flux", row, case | dict(
                    edge=edge, tick=tick, time_s=tick*dt, id_a=x(u), iq_a=q(u),
                    did_a_s=x.deriv()(u)/duration, diq_a_s=q.deriv()(u)/duration,
                    flux_d_wb=fd(u), flux_q_wb=fq(u), jdd_h=jac[0](u), jdq_h=jac[1](u),
                    jqd_h=jac[2](u), jqq_h=jac[3](u), torque_nm=torque(u), vd_v=v.real,
                    vq_v=v.imag, required_v=abs(v), limit_v=limit, limited_v=amp,
                    duty_a=duties[0], duty_b=duties[1], duty_c=duties[2],
                    voltage_ok=int(abs(v) <= limit), field_power_w=field(u)/duration,
                    co_power_w=co(u)/duration))
        # Green's theorem for the CCW rectangle. Electrical field input is -∮λ·di.
        target = 0. if case["map"] else 1.5*case["direction"]*m["d_wb_per_a"]*ir**2/8
        if abs(work-target) > 1e-11:
            raise ValueError("wrong oriented magnetic circulation")
        # For these particular paths the peak and the control bound coincide.
        compare("work", traces["work"][idx], case | dict(
            field_work_j=target, co_work_j=-target, peak_sample_v=peak, peak_bound_v=peak,
            limit_v=limit, voltage_ok=int(peak <= limit), reciprocal=int(case["map"] != 0)))
    count = _vertices(params["motors"][0], report["precision_gate"])
    return {"max_abs_by_unit": residual, "independent_loops": len(cases),
            "vertices_per_completion": count}
