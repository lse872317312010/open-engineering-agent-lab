"""Bach 2026 DCC-MPCC Eq14–18 conditional native delay estimator audit."""
import argparse
import hashlib
import itertools
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from oeal import algorithm_model, foc, paper_source, transforms
from oeal.models import pmsm

DOI = "10.48084/etasr.17634"
PDF_SHA = "c4d2425c5c8256529f0f39b85d0b7fc3a9d02ddcbe0c86cfa11d4a1c25c0205b"
PDF_BYTES = 2467840
PAGE5_SHA = "429e2cc5e5e28a44f19ce92ace97f86a607d9c45f732edccbe57d93b7d70bf0d"
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
R, L, PSI, P, J, B, BUS, LOAD = .11, .00097, .1119, 4, .0016, .0002024, 460., 15.
MOTOR = pmsm.MotorParameters(R, L, L, PSI, P, J, B)
NOTE = (
    "Bach et al. DOI10.48084/etasr.17634 exact PDF SHA "+PDF_SHA+"; page 5 visually checked.\n"
    "Eq14-16: a=m1-p0, b=m2-p1, e=m0-p0; Td=Ts*e/(a+b); delta1=Td*a/Ts.\n"
    "Eq17: ic=m0-delta1. Eq18 Euler dq prediction; Fig5 shows d and q compensation, "
    "but printed Eq14-17 are q only. Host guard is not from author.\n"
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, indent=2)+"\n").encode()


def checked_pdf(pdf):
    pdf = Path(pdf)
    if (pdf.is_symlink() or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES
            or sha(pdf.read_bytes()) != PDF_SHA):
        raise ValueError("Bach original PDF identity mismatch")
    src = paper_source.ingest_source(pdf, citation="Bach et al. DOI10.48084/etasr.17634")
    if src["source_sha256"] != PDF_SHA or len(src["pages"]) != 10:
        raise ValueError("Bach source importer identity mismatch")
    if src["pages"][4]["sha256"] != PAGE5_SHA:
        raise ValueError("Bach reviewed PDF extraction identity mismatch")
    for name, digest in PINS.items():
        if sha((ROOT/name).read_bytes()) != digest:
            raise ValueError("Bach native model binding differs")
    return src["extractor"]


def compile_ratio(ts):
    digest = sha(NOTE.encode())
    src = paper_source.verify_source({"schema": "oeal.paper-source/1", "citation": DOI,
        "source_kind": "transcription", "source_sha256": digest, "extractor": "utf8",
        "pages": [{"page": 1, "text": NOTE, "sha256": digest}]})
    anchor = {"page": 1, "start": NOTE.index("Eq14"), "end": len(NOTE),
              "sha256": sha(NOTE[NOTE.index("Eq14"):].encode())}
    equations = [("a", "A", "m1-p0"), ("b", "A", "m2-p1"), ("e", "A", "m0-p0"),
                 ("delay", "s", "period_s*e/(a+b)"), ("delta", "A", "delay*a/period_s"),
                 ("corrected", "A", "m0-delta")]
    return algorithm_model.compile_model({"schema": "oeal.algorithm-spec/1",
        "id": "bach-2026-dcc-q-ratio", "source_sha256": digest, "period_s": ts,
        "assumptions": ["Source q-axis ratio; denominator and physical delay guards external.",
                        "Clock is engineering fixture, not disclosed source Ts."],
        "inputs": {k: "A" for k in ("m0", "m1", "m2", "p0", "p1")},
        "parameters": {"period_s": {"unit": "s", "value": ts}}, "states": {},
        "equations": [{"name": n, "unit": u, "expr": e, "anchor": anchor}
                      for n, u, e in equations],
        "outputs": {"delay": "delay", "corrected": "corrected"}, "updates": {}}, src)


