"""Conditional locked-shaft timing and vector tests. No author hardware parameters."""
import math

import numpy as np

from benchmarks.huo_paper_binding import CITATION, SOURCE, normalized_tan, spec
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.paper_source import ingest_source

R, L, T = .2, .0005, 50e-6
H = T / 2
BUS = 48.
M = MotorParameters(R, L, L, .003, 4, .01)
LIMIT = BUS / math.sqrt(3)
PI = CurrentPIParameters(2., 800., 2., 800., LIMIT, 15., 4000.)


def hold(i, u, dt, motor=M):
    if dt == 0:
        return i
    if not 0 < dt <= T:
        raise ValueError("invalid hold")
    c = Case(motor.stator_resistance_ohm, motor.d_inductance_h, 0, dt, 1, 0)
    return complex(*advance_electrical(c, motor, np.array([i.real, i.imag]), 0,
                                       u.real, u.imag, 8))


def exact(i, u, dt, motor=M):
    x = -motor.stator_resistance_ohm * dt / motor.d_inductance_h
    return i * math.exp(x) - u * math.expm1(x) / motor.stator_resistance_ohm


def pi_step(state, measured, target, dt):
    out = current_control_step(PI, state, reference_d_a=0., reference_q_a=target,
                               measured_d_a=0., measured_q_a=measured, period_s=dt)
    return out.vq_v, out.next_state, out.voltage_limited


def load(staged, k, drop=None):
    events = [(j, 2*k, 2*k+j, v) for j, v in enumerate(staged) if j != drop]
    if [e[0] for e in events] != [0, 1]:
        raise ValueError("missing load slot")
    if any(abs(e[-1]) > LIMIT for e in events):
        raise ValueError("outside linear voltage domain")
    return events


def huo():
    src = ingest_source(SOURCE, citation=CITATION, source_kind="transcription")
    model = compile_model(spec(src), src)
    traces, metrics = {}, {}
    for drop in (0, 1):
        try:
            load([1., 2.], 0, drop)
        except ValueError as err:
            metrics[f"missing_slot_{drop}"] = str(err)
        else:
            raise AssertionError("accepted missing load")
    for mode in ("pi", "cancel", "literal", "axis", "pi_mismatch", "cancel_mismatch"):
        motor = MotorParameters(R, L*1.1, L*1.1, .003, 4, .01) if "mismatch" in mode else M
        adc, loads, truth = [], [], []
        state, i, z = CurrentPIState(), 0j, 0j
        for k in range(96):
            q = i.imag
            ref = .3 if k < 48 else -.2
            adc.append(dict(cohort=k, time_s=k*T, q_a=q, ref_a=ref, old_v=state.integral_q_v))
            if mode in ("literal", "axis"):
                # One ADC cohort. Both PI updates complete before the first load.
                y = .1
                inputs = dict(id=0., iq=q, rd=0., rq=ref, x=y, y=y, td=0.,
                              tql=normalized_tan(ref), tqa=normalized_tan(ref-q))
                estimated = model.step(inputs)["outputs"]["iq2_"+mode]
                u, state, _ = pi_step(state, q, ref, H)
                v, state, _ = pi_step(state, estimated, ref, H)
                staged = (u, v)
                adc[-1]["estimated_mid_a"] = estimated
            else:
                u, state, _ = pi_step(state, q, ref, T)
                staged = (u, u) if mode.startswith("pi") else (u+4, u-4*math.exp(-.01))
            adc[-1]["new_v"] = state.integral_q_v
            for slot, stage, epoch, v in load(staged, k):
                loads.append(dict(cohort=k, slot=slot, stage_half=stage, load_half=epoch,
                                  time_s=epoch*H, staged_v=staged[slot], applied_v=v))
                i = hold(i, 1j*v, H, motor)
                z = exact(z, 1j*v, H, motor)
                truth.append(dict(time_s=(epoch+1)*H, cohort=k, slot=slot, instrument_a=i.imag,
                                  reference_a=z.imag, err_a=abs(i-z)))
        traces.update({mode+"_adc": adc, mode+"_loads": loads, mode+"_instrument": truth})
        diff = [abs(a["instrument_a"]-b["instrument_a"]) for a, b in
                zip(truth, traces["pi_mismatch_instrument" if "mismatch" in mode
                                  else "pi_instrument"], strict=True)]
        metrics[mode] = dict(mid_delta_vs_pi_a=max(diff[::2]), end_delta_vs_pi_a=max(diff[1::2]),
                             max_reference_err_a=max(x["err_a"] for x in truth))
    return dict(doi="10.15938/j.emc.2024.09.014", prior="Eq.7–9、首匹配、归一化界",
                method="合成锁轴 20 kHz，单 ADC 双装载。PI、抵消对、印刷/分轴估计与 L+10%。",
                pending="R/L、增量系数、PI 和装载时刻未获作者确认。未复现 1370/1250 Hz。",
                parameters=dict(R_ohm=R, L_h=L, T_s=T, bus_v=BUS, kp=2, ki=800,
                                y_a=.1, normalization_a=1, source_sha256=src["source_sha256"]),
                metrics=metrics, traces=traces)


