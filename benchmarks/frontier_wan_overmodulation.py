"""Source-scoped Wan vector dynamic overmodulation, not a full controller reproduction.

Run: python -m benchmarks.frontier_wan_overmodulation --output-dir /new/evidence
Verify: same command with --verify-only; regenerates and compares exact bytes.
No PDF, hardware, author measured waveforms or proprietary files are included.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import platform
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks import reproduce_hu_fscd
from benchmarks.paper_replay_evidence import digest
from oeal import foc, multiphysics, transforms
from oeal.models import pmsm

DOI = "10.3390/electronics15245954"
SOURCE_URL = "https://www.mdpi.com/2079-9292/15/24/5954"
SOURCE_KIND = "transcription_of_online_publisher_pdf"
SOURCE_PDF_URL = (
    "https://mdpi-res.com/d_attachment/electronics/electronics-15-05954/"
    "article_deploy/electronics-15-05954.pdf?version=1797564585"
)
SOURCE_SHA256 = "48a7c288b7dc5658ac85f3eb63a2fe43ccd543e1233e23325a36a0bc5fed2eb8"
SOURCE_ANCHORS = (
    "PDF pp8-9 Eq12,16: projection after signed tangential offset; same-edge interior only.\n"
    "PDF p9 Eq14,17: voltage differences change dq slopes by deltaV divided by Ld,Lq.\n"
    "PDF p9 Eq18: printed Wdot_d label, but q-energy definition implies Wdot_q.\n"
    "PDF p9 Eq19,20: B0+gamma*xi_d>=0; printed xi_d>0 upper bound has sign ambiguity.\n"
    "Eq21: gamma(M)=1694.872*M^3-4665.9136*M^2+4281.83944*M-1308.8067.\n"
    "PDF p13 Eq37-42: first-sector dwell formulas; Eq42 guard on unshifted d1,d2.\n"
    "PDF p13-14 Table1/2: R=.0255 ohm, Ld=.007 H, Lq=.045 H, psi=.0883 Wb,\n"
    "Vdc=311 V, PWM=10000 Hz, control=20000 Hz; pole-pair cell is blank.\n"
)
ROOT = Path(__file__).resolve().parents[1]
NATIVE_PINS = (
    (pmsm, "src/oeal/models/pmsm.py",
     "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
    (transforms, "src/oeal/transforms.py",
     "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0"),
    (foc, "src/oeal/foc.py",
     "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c"),
    (multiphysics, "src/oeal/multiphysics.py",
     "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"),
    (reproduce_hu_fscd, "benchmarks/reproduce_hu_fscd.py",
     "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"),
)
VDC, RS, LD, LQ, PSI, TS = 311., .0255, .007, .045, .0883, 50e-6
RADIUS = 2 * VDC / 3
APOTHEM = VDC / math.sqrt(3)
VERTICES = np.array([
    [RADIUS * math.cos(k * math.pi / 3), RADIUS * math.sin(k * math.pi / 3)]
    for k in range(6)
])
NORMALS = np.array([
    [math.cos((k + .5) * math.pi / 3), math.sin((k + .5) * math.pi / 3)]
    for k in range(6)
])
J = np.array([[0., -1.], [1., 0.]])
GEOMETRY_GRID = (.91, .94, .97, 1., 1.1, 1.25)
NATIVE_GRID = GEOMETRY_GRID[:-1]
COLUMNS = (
    "M stationary_deg rotor_e_deg sign w_e_rad_s inside same_edge "
    "base_alpha_v base_beta_v dyn_alpha_v dyn_beta_v "
    "phase_duty_a phase_duty_b phase_duty_c dv_d dv_q ddid ddiq "
    "wdot_q_delta wdot_d_literal_residual barrier_B0_v barrier_B1_v "
    "baseline_id_next baseline_iq_next dyn_id_next dyn_iq_next independent_step_error"
).split()
BLOCKERS = [
    "Table1 pole pairs blank; no author physical speed/torque closure.",
    "Author Simulink initialization, switching schedule and fit calibration unavailable.",
    "Fit extrapolation is diagnostic only; Eq42 does not cover all shifted negative duties.",
    "Eq18 label and Eq20 sign ambiguities retained, no author-code error inferred.",
    "Synthetic angle/state sweep, not author trajectory or hardware.",
]


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _json(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def _pins():
    pins = {}
    for module, relative, expected in NATIVE_PINS:
        path = ROOT / relative
        if (Path(module.__file__).resolve() != path.resolve()
                or path.is_symlink() or digest(path) != expected):
            raise ValueError(f"native source pin mismatch: {relative}")
        pins[relative] = expected
    return pins


def gamma(m):
    """Literal cubic shown in Eq21; values beyond M=1 are stress-only."""
    return ((1694.872 * m - 4665.9136) * m + 4281.83944) * m - 1308.8067


def project(vector):
    """Euclidean projection onto all six closed segments; never radial clipping."""
    if np.max(NORMALS @ vector) <= APOTHEM + 1e-10:
        return vector.copy()
    choices = []
    for a, b in zip(VERTICES, np.roll(VERTICES, -1, axis=0), strict=True):
        u = b - a
        t = np.clip((vector - a) @ u / (u @ u), 0, 1)
        choices.append(a + u * t)
    return min(choices, key=lambda y: np.linalg.norm(y - vector))


def reconstruct(vector):
    """Common-mode abc duties of a feasible hexagon vector, not source dwell labels."""
    phases = np.array(transforms.inverse_clarke(*vector))
    duty = .5 + (phases - (max(phases) + min(phases)) / 2) / VDC
    result = np.array(transforms.clarke(*(duty * VDC))[:2])
    return duty, result


def reference_step(current, w, theta, voltage):
    """Independent analytic stationary-hold 5x5 augmented matrix exponential.

    A convergent Taylor series is used instead of another time integrator or
    SciPy dependency. The matrix norm and series tail bound are checked.
    """
    alpha, beta = voltage
    matrix = np.array([
        [-RS / LD, w * LQ / LD, alpha / LD, beta / LD, 0],
        [-w * LD / LQ, -RS / LQ, beta / LQ, -alpha / LQ, -w * PSI / LQ],
        [0, 0, 0, -w, 0],
        [0, 0, w, 0, 0],
        [0, 0, 0, 0, 0],
    ]) * TS
    norm = np.linalg.norm(matrix, ord=np.inf)
    if not math.isfinite(norm) or norm > 4:
        raise ValueError("matrix exponential outside validated series domain")
    term = total = np.eye(5)
    for n in range(1, 65):
        term = term @ matrix / n
        total = total + term
    ratio = norm / 65
    bound = math.exp(norm) * norm ** 65 / math.factorial(65)
    if ratio >= 1 or bound > 1e-14:
        raise ValueError("matrix exponential truncation bound")
    state = np.r_[current, math.cos(theta), math.sin(theta), 1.]
    result = (total @ state)[:2]
    if not np.isfinite(result).all():
        raise ValueError("nonfinite reference")
    return result


def barrier_interval(base, xi):
    """Analytic Eq19 bound for nonnegative gamma; None means infeasible."""
    if xi == 0:
        return (0., None) if base >= 0 else None
    if xi > 0:
        return (max(0., -base / xi), None)
    return (0., base / -xi) if base >= 0 else None


def geometry_witness():
    """Source Eq37–41 first-sector raw dwell and Eq42 extrapolation negatives."""
    geo = dict(base_same_edge=0, inside=0, raw_valid=0, raw_negative=0,
               raw_eq42_eligible=0, unassigned_under_literal_eq42=0,
               max_forward_error_v=0., max_clipped_error_v=0.)
    by_m, examples = {}, []
    for m in GEOMETRY_GRID:
        counts = by_m[str(m)] = dict(valid=0, negative=0, eq42_unassigned=0,
                                     max_vertex_clipping_error_v=0.)
        for deg in range(1, 60):
            angle = math.radians(deg)
            magnitude = m * 2 * VDC / math.pi
            vector = magnitude * np.array([math.cos(angle), math.sin(angle)])
            normal = NORMALS[0]
            tangent = J @ normal
            rho = vector @ normal - APOTHEM
            if rho <= 1e-10:
                geo["inside"] += 1
                continue
            base = project(vector)
            t0 = vector @ tangent
            if abs(t0) >= RADIUS / 2 - 1e-10:
                continue
            geo["base_same_edge"] += 1
            g = gamma(m)
            moved = project(vector + g * J @ (vector - base))
            d2 = (RADIUS / 2 + t0 + g * rho) / RADIUS
            d1 = (RADIUS - (RADIUS / 2 + t0 + g * rho)) / RADIUS
            sa = math.sqrt(3) * magnitude / VDC * math.sin(math.pi / 3 - angle)
            sb = math.sqrt(3) * magnitude / VDC * math.sin(angle)
            raw = d1 * VERTICES[0] + d2 * VERTICES[1]
            dcl = np.clip(d2, 0, 1)
            clipped = (1 - dcl) * VERTICES[0] + dcl * VERTICES[1]
            clip_err = float(np.linalg.norm(clipped - moved))
            geo["max_clipped_error_v"] = max(geo["max_clipped_error_v"], clip_err)
            counts["max_vertex_clipping_error_v"] = max(
                counts["max_vertex_clipping_error_v"], clip_err
            )
            if min(d1, d2) >= -1e-12:
                geo["raw_valid"] += 1
                counts["valid"] += 1
                geo["max_forward_error_v"] = max(
                    geo["max_forward_error_v"], float(np.linalg.norm(raw - moved))
                )
            else:
                geo["raw_negative"] += 1
                counts["negative"] += 1
                if abs(sa - sb) > 1:
                    geo["raw_eq42_eligible"] += 1
                else:
                    geo["unassigned_under_literal_eq42"] += 1
                    counts["eq42_unassigned"] += 1
                    if len(examples) < 5:
                        examples.append(dict(M=m, alpha_deg=deg, gamma=g,
                                             d1_raw=d1, d2_raw=d2,
                                             unshifted_abs_d1_d2=abs(sa - sb)))
    return geo, by_m, examples


def _update_max(stats, key, value):
    stats[key] = max(stats[key], float(value))


def _native_pair(stats, base, moved, theta, w, current, reference):
    """Compare exactly two stationary holds using existing native PMSM RHS/RK4."""
    motor = pmsm.MotorParameters(RS, LD, LQ, PSI, 1, .001)
    # p=1 is a coordinate proxy only; no author mechanical parameters inferred.
    state = pmsm.PMSMState(*current, w, theta)
    case = SimpleNamespace(w=w, h=TS)
    slopes, next_states, errors = [], [], []
    for vec in (base, moved):
        duty, recon = reconstruct(vec)
        _update_max(stats, "max_duty_reconstruction_error_v", np.linalg.norm(recon - vec))
        stats["min_duty"] = min(stats["min_duty"], float(min(duty)))
        stats["max_duty"] = max(stats["max_duty"], float(max(duty)))
        a, b, _ = foc.average_svpwm(*vec, VDC)
        _update_max(stats, "max_circle_clip_loss_v", np.linalg.norm(vec - np.array([a, b])))
        vd, vq = transforms.park(*recon, theta)
        dx = pmsm.state_derivative(state, pmsm.PMSMInput(vd, vq), motor)
        slope = np.array([dx.id_a, dx.iq_a])
        expected = np.array([
            (vd - RS * current[0] + w * LQ * current[1]) / LD,
            (vq - RS * current[1] - w * (LD * current[0] + PSI)) / LQ,
        ])
        _update_max(stats, "max_abs_deriv_ref_diff", np.max(np.abs(expected - slope)))
        next_i = reproduce_hu_fscd.advance_electrical(
            case, motor, current.copy(), theta / w, *recon, 8
        )
        independent = reference_step(current, w, theta, recon)
        err = float(np.max(np.abs(next_i - independent)))
        _update_max(stats, "max_native_step_error_a", err)
        slopes.append(slope)
        next_states.append(next_i)
        errors.append(err)
    dv = np.array(transforms.park(*(moved - base), theta))
    ds = slopes[1] - slopes[0]
    _update_max(stats, "max_eq17_err_a_s", np.max(np.abs(ds - dv / np.array([LD, LQ]))))
    e = reference - current
    wdot = -LQ * e[1] * ds[1]
    literal = -LD * e[0] * ds[0] + e[1] * dv[1]
    _update_max(stats, "max_eq18_q_resid", abs(wdot + e[1] * dv[1]))
    _update_max(stats, "max_eq18_literal_d_resid", abs(literal))
    h = current[0] - reference[0] + .25
    b0 = LD * (slopes[0][0] + 400 * h)
    b1 = LD * (slopes[1][0] + 400 * h)
    stats["q_better" if wdot < -1e-9 else "q_worse" if wdot > 1e-9 else "q_tie"] += 1
    stats["barrier_baseline_bad"] += int(b0 < 0)
    stats["barrier_dyn_bad"] += int(b1 < 0)
    stats["barrier_recovered"] += int(b0 < 0 <= b1)
    stats["barrier_lost"] += int(b1 < 0 <= b0)
    duty, _ = reconstruct(moved)
    return [*duty, *dv, *ds, wdot, literal, b0, b1,
            *next_states[0], *next_states[1], max(errors)]


def run_benchmark():
    """Fixed historical matrix: 480 pairs/960 held samples; no closed-loop claim."""
    if _sha(SOURCE_ANCHORS.encode()) != SOURCE_SHA256:
        raise ValueError("source transcription pin mismatch")
    geo, by_m, examples = geometry_witness()
    stats = dict(
        cases=0, same_edge=0, outside_or_vertex=0, inside=0,
        q_better=0, q_worse=0, q_tie=0, barrier_baseline_bad=0,
        barrier_dyn_bad=0, barrier_recovered=0, barrier_lost=0,
        max_native_step_error_a=0., max_abs_deriv_ref_diff=0.,
        max_eq17_err_a_s=0., max_eq18_q_resid=0., max_eq18_literal_d_resid=0.,
        max_duty_reconstruction_error_v=0., min_duty=1., max_duty=0.,
        max_circle_clip_loss_v=0.,
    )
    writer_io = io.StringIO()
    writer = csv.writer(writer_io, lineterminator="\n")
    writer.writerow(COLUMNS)
    current = np.array([-5., 8.])
    reference = np.array([-6., 15.])
    for m in NATIVE_GRID:
        for deg in (5, 15, 25, 35, 45, 55):
            angle = math.radians(deg)
            vector = m * 2 * VDC / math.pi * np.array([math.cos(angle), math.sin(angle)])
            base = project(vector)
            for sign in (-1, 1):
                w = sign * 600.
                moved = project(vector + sign * gamma(m) * J @ (vector - base))
                inside = np.linalg.norm(base - vector) < 1e-9
                n = NORMALS[0]
                same_edge = (
                    not inside
                    and abs(base @ n - APOTHEM) < 1e-9
                    and abs(moved @ n - APOTHEM) < 1e-9
                    and abs(base @ (J @ n)) < RADIUS / 2 - 1e-9
                    and abs(moved @ (J @ n)) < RADIUS / 2 - 1e-9
                )
                for rotor_deg in range(0, 360, 45):
                    row = _native_pair(stats, base, moved, math.radians(rotor_deg),
                                       w, current, reference)
                    stats["cases"] += 1
                    stats["same_edge" if same_edge else
                          "inside" if inside else "outside_or_vertex"] += 1
                    fields = [m, deg, rotor_deg, sign, w, int(inside), int(same_edge),
                              *base, *moved, *row]
                    if not np.isfinite(fields).all():
                        raise ValueError("nonfinite trace")
                    writer.writerow([format(float(v), ".17g") for v in fields])
    trace = writer_io.getvalue().encode()
    checks = dict(
        native_case_count=stats["cases"] == 480,
        reference_step=stats["max_native_step_error_a"] < 1e-7,
        native_duty=(stats["max_duty_reconstruction_error_v"] < 1e-9
                     and -1e-10 <= stats["min_duty"] <= stats["max_duty"] <= 1 + 1e-10),
        eq17=stats["max_eq17_err_a_s"] < 1e-8,
        eq18_q=stats["max_eq18_q_resid"] < 1e-8,
        literal_d_negative_witness=stats["max_eq18_literal_d_resid"] > 1,
        raw_same_edge=geo["max_forward_error_v"] < 1e-10,
        literal_eq42_negative_witness=geo["unassigned_under_literal_eq42"] == 103,
        in_range_no_negative=all(by_m[str(m)]["negative"] == 0 for m in GEOMETRY_GRID[:4]),
        circle_negative_witness=stats["max_circle_clip_loss_v"] > 20,
    )
    if not all(checks.values()):
        raise ValueError(f"scoped benchmark checks failed: {checks}")
    summary = dict(
        doi=DOI, scope="scoped_native_electrical_hold", source_url=SOURCE_URL,
        source_kind=SOURCE_KIND, source_sha256=SOURCE_SHA256,
        source_pdf_url=SOURCE_PDF_URL,
        publisher_pdf_binary_verified=False,
        scientific_acceptance="not_evaluated", native_closed_loop="not_evaluated",
        original_paper_numerical_reproduction="not_evaluated", hardware_acceptance=False,
        original_paper_acceptance=False, blockers=BLOCKERS,
        assumptions=dict(pole_pairs_coordinate_proxy=1, electrical_rad_s=[-600., 600.],
                         initial_id_iq_a=current.tolist(), reference_id_iq_a=reference.tolist(),
                         Ts_s=TS, subdivisions=8, Vdc_v=VDC, Rs_ohm=RS,
                         Ld_h=LD, Lq_h=LQ, psi_wb=PSI, geometry_M=GEOMETRY_GRID,
                         native_M=NATIVE_GRID, rotation="CCW J, signed speed",
                         reference="independent augmented matrix exponential Taylor series"),
        native=stats, geo=geo, geo_by_M=by_m, negative_examples=examples,
        native_held_samples=960, trace_rows=480, trace_bytes=len(trace),
        trace_sha256=_sha(trace), checks=checks,
    )
    return summary, trace


def build_artifacts():
    pins = _pins()
    summary, trace = run_benchmark()
    payloads = {
        "trace.csv": trace,
        "summary.json": _json(summary),
        "source-transcription.txt": SOURCE_ANCHORS.encode(),
    }
    receipt = dict(
        schema="oeal.frontier-wan-scoped/1", doi=DOI,
        scope=summary["scope"], native_pins=pins,
        runner_sha256=digest(__file__), python=platform.python_version(), numpy=np.__version__,
        source_sha256=summary["source_sha256"], source_kind=SOURCE_KIND,
        source_url=SOURCE_URL, publisher_pdf_binary_verified=False,
        trace_rows=480, output_sha256={k: _sha(v) for k, v in payloads.items()},
        scientific_acceptance=False, hardware_acceptance=False,
        native_closed_loop="not_evaluated", original_paper_acceptance=False,
    )
    payloads["receipt.json"] = _json(receipt)
    return payloads


def verify_payloads(output, payloads):
    """Fixed complete output set and exact replayed bytes; not adversarial host attestation."""
    if output.is_symlink() or not output.is_dir():
        raise ValueError("expected regular evidence directory")
    if {p.name for p in output.iterdir()} != set(payloads):
        raise ValueError("unexpected evidence output set")
    for name, expected in payloads.items():
        path = output / name
        if (path.is_symlink() or not path.is_file() or path.stat().st_size != len(expected)
                or path.read_bytes() != expected):
            raise ValueError(f"evidence mismatch: {name}")


def replay(output, *, verify_only=False):
    output = Path(output)
    if not verify_only:
        if output.exists() or output.is_symlink() or not output.parent.is_dir():
            raise ValueError("output must be new and its parent must exist")
    payloads = build_artifacts()
    if verify_only:
        verify_payloads(output, payloads)
    else:
        with tempfile.TemporaryDirectory(prefix=".wan-", dir=output.parent) as tmp:
            generated = Path(tmp) / "evidence"
            generated.mkdir()
            for name, data in payloads.items():
                (generated / name).write_bytes(data)
            verify_payloads(generated, payloads)
            if output.exists() or output.is_symlink():
                raise ValueError("output appeared during staging")
            generated.rename(output)
    return json.loads(payloads["receipt.json"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        receipt = replay(args.output_dir, verify_only=args.verify_only)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Wan scoped evidence rejected: {exc}\n")
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
