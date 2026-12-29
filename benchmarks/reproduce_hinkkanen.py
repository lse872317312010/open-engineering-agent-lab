"""Reproduce Hinkkanen et al. 2016, Sec. VI-B, using the OEAL native electrical plant."""

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import scipy
from scipy.linalg import expm

from benchmarks import hinkkanen_reference as independent
from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    digest,
    equation,
    publish,
    replay,
)
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal import multiphysics, transforms
from oeal.algorithm_model import compile_model
from oeal.cli import main
from oeal.hinkkanen_confirmation import PROFILE, SCOPE, SOURCE, TABLE_SCOPE
from oeal.ir import document_hash
from oeal.models import pmsm
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json, verify_source
from oeal.transforms import inverse_park, park

DOI = "10.1109/TIA.2015.2495288"
PAPER_PATH = PAPER / "hinkkanen_syrm.md"
R, LD, LQ = 0.55, 0.0456, 0.00684
TS, W, ALPHA = 0.0005, math.tau * 200, math.tau * 100
BASE_A, BASE_V = math.sqrt(2) * 15.5, math.sqrt(2 / 3) * 370
Z = BASE_V / BASE_A
TOL_A, TOL_V, TOL_SUM, TOL_GAIN = 2e-6, 2e-4, 5e-5, 0.002
EYE = np.eye(2)
J = np.array([[0.0, -1.0], [1.0, 0.0]])
# Kt, Ki, K1, K2. These rounded entries are comparators only.
PRINTED = {
    2: [
        [[1.444, -0.157], [1.049, 0.217]],
        [[-0.086, -0.146], [0.950, -0.007]],
        [[4.152, 0.021], [-0.064, 0.606]],
        [[0.534, 0.174], [-0.165, 0.532]],
    ],
    4: [
        [[1.446, -0.160], [1.058, 0.221]],
        [[0.148, -0.160], [1.053, 0.029]],
        [[3.355, -0.006], [0.059, 0.496]],
        [[0.486, 0.157], [-0.153, 0.480]],
    ],
}


@dataclass(frozen=True)
class _SynRM:
    """Fixed-speed zero-PM projection. Only q inductance is varied."""

    q_inductance_h: float
    stator_resistance_ohm = R
    d_inductance_h = LD
    flux_linkage_wb = 0.0
    pole_pairs = 2
    inertia_kg_m2 = 1.0  # Only used by the discarded mechanical derivative.
    viscous_friction_nms = 0.0

    def __post_init__(self):
        if self.q_inductance_h not in (LQ / 2, LQ, LQ * 2):
            raise ValueError("outside reviewed q inductances")


def plant(ts=TS, w=W, lq=LQ, rs=R, design=4):
    """Eqs. 18–21. A constant stator voltage rotates at -w in rotor coordinates."""
    inductance = np.diag([LD, lq])
    a = np.linalg.solve(inductance, -rs * EYE - w * J @ inductance)
    b = np.linalg.inv(inductance)
    if design == 4:
        h = expm(ts * np.block([[a, b], [np.zeros_like(a), -w * J]]))
        return h[:2, :2], h[:2, 2:]
    if design not in (2, 3):
        raise ValueError("unknown plant approximation")
    psi = EYE if design == 2 else EYE + ts * a / 2
    angle = w * ts / 2
    g = ts * psi @ b @ expm(-angle * J) / np.sinc(angle / np.pi)
    return EYE + ts * psi @ a, g


def gains(design, ts=TS, w=W, alpha=ALPHA):
    """Design on nominal parameters only, always in SI."""
    if design == 1:
        # Eqs. 12, 16, 26. Compensation for the hold is embedded in the gains.
        inductance = np.diag([LD, LQ])
        a = np.linalg.solve(inductance, -R * EYE - w * J @ inductance)
        kt = alpha * expm(w * ts / 2 * J) @ inductance
        return np.array([kt, ts * kt @ (alpha * EYE - a), 2 * kt, np.zeros_like(EYE)])
    f, g = plant(ts, w, design=design)
    return _placement(f, g, math.exp(-alpha * ts))