VQ = 16*math.sqrt(3)
A, B = complex(16, VQ), complex(-16, VQ)
VECTORS = (0j, 32+0j, A, B, -32+0j, -A, -B)
EPS = 1e-9  # A/s, original absolute skip threshold


def slopes(i, indices):
    values = {}
    for index in indices:
        u = VECTORS[index]
        dx = state_derivative(PMSMState(i.real, i.imag, 0., 0.), PMSMInput(u.real, u.imag), M)
        values[index] = complex(dx.id_a, dx.iq_a)
    return values


def endpoint(i, a, b, t):
    return exact(exact(i, a, t), b, T-t)


def dwell(i, a, b, target, objective, tick=0.):
    # For locked isotropic RL the reachable locus is a straight segment in current.
    lo, hi = endpoint(i, a, b, 0.), endpoint(i, a, b, T)
    span = hi-lo
    fractions = [0., 1.]
    for gap, width in ((target.real-lo.real, span.real), (target.imag-lo.imag, span.imag)):
        if width:
            fractions.append(min(1., max(0., gap/width)))
    times = [L/R*math.log1p(x*math.expm1(R*T/L)) for x in fractions]
    if tick:
        times = [min(T, max(0., f(t/tick)*tick)) for t in times for f in (math.floor, math.ceil)]

    def cost(t):
        # Avoid two separate floating propagations breaking an exact q tie.
        err = lo + span * (math.expm1(R*t/L)/math.expm1(R*T/L)) - target
        d, q = abs(err.real), abs(err.imag)
        return (q, d) if objective == "q" else (d+q, q)

    return min(times, key=cost)


def _q_pair(i, a, b, target, include_equal):
    """Exact locked RL, q first then d on a common 1 us timer grid."""
    difference = (a.imag - b.imag) / L
    if abs(difference) < EPS and not include_equal:
        return None
    t = dwell(i, a, b, target, "q", 1e-6)
    # Evaluate the same affine segment as dwell, preserving constant-q ties.
    lo, hi = exact(i, b, T), exact(i, a, T)
    err = lo + (hi-lo) * (math.expm1(R*t/L) / math.expm1(R*T/L)) - target
    return (abs(err.imag), abs(err.real)), t


def _matched(q, *, lazy, include_equal):
    """Hold first-vector ranking, second-vector search, dynamics and timer fixed."""
    rows = []
    i = z = 0j
    old = 0
    for k in range(90):
        ref = 1j*(q if k < 30 else -q if k < 60 else .5*q)
        active = range(1, 7) if k % 30 == 0 else ((old-2)%6+1, old, old%6+1)
        s = slopes(i, active if lazy else range(7))
        # Same staged Euler L1 shortlist as before. Only the pair uses exact q priority.
        first = [(abs((i+T*s[j]-ref).real)+abs((i+T*s[j]-ref).imag), j) for j in active]
        old = min(first, key=lambda x: x[0])[1]
        a = VECTORS[old]
        options = []
        for j in (0, (old-2)%6+1, old%6+1):
            pair = _q_pair(i, a, VECTORS[j], ref, include_equal)
            if pair is not None:
                options.append((*pair, j))
        cost, t, second = min(options, key=lambda x: x[0])
        b = VECTORS[second]
        i = hold(hold(i, a, t), b, T-t)
        z = endpoint(z, a, b, t)
        rows.append(dict(k=k, ref_q_a=ref.imag, first=old, second=second,
                         first_s=t, slope_calls=len(s), pairs=len(options),
                         q_cost_a=cost[0], d_cost_a=cost[1], d_a=i.real, q_a=i.imag,
                         err_a=abs(i-ref), reference_err_a=abs(i-z)))
    return rows


