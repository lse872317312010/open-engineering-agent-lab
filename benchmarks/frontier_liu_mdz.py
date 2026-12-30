"""Liu et al. source-scoped single-shunt voltage geometry and pixel diagnostic."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm
from oeal.models.pmsm import MotorParameters
from oeal.paper_source import verify_source
from oeal.transforms import clarke, inverse_clarke

DOI = "10.3390/machines14080896"
URL = "https://www.mdpi.com/2075-1702/14/8/896"
PDF_SHA = "595eeae9cb4e108b60e087322e7ae5fde7acfa433f02f0e730d57b3ca298f4bd"
SOURCE_SHA = "af626a5e293884cbdde6e866a9f2c99ac03253bd5870ff0ec62e59c4600d4222"
TS = 1e-4
XB = 0.08
TMIN = XB * math.sqrt(3) * TS / 2
DMIN = 2 * TMIN / TS
R, LD, LQ = 0.425, 0.0078, 0.0105
MOTOR = MotorParameters(R, LD, LQ, 0.12475, 5, 0.0009)
# Explicit synthetic bus, not the 200-V rated motor entry of Table 3.
BUS = 48.0
STATES = ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1), (1, 0, 1), (1, 1, 1))
V = np.array([clarke(*s)[:2] for s in STATES])
SOURCE_TEXT = (
    "Liu et al. 10.3390/machines14080896; section 3.3 typed recurrence.\n"
    "IDCS target = original reference + previous voltage error; "
    "next error = target - nearest measurable vector.\n"
    "RACS second vector = 2 times original reference - nearest measurable vector.\n"
)
FIGURES = {
    15: (
        "84701f012613c07ebbcec00837ad912b81f474795a1991e18bc7ad292a5405a9",
        (2793, 2150),
        "964ad55309688cf447f4f02b8d62f21c8898593b3529a85ae518a872e5cbc133",
    ),
    18: (
        "81b0cc33261ffb4eaa262aaeee660bbb2ad30d914a97abdc991c465da9911a61",
        (2789, 2126),
        "cd28d0c324fbec3dcb52ef02b3c7d32aa3b5b55b8267a101875f838db951828d",
    ),
    21: (
        "6355b7706c741497f27a317f76b259f388fffe97f46456e63d358ed2386137d1",
        (3779, 1502),
        "d7608a4cd2944064987815c816999a50982ce9e1722d23ab27727c0a433be8dc",
    ),
}
TABLE = (
    (
        15,
        150,
        2.0,
        (
            (201, 1185, 53, 782),
            (1742, 2726, 53, 782),
            (201, 1185, 1125, 1854),
            (1742, 2726, 1125, 1854),
        ),
        (0.69873, 0.22409, 0.21316, 0.16701),
        (0.52471, 0.18130, 0.17436, 0.13150),
    ),
    (
        18,
        1000,
        1.5,
        (
            (203, 1188, 49, 778),
            (1744, 2728, 49, 778),
            (203, 1188, 1096, 1824),
            (1744, 2728, 1096, 1824),
        ),
        (0.23009, 0.50869, 0.18586, 0.17297),
        (0.18019, 0.41516, 0.15344, 0.14193),
    ),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def recurrence():
    source_hash = sha(SOURCE_TEXT.encode())
    if source_hash != SOURCE_SHA:
        raise ValueError("typed recurrence transcription differs")
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            extractor="utf8",
            source_sha256=source_hash,
            pages=[dict(page=1, text=SOURCE_TEXT, sha256=source_hash)],
        )
    )
    eqs = []
    for axis in ("a", "b"):
        for name, expr, phrase in (
            ("target" + axis, "r" + axis + "+e" + axis, "IDCS target"),
            ("next" + axis, "target" + axis + "-n" + axis, "IDCS target"),
            ("second" + axis, "2*r" + axis + "-n" + axis, "RACS second"),
        ):
            start = SOURCE_TEXT.index(phrase)
            end = SOURCE_TEXT.index("\n", start)
            eqs.append(
                dict(
                    name=name,
                    expr=expr,
                    unit="1",
                    anchor=dict(
                        page=1, start=start, end=end, sha256=sha(SOURCE_TEXT[start:end].encode())
                    ),
                )
            )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="liu-mdz-recurrence",
            period_s=TS,
            source_sha256=source_hash,
            assumptions=[
                "Nearest measurable vector supplied by reviewed modulation geometry.",
                "Normalized voltage per unit DC bus; no hardware or plant admission.",
            ],
            inputs=dict.fromkeys(("ra", "rb", "na", "nb"), "1"),
            states={k: dict(unit="1", initial=0) for k in ("ea", "eb")},
            parameters={},
            equations=eqs,
            outputs={k: k for k in ("targeta", "targetb", "seconda", "secondb")},
            updates={"ea": "nexta", "eb": "nextb"},
        ),
        src,
    )


def sector(x):
    if np.shape(x) != (2,) or not np.all(np.isfinite(x)):
        raise ValueError("nonfinite voltage")
    angle = math.atan2(x[1], x[0]) % math.tau
    return min(5, int(angle / (math.pi / 3)))


def pair(k):
    return k + 1, (k + 1) % 6 + 1


def duties(x, k):
    i, j = pair(k)
    return np.linalg.solve(V[[i, j]].T, x)


def allowed(x, measured=False, eps=1e-10):
    d = duties(x, sector(x))
    return bool(min(d) >= (DMIN if measured else 0) - eps and sum(d) <= 1 + eps)


def triangle(k):
    i, j = pair(k)
    a, b = V[i], V[j]
    return np.array([DMIN * (a + b), (1 - DMIN) * a + DMIN * b, DMIN * a + (1 - DMIN) * b])


def segment_projection(x, a, b):
    d = b - a
    return a + np.clip(np.dot(x - a, d) / np.dot(d, d), 0, 1) * d


def oracle_distance(x):
    # Independent global search over the six feasible barycentric triangles.
    if allowed(x, measured=True):
        return 0.0
    return min(
        float(np.linalg.norm(x - segment_projection(x, a, b)))
        for k in range(6)
        for a, b in zip(triangle(k), np.roll(triangle(k), -1, axis=0), strict=True)
    )


def map_near(x):
    """Section 3.2 rotation/reflection and lower boundary region logic."""
    x = np.asarray(x, dtype=float)
    if not allowed(x):
        raise ValueError("original reference outside ideal hexagon")
    k = sector(x)
    a = k * math.pi / 3
    c, s = math.cos(a), math.sin(a)
    rot = np.array([[c, s], [-s, c]])
    u = rot @ x
    reflect = np.array([[0.5, math.sqrt(3) / 2], [math.sqrt(3) / 2, -0.5]])
    flip = u[1] > u[0] / math.sqrt(3)
    if flip:
        u = reflect @ u
    # Below y=xb: nearest point on the lower horizontal edge, clamped to corners.
    # Inside measurable region: original vector. Input domain is the source hexagon.
    if u[1] < XB:
        u = np.array([np.clip(u[0], math.sqrt(3) * XB, 2 / 3 - XB / math.sqrt(3)), XB])
    if flip:
        u = reflect @ u
    return rot.T @ u


def grid_audit():
    count = inside = bound = 0
    # Independently match Eq.2 and Table2 against native Clarke leg-state
    # vectors and balanced KCL, including both zero vectors.
    source_vectors = np.array(
        [[0.0, 0.0]]
        + [
            [(2 / 3) * math.cos(k * math.pi / 3), (2 / 3) * math.sin(k * math.pi / 3)]
            for k in range(6)
        ]
        + [[0.0, 0.0]]
    )
    eq2_error = float(np.max(np.abs(source_vectors - V)))
    a, b, c = 1.3, -0.4, -0.9
    actual = np.array(STATES) @ [a, b, c]
    table2_error = float(np.max(np.abs(actual - [0, a, -c, b, -a, c, -b, 0])))
    error = window_error = oeal_error = 0.0
    for k in range(6):
        i, j = pair(k)
        for a in np.linspace(0, 1, 41):
            for b in np.linspace(0, 1 - a, 41):
                x = a * V[i] + b * V[j]
                y = map_near(x)
                count += 1
                inside += int(allowed(x, measured=True))
                if not allowed(y, measured=True):
                    raise ValueError("mapped vector not measurable/feasible")
                error = max(error, abs(float(np.linalg.norm(x - y)) - oracle_distance(x)))
                dy = duties(y, sector(y))
                window_error = max(window_error, max(0.0, TMIN - min(dy) * TS / 2))
                if np.linalg.norm(y) <= 1 / math.sqrt(3) + 1e-12:
                    av, bv, p = average_svpwm(*y, 1.0)
                    p = np.sort(p)
                    dd = np.diff(p)
                    oeal_error = max(
                        oeal_error,
                        float(np.max(np.abs(np.sort(dy) - np.sort(dd)))),
                        float(np.linalg.norm(y - [av, bv])),
                    )
                    bound += 1
    return dict(
        eq2_native_vector_error_pu=eq2_error,
        table2_native_kcl_error_A=table2_error,
        grid_points=count,
        originally_measurable=inside,
        global_nearest_distance_error_pu=error,
        sampling_shortfall_s=window_error,
        oeal_linear_region_points=bound,
        oeal_svpwm_duty_error=oeal_error,
    )


def sequence(x):
    k = sector(x)
    if not allowed(x):
        raise ValueError("compensation outside ideal hexagon")
    i, j = pair(k)
    d = duties(x, k)
    if sum(STATES[i]) > sum(STATES[j]):
        i, j = j, i
        d = d[::-1]
    zero = max(0.0, 1 - sum(d)) / 4
    return (
        (0, zero),
        (i, d[0] / 2),
        (j, d[1] / 2),
        (7, 2 * zero),
        (j, d[1] / 2),
        (i, d[0] / 2),
        (0, zero),
    )


def exact_rl(x, v, h):
    inductance = np.array([LD, LQ])
    e = np.exp(-R * h / inductance)
    return e * x + (1 - e) * v / R


def hold(x, ref, measure):
    """One locked-rotor ideal switch schedule, samples at first active midpoints."""
    oracle = x.copy()
    start = x.copy()
    t = 0.0
    current_samples = []
    epoch = None
    max_error = 0.0
    volt = np.zeros(2)
    periods = 0
    for vector, d in sequence(ref):
        if d < -1e-10:
            raise ValueError("negative dwell")
        h = max(0.0, d) * TS
        if not h:
            continue
        # Split at midpoints (including central zero-state midpoint).
        dt = h / 2
        u = BUS * V[vector]
        for q in range(2):
            x = advance_electrical(SimpleNamespace(w=0.0, h=dt), MOTOR, x, t, *u, 2)
            oracle = exact_rl(oracle, u, dt)
            max_error = max(max_error, float(np.max(np.abs(x - oracle))))
            t += dt
            periods += 1
            if q == 0 and vector not in (0, 7) and t < TS / 2 and measure:
                abc = inverse_clarke(*x)
                current_samples.append((vector, float(np.dot(STATES[vector], abc)), t))
            if abs(t - TS / 2) < 1e-10:
                epoch = x.copy()
        volt += u * h
    if not math.isclose(t, TS, abs_tol=1e-12) or np.linalg.norm(volt - BUS * ref * TS) > 1e-10:
        raise ValueError("native switching time/volt-second mismatch")
    residual = None
    same_epoch_residual = None
    if measure:
        if len(current_samples) != 2 or epoch is None:
            raise ValueError("missing midpoint sample or center epoch")
        a, b = current_samples
        # Independent solve of Table2 switch states plus balanced KCL.
        mat = np.array([STATES[a[0]], STATES[b[0]], [1, 1, 1]])
        estimate = np.linalg.solve(mat, [a[1], b[1], 0.0])
        truth = np.array(inverse_clarke(*epoch))
        same = np.linalg.solve(mat, [np.dot(STATES[a[0]], truth), np.dot(STATES[b[0]], truth), 0.0])
        residual = float(np.max(np.abs(estimate - truth)))
        same_epoch_residual = float(np.max(np.abs(same - truth)))
    return x, dict(
        native_error_A=max_error,
        mixed_epoch_error_A=residual,
        same_epoch_error_A=same_epoch_residual,
        subholds=periods,
        average_endpoint_error_A=float(np.max(np.abs(x - exact_rl(start, BUS * ref, TS)))),
    )


def replay():
    compiled = recurrence()
    checks = grid_audit()
    results = []
    max_compiler = 0.0
    max_native = 0.0
    max_epoch = 0.0
    max_same = 0.0
    ticks = 0
    subholds = 0
    for ref in ([0.0, 0.0], [0.05, 0.0], [0.2, 0.01], [0.35, 0.10], [0.66, 0.0]):
        r = np.array(ref)
        n = map_near(r)
        r2 = 2 * r - n
        for mode in ("IDCS", "RACS"):
            x = np.zeros(2)
            e = np.zeros(2)
            state = compiled.initial_state
            requested = np.zeros(2)
            applied = np.zeros(2)
            stops = None
            samples = 0
            windows = 0
            max_end = 0.0
            max_pair_gap = 0.0
            max_pair_current_gap = 0.0
            completed = 0
            # RACS alternates only if the original reference is in MDZ.
            racs_active = mode == "RACS" and not allowed(r, measured=True)
            pair_start = x.copy()
            completed_pairs = 0
            overcurrent = 0
            for k in range(20):
                if k % 2 == 0:
                    pair_start = x.copy()
                if racs_active and k % 2:
                    v = r2
                    measured = False
                    if not allowed(v):
                        stops = "second compensation outside hexagon"
                        break
                else:
                    target = r + e if mode == "IDCS" else r
                    if not allowed(target):
                        stops = "accumulated target outside hexagon"
                        break
                    v = map_near(target)
                    measured = True
                    out = compiled.step(
                        dict(ra=float(r[0]), rb=float(r[1]), na=float(v[0]), nb=float(v[1])), state
                    )
                    if mode == "IDCS":
                        target_comp = np.array(
                            [out["outputs"]["targeta"], out["outputs"]["targetb"]]
                        )
                        new = target - v
                        comp = np.array([out["state"]["ea"], out["state"]["eb"]])
                        max_compiler = max(
                            max_compiler,
                            float(np.max(np.abs(comp - new))),
                            float(np.max(np.abs(target_comp - target))),
                        )
                        state = out["state"]
                        e = new
                    else:
                        second = np.array([out["outputs"]["seconda"], out["outputs"]["secondb"]])
                        max_compiler = max(max_compiler, float(np.max(np.abs(second - r2))))
                    windows += 1
                if measured and not allowed(v, measured=True):
                    raise ValueError("invalid two-window sampling command")
                x, diag = hold(x, v, measured)
                subholds += diag["subholds"]
                overcurrent += int(np.linalg.norm(x) > 4.0)
                max_native = max(max_native, diag["native_error_A"])
                max_end = max(max_end, diag["average_endpoint_error_A"])
                if measured:
                    samples += 2
                    max_epoch = max(max_epoch, diag["mixed_epoch_error_A"])
                    max_same = max(max_same, diag["same_epoch_error_A"])
                ticks += 1
                completed += 1
                requested += r
                applied += v
                if racs_active and k % 2:
                    completed_pairs += 1
                    max_pair_gap = max(max_pair_gap, float(np.linalg.norm(v + n - 2 * r)))
                    max_pair_current_gap = max(
                        max_pair_current_gap,
                        float(np.max(np.abs(x - exact_rl(pair_start, BUS * r, 2 * TS)))),
                    )

            results.append(
                dict(
                    ref_pu=ref,
                    mode=mode,
                    cycles=completed,
                    measurement_cycles=windows,
                    samples=samples,
                    stopped=stops,
                    final_voltage_debt_pu_cycles=(requested - applied).tolist(),
                    final_dq_A=x.tolist(),
                    max_switched_vs_average_endpoint_A=max_end,
                    max_racs_pair_balance_pu=max_pair_gap if completed_pairs else None,
                    max_racs_pair_vs_average_current_A=max_pair_current_gap
                    if completed_pairs
                    else None,
                    racs_mdz_alternation=racs_active,
                    racs_completed_pairs=completed_pairs,
                    cycles_above_rated_current_magnitude=overcurrent,
                    racs_second_vector_pu=r2.tolist(),
                )
            )
    return dict(
        doi=DOI,
        source_url=URL,
        scope="fixed zero-speed ideal switched model, synthetic 48V",
        source_transcription_sha256=sha(SOURCE_TEXT.encode()),
        compiler_spec_sha256=sha(
            json.dumps(compiled.description, sort_keys=True, allow_nan=False).encode()
        ),
        source_parameters=dict(
            R_ohm=R, Ld_H=LD, Lq_H=LQ, Ts_s=TS, xblind=XB, inferred_window_s=TMIN
        ),
        grid=checks,
        runs=results,
        native_periods=ticks,
        native_half_segment_subholds=subholds,
        compiler_recurrence_max_error_pu=max_compiler,
        native_reference_max_error_A=max_native,
        max_mixed_epoch_error_A=max_epoch,
        max_same_epoch_error_A=max_same,
        scientific_acceptance="not_evaluated",
        closed_loop_admission="blocked",
    )


def source_bytes(root):
    # Check original publisher source identity before optional dependencies.
    pdf = (root / "source.pdf").read_bytes()
    if sha(pdf) != PDF_SHA or len(pdf) != 7377761 or not pdf.startswith(b"%PDF-"):
        raise ValueError("wrong original publisher PDF SHA-256")
    originals = {}
    for n, (digest, _, _) in FIGURES.items():
        raw = (root / f"fig{n:03}.png").read_bytes()
        if sha(raw) != digest:
            raise ValueError(f"wrong original Figure {n} SHA-256")
        originals[n] = raw
    return originals


def figures(root):
    originals = source_bytes(root)
    import io

    from PIL import Image

    images = {}
    for n, raw in originals.items():
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        if im.size != FIGURES[n][1] or sha(im.tobytes()) != FIGURES[n][2]:
            raise ValueError("wrong decoded original image")
        images[n] = np.asarray(im).astype("int16")
    table = []
    for n, rpm, ymax, axes, rms, mae in TABLE:
        for idx, (box, r, m) in enumerate(zip(axes, rms, mae, strict=True)):
            x0, x1, y0, y1 = box
            arr = images[n][y0 : y1 + 1, x0 : x1 + 1]
            red, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
            mask = (b - red >= 20) & (g - red >= 10) & (b >= g)
            low = []
            high = []
            clip = missing = 0
            for x in range(x1 - x0 + 1):
                ys = np.where(mask[:, max(0, x - 2) : x + 3].any(axis=1))[0]
                if len(ys) == 0:
                    missing += 1
                    lo, hi = -ymax, ymax
                else:
                    lo = ymax - 2 * ymax * (ys[-1] + 4) / (y1 - y0)
                    hi = ymax - 2 * ymax * (ys[0] - 4) / (y1 - y0)
                    clip += int(ys[0] <= 2 or ys[-1] >= y1 - y0 - 2)
                low.append(min(abs(lo), abs(hi)) if lo * hi > 0 else 0.0)
                high.append(max(abs(lo), abs(hi)))
            rb = [float(np.sqrt(np.mean(np.square(t)))) for t in (low, high)]
            mb = [float(np.mean(t)) for t in (low, high)]
            table.append(
                dict(
                    figure=n,
                    rpm=rpm,
                    method=("conventional", "SSPS", "IDCS", "RACS")[idx],
                    visible_RMS_envelope_A=rb,
                    visible_MAE_envelope_A=mb,
                    printed_RMS_A=r,
                    printed_MAE_A=m,
                    conditional_visible_consistency=rb[0] <= r <= rb[1] and mb[0] <= m <= mb[1],
                    columns=len(low),
                    clipped_columns=clip,
                    missing_columns=missing,
                )
            )
    # Fig21 cursor spacing is independent of amplitude gain; 800us/div in zoom.
    # Axis/cursor centers manually read from exact original (±3px each).
    step = []
    for name, a, b, grid, printed, peak in (
        ("IDCS", 945, 1152, 177.75, 0.930, 2.4),
        ("RACS", 2854, 3107, 177.75, 1.138, 3.3),
    ):
        measured = (b - a) * 0.8 / grid
        interval = [(b - a - 6) * 0.8 / (grid + 3), (b - a + 6) * 0.8 / (grid - 3)]
        step.append(
            dict(
                method=name,
                cursor_ms=measured,
                pixel_interval_ms=interval,
                source_cursor_ms=printed,
                source_peak_label_A=peak,
                source_nominal_overshoot_pct=100 * (peak - 2) / 2,
                time_consistent=interval[0] <= printed <= interval[1],
            )
        )
    return dict(
        publisher_pdf_sha256=PDF_SHA,
        original_hashes={str(n): d[0] for n, d in FIGURES.items()},
        plotted_error_envelopes=table,
        zero_speed_cursor_check=step,
        caveat="Visible geometry only; no raw samples, gain, PI or exact error distribution. "
        "Clipping and decimation prevent statistical reproduction.",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    original = figures(args.source_dir)
    print(
        json.dumps(
            dict(native=replay(), source_figures=original),
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
