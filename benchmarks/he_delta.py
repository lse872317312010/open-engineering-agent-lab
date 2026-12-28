"""Dual-sampling, dynamic Delta and polarity audit. No controller or profile registration."""

import argparse
import cmath
import math
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from benchmarks import he_ffrls as he
from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    equation,
    publish,
    replay,
    reviewed,
)
from oeal.algorithm_model import compile_model
from oeal.transforms import clarke, inverse_clarke, inverse_park, park

TEXT = PAPER / "he_delta.md"
SHA = "24477ce7087f8b9d9cfe762c4400f8f70769c293ed0813fabaac575e8251ced5"
H, T, S = he.H, he.T, he.SCALE


def source():
    return reviewed(TEXT, f"He {he.DOI}, §§2–4 and CN120377745A [0025],[0073]", SHA)


@dataclass(frozen=True)
class Rule:
    refresh: str = "half"
    column: int = 1
    residual: int = 1
    stationary: bool = False
    restore: bool = False
    seed: int = 1

    def __post_init__(self):
        if (self.refresh not in {"half", "pair", "row", "carry", "frozen"}
                or {self.column, self.residual, self.seed} - {-1, 1}):
            raise ValueError("unknown recursion")

    def initial(self):
        return he.initial() * [1, 1, self.seed]


PHYSICAL = Rule("half", -1, -1, True, True)


def _series(start):
    expr = str(1 / math.factorial(start + 8))
    for n in range(start + 7, start, -1):
        expr = f"{1/math.factorial(n)}+Z*({expr})"
    return expr


def specification(src, rule):
    original = he.specification(src)
    states = original["states"]
    states["w2"]["initial"] *= rule.seed
    updates = {s: "r1"+s for s in states}
    inputs = dict(id0="A", iq0="A", ud="V", uq="V", id1="A", iq1="A", omega="1/s",
                  ct="1", st="1", tau="s", tr="s", c1="1", s1="1", c2="1", s2="1",
                  valid="1", renew="1", r0lam="1", r1lam="1")
    coeff = dict(col=rule.column, polarity=rule.residual, exact=int(rule.stationary),
                 restore=int(rule.restore))
    params = {k: dict(unit="1", value=v) for k, v in coeff.items()}
    eqs = []

    def add(prefix, key, expr, unit="1"):
        eqs.append(equation(src, prefix, key, expr, unit))

    def delta(key, before):
        # Complex normalized integrals with cos and sin at the selected interval.
        def term(name, expr, unit="1", label="Response"):
            for token in ("Z", "tail", "phi", "rz", "base", "rho", "aarg", "farg", "mre",
                          "mim", "fre", "fim", "mag", "damp"):
                expr = expr.replace(token, key+token)
            add(label, key+name, expr, unit)

        term("aarg", before+"0*tau")
        term("Z", "aarg/4", label="Exponential")
        term("tail", _series(8), label="Exponential")
        term("phi", _series(0)+"+Z**8*tail", label="Exponential")
        term("rz", "1+Z*phi", label="Exponential")
        term("base", "phi*(1+rz)*(1+rz**2)/4", label="Exponential")
        term("rho", "1+aarg*base")
        term("farg", "omega*tau")
        for tag, f, cs, sn in (("m", "(2*farg)", "c2", "s2"), ("f", "farg", "c1", "s1")):
            num = f"(rho*{cs}-1)"
            den = f"(aarg**2+{f}**2)"
            parts = (f"({num}*aarg+rho*{sn}*{f})/{den}",
                     f"({num}*{f}-rho*{sn}*aarg)/{den}")
            for part, raw, proj in zip(("re", "im"), parts, ("c1", "(-s1)"), strict=True):
                if tag == "m":
                    raw = f"(1-exact)*{raw}+exact*base*{proj}"
                term(tag+part, raw)
        term("mag", "polarity*"+before+"2*omega*tau", "A", "Correction")
        term("damp", "restore*aarg*(base-1)", label="Correction")
        term("d", before+"1*tau*((mre-1)*ud-mim*uq)-mag*fim+damp*xd", "A", "Correction")
        term("q", before+"1*tau*((mre-1)*uq+mim*ud)+mag*(fre-1)+damp*xq", "A",
             "Correction")

    add("Rotation", "xd", "ct*id0+st*iq0", "A")
    add("Rotation", "xq", "ct*iq0-st*id0", "A")
    if rule.refresh == "carry":
        for axis in "dq":
            states["buf"+axis] = dict(unit="A", initial=0.)
            updates["buf"+axis] = "new"+axis
        delta("post", "r1w")
        for axis in "dq":
            add("Refresh", "new"+axis, f"valid*post{axis}+(1-valid)*buf{axis}", "A")
        tags = ("buf", "buf")
    else:
        for axis, unit in enumerate(he.UNITS):
            states[f"l{axis}"] = dict(unit=unit, initial=float(rule.initial()[axis]))
            updates[f"l{axis}"] = f"new{axis}"
            add("Refresh", f"new{axis}", f"renew*r1w{axis}+(1-renew)*l{axis}", unit)
        delta("lag", "l")
        tags = ("lag", "lag")
        if rule.refresh == "row":
            delta("sub", "r0w")
            tags = ("lag", "sub")
    for j, axis in enumerate("dq"):
        for n, expr, unit in ((0, "tr*x"+axis, "s*A"), (1, "tr*u"+axis, "s*V"),
                              (2, f"{j}*col*tr*omega", "1")):
            add("Regressor", f"r{j}a{n}", "valid*"+expr, unit)
        add("Mask", f"r{j}y", f"valid*(i{axis}1-x{axis}-{tags[j]}{axis})", "A")
    eqs.extend(eq for eq in original["equations"] if eq["name"].startswith(("r0", "r1")))
    flags = "".join("p" if s == 1 else "n" for s in (rule.column, rule.residual, rule.seed))
    return dict(schema="oeal.algorithm-spec/1", source_sha256=SHA,
                id=f"he-delta-{rule.refresh}-{flags}-{int(rule.stationary)}{int(rule.restore)}",
                period_s=H, inputs=inputs, parameters=params, states=states, equations=eqs,
                outputs={f"x{i}": f"r1w{i}" for i in range(3)}, updates=updates,
                assumptions=[
                    "Two scalar updates after the measured half interval. Bounded host provides "
                    "aligned observations, positive speed, trigonometry, flags and durations.",
                    "Only simulated. Both e signs positive in journal, other signs diagnostic. "
                    "The optional stationary input and restored decay are independent derivations.",
                    f"Refresh={rule.refresh}. A carried correction starts at zero. "
                    "Scaled exponential evaluated only inside |sigma*tau|<=2.",
                ])