def dong():
    q = exact(0j, A, T).imag
    traces, metrics = {}, {}
    rows = []
    for label, b, target in (("equal", B, 1j*q), ("outside_q", B, 1j*(q+.2)),
                             ("outside_d", B, 2+1j*q), ("synthetic_tradeoff", B-1j, 1j*q)):
        for objective in ("q", "L1"):
            for resolution in (0., 1e-6):
                t = dwell(0j, A, b, target, objective, resolution)
                x = hold(hold(0j, A, t), b, T-t)
                rows.append(dict(case=label, objective=objective, timer_s=resolution,
                                 second_v=[b.real, b.imag],
                                 target_d_a=target.real, target_q_a=target.imag, first_s=t,
                                 d_a=x.real, q_a=x.imag, d_error_a=x.real-target.real,
                                 q_error_a=x.imag-target.imag, exact_error_a=abs(
                                     x-endpoint(0j,A,b,t)),
                                 reachable=abs(x-target)<1e-10))
    traces["pair"] = rows
    traces["threshold"] = []
    for delta in (0., .5*EPS, EPS, math.nextafter(EPS, 0.), 2*EPS, -2*EPS):
        # Synthetic slope perturbation, distinct from physical switching vectors.
        b = B - 1j*delta*L
        actual = A.imag/L - b.imag/L
        traces["threshold"].append(dict(request_a_s=delta, represented_a_s=actual,
                                          skip_requested=abs(delta)<EPS,
                                          skip_actual=abs(actual)<EPS,
                                          first_s=dwell(0j,A,b,1j*q,"q")))
    for branch in ("full_skip", "staged_skip", "lazy_exact", "pi"):
        run = []
        i = z = 0j
        state = CurrentPIState()
        old = 0
        for k in range(90):
            ref = 1j*(q if k < 30 else -q if k < 60 else .5*q)
            active = list(range(1,7))
            if branch != "full_skip" and old and k%30:
                active = [(old-2)%6+1, old, old%6+1]
            s = slopes(i, [] if branch=="pi" else active if branch=="lazy_exact" else range(7))
            skipped = 0
            if branch == "pi":
                v, state, _ = pi_step(state, i.imag, ref.imag, T)
                a, b, t = 1j*v, 0j, T
            else:
                def l1(e):
                    return abs(e.real)+abs(e.imag)
                old = min(active, key=lambda j, i=i, s=s, ref=ref: l1(i+T*s[j]-ref))
                a = VECTORS[old]
                choices = []
                for j in (0, (old-2)%6+1, old%6+1):
                    b = VECTORS[j]
                    if branch == "lazy_exact":
                        t = dwell(i, a, b, ref, "L1", 1e-6)
                        err = endpoint(i,a,b,t)-ref
                    else:
                        den = s[old].imag-s[j].imag
                        if abs(den)<EPS:
                            skipped += 1
                            continue
                        raw = (ref.imag-i.imag-T*s[j].imag)/den
                        t = min(T,max(0.,raw))
                        err = i+t*s[old]+(T-t)*s[j]-ref
                    choices.append((l1(err), t, b))
                _, t, b = min(choices, key=lambda x: x[0])
            i = hold(hold(i,a,t), b,T-t)
            z = endpoint(z,a,b,t)
            run.append(dict(k=k, ref_q_a=ref.imag, first_v=[a.real,a.imag],
                            second_v=[b.real,b.imag], first_s=t, slope_calls=len(s),
                            skips=skipped, d_a=i.real, q_a=i.imag, err_a=abs(i-ref),
                            reference_err_a=abs(i-z)))
        traces[branch] = run
        metrics[branch] = dict(slope_calls=sum(x["slope_calls"] for x in run),
                               skipped=sum(x["skips"] for x in run),
                               rms_a=math.sqrt(sum(x["err_a"]**2 for x in run)/len(run)),
                               max_reference_err_a=max(x["reference_err_a"] for x in run))
    for lazy in (False, True):
        for include in (False, True):
            key = "q_" + ("lazy" if lazy else "eager") + ("_tie" if include else "_skip")
            run = traces[key] = _matched(q, lazy=lazy, include_equal=include)
            metrics[key] = dict(
                slope_calls=sum(x["slope_calls"] for x in run),
                pairs=sum(x["pairs"] for x in run),
                rms_a=math.sqrt(sum(x["err_a"]**2 for x in run)/len(run)),
                q_rms_a=math.sqrt(sum((x["q_a"]-x["ref_q_a"])**2 for x in run)/len(run)),
                max_reference_err_a=max(x["reference_err_a"] for x in run),
            )
    metrics.update(q_a=q, single_abs_d_a=abs(exact(0j,A,T).real), equal_dwell_s=rows[0]["first_s"])
    return dict(doi="10.3390/en17010147", prior="原 q 斜率跳过基线；全选与缩选均预算七项",
                method="锁轴 RL，48 V 两相邻有效矢量。精确驻留分开比较 q 优先与 L1。"
                       "新增四支固定首矢量排序、精确分段、q 优先、1 µs。仅改变预计算或等 q。",
                pending="等斜率处理是候选。作者选矢量、定时器及真实负载未核。调用数不代表耗时。",
                parameters=dict(R_ohm=R, L_h=L, T_s=T, bus_v=BUS, threshold_a_s=EPS),
                metrics=metrics, traces=traces)