def _placement(f, g, beta):
    """Eqs. 30, 33 using specified linearization and voltage input matrices."""
    a1, a2, b1 = beta**2 * f, -beta * (EYE + f), (1 - beta) * EYE
    inv = np.linalg.inv(g)
    kt = inv @ b1
    k2 = EYE + inv @ (f + a2) @ g
    k1 = k2 @ inv @ (EYE + f) - inv @ (f - a1)
    ki = k1 - k2 @ inv @ f
    return np.array([kt, ki, k1, k2])


def proposal(source, design, *, printed=False):
    if source["source_sha256"] != SOURCE or design not in PRINTED:
        raise ValueError("unreviewed transcription or design")
    params = {}
    values = (
        np.array(PRINTED[design]) * np.array([Z, Z, Z, 1])[:, None, None]
        if printed
        else (gains(design))
    )
    for prefix, matrix in zip(("kt", "ki", "k1", "k2"), values, strict=True):
        for pair, value in zip(("dd", "dq", "qd", "qq"), matrix.flat, strict=True):
            params[f"{prefix}_{pair}"] = dict(
                value=round(float(value), 11), unit="1" if prefix == "k2" else "V/A"
            )
    records = []
    for axis in "dq":
        expr = f"x_{axis} + r_{axis} - i_{axis}"
        name = f"next_{axis}"
        records.append(equation(source, name + " = ", name, expr, "A"))
        expr = (
            f"kt_{axis}d*r_d + kt_{axis}q*r_q + ki_{axis}d*x_d + ki_{axis}q*x_q"
            f" - k1_{axis}d*i_d - k1_{axis}q*i_q - k2_{axis}d*held_d - k2_{axis}q*held_q"
        )
        name = f"cmd_{axis}"
        records.append(equation(source, name + " = ", name, expr, "V"))
    return dict(
        schema="oeal.algorithm-spec/1",
        id=f"hinkkanen_d{design}" + ("_printed" if printed else ""),
        source_sha256=SOURCE,
        period_s=TS,
        assumptions=list(TABLE_SCOPE if printed else SCOPE),
        inputs=dict.fromkeys(("i_d", "i_q", "r_d", "r_q"), "A"),
        parameters=params,
        states={
            name: dict(unit=unit, initial=0)
            for name, unit in (("x_d", "A"), ("x_q", "A"), ("held_d", "V"), ("held_q", "V"))
        },
        equations=records,
        outputs=dict(cmd_d="cmd_d", cmd_q="cmd_q"),
        updates=dict(x_d="next_d", x_q="next_q", held_d="cmd_d", held_q="cmd_q"),
    )


def requests():
    target = np.zeros((321, 2))
    for k in range(321):
        target[k, 0] = 0.15 if k >= 40 else 0.0
        target[k, 1] = 0.30 if 80 <= k < 160 else -0.30 if 160 <= k < 240 else 0.0
    return target * BASE_A


def desired(target):
    beta = math.exp(-TS * ALPHA)
    result = np.zeros_like(target)
    for k in range(len(target) - 2):
        result[k + 2] = beta * result[k + 1] + (1 - beta) * target[k]
    return result


def simulate(model, ratio, *, steps=32, fault=None):
    """Apply one voltage per period using the existing rotating-dq OEAL RK4 projection."""
    if fault not in (None, "old_angle", "no_delay"):
        raise ValueError("unknown timing probe")
    motor = _SynRM(LQ * ratio)
    clock = Case(R, LD, 200, TS, 1, 0)
    state, current, stationary = model.initial_state, np.zeros(2), (0.0, 0.0)
    rows, samples = [], []
    for k, ref in enumerate(requests()[: 45 if fault else 321]):
        t = k * TS
        sample = dict(
            i_d=float(current[0]), i_q=float(current[1]), r_d=float(ref[0]), r_q=float(ref[1])
        )
        out = model.step(sample, state)
        command = (out["outputs"]["cmd_d"], out["outputs"]["cmd_q"])
        issue_angle = W * (t if fault else t + TS)
        pending = inverse_park(*command, issue_angle)
        if fault == "no_delay":
            stationary = pending
        applied = park(*stationary, W * t)
        if not fault and math.dist(applied, (state["held_d"], state["held_q"])) > 1e-9:
            raise ValueError("wrong held voltage epoch")
        samples.append(sample)
        rows.append(
            [t, *ref, *current, *command, state["x_d"], state["x_q"], *stationary, *applied]
        )
        if k < 320:
            current = advance_electrical(clock, motor, current, t, *stationary, steps)
        stationary, state = pending, out["state"]
    return samples, np.array(rows)


