"""Design 2 diagnostics only. Retain the literal Appendix B failure and the original bindings."""

import argparse
import math
from pathlib import Path

import numpy as np
import scipy

from benchmarks import hinkkanen_reference as ref
from benchmarks import reproduce_hinkkanen as h
from benchmarks import reproduce_hu_fscd
from benchmarks.paper_replay_evidence import archive_stream, digest, publish, replay, reviewed
from oeal import algorithm_model, current_control, foc, paper_queue
from oeal.cli import main
from oeal.ir import document_hash
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm, write_manifest
from oeal.paper_source import read_json, verify_source

# Synthetic circular caps. Awan's 2015 thesis reports about 0.9 pu for a different experiment.
# The equivalent DC voltage merely selects the radius in OEAL's average inverter.
BUSES = {"cap90": 0.9 * h.BASE_V * math.sqrt(3), "dc360": 360.0, "dc320": 320.0}
SCALE = np.array([h.Z, h.Z, h.Z, 1])[:, None, None]
PRINTED = np.array(h.PRINTED[2])
BETA = math.exp(-h.ALPHA * h.TS)
THETA = h.W * h.TS
SOURCES = {
    "primary": "https://doi.org/" + h.DOI,
    "equations": "https://aaltodoc.aalto.fi/server/api/core/bitstreams/"
    "7dc81815-79ce-475b-9760-fa8f948e8023/content#page=5",
    "earlier_approximation_only": "https://doi.org/10.1109/WEMDCD.2015.7194524",
    "lossless_input_only": "https://doi.org/10.1109/TIA.2019.2919258",
    "cap_context_only": "https://aaltodoc.aalto.fi/bitstreams/"
    "2c80d702-ec9b-41f9-b570-f6f548b9dc62/download#page=58",
}


def angles():
    """Outer bounds from the two printed matrices, each entry rounded to 0.001 pu."""
    kt, _, _, k2 = PRINTED
    p, eps = 1 - BETA, 0.0005
    dd, qd = kt[:, 0]
    # For Euler F and ANY invertible G, K2/p is similar to I+F.
    # d = T R/Ld and q = T R/Lq are nonnegative, so |d-q| <= d+q.
    trace_min = float(np.trace(k2) - 2 * eps)
    max_sum = 4 - trace_min / p
    delta = k2[0, 0] - k2[1, 1]
    u, v = k2[0, 1], -k2[1, 0]
    if min(dd, qd, u, v) <= eps or delta < 2 * eps or max_sum < 0 or trace_min <= 0:
        raise ValueError("outside the reviewed Appendix B sign intervals")
    kt_angles, k2_angles = [], []
    for s in (-1, 1):
        kt_angles.append(math.degrees(math.atan2(qd + s * eps, dd - s * eps)))
        disc = (u + s * eps) * (v + s * eps) - ((delta - 2 * s * eps) / 2) ** 2
        theta2 = disc / p**2 + (0 if s < 0 else (max_sum / 2) ** 2)
        k2_angles.append(math.degrees(math.sqrt(theta2)))
    # With G proportional to inv(L) R(-phi), conjugation removes the saliency
    # factors. K2_dq - K2_qd = 2 p theta, and trace(K2) <= 4 p for d,q >= 0.
    # This bound does not need a fixed beta, sampling period or inductance ratio.
    skew_max = float(u + v + 2 * eps)
    return dict(
        electrical_deg=math.degrees(THETA),
        kt_column_deg=kt_angles,
        euler_step_deg=k2_angles,
        eq21_step_required_deg=[2 * a for a in kt_angles],
        max_normalized_loss_sum=float(max_sum),
        trace_p_min=trace_min / 4,
        eq21_skew_p_max=skew_max / (4 * math.radians(kt_angles[0])),
        free_pole_step_upper_deg=math.degrees(2 * skew_max / trace_min),
    )