def schedule(data, omega, rule, timing="hhh", gate="both_h", correction=False, shift=0):
    if (omega <= 0 or gate not in {"both_h", "both_T", "local_h"} or shift not in {-1, 0, 1}
            or len(timing) != 3 or set(timing)-set("Th")):
        raise ValueError("unknown timing or speed")
    for pair in data:
        ts = T if gate == "both_T" else H
        flags = [he.gate(p[3], abs(p[0]), omega, ts)[0] for p in pair]
        any_update = False
        for j, (i, u, end, abc, theta, _) in enumerate(pair):
            accept = flags[j] if gate == "local_h" else all(flags)
            rot, tau, tr = [T if flag == "T" and not j else H for flag in timing]
            if accept and correction:
                u += complex(*park(*clarke(*he.compensation(abc, j))[:2], theta))
            u *= cmath.exp(-1j*shift*omega*T*(1.5, .75)[j])
            renew = accept and (rule.refresh in {"row", "half"} or
                                (rule.refresh == "pair" and (j or not flags[1])))
            yield dict(id0=i.real, iq0=i.imag, id1=end.real, iq1=end.imag, ud=u.real, uq=u.imag,
                       ct=math.cos(omega*rot), st=math.sin(omega*rot), tr=tr, tau=tau,
                       omega=omega, c1=math.cos(omega*tau), s1=math.sin(omega*tau),
                       c2=math.cos(2*omega*tau), s2=math.sin(2*omega*tau),
                       valid=int(accept), renew=int(renew),
                       r0lam=he.LAMBDA if accept and not any_update else 1., r1lam=1.)
            any_update |= accept


