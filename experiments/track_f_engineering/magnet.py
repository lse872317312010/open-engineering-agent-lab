"""Yan 10.3390/electronics13040699. Static matched-radius, supported torque envelope."""

import math
from dataclasses import replace
from itertools import groupby

from oeal.current_control import radial_limit
from oeal.foc import average_svpwm, decoupling_voltage
from oeal.models import PMSMState

SPEED = [0, 75, 90, 100, 110, 125, 150]
CURRENT = [25, 50, 75, 100]
DERATE = 75
V_TOL, T_TOL = 1e-9, 1e-7
UNITS = {
    "case_id": "1", "motor": "1", "nominal": "1", "branch": "1", "rpm": "rpm",
    "command_a": "A", "current_limit_a": "A", "ld_h": "H", "id_a": "A", "iq_a": "A",
    "limited_current_a": "A", "torque_nm": "N*m", "vd_v": "V", "vq_v": "V",
    "required_v": "V", "dc_v": "V", "limit_v": "V", "limited_v": "V",
    "duty_a": "1", "duty_b": "1", "duty_c": "1", "current_ok": "1",
    "voltage_ok": "1", "half_bus_ok": "1", "fit_ok": "1", "accepted": "1",
    "domain_ok": "1", "paired": "1",
}


def _parameters():
    from experiments.track_f.audit import bound_inputs
    from experiments.track_f.followup.audit import load_profile

    profile, _, fits = bound_inputs("yan")
    followup, _, table = load_profile("yan")
    motors = [{k: v for k, v in m.items() if k not in ("phase_peak_a", "reported_gain_pct")} | t
              for m, t in zip(fits["motors"], table["table1"], strict=True)]
    return dict(motors=motors, rated_speed_pct=SPEED, rated_current_pct=CURRENT,
                derated_limit_pct=DERATE, voltage_tol_v=V_TOL, optimum_tol_nm=T_TOL,
                branches={"0": "id=0", "1": "Yan 式 (21)", "2": "可行域内静态最大转矩"},
                input_sha256=profile["input_sha256"], followup_sha256=followup["input_sha256"])


def _cases(motors):
    sweep = [(i, w, 100) for i in CURRENT for w in SPEED] + [(100, 0, DERATE)]
    case = 0
    for n, m in enumerate(motors, 1):
        for nominal, ld in enumerate((m["ld_h"], m["nominal_ld_h"])):
            for amp, rpm, cap in sweep:
                case += 1
                yield m, dict(case_id=case, motor=n, nominal=nominal,
                              rpm=m["rated_rpm"]*rpm/100, command_a=m["rated_a"]*amp/100,
                              current_limit_a=m["rated_a"]*cap/100, ld_h=ld)


def _points(m, c):
    from scipy.optimize import brentq

    from experiments.track_f.yan.model import Fit, _TorquePoint, current_pair

    fit = replace(Fit.read(m), ld=c["ld_h"])
    radius, cap, speed = c["command_a"], c["current_limit_a"], c["rpm"]*math.pi/30
    dc, resistance = m["dc_link_v"], m["nominal_r_ohm"]
    limit = dc/math.sqrt(3)
    lo, hi = m["approx_common_iq_support_a"]

    def point(branch, x, q):
        fields = _TorquePoint(fit.p, fit.ld, fit.lq(q), fit.flux(q))
        fd, fq = decoupling_voltage(fields, PMSMState(x, q, speed))
        vd, vq = fd + resistance*x, fq + resistance*q
        v = math.hypot(vd, vq)
        # Electrical angle zero. Independent clip diagnostics at the original command.
        a, b, duties = average_svpwm(vd, vq, dc)
        amp = math.hypot(*radial_limit(x, q, cap))
        ok = radius <= cap and v <= limit+V_TOL and lo <= q <= hi
        row = (c["case_id"], c["motor"], c["nominal"], branch, c["rpm"], radius, cap,
               fit.ld, x, q, amp, fit.torque(x, q), vd, vq, v, dc, limit, math.hypot(a, b),
               *duties, int(radius <= cap), int(v <= limit+V_TOL), int(v <= dc/2+V_TOL),
               int(lo <= q <= hi), int(ok))
        return dict(zip(list(UNITS)[:-2], row, strict=True))

    def supported(q):
        return point(2, -math.sqrt((radius-q)*(radius+q)), q)

    x, q = current_pair(fit, radius)
    rows = [point(0, 0., radius), point(1, x, q)]
    paired = int(all(r["accepted"] for r in rows))
    if lo <= radius <= cap:
        # Candidate only. The independent angle intervals below check the complete domain,
        # including possible missed islands. No unimodality assumption passes unchecked.
        q = min(max(q, lo), hi)
        best = supported(q)
        if not best["voltage_ok"] and supported(lo)["required_v"] <= limit:
            root = brentq(lambda z: supported(z)["required_v"]-limit, lo, q, xtol=1e-14)
            best = supported(root)
        if best["accepted"]:
            rows.append(best)
    return [r | {"domain_ok": int(len(rows) == 3), "paired": paired} for r in rows]