def compare_gains():
    """The only Appendix B gate uses the original SI model. Other rows are sensitivity probes."""
    f, _ = h.plant(design=2)
    f0, g0 = h.plant(rs=0)
    literal = h.gains(2)
    endpoint = h._placement(f, g0, BETA)
    comparisons = {}

    def compare(name, values, design=2):
        table = np.asarray(h.PRINTED[design])
        diff = abs(values - table)
        # Even arbitrary entry permutations and sign changes cannot beat sorted matching.
        lower = abs(np.sort(abs(values).ravel()) - np.sort(abs(table).ravel()))
        comparisons[name] = dict(
            design=design,
            pu=values.tolist(),
            max_error_pu=float(diff.max()),
            over_half_digit=int((diff > 0.0005).sum()),
            unsigned_permutation_floor_pu=float(lower.max()),
        )

    compare("eq21", literal / SCALE)
    compare("endpoint", endpoint / SCALE)
    compare("lossless_pair", h._placement(f0, g0, BETA) / SCALE)
    compare("exact_g_only", h._placement(f, h.plant()[1], BETA) / SCALE)
    compare("full_angle_keep_sinc", h._placement(f, g0 / np.sinc(THETA / math.tau), BETA) / SCALE)
    compare("double_speed", h.gains(2, w=2 * h.W) / SCALE)
    compare("double_period", h.gains(2, ts=2 * h.TS) / SCALE)
    compare("transpose", literal.transpose(0, 2, 1) / SCALE)
    compare("exchange_axes", literal[:, ::-1, ::-1] / SCALE)
    compare("reverse_speed", h.gains(2, w=-h.W) / SCALE)
    compare("exact_d4", h.gains(4) / SCALE, 4)
    # Independently use the printed dimensionless motor, then the rounded Appendix B clocks.
    for name, ts, w, alpha in (
        ("pu_hz", math.tau * 105.8 * h.TS, 200 / 105.8, 100 / 105.8),
        ("pu_rpm", math.tau * 3175 / 30 * h.TS, 6000 / 3175, 3000 / 3175),
        ("pu_rounded", 0.332, 1.89, 0.945),
    ):
        inductance = np.diag([2.20, 0.33])
        a = np.linalg.solve(inductance, -0.04 * h.EYE - w * h.J @ inductance)
        for label, angle, scale in (
            ("eq21", w * ts / 2, np.sinc(w * ts / math.tau)),
            ("endpoint", w * ts, 1),
        ):
            rot = math.cos(angle) * h.EYE - math.sin(angle) * h.J
            g = ts * np.linalg.solve(inductance, rot) / scale
            compare(name + "_" + label, h._placement(h.EYE + ts * a, g, math.exp(-alpha * ts)))
    return endpoint, comparisons


def _endpoint_reference():
    """Use the endpoint quadrature of Eq. 42 and collect the gain polynomial independently."""
    # The left rectangle in tau gives Gamma ~ T R(-theta), exact for the R_s=0 input.
    t, w = 1 / 2000, 400 * math.pi
    ld, lq = 0.0456, 0.00684
    c, s = math.cos(w * t), math.sin(w * t)
    inv = np.array([[c * ld, -s * lq], [s * ld, c * lq]]) / t
    f = np.eye(2) + t * np.array([[-0.55 / ld, w * lq / ld], [-w * ld / lq, -0.55 / lq]])
    b = math.exp(-200 * math.pi * t)
    kt = (1 - b) * inv
    return np.array(
        [
            kt,
            kt @ (np.eye(2) - b * f),
            kt @ (np.eye(2) + (1 - b) * f + f @ f),
            kt @ (np.eye(2) + f) @ np.linalg.inv(inv),
        ]
    )


def _reference(gains, vdc):
    """Stationary flux DOP853 basis responses with a separate dq-magnitude limiter."""
    kt, ki, k1, k2 = gains
    f, g = ref._sample(1.0)
    limit = vdc / math.sqrt(3)
    i, x, u, applied = np.zeros((4, 2))
    results = []
    for k in range(321):
        r = np.array(
            [0.15 if k >= 40 else 0.0, 0.3 if 80 <= k < 160 else -0.3 if 160 <= k < 240 else 0]
        )
        r *= math.sqrt(2) * 15.5
        cmd = kt @ r + ki @ x - k1 @ i - k2 @ u
        mag = np.linalg.norm(cmd)
        results.append([*i, *cmd, *x, *applied, float(mag > limit)])
        i, x, u = f @ i + g @ applied, x + r - i, cmd
        applied = cmd * (limit / mag) if mag > limit else cmd
    return np.array(results)