def _prepare(root, queue, design, *, printed=False):
    """Select one reviewed DOI, generate it and require scoped confirmation first."""
    source_path, model_path = root / "source.json", root / "model.json"
    shared = ["--source", str(source_path), "--paper", str(PAPER_PATH)]
    main(
        [
            "paper-ingest",
            str(PAPER_PATH),
            "--source-kind",
            "transcription",
            "--candidate",
            str(queue),
            DOI,
            "--output",
            str(source_path),
        ]
    )
    source = verify_source(read_json(source_path), PAPER_PATH)
    spec = proposal(source, design, printed=printed)
    _write_json(root / "spec.json", spec)
    main(["generate-algorithm", str(root / "spec.json"), *shared, "--output", str(model_path)])
    main(
        [
            "confirm-algorithm",
            str(model_path),
            *shared,
            "--profile",
            PROFILE,
            "--output",
            str(root / "confirmation"),
        ]
    )
    report = read_json(root / "confirmation/confirmation.json")
    if (
        report["model_sha256"] != document_hash(read_json(model_path))
        or report["model_confirmation"] != "confirmed_scoped_recurrence"
    ):
        raise ValueError("model not confirmed for controller replay")
    return source, spec, compile_model(spec, source), report


COLUMNS = (
    "time_s rd_a rq_a id_a iq_a cmd_d_v cmd_q_v sum_d_a sum_q_a "
    "held_alpha_v held_beta_v applied_d_v applied_q_v"
)
SEMANTICS = (
    "At tick k, sample i and old sum, apply held alpha/beta from k-1 and issue "
    "cmd for k+1. The last sample at 160 ms is observed, with no subsequent interval."
)


def _case(root, name, design, ratio, model, source, spec, streams, checks):
    samples, native = simulate(model, ratio)
    receipt, columns, rows = replay(root / name, PAPER_PATH, source, spec, samples)
    replayed = np.asarray(rows)
    for col, field in enumerate(
        ("output.cmd_d", "output.cmd_q", "state_before.x_d", "state_before.x_q"), start=5
    ):
        if not np.array_equal(replayed[:, columns.index(field)], native[:, col]):
            raise ValueError("CLI replay differs from native controller")
    ref = independent.reference(
        design, ratio, rounded_pu=PRINTED[design] if name == "printed" else None
    )
    if not np.array_equal(native[:, 1:3], ref["reference"]):
        raise ValueError("reference signal mismatch")
    _, fine = simulate(model, ratio, steps=64)
    diff = np.abs(native[:, 3:5] - ref["current"])
    err = float(diff.max())
    fine_err = float(np.max(abs(fine[:, 3:5] - ref["current"])))
    v_err = float(np.max(abs(native[:, 5:7] - ref["command"])))
    x_err = float(np.max(abs(native[:, 7:9] - ref["integral"])))
    checks[name + "_reference"] = err <= TOL_A and v_err <= TOL_V and x_err <= TOL_SUM
    checks[name + "_refinement"] = fine_err < err and fine_err <= TOL_A
    streams[name] = archive_stream(
        root,
        name,
        COLUMNS + " ref_id_a ref_iq_a ref_cmd_d_v ref_cmd_q_v ref_sum_d_a ref_sum_q_a "
        "fine_id_a fine_iq_a",
        np.column_stack([native, ref["current"], ref["command"], ref["integral"], fine[:, 3:5]]),
        SEMANTICS + " ref columns use stationary flux integration. fine uses 64 RK4 substeps.",
    )
    q_step = native[80:160, 4] / BASE_A
    crossing = np.flatnonzero(q_step >= 0.90 * 0.30)
    excursion = q_step - 0.3
    significant = excursion[abs(excursion) > TOL_A / BASE_A]
    oscillations = int(np.count_nonzero(np.diff(np.sign(significant))))
    coupling = native[40:80, 4]
    return dict(
        receipt=receipt,
        lq_actual_h=LQ * ratio,
        lq_estimate_h=LQ,
        max_current_error_a=err,
        fine_error_a=fine_err,
        max_command_error_v=v_err,
        max_sum_error_a=x_err,
        q_coupling_peak_a=float(max(abs(native[40:80, 4]))),
        signed_q_excursion_pu=float(coupling[np.argmax(abs(coupling))] / BASE_A),
        q_step_crossings=oscillations,
        q_reversal_min_pu=float(native[160:240, 4].min() / BASE_A),
        q_step_peak_pu=float(q_step.max()),
        q_first_90_s=float(crossing[0] * TS) if crossing.size else None,
        peak_command_v=float(np.linalg.norm(native[:, 5:7], axis=1).max()),
    ), native