def _correction(point, x, rule):
    """Independent complex reference. No Taylor approximation or real matrix expansion."""
    a, b, c = x
    dt, w = point["tau"], point["omega"]
    if abs(a*dt) > 2.:
        raise ArithmeticError("outside series audit domain")

    def integral(f):
        z = complex(a, -f)*dt
        return dt if not z else dt*np.expm1(z)/z

    m = cmath.exp(-1j*w*dt)*integral(0) if rule.stationary else integral(2*w)
    u = complex(point["ud"], point["uq"])
    ei = complex(point["ct"], -point["st"])*complex(point["id0"], point["iq0"])
    return (b*(m-dt)*u+rule.residual*c*(integral(w)-dt)*1j*w
            + rule.restore*(math.expm1(a*dt)-a*dt)*ei)


def reference(inputs, rule):
    """Rebuild independent Δ at every update from the information-form posterior only."""
    w = cache = rule.initial()
    info = np.eye(3)/he.P0
    rhs = info@(w/S)
    buf = 0j
    records = []
    history, weighting = [], 0.
    fail = None
    for k, sample in enumerate(inputs):
        xi = complex(sample["ct"], -sample["st"])*complex(sample["id0"], sample["iq0"])
        end = complex(sample["id1"], sample["iq1"])
        u = complex(sample["ud"], sample["uq"])
        aa = sample["tr"]*np.array([xi, u, 1j*rule.column*sample["omega"]])
        active = sample["valid"]
        partial, pending = [], []
        try:
            for j, a in enumerate((aa.real, aa.imag)):
                delta = buf if rule.refresh == "carry" else _correction(sample, cache, rule)
                y = active*(end-xi-delta)
                y = (y.real, y.imag)[j]
                ar, lam = active*a*S, sample[f"r{j}lam"]
                weighting += math.log(lam)
                if active:
                    info = lam*info + np.outer(ar, ar)
                    rhs = lam*rhs + ar*y
                    pending.append([*ar, y, weighting])
                w = np.linalg.solve(info, rhs)*S
                partial.append((w, np.linalg.inv(info), y, (delta.real, delta.imag)[j]))
                if rule.refresh == "row" and active:
                    cache = w
            if sample["renew"]:
                cache = w
            if rule.refresh == "carry":
                candidate = _correction(sample, w, rule)
                if active:
                    buf = candidate
        except ArithmeticError as exc:
            fail = dict(half_index=k, time_s=k*H, reason=str(exc),
                        sigma_tau=float((w if rule.refresh == "carry" else cache)[0]*sample["tau"]))
            break
        history.extend(pending)
        records.append(partial)
    if not history:
        raise ValueError("no accepted samples")
    logs = np.array(history)
    discount = logs[-1, -1]
    free = logs[:, :4]*np.exp((discount-logs[:, -1])/2)[:, None]
    prior = np.column_stack((np.eye(3), rule.initial()/S))*math.sqrt(math.exp(discount)/he.P0)
    batch = np.vstack((prior, free))
    svd = np.linalg.lstsq(batch[:, :3], batch[:, 3], rcond=None)[0]*S
    singular = np.linalg.svd(free[:, :3], compute_uv=False)
    return records, fail, svd, singular