def _drive(model, vdc, steps):
    """Raw command memory is inside Eq. 24. The inverter limiter is external."""
    clock = h.Case(h.R, h.LD, 200, h.TS, 1, 0)
    motor = h._SynRM(h.LQ)
    state, current, held = model.initial_state, np.zeros(2), (0.0, 0.0)
    rows, inputs = [], []
    for k, (rd, rq) in enumerate(h.requests()):
        t = k * h.TS
        sample = dict(r_d=float(rd), r_q=float(rq), i_d=float(current[0]), i_q=float(current[1]))
        inputs.append(sample)
        out = model.step(sample, state)
        cmd = out["outputs"]["cmd_d"], out["outputs"]["cmd_q"]
        raw = h.inverse_park(*cmd, h.W * (t + h.TS))
        a, b, duties = foc.average_svpwm(*raw, vdc)
        applied = h.park(*held, h.W * t)
        rows.append(
            [
                t,
                rd,
                rq,
                *current,
                *cmd,
                state["x_d"],
                state["x_q"],
                *held,
                *applied,
                state["held_d"],
                state["held_q"],
                *duties,
                float(raw != (a, b)),
            ]
        )
        if k < 320:
            current = h.advance_electrical(clock, motor, current, t, *held, steps)
        held, state = (a, b), out["state"]
    return inputs, np.array(rows)


def _case(root, name, vdc, source, spec, gains, streams, checks):
    model = algorithm_model.compile_model(spec, source)
    inputs, data = _drive(model, vdc, 32)
    _, fine = _drive(model, vdc, 64)
    target = _reference(gains, vdc)
    receipt, columns, rows = replay(root / name, h.PAPER_PATH, source, spec, inputs)
    fields = (
        "time_s input.r_d input.r_q input.i_d input.i_q output.cmd_d output.cmd_q "
        "state_before.x_d state_before.x_q state_before.held_d state_before.held_q"
    )
    observed = np.array(rows)[:, [columns.index(n) for n in fields.split()]]
    if not np.array_equal(observed, data[:, [*range(9), 13, 14]]):
        raise ValueError("CLI replay differs from native controller")
    error = abs(data[:, [3, 4, 5, 6, 7, 8, 11, 12]] - target[:, :8])
    err_a = float(error[:, :2].max())
    fine_a = float(abs(fine[:, 3:5] - target[:, :2]).max())
    err_v = float(error[:, [2, 3, 6, 7]].max())
    err_x = float(error[:, 4:6].max())
    checks[name + "_reference"] = (
        err_a <= h.TOL_A and fine_a < err_a and err_v <= h.TOL_V and err_x <= h.TOL_SUM
    )
    clips = np.flatnonzero(data[:-2, 18])
    checks[name + "_limiter"] = bool(
        np.array_equal(data[:, 18], target[:, 8])
        and np.array_equal(fine[:, 18], target[:, 8])
        and (len(clips) > 0) == (vdc != BUSES["cap90"])
        and data[:, 15:18].min() >= 0
        and data[:, 15:18].max() <= 1
        and np.linalg.norm(data[:, 11:13], axis=1).max() <= vdc / math.sqrt(3) + 1e-9
    )
    streams[name] = archive_stream(
        root,
        name,
        h.COLUMNS + " raw_prior_d_v raw_prior_q_v duty_a duty_b duty_c voltage_limited "
        "ref_id_a ref_iq_a ref_cmd_d_v ref_cmd_q_v ref_sum_d_a ref_sum_q_a "
        "ref_applied_d_v ref_applied_q_v fine_id_a fine_iq_a",
        np.column_stack([data, target[:, :8], fine[:, 3:5]]),
        "Sample i and old sum at k. Apply limited stationary vector from k-1. "
        "K2 uses raw prior command. Duties and clip flag refer to issue k for interval k+1. "
        "Tick 320 is the endpoint. ref uses DOP853, fine uses 64 RK4 substeps.",
    )
    return dict(
        receipt=receipt,
        synthetic_vdc_v=vdc,
        max_current_error_a=err_a,
        fine_error_a=fine_a,
        max_command_or_hold_error_v=err_v,
        max_sum_error_a=err_x,
        clips_affecting_samples=len(clips),
        first_clip_tick=int(clips[0]) if len(clips) else None,
        iq_at_21ms_pu=float(data[42, 4] / h.BASE_A),
        iq_at_22ms_pu=float(data[44, 4] / h.BASE_A),
        raw_peak_v=float(np.linalg.norm(data[:-2, 5:7], axis=1).max()),
    ), data