def _appendix(root, design, nominal, table, streams):
    """Test the printed alternative on the exact hold model without fitting."""
    printed = np.array(PRINTED[design])
    scale = np.array([Z, Z, Z, 1])[:, None, None]
    computed = gains(design) / scale
    diff = abs(computed - printed)
    kt, ki, k1, k2 = printed * scale
    f, g = plant()
    i = x = u = np.zeros(2)
    rows = []
    for k, r in enumerate(requests()):
        rows.append([k * TS, *i])
        i, x, u = f @ i + g @ u, x + r - i, kt @ r + ki @ x - k1 @ i - k2 @ u
    streams["printed_exact"] = archive_stream(
        root,
        "printed_exact",
        "time_s id_a iq_a",
        rows,
        "Diagnostic only. Appendix B rounded gains on the exact sampled plant.",
    )
    appendix = dict(
        order=["Kt", "Ki", "K1", "K2"],
        computed_pu=computed.tolist(),
        printed_pu=printed.tolist(),
        max_discrepancy_pu=float(diff.max()),
        over_half_last_digit=int((diff > 0.0005).sum()),
        max_current_gap_a=float(abs(nominal[:, 3:5] - table[:, 3:5]).max()),
        table_exact_current_error_a=float(abs(table[:, 3:5] - np.array(rows)[:, 1:]).max()),
        reference_gain_error_si=float(abs(gains(design) - independent._gains(design)).max()),
    )
    if design == 2:
        # Eq. 21 with Psi=I and Eq. 30 require Kt proportional to R(+a) L.
        # The direction of its first column is independent of R, L and p.u. bases.
        angle = W * TS / 2
        dd, qd = map(float, printed[0, :, 0])
        half_digit = 0.0005
        appendix["direction_check"] = {
            "required_qd_over_dd": math.tan(angle),
            "computed_qd_over_dd": float(computed[0, 1, 0] / computed[0, 0, 0]),
            "printed_lower": (qd - half_digit) / (dd + half_digit),
            "printed_upper": (qd + half_digit) / (dd - half_digit),
            "full_period_ratio": math.tan(2 * angle),
        }
        # Diagnostic after observing the discrepancy. Never substitute these gains.
        beta = math.exp(-ALPHA * TS)
        euler_f, literal_g = plant(design=2)
        implied_g = (1 - beta) * np.linalg.inv(kt)
        implied_f = (EYE - np.linalg.solve(kt, ki)) / beta
        _, lossless_g = plant(rs=0)
        alternative = _placement(euler_f, lossless_g, beta) / scale
        appendix["post_hoc_probe"] = {
            "scope": "Euler F with a lossless exact G. Unconfirmed, excluded from all gates.",
            "max_implied_f_gap": float(abs(implied_f - euler_f).max()),
            "max_implied_g_gap_a_per_v": float(abs(implied_g - literal_g).max()),
            "max_implied_lossless_g_gap_a_per_v": float(abs(implied_g - lossless_g).max()),
            "alternative_pu": alternative.tolist(),
            "max_discrepancy_pu": float(abs(alternative - printed).max()),
        }
    return appendix