def ratio(model, ts, m0, m1, m2, p0, p1):
    a, b, e = m1-p0, m2-p1, m0-p0
    den = a+b
    if abs(den) <= 1e-9:
        return "singular", None, None
    expected = ts*e/den
    got = model.step(dict(m0=m0, m1=m1, m2=m2, p0=p0, p1=p1))["outputs"]
    if not math.isclose(got["delay"], expected, rel_tol=1e-12, abs_tol=1e-15):
        raise ArithmeticError("Bach compiler delay parity")
    corrected = m0-expected*a/ts
    if not math.isclose(got["corrected"], corrected, rel_tol=1e-12, abs_tol=1e-12):
        raise ArithmeticError("Bach compiler corrected current parity")
    if not 0 <= expected <= ts:
        return "outside_clock", expected, None
    return "valid", expected, corrected


def euler(i, vdq, wm, ts):
    d, q = i
    w = P*wm
    return np.array([d+ts*(vdq[0]-R*d+w*L*q)/L,
                     q+ts*(vdq[1]-R*q-w*(L*d+PSI))/L])


def vectors():
    return [np.array([BUS*(2*a-b-c)/3, BUS*(b-c)/math.sqrt(3)])
            for a,b,c in itertools.product((0,1), repeat=3)]


def independent_hold(state, voltage, duration, ts):
    # Independent explicit RK4, independently stated stationary-to-dq projection.
    if duration == 0:
        return state.as_array()
    n = math.ceil(duration/(ts/32))
    dt = duration/n
    x = state.as_array()

    def rhs(v):
        d, q, wm, ang = v
        c, s = math.cos(P*ang), math.sin(P*ang)
        vd, vq = voltage[0]*c+voltage[1]*s, -voltage[0]*s+voltage[1]*c
        w = P*wm
        return np.array([(vd-R*d)/L+w*q, (vq-R*q-w*PSI)/L-w*d,
                         (1.5*P*PSI*q-LOAD-B*wm)/J, wm])
    for _ in range(n):
        a = rhs(x)
        b = rhs(x+dt*a/2)
        c = rhs(x+dt*b/2)
        d = rhs(x+dt*c)
        x = x+dt*(a+2*b+2*c+d)/6
    return x


def run_case(ts, fraction, branch, ticks=600):
    model = compile_ratio(ts)
    target = (LOAD+B*94)/(1.5*P*PSI)
    state = pmsm.PMSMState(0., target, 94., 0.)
    old = np.zeros(2)
    i_hist, p_hist = [], []
    statuses = {k: 0 for k in ("startup", "singular", "outside_clock", "valid", "not_used")}
    delays, traces, errors, estimation_errors = [], [], [], []
    parity = 0.
    dt = ts*fraction
    for k in range(ticks):
        i = state.as_array()[:2]
        actual_apply = foc._advance_hold(MOTOR, state, old, LOAD, dt, ts/16)
        init = i.copy()
        r = "not_used"
        estimated = None
        if branch == "source_guarded":
            if k < 2:
                r = "startup"
            else:
                r, estimated, corrected = ratio(model, ts, float(i[1]), float(i_hist[-1][1]),
                    float(i_hist[-2][1]), float(p_hist[-1][1]), float(p_hist[-2][1]))
                if estimated is not None:
                    delays.append(float(estimated/ts))
                if r == "valid":
                    init[1] = corrected
                    # Common q delay, d analogue inferred from Fig5, not printed Eq17.
                    init[0] -= estimated/ts*(i_hist[-1][0]-p_hist[-1][0])
                    estimation_errors.append(abs(estimated-dt)/ts)
        elif branch == "oracle_apply_state":
            init = actual_apply.as_array()[:2]
        statuses[r] += 1
        errors.append(float(np.linalg.norm(init-actual_apply.as_array()[:2])))
        predictions = [euler(init, transforms.park(*v, P*state.mechanical_angle_rad),
                             state.mechanical_speed_rad_s, ts) for v in vectors()]
        costs = [abs(x[0])+abs(x[1]-target) for x in predictions]
        chosen = min(range(8), key=costs.__getitem__)
        pending = vectors()[chosen]
        # Selected prediction at k+1 retained, not the measured state or next command.
        i_hist.append(i.copy())
        p_hist.append(predictions[chosen])
        next_state = foc._advance_hold(MOTOR, actual_apply, pending, LOAD, ts-dt, ts/16)
        if k % 50 == 0:
            first = independent_hold(state, old, dt, ts)
            second = independent_hold(pmsm.PMSMState.from_array(first), pending, ts-dt, ts)
            parity = max(parity, float(np.max(np.abs(second-next_state.as_array()))))
        if not np.all(np.isfinite(next_state.as_array())) or max(abs(i)) > 150:
            raise RuntimeError("native engineering current guard exceeded")
        traces.append([k, *i.tolist(), state.mechanical_speed_rad_s,
                       pmsm.electromagnetic_torque(state, MOTOR), r, estimated, chosen])
        state, old = next_state, pending
    if parity > 1e-6:
        raise ArithmeticError("native independent hold parity")
    tail = np.asarray([r[1:5] for r in traces[100:]], dtype=float)
    return {"period_s": ts, "true_delay_fraction_fixture": fraction, "branch": branch,
            "ticks": ticks, "status_counts": statuses,
            "native_independent_hold_max_error": parity,
            "initial_state_vs_actual_apply_vector_rmse_a": math.sqrt(np.mean(np.square(errors))),
            "valid_delay_fraction_mae": (float(np.mean(estimation_errors))
                                         if estimation_errors else None),
            "estimated_delay_fraction_minmax": [min(delays),max(delays)] if delays else None,
            "post100_dq_tracking_vector_rmse_a": float(np.sqrt(np.mean(
                tail[:,0]**2+(tail[:,1]-target)**2))),
            "post100_torque_peak_to_peak_nm": float(np.ptp(tail[:,3])),
            "sparse_native_trace": traces[::10]}