def run(root, queue):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    prior = reviewed(h.PAPER_PATH, h.DOI, h.SOURCE)
    write_manifest(root / "prior.json", prior)
    main(
        [
            "paper-ingest",
            str(h.PAPER_PATH),
            "--source-kind",
            "transcription",
            "--candidate",
            str(queue),
            h.DOI,
            "--match-source",
            str(root / "prior.json"),
            "--output",
            str(root / "source.json"),
        ]
    )
    source = verify_source(read_json(root / "source.json"), h.PAPER_PATH)
    endpoint, comparisons = compare_gains()
    bounds = angles()
    runs, streams = {}, {}
    checks = dict(
        appendix_b=comparisons["eq21"]["max_error_pu"] <= h.TOL_GAIN,
        inconsistent_angles_detected=bounds["euler_step_deg"][1]
        < bounds["eq21_step_required_deg"][0],
        inconsistent_free_pole=bounds["eq21_skew_p_max"] < bounds["trace_p_min"],
        endpoint_identity=bool(abs(endpoint - _endpoint_reference()).max() < 1e-9),
    )
    bases, confirmations = {}, {}
    for branch, gains in (
        ("eq21", ref._gains(2)),
        ("printed", PRINTED * np.array([370 / (math.sqrt(3) * 15.5)] * 3 + [1])[:, None, None]),
        ("endpoint", _endpoint_reference()),
    ):
        spec = h.proposal(source, 2, printed=branch == "printed")
        if branch == "endpoint":
            spec["id"] = "hinkkanen_endpoint_probe"
            spec["assumptions"].append("Post hoc Euler F and lossless G. Author usage unverified.")
            for prefix, mat in zip(("kt", "ki", "k1", "k2"), endpoint, strict=True):
                for pair, value in zip(("dd", "dq", "qd", "qq"), mat.flat, strict=True):
                    spec["parameters"][prefix + "_" + pair]["value"] = round(float(value), 11)
        else:
            # The existing profile covers only the original, internally unsaturated recurrence.
            document = generate_algorithm(spec, source)
            report, *_ = confirm_generated(document, source, h.PROFILE)
            confirmations[branch] = report
        for case, vdc in BUSES.items():
            name = branch + "_" + case
            run, data = _case(root, name, vdc, source, spec, gains, streams, checks)
            if case == "cap90":
                bases[branch] = data[:, 3:5]
                run["unclipped_min_linear_vdc_v"] = math.sqrt(3) * run["raw_peak_v"]
            elif run["first_clip_tick"] is not None:
                first = run["first_clip_tick"]
                diff = np.max(abs(data[:, 3:5] - bases[branch]), axis=1)
                run["peak_cap_effect_a"] = float(diff.max())
                checks[name + "_delay"] = bool(
                    not diff[: first + 2].any() and diff[first + 2] > h.TOL_A
                )
            runs[name] = run
    modules = (
        h,
        ref,
        reproduce_hu_fscd,
        h.pmsm,
        h.multiphysics,
        h.transforms,
        algorithm_model,
        current_control,
        foc,
        paper_queue,
    )
    settings = dict(
        period_s=h.TS,
        electrical_rad_s=h.W,
        alpha_rad_s=h.ALPHA,
        base_a=h.BASE_A,
        base_v=h.BASE_V,
        ld_h=h.LD,
        lq_h=h.LQ,
        rs_ohm=h.R,
        scipy=scipy.__version__,
        limits=dict(current_a=h.TOL_A, command_v=h.TOL_V, sum_a=h.TOL_SUM, gain_pu=h.TOL_GAIN),
        source_manifest_sha256=document_hash(source),
        prior_manifest_sha256=document_hash(prior),
        queue_sha256=digest(queue),
        source_links=SOURCES,
        recurrence_only=confirmations,
        max_unclipped_gap_to_printed_a={
            name: float(abs(v - bases["printed"]).max()) for name, v in bases.items()
        },
        module_sha256={m.__name__: digest(m.__file__) for m in modules},
        angles=bounds,
        gains=comparisons,
        order=["Kt", "Ki", "K1", "K2"],
        printed_pu=h.PRINTED[2],
        printed_control_d4_pu=h.PRINTED[4],
        scope="External circular clipping with raw command feedback and no anti-windup. "
        "Synthetic voltages. Endpoint gains are a diagnostic hypothesis only.",
    )
    return publish(
        root,
        Path(__file__),
        h.DOI,
        runs,
        streams,
        settings,
        [
            "Literal Eq. 21 and Appendix B disagree. No author code or correction confirmed.",
            "No author samples or DC link, magnetic saturation, switching ripple or hardware test.",
        ],
        checks,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--queue", required=True, type=Path)
    args = parser.parse_args()
    raise SystemExit(run(args.output, args.queue))