def run(root, queue, design=4):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    source, spec, model, report = _prepare(root, queue, design)
    streams, runs, checks = {}, {}, {}
    runs["nominal"], nominal = _case(
        root, "nominal", design, 1.0, model, source, spec, streams, checks
    )
    other, table_spec, table_model, table_report = _prepare(
        root / "table", queue, design, printed=True
    )
    if other != source:
        raise ValueError("separate gain check must use the same source")
    runs["printed"], table = _case(
        root, "printed", design, 1.0, table_model, source, table_spec, streams, checks
    )
    appendix = _appendix(root, design, nominal, table, streams)
    checks["printed_exact"] = appendix["table_exact_current_error_a"] <= TOL_A
    checks["gain_derivation"] = appendix["reference_gain_error_si"] < 1e-9
    checks["appendix_b"] = appendix["max_discrepancy_pu"] <= TOL_GAIN
    checks["one_period_delay"] = bool(np.all(nominal[:42, 3:5] == 0) and nominal[42, 3] > 0)
    blockers = [
        "No original sampled data or experimental saturation replay.",
        "No hardware or formal study registration. No modeled DC bus limit.",
    ]
    if not checks["appendix_b"]:
        blockers.append("Published gain table disagrees with literal equation design.")
    if design == 4:
        oracle = desired(requests())
        streams["target"] = archive_stream(
            root,
            "target",
            "time_s id_a iq_a",
            np.column_stack([nominal[:, 0], oracle]),
            "Eq. 32 nominal analytical target only.",
        )
        track = float(np.max(abs(nominal[:, 3:5] - oracle)))
        runs["nominal"]["eq32_error_a"] = track
        checks["eq32"] = track <= TOL_A and runs["nominal"]["q_coupling_peak_a"] <= TOL_A
        for name, ratio in (("half", 0.5), ("double", 2.0)):
            runs[name], _ = _case(root, name, design, ratio, model, source, spec, streams, checks)
        checks["mismatch_trends"] = (
            runs["half"]["q_step_peak_pu"] > 0.3 + TOL_A / BASE_A
            and runs["half"]["q_step_crossings"] >= 2
            and runs["double"]["q_first_90_s"] is not None
            and runs["nominal"]["q_first_90_s"] is not None
            and runs["double"]["q_first_90_s"] > runs["nominal"]["q_first_90_s"]
        )
        for fault in ("old_angle", "no_delay"):
            _, bad = simulate(model, 1.0, fault=fault)
            streams[fault] = archive_stream(
                root,
                fault,
                COLUMNS,
                bad,
                "Negative control: " + fault + ". Early ticks only. Timing intentionally wrong.",
            )
            error = float(np.max(abs(bad[:, 3:5] - oracle[: len(bad)])))
            runs["nominal"][fault + "_error_a"] = error
            checks["reject_" + fault] = error > TOL_A
    else:
        checks["cross_coupling"] = runs["nominal"]["q_coupling_peak_a"] > TOL_A
    settings = dict(
        design=design,
        base_a=BASE_A,
        base_v=BASE_V,
        ld_h=LD,
        nominal_lq_h=LQ,
        rs_ohm=R,
        electrical_rad_s=W,
        period_s=TS,
        alpha_rad_s=ALPHA,
        pm_flux_wb=0,
        pole_pairs=2,
        rk4_steps=32,
        fine_steps=64,
        scipy=scipy.__version__,
        queue_sha256=digest(queue),
        reference_sha256=digest(independent.__file__),
        native_binding_sha256=digest(Path(__file__).with_name("reproduce_hu_fscd.py")),
        native_modules_sha256={
            module.__name__: digest(module.__file__) for module in (pmsm, multiphysics, transforms)
        },
        confirmation=report,
        table_confirmation=table_report,
        appendix=appendix,
        limits=dict(current_a=TOL_A, command_v=TOL_V, sum_a=TOL_SUM, gain_pu=TOL_GAIN),
    )
    return publish(root, Path(__file__), DOI, runs, streams, settings, blockers, checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--design", type=int, choices=(2, 4), default=4)
    args = parser.parse_args()
    raise SystemExit(run(args.output, args.queue, args.design))