def run(pdf):
    extractor = checked_pdf(pdf)
    rows = [run_case(ts, fraction, branch) for ts in (50e-6, 100e-6)
            for fraction in (.2, .5) for branch in ("ss_baseline", "source_guarded",
                                                    "oracle_apply_state")]
    # Source Fig8 startup labels and Table I inertia: conditional if printed ms
    # axis and printed torque peaks are actual total startup bounds.
    startup = [{"method": b, "source_speed_peak_rad_s": w, "source_torque_peak_nm": t,
                "min_time_ignore_load_s": J*w/t,
                "min_time_source_load_s": J*w/(t-LOAD), "source_zoom_end_s_if_ms": .004}
               for b,w,t in (("SS",115,33.7),("DS",113,33.7),("DCC",110,32.8))]
    return {"doi": DOI, "source_pdf_sha256": PDF_SHA, "source_pdf_page5_text_sha256": PAGE5_SHA,
            "source_extractor": extractor, "source_license": "CC BY 4.0",
            "transcription_sha256": sha(NOTE.encode()), "native_pins": PINS,
            "entry_sha256": sha(Path(__file__).read_bytes()), "native_cases": rows,
            "source_startup_conditional_time_bound": startup,
            "source_reported_thd_percent": [14.2,9.9,7.3],
            "source_reported_torque_ripple_nm": [6.5,4.4,2.4],
            "source_sampling_period_known": False, "source_speed_pi_known": False,
            "author_raw_simulation_available": False, "original_numerical_reproduction": False,
            "hardware_acceptance": False,
            "scope": ("Source Eq14-18 q ratio, host guard/fallback, d analogue and "
                      "engineering clock; fixed current reference, free mechanical state, "
                      "segmented stationary VSI holds. Oracle known-delay state is baseline "
                      "not author method; no original trajectory/THD.")}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    if args.out.exists() or args.out.is_symlink():
        raise ValueError("output must be new")
    result = encode(run(args.source_pdf))
    with tempfile.TemporaryDirectory(dir=args.out.parent) as d:
        stage = Path(d)/"result"
        stage.mkdir()
        (stage/"result.json").write_bytes(result)
        (stage/"receipt.json").write_bytes(encode({"result_sha256": sha(result),
                                                  "source_pdf_sha256": PDF_SHA}))
        if args.out.exists() or args.out.is_symlink():
            raise ValueError("output must be new")
        stage.rename(args.out)


if __name__ == "__main__":
    main()