def run():
    parameters = _parameters()
    rows = [r for m, c in _cases(parameters["motors"]) for r in _points(m, c)]
    yan = [r for r in rows if r["branch"] == 1]
    zero = [r for r in rows if r["branch"] == 0]
    metrics = dict(
        cases=len(yan), paired_cases=sum(r["paired"] for r in yan),
        empty_circles=sum(not r["domain_ok"] for r in yan),
        yan_accepted=sum(r["accepted"] for r in yan),
        yan_current_rejected=sum(not r["current_ok"] for r in yan),
        yan_voltage_rejected=sum(not r["voltage_ok"] for r in yan),
        yan_outside_markers=sum(not r["fit_ok"] for r in yan),
        yan_accepted_above_half_bus=sum(r["accepted"] and not r["half_bus_ok"] for r in yan),
        constrained_with_rejected_yan=sum(r["domain_ok"] and not r["accepted"] for r in yan),
        constrained_only=sum(r["domain_ok"] and not (r["accepted"] or z["accepted"])
                             for r, z in zip(yan, zero, strict=True)),
    )
    # Never form a torque comparison from a clipped, unsupported or rejected request.
    differences = {str(r["case_id"]): r["torque_nm"]-z["torque_nm"]
                   for r, z in zip(yan, zero, strict=True) if r["paired"]}
    return rows, dict(
        units=UNITS, parameters=parameters, metrics=metrics, paired_torque_delta_nm=differences,
        protocol="同一相峰值电流圆、机械转速和磁图比较。按表 1 给定 R 与母线，nominal=1 仅替换 Ld。"
                 "转速和电流取额定值的指定百分比，另在静止额定请求时将电流上限降至 75%。"
                 "要求电流不超限、iq 位于两组拟合标记的近似交集、稳态电压不超过 Vdc/√3。"
                 "半母线仅作误判对照。paired 仅在零 d 轴与式 (21) 均通过时成立。",
        scope="工程静态扫描。分支 2 限 id≤0 和固定电流圆，无解时不降流补齐。"
              "估计的 iq 支撑区间不能验证整张二维磁图。拒绝原因可重叠。"
              "拒绝点只列请求转矩，电流与电压裁剪分别诊断。未验证动态弱磁、原样机增益或硬件。",
    )


def _enclose(m, c, bound, constrained):
    """Try to disprove the incumbent independently on q=I sin(t), -id=I cos(t).

    A degree n sine/cosine monomial has second derivative bounded by n². Hence
    endpoint interpolation plus M*width²/8 bounds torque throughout a cell. For
    voltage, bound each component from below using positive, decreasing f,g.
    An absent incumbent requires every cell to fail the voltage test. Numeric
    enclosure only, with slack on pruning, not a formal interval arithmetic proof.
    """
    a, b, h = m["a_h_per_a2"], m["b_h_per_a"], m["c_h"]-c["ld_h"]
    d, e, i = m["d_wb_per_a"], m["e_wb"], c["command_a"]
    k = 1.5*m["pole_pairs"]
    w = m["pole_pairs"]*math.radians(c["rpm"]*6)
    r, limit = m["nominal_r_ohm"], m["dc_link_v"]/math.sqrt(3)
    curvature = k*(e*i + 4*(abs(d)+abs(h))*i**2 + 9*abs(b)*i**3 + 16*abs(a)*i**4)
    lo, hi = m["approx_common_iq_support_a"] if constrained else (0, i)
    if constrained and (i > c["current_limit_a"] or i < lo):
        if bound is not None:
            raise ValueError("current or support rejection omitted")
        return 0

    def node(t):
        u, q = i*math.cos(t), i*math.sin(t)
        saliency, flux = h+b*q+a*q*q, e+d*q
        return t, q, u, flux, saliency+c["ld_h"], k*q*(flux+saliency*u)

    pending = [(node(math.asin(lo/i)), node(math.asin(min(i, hi)/i)))]
    cells = 0
    while pending:
        left, right = pending.pop()
        cells += 1
        width = right[0]-left[0]
        if constrained:
            vd = r*right[2] + w*right[4]*left[1]
            vq = r*left[1] + w*(right[3]-c["ld_h"]*left[2])
            if math.hypot(vd, max(0., vq)) > limit+V_TOL:
                continue
        if bound is not None and max(left[5], right[5])+curvature*width**2/8 <= bound+T_TOL:
            continue
        if width < 1e-13 or cells > 100000:
            raise ValueError("unsupported optimum or unreported feasible angle")
        middle = node((left[0]+right[0])/2)
        pending.extend(((left, middle), (middle, right)))
    return cells