def fit(root, tag, src, data, rpm, rule=Rule(), **options):
    spec = specification(src, rule)
    compile_model(spec, src)
    omega = math.tau*(rpm*he.P/60)
    inputs = list(schedule(data, omega, rule, **options))
    ref, failure, batch, singular = reference(inputs, rule)
    inputs = inputs[:len(ref)]
    receipt, columns, rows = replay(root/tag, TEXT, src, spec, inputs)
    errors = np.zeros(4)
    hist = []
    accepted = missing = outside = failed_sign = 0
    min_eig = math.inf
    for k, (sample, row, step) in enumerate(zip(inputs, rows, ref, strict=True)):
        obs = dict(zip(columns, row, strict=True))
        enabled = sample["valid"]
        accepted += enabled
        if not enabled:
            missing += int(any(obs["state_before."+s] != obs["state_after."+s]
                               for s in spec["states"]))
        entry = [k, (k+1)*H, enabled, sample["renew"]]
        for j, (expected, covariance, y, delta) in enumerate(step):
            prefix = f"equation.r{j}"
            x = np.array([obs[prefix+"w"+str(i)] for i in range(3)])
            p = np.array([[obs[prefix+f"p{min(i,b)}{max(i,b)}"] for b in range(3)]
                          for i in range(3)])/np.outer(S, S)
            key = {"carry": "buf", "row": ("lag", "sub")[j]}.get(rule.refresh, "lag")
            variable = "state_before." if key == "buf" else "equation."
            actual = obs[variable+key+"dq"[j]]
            min_eig = min(min_eig, float(np.linalg.eigvalsh(p)[0]))
            errors = np.maximum(errors, [
                np.max(np.abs((x-expected)/S)),
                np.linalg.norm(p-covariance)/max(1., np.linalg.norm(covariance)),
                abs(obs[prefix+"y"]-y), abs(actual-delta)])
            entry.extend([actual, delta, *x, *expected])
        outside += int(enabled and (x[0] >= 0 or x[1] <= 0))
        failed_sign += int(enabled and x[1] > 0 and x[2] <= 0)
        hist.append(entry)
    np.savetxt(root/tag/"independent.csv", hist, delimiter=",", comments="", header=(
        "half,end_s,valid,renew,delta_d,ref_delta_d,sd,bd,cd,ref_sd,ref_bd,ref_cd,"
        "delta_q,ref_delta_q,s,b,c,ref_s,ref_b,ref_c"))
    estimate = he.decode(x, "printed", omega)
    rank = int(sum(singular > singular[0]*he.RANK_RTOL))
    status = ("stopped_domain" if failure else "rank_deficient" if rank < 3
              else estimate["status"])
    return dict(receipt=receipt, rpm=rpm, rule=asdict(rule), options=options,
                accepted_halves=accepted, skipped_halves=len(inputs)-accepted,
                state_changes_on_skip=missing, invalid_RL_halves=outside,
                nonpositive_flux_halves=failed_sign, raw_x=x.tolist(),
                raw_psi_Wb=float(x[2]/x[1]) if x[1] else None,
                status=status, estimate=estimate if not failure and rank == 3 else None,
                stopped_before=failure, rank=rank, singular=singular.tolist(),
                max_scaled_w_error=errors[0], relative_P_error=errors[1],
                y_error_a=errors[2], delta_error_a=errors[3], min_scaled_eigenvalue=min_eig,
                batch_scaled_error=float(np.max(np.abs((x-batch)/S))), batch=batch.tolist())