def verify(rows):
    """Recompute SI coordinates, clip flags, power and duty inversion from the recorded CSV."""
    if any(list(r) != list(UNITS) or not all(map(math.isfinite, r.values())) for r in rows):
        raise ValueError("invalid magnetic stream")
    groups = groupby(rows, lambda r: r["case_id"])
    cells = absent = 0
    differences = {}
    residual = dict(current_a=0., voltage_v=0., torque_nm=0., power_w=0., gradient_nm=0.)
    for (m, c), (_, block) in zip(_cases(_parameters()["motors"]), groups, strict=True):
        points = list(block)
        if [r["branch"] for r in points] not in ([0, 1], [0, 1, 2]):
            raise ValueError("missing or reordered magnetic requests")
        p, dc, rs = m["pole_pairs"], m["dc_link_v"], m["nominal_r_ohm"]
        i, cap, ld = c["command_a"], c["current_limit_a"], c["ld_h"]
        speed, limit = math.radians(6*c["rpm"]), math.sqrt(dc*dc/3)
        lo, hi = m["approx_common_iq_support_a"]
        torques = []
        for row in points:
            x, q = row["id_a"], row["iq_a"]
            if abs(math.hypot(x, q)-i) > 1e-10:
                raise ValueError("changed requested radius")
            f = m["a_h_per_a2"]*q**2 + m["b_h_per_a"]*q + m["c_h"]
            g = m["d_wb_per_a"]*q + m["e_wb"]
            fd, fq = ld*x+g, f*q
            torque = 1.5*p*(q*fd-x*fq)
            torques.append(torque)
            vd, vq = rs*x-p*speed*fq, rs*q+p*speed*fd
            v = math.sqrt(vd**2+vq**2)
            ok = i <= cap and lo <= q <= hi and v <= limit+V_TOL
            flags = dict(current_ok=i <= cap, voltage_ok=v <= limit+V_TOL, fit_ok=lo <= q <= hi,
                         half_bus_ok=v <= dc/2+V_TOL, accepted=ok, domain_ok=len(points) == 3,
                         paired=all(z["accepted"] for z in points[:2]))
            if (any(row[k] != val for k, val in (c | flags).items())
                    or x > 0 or q < 0 or (row["branch"] == 0 and x != 0)
                    or (row["branch"] == 2 and not ok)):
                raise ValueError("inconsistent magnetic branch or feasibility flag")
            a, b, z = row["duty_a"], row["duty_b"], row["duty_c"]
            low, high = min(a, b, z), max(a, b, z)
            if low < -1e-12 or high > 1+1e-12 or abs(low+high-1) > 1e-12:
                raise ValueError("invalid centered duty")
            k = min(1., limit/v)
            errors = dict(
                current_a=max(abs(math.hypot(x, q)-i), abs(row["limited_current_a"]-min(i, cap))),
                voltage_v=max(abs(row["vd_v"]-vd), abs(row["vq_v"]-vq), abs(row["dc_v"]-dc),
                              abs(row["limit_v"]-limit), abs(row["required_v"]-v),
                              abs(row["limited_v"]-k*v), abs(dc*(2*a-b-z)/3-k*vd),
                              abs(dc*(b-z)/math.sqrt(3)-k*vq)),
                torque_nm=abs(row["torque_nm"]-torque),
                power_w=abs(1.5*(row["vd_v"]*x+row["vq_v"]*q-rs*i*i)-speed*torque),
            )
            if row["branch"] == 1:
                df = 2*m["a_h_per_a2"]*q+m["b_h_per_a"]
                grad = -x*(g+m["d_wb_per_a"]*q)+(x*x-q*q)*(f-ld)+x*x*q*df
                errors["gradient_nm"] = abs(1.5*p*grad)
            for key, error in errors.items():
                residual[key] = max(residual[key], error)
        if points[0]["accepted"] and points[1]["accepted"]:
            differences[str(c["case_id"])] = torques[1]-torques[0]
        absent += int(len(points) == 2)
        cells += _enclose(m, c, torques[1], False)
        cells += _enclose(m, c, torques[2] if len(points) == 3 else None, True)
    if (residual["power_w"] > 1e-8 or residual["voltage_v"] > V_TOL
            or max(residual[k] for k in ("current_a", "torque_nm", "gradient_nm")) > 1e-10):
        raise ValueError("magnetic SI reference mismatch")
    return residual | {"angle_cells": cells, "optimum_gap_bound_nm": T_TOL,
                       "paired_cases": len(differences), "empty_circles": absent,
                       "paired_torque_delta_nm": differences}