def witness(rpm):
    """A full-rank, gated sign witness. The first q row isolates the discrepancy."""
    if rpm not in {500, 1000, 1500, 2000}:
        raise ValueError("outside witness set")
    m = 64
    case = he.Case(he.R, he.L, rpm*he.P/60, T, 2*m, 0)
    w = case.w
    s, b, c = -he.R/he.L, 1/he.L, he.PSI/he.L
    start, command, theta = (1., 45., math.tau-.14) if rpm == 2000 else (5., 20., .19)
    rot = cmath.exp(-1j*w*H)
    i, u = start/rot, command/rot
    volts = inverse_park(u.real, u.imag, theta)
    if he.average_svpwm(*volts, he.VDC)[:2] != volts:
        raise ValueError("witness outside modulation")
    x = np.array([i.real, i.imag])
    raw, matrix = [], []
    err = 0.
    for n in range(2*m+1):
        t = n*case.h
        angle = theta+w*t
        abc = inverse_clarke(*inverse_park(*x, angle))
        local = complex(*park(*volts, angle))
        current = complex(*x)
        analytic = (cmath.exp(complex(s, -w)*t)*i
                    + b*cmath.exp(-1j*w*t)*u*math.expm1(s*t)/s
                    - c*1j*w*np.expm1(complex(s, -w)*t)/complex(s, -w))
        err = max(err, abs(current-analytic))
        raw.append([t, angle, *abc, *x, *volts, local.real, local.imag, analytic.real,
                    analytic.imag, abs(current)*math.sin(w*H), abs(current)*math.sin(w*T)])
        if n == 0 or n == m:
            ar = H*np.array([rot*current, local, 1j*w])
            matrix.extend([ar.real, ar.imag])
        if n < 2*m:
            x = he.advance_electrical(case, he.MOTOR, x, theta/w+t, *volts, 1)
    data = np.array(raw)
    sampled = data[::m]
    minima = np.min(abs(sampled[:, 2:5]), axis=1)
    sv = np.linalg.svd(np.array(matrix)*S, compute_uv=False)
    crossings = np.argwhere(data[1:, 2:5]*data[:-1, 2:5] < 0)
    j1, j2 = [np.expm1(complex(s, -f)*H)/complex(s, -f) for f in (w, 2*w)]
    emf = c*w*j1.real
    voltage = (b*j2*u).imag
    return raw, dict(
        rpm=rpm, start_projected_A=start, voltage_projected_V=command, theta0_rad=theta,
        omega_sq_over_sigma_sq=(w/s)**2, sv=sv.tolist(), rank=int(sum(sv > sv[0]*he.RANK_RTOL)),
        minima_minus_h_A=(minima-sampled[:, -2]).tolist(),
        minima_minus_T_A=(minima-sampled[:, -1]).tolist(),
        phase_crossing_brackets_s=[["abc"[p], raw[n][0], raw[n+1][0]] for n, p in crossings],
        native_max_error_A=err, max_i_A=float(np.max(np.linalg.norm(data[:, 5:7], axis=1))),
        first_q_native_A=sampled[1, 6], first_q_analytic_A=-emf, first_q_J4_A=voltage-emf,
        first_q_J6_7_A=voltage+emf, first_q_J5_input_A=voltage,
        fixed_RL_scalar_contraction=1-j1.real/H,
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = source()
    runs, streams, physics = {}, {}, {}
    for rpm, controlled in ((2000, False), (500, False), (2000, True)):
        key = f"rpm{rpm}" + ("_pi" if controlled else "")
        data, rows, meta = he.acquire(rpm, distorted=controlled, regulated=controlled)
        physics[key] = meta
        w = math.tau*(rpm*he.P/60)
        meta["P_0071_omega_sq_over_sigma_sq"] = (w*he.L/he.R)**2
        for pair, start in zip(data, range(0, len(rows), 2), strict=True):
            for j, (i, _, _, abc, _, _) in enumerate(pair):
                ok, threshold = he.gate(abc, abs(i), w, H)
                rows[start+j][8] = int(ok)
                rows[start+j].append(threshold)
        streams[key] = archive_stream(
            root, key, "time_s theta_rad ia_a ib_a ic_a id_a iq_a gate_T_a enabled "
            "cmd_d_v cmd_q_v error_a_v error_b_v error_c_v alpha_v beta_v applied_d_v "
            "applied_q_v next_d_a next_q_a exact_d_a exact_q_a target_d_a target_q_a "
            "old_d_v old_q_v new_d_v new_q_v gate_h_a", rows,
            "Half starts kT,kT+h. Endpoints at t+h. Aligned local dq and stationary holds. "
            "Both thresholds archived. enabled is local h. A pair decision is available at kT+h.",
        )

        def trial(label, rule=Rule(), *, _data=data, _rpm=rpm, _key=key, **opts):
            options = dict(timing="hhh", gate="both_h", shift=0, correction=False)
            options.update(opts)
            runs[f"{_key}_{label}"] = fit(root, f"{_key}_{label}", src, _data, _rpm, rule,
                                         **options)

        if controlled:
            trial("printed", correction=True)
            trial("physical", PHYSICAL, correction=True)
            trial("uncompensated", PHYSICAL)
            continue
        for mode in ("half", "pair", "row", "carry", "frozen"):
            trial(mode, Rule(mode))
        trial("physical", PHYSICAL)
        trial("mixed", timing="TTh")
        trial("long", timing="TTT")
        if rpm == 2000:
            trial("rotate", timing="Thh")
            trial("delta", timing="hTh")
            trial("scale", timing="hhT")
            trial("rotate_scale", timing="ThT")
            trial("delta_scale", timing="hTT")
            trial("both_stationary", Rule(column=-1, residual=-1, stationary=True))
            trial("both_decay", Rule(column=-1, residual=-1, restore=True))
            trial("column", Rule(column=-1))
            trial("residual", Rule(residual=-1))
            trial("both", Rule(column=-1, residual=-1))
            trial("mirror", Rule(seed=-1))
            trial("old", Rule("frozen"), gate="both_T")
            trial("local", gate="local_h")
            trial("delay", shift=1)
            trial("advance", shift=-1)
    witnesses = {}
    for speed in (500, 1000, 1500, 2000):
        key = f"witness{speed}"
        raw, witnesses[key] = witness(speed)
        streams[key] = archive_stream(
            root, key, "time_s theta_rad ia_a ib_a ic_a id_a iq_a alpha_v beta_v "
            "ud_v uq_v exact_d_a exact_q_a gate_h_a gate_T_a", raw,
            "Transient, relative time, 64 native substeps per half. "
            "Sample at indices 0,64,128. Complete first q observation at index 64.",
        )
    ideal = runs["rpm2000_half"]
    signed = runs["rpm2000_mirror"]
    mirror_error = float(np.max(np.abs((np.array(signed["raw_x"])*[1, 1, -1]
                                        -runs["rpm2000_both"]["raw_x"])/S)))
    checks = dict(
        sign_witness=all(z["rank"] == 3 and z["native_max_error_A"] < he.NATIVE_TOL and
                         min(z["minima_minus_T_A"]) > 0 and z["first_q_J6_7_A"] > 0 and
                         z["first_q_native_A"] < 0 and z["max_i_A"] < 7.2
                         for z in witnesses.values()),
        gate_counterexample=bool(witnesses["witness2000"]["phase_crossing_brackets_s"]),
        physical=all(m["native_max_error_a"] < he.NATIVE_TOL for m in physics.values()),
        skip_freeze=all(r["state_changes_on_skip"] == 0 for r in runs.values()),
        independent=all(max(r[k] for k in ("max_scaled_w_error", "relative_P_error",
            "delta_error_a", "y_error_a", "batch_scaled_error")) < he.FIT_TOL
                        and r["min_scaled_eigenvalue"] > 0 for r in runs.values()),
        sign_invariance=mirror_error < 1e-10,
        negative_persists=all(runs[f"rpm{rpm}_{m}"]["raw_psi_Wb"] < 0 for rpm in
                              (500, 2000) for m in ("half", "pair", "row", "carry", "frozen")),
        mixed_rejected=runs["rpm2000_mixed"]["status"] == "stopped_domain",
        half_refresh=ideal["rank"] == 3 and ideal["status"] == "rejected_flux_sign",
        independent_physical=all(runs[f"{k}_physical"]["status"] ==
                                 "conditional_numeric_estimate" for k in physics),
    )
    settings = dict(
        motor=asdict(he.MOTOR), rpm_fixed=True, periods=800, half_s=H, pwm_s=T,
        substeps_per_half=16, injection_A=.5, injection_Hz=10, initial_phase_rad=.3,
        iq_A=4/(1.5*he.P*he.PSI), prior_R_L_psi=he.PRIOR, P0_scaled=he.P0, scales=S.tolist(),
        duty="paired gating both_h unless specified, strict all phases, lambda once per "
             "nonempty PWM at first accepted d row. Refuse |cached sigma*tau| > 2.",
        lambda_accepted=he.LAMBDA, mirror_scaled_error=mirror_error, rank_rtol=he.RANK_RTOL,
        distortion=dict(Vdc=he.VDC, td=he.TD, ton=he.TON, toff=he.TOFF, Vce=he.VCE, Vd=he.VD),
        regulated="synthetic average distortion, prior feed-forward dq PI, Kp=700 L0, "
                  "Ki=700 R0, tracking 700/s, 7 A limit, no added delay",
        timing="each h, endpoints at (n+1)h, timing encodes first rotation, Delta and "
               "regression durations respectively. For second row pair all h.",
        angle_test="u only times exp(-j shift omega (1.5 or .75) T) per half",
        witnesses=witnesses, physics=physics, fit_tol=he.FIT_TOL, native_tol_A=he.NATIVE_TOL,
    )
    return publish(root, __file__, he.DOI, runs, streams, settings, [
        "CN120377745A [0073] specifies a next-recursion update in a related disclosure. "
        "Journal implementation, actual clock and gate, output convention and prior unknown.",
        "P (4),(6),(11),(12),(13) do not uniquely specify a dimensional two-step matrix.",
        "J (4) versus J (6)-(7) polarity and J (5) hold kernel unresolved in author firmware.",
        "Modelled mean inverter errors, no ADC/switch logs. No physical or controller admission.",
    ], checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
