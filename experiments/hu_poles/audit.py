"""Re-score archived states with NumPy, independent of the producing study and controller."""

import argparse
import hashlib
import io
import itertools
import json
from collections import Counter
from pathlib import Path

import numpy as np
from inputs import CONTRACT_HASH, MEMBERS_HASH, config, read_inputs, require


def sha(data):
    return hashlib.sha256(data).hexdigest()


def near(actual, expected, tol, title):
    require(np.allclose(actual, expected, rtol=0, atol=tol), title)


def status(r, tol):
    if r < 1 - tol:
        return "inside"
    return "outside" if r > 1 + tol else "boundary"


def canonical(plan):
    return itertools.product(plan["electrical_hz"], plan["inductance_scale"], plan["paper_gain"])


def load(archive):
    meta = json.loads((archive / "manifest.json").read_bytes())
    files = meta["files"]
    require(set(files) == {"matrices.npz", "poles.json", "clocks.json"}, "record inventory")
    for k, d in files.items():
        require(sha((archive / k).read_bytes()) == d, "digest: " + k)
    with np.load(archive / "matrices.npz", allow_pickle=False) as z:
        raw = dict(z)
    require(
        set(raw) == {"full", "coefficients", "measured", "reference", "fixed", "late"},
        "raw inventory",
    )
    for k, a in raw.items():
        require(np.isfinite(a).all(), "nonfinite " + k)
    return (
        meta,
        raw,
        json.loads((archive / "poles.json").read_bytes()),
        json.loads((archive / "clocks.json").read_bytes()),
    )


def expected_spectra(plan):
    for hz, scale in itertools.product(plan["electrical_hz"], plan["inductance_scale"]):
        for gain in plan["paper_gain"]:
            yield hz, scale, gain, None
        if scale == 1:
            for f in plan["extra_matched_gain_factors"]:
                yield hz, scale, None, f


def matrices_to_complex(r):
    return r[..., ::2, ::2] + 1j * r[..., 1::2, ::2]


def check_spectra(cfg, base, old, raw, rows):
    plan = cfg["spectra"]
    limits = plan["accept"]
    expected = list(expected_spectra(plan))
    n = len(expected)
    measured, reference = raw["full"].transpose(1, 0, 2, 3)
    require(
        len(rows) == n and measured.shape == reference.shape == (n, 8, 8),
        "incomplete spectrum matrix",
    )
    require(raw["coefficients"].shape == (n, 5, 2), "coefficient dimensions")
    coefs = raw["coefficients"][..., 0] + 1j * raw["coefficients"][..., 1]
    dif = np.max(np.abs(measured - reference), axis=(1, 2))
    require(dif.max() <= limits["jacobian_abs"], "Jacobian drift")
    radii = np.max(abs(np.linalg.eigvals(raw["full"])), axis=-1)
    require(np.max(abs(radii[:, 0] - radii[:, 1])) <= limits["spectral_radius_abs"], "radius drift")
    probes = [complex(*z) for z in plan["determinant_probes_re_im"]]
    recorded = np.array([[complex(*z) for z in row["poles"]] for row in rows])
    require(recorded.shape == (n, 4), "four complex roots required")
    delta = np.zeros(n)
    for z in probes:
        target = np.prod((z - recorded) * (z - recorded.conjugate()), axis=1)
        det = np.linalg.det(z * np.eye(8) - raw["full"])
        scaled = abs(target[:, None] - det) / np.maximum(1, abs(target))[:, None]
        delta = np.maximum(delta, np.max(scaled, axis=1))
    require(delta.max() <= limits["det_scaled"], "off-axis determinant or root set")
    original = []
    edges = []
    stress = []
    for j, (row, (hz, scale, gain, f)) in enumerate(zip(rows, expected, strict=True)):
        require(
            (row["hz"], row["scale"], row["edge_factor"]) == (hz, scale, f), "spectrum identity"
        )
        require(row["matched"] is (scale == 1), "wrong scope")
        p, q, k, alpha, beta = coefs[j]
        require(abs(k.imag) == 0, "complex memory scale")
        # Recover P directly from the two half-step rotating stationary holds.
        t = base["period_s"]
        r = base["resistance_ohm"]
        ell = base["nominal_inductance_h"]
        g = np.exp((-r / ell - 2j * np.pi * hz) * t / 2)
        ga = np.exp((-r / (ell * scale) - 2j * np.pi * hz) * t / 2)
        h = (1 - abs(g)) * ell / r * np.exp(-1j * np.pi * hz * t)
        b = (1 - abs(ga)) / r * np.exp(-1j * np.pi * hz * t)
        a = 2 / abs(1 + g) ** 2
        target_k = t * row["gain"] * ell / abs(h * (1 + g)) ** 2
        target_ab = b * np.conj(h) / t
        near(
            [p, q, alpha, beta],
            [ga**2, g**2, 2 * target_ab, target_ab * (np.conj(g) - 1 + ga * (1 + np.conj(g)))],
            limits["coefficient_abs"],
            "hold coefficients",
        )
        near(k, target_k, limits["coefficient_abs"] * max(1, target_k), "normalization")
        if scale == 1:
            cap = 1 / max(1 - a, a - 0.5)
            if f is not None:
                gain = cap * f
            near([row["upper"], row["a"]], [cap, a], limits["coefficient_abs"], "Jury cap")
            u, v = gain * a - 1, gain * (1 - a)
            margins = [1 + u + v, 1 - u + v, 1 - v]
            near(row["margins"], margins, limits["coefficient_abs"], "Jury values")
            err = max(
                abs(p - q),
                abs(row["a"] - alpha * t * ell / abs(h * (1 + g)) ** 2),
                abs((1 - row["a"]) - beta * t * ell / abs(h * (1 + g)) ** 2),
            )
            require(
                max(err, row["coefficient_error"]) <= limits["coefficient_abs"], "matched identity"
            )
            near(recorded[j, :2], [0, p], limits["coefficient_abs"], "hidden mode")
            near(np.poly(recorded[j, 2:]), [1, u, v], limits["coefficient_abs"], "quadratic roots")
            require(
                status(1 - min(margins), limits["unit_band"]) == row["classification"],
                "Jury conflict",
            )
            if f is not None:
                expected_class = "boundary" if f == 1 else "inside" if f < 1 else "outside"
                require(row["classification"] == expected_class, "gain bracket")
                if f == 1:
                    edges.append(dict(hz=hz, upper=row["upper"], electrical_radius=float(abs(p))))
            if gain == base["paper_gain"]:
                require(row["classification"] == "inside", "matched paper gain outside")
        else:
            require(
                all(row[k] is None for k in ("upper", "a", "margins", "coefficient_error")),
                "Jury overclaim",
            )
        near(row["gain"], gain, limits["coefficient_abs"], "gain changed")
        near(row["matrix_error"], dif[j], 1e-13, "matrix error")
        near(
            [row["rho_centered"], row["rho_expm"]],
            radii[j],
            limits["spectral_radius_abs"],
            "published radii",
        )
        near(row["rho"], max(abs(recorded[j])), limits["spectral_radius_abs"], "polynomial radius")
        near(row["rho"], radii[j], limits["spectral_radius_abs"], "eigenvalue disagreement")
        require(
            row["classification"] == status(radii[j, 1], limits["unit_band"]), "verdict changed"
        )
        require(
            row["radius_error"] <= limits["spectral_radius_abs"]
            and row["det_error"] <= limits["det_scaled"],
            "producer disagreement",
        )
        if gain == 0:
            require(row["classification"] == "boundary", "lost integrator")
        label = f"{hz:.3f}Hz-L{scale:.2f}-hu_dual"
        if gain == base["paper_gain"] and label in old:
            actual = np.max(abs(measured[j] - old[label]))
            near(row["original_error"], actual, 1e-13, "parent error")
            require(actual <= limits["jacobian_abs"], "parent Jacobian")
            original.append(label)
            if scale in base["pole_stress_scales"]:
                stress.append(row["classification"])
        else:
            require(row["original_error"] is None, "unregistered original")
    require(sorted(original) == sorted(k for k in old if k.endswith("hu_dual")), "missing anchors")
    require("outside" in stress, "lost unstable case")
    return dict(
        total=n,
        matched=sum(r["matched"] for r in rows),
        original=len(original),
        by_class=dict(Counter(r["classification"] for r in rows)),
        paper_by_class=dict(
            Counter(r["classification"] for r in rows if r["gain"] == base["paper_gain"])
        ),
        max_matrix_error=float(dif.max()),
        max_det_rescore=float(delta.max()),
        max_radius_error=max(r["radius_error"] for r in rows),
        max_original_error=max(r["original_error"] or 0 for r in rows),
        brackets=edges,
    )


def check_latches(cfg, meta, raw, records):
    plan = cfg["clocks"]
    for profile in plan["profiles"]:
        name = plan["wave_member"].format(profile=profile)
        with np.load(io.BytesIO(records[name]), allow_pickle=False) as z:
            n = plan["ticks"]
            k = np.arange(n)
            deadline = plan["half_ns"]
            delay = z["compute_ns"] + z["release_ns"]
            tied = delay == deadline
            missed = delay >= deadline
            require(np.all(delay < plan["tick_ns"]), "second deadline")
            require(np.array_equal(z["owner"], k - missed), "owner mismatch")
            require(np.array_equal(z["slot"], 1 + missed), "slot mismatch")
            require(
                np.array_equal(z["adc_time_ns"], np.maximum(0, k * plan["tick_ns"] - deadline)),
                "age mismatch",
            )
            require(np.array_equal(raw[profile], missed), "raw schedule")
            changed = np.zeros(n, dtype=bool)
            for p in "abc":
                active = np.where(missed, np.roll(z["u2" + p], 1), z["u1" + p])
                require(np.array_equal(z["latch_" + p], active), "compare mismatch")
                changed |= active != z["u1" + p]
            expected = dict(
                ticks=n,
                held=int(missed.sum()),
                changed=int(changed.sum()),
                tied=int(tied.sum()),
                first_hold=int(missed.argmax()) if missed.any() else None,
                held_sha256=sha(missed.astype("u1").tobytes()),
                first_age_ns=0,
                regular_age_ns=deadline,
            )
            require(expected == meta["schedules"][profile], "schedule summary")
            require((profile == "fixed") == (expected["held"] == 0), "missing control group")


def real_blocks(a):
    return np.kron(a.real, np.eye(2)) + np.kron(a.imag, [[0, -1], [1, 0]])


def clock_maps(base, plan, raw, spectra):
    lookup = {
        (r["hz"], r["scale"], r["gain"]): j
        for j, r in enumerate(spectra)
        if r["edge_factor"] is None
    }
    t = base["period_s"] / 2
    r = base["resistance_ohm"]
    ref = raw["reference"]
    measured = raw["measured"]
    n = len(list(canonical(plan)))
    require(ref.shape == (n, 4, 5, 5) and measured.shape == (n, 4, 10, 10), "clock shape")
    errors = np.max(abs(real_blocks(ref) - measured), axis=(1, 2, 3))
    require(max(errors) <= plan["accept"]["jacobian_abs"], "clock matrix disagreement")
    for j, (hz, scale, gain) in enumerate(canonical(plan)):
        idx = lookup[hz, scale, gain]
        f = matrices_to_complex(raw["full"][idx, 1])
        angle = np.exp(-2j * np.pi * hz * t)
        decay = np.exp(-r * t / (scale * base["nominal_inductance_h"]))
        g = decay * angle
        b = (1 - decay) * angle / r
        on = np.zeros((5, 5), complex)
        on[:4, :4] = f
        on[4, 0] = g
        on[4, 3] = b
        late = on.copy()
        late[0] = g * late[4]
        late[0, 3] += angle * b
        for slot, expected in enumerate([on, late]):
            near(ref[j, slot], expected, 2e-12, "new-sample map")
            previous = expected.copy()
            previous[:4, 4] = previous[:4, 0]
            previous[:4, 0] = 0
            previous[0, 0] = g * g
            previous[0, 4] -= g * g
            near(ref[j, slot + 2], previous, 2e-12, "delayed sample or dropped word")
        near(
            measured[j, 0, :8, :8],
            raw["full"][idx, 0],
            plan["accept"]["jacobian_abs"],
            "startup owner",
        )
    return errors


def prefixes(raw, plan):
    # Third implementation: chronological, batched complex powers of short blocks.
    # Every recorded latch enters a product. The initial map always samples i.
    ref = raw["reference"]
    first = ref[:, 0]
    result = []
    for profile in plan["profiles"]:
        use = raw[profile]
        m = np.stack([ref[:, [0, 2]], ref[:, [1, 3]]], axis=0)
        current = np.repeat(first[:, None], 2, axis=1)
        offset = np.zeros(current.shape[:2])
        values = []
        start = 1
        for stop in plan["horizon_ticks"]:
            for i in range(start, stop):
                current = m[int(use[i])] @ current
                if i % 48 == 0:
                    scale = np.linalg.norm(current, axis=(2, 3))
                    require(np.all(np.isfinite(scale) & (scale > 0)), "prefix overflow")
                    current /= scale[:, :, None, None]
                    offset += np.log10(scale)
            values.append(offset + np.log10(np.linalg.svd(current, compute_uv=False)[:, :, 0]))
            start = stop
        result.append(np.stack(values, axis=-1))
    return np.stack(result, axis=2).reshape(-1, len(plan["horizon_ticks"]))


def check_clocks(cfg, base, raw, spectra, rows):
    plan = cfg["clocks"]
    expected = [
        (*identity, age, profile)
        for identity in canonical(plan)
        for age in plan["sample_age_ns"]
        for profile in plan["profiles"]
    ]
    require(len(rows) == len(expected), "clock cardinality")
    errors = clock_maps(base, plan, raw, spectra)
    horizons = np.array(plan["horizon_ticks"])
    for j, (row, key) in enumerate(zip(rows, expected, strict=True)):
        require(
            tuple(row[k] for k in ("hz", "scale", "gain", "age_ns", "profile")) == key,
            "clock identity",
        )
        near(row["matrix_error"], errors[j // 4], 1e-13, "clock error")
        require(row["startup_error"] <= plan["accept"]["jacobian_abs"], "startup")
    step = np.array([r["log10_centered"] for r in rows])
    segment = np.array([r["log10_expm"] for r in rows])
    require(step.shape == segment.shape == (len(rows), len(horizons)), "horizon cardinality")
    gap = np.max(abs(step - segment) / horizons, axis=1)
    near([r["log10_gap_per_tick"] for r in rows], gap, 1e-14, "prefix difference")
    reference = prefixes(raw, plan)
    limit = plan["accept"]["log10_norm_per_tick_abs"]
    for values in (step, segment):
        require(np.max(abs(reference - values) / horizons) <= limit, "chronological replay")
    require(gap.max() <= limit, "growth rate disagreement")
    groups = []
    paper = base["paper_gain"]
    z = reference[:, -1].reshape(-1, 4)
    gains = np.array([r["gain"] for r in rows[::4]])
    for j, (age, profile) in enumerate(itertools.product(plan["sample_age_ns"], plan["profiles"])):
        column = z[:, j]
        groups.append(
            dict(
                age_ns=age,
                profile=profile,
                count=len(column),
                positive=int(sum(column > 0)),
                paper_count=int(sum(gains == paper)),
                paper_positive=int(sum(column[gains == paper] > 0)),
            )
        )
    return dict(
        total=len(rows),
        horizons=len(horizons),
        groups=groups,
        max_matrix_error=float(errors.max()),
        max_gap_per_tick=float(gap.max()),
        max_prefix_rescore_per_tick=float(np.max(abs(reference - segment) / horizons)),
        sign_changes=dict(
            now_to_previous=int(sum((z[:, 0] > 0) != (z[:, 2] > 0))),
            now_to_held=int(sum((z[:, 0] > 0) != (z[:, 1] > 0))),
            previous_to_held=int(sum((z[:, 2] > 0) != (z[:, 3] > 0))),
        ),
    )


def review(root, members):
    cfg = config()
    records = read_inputs(cfg, members)
    base = json.loads(
        (Path(__file__).resolve().parents[2] / "benchmarks/hu_recovery/contract.json").read_bytes()
    )
    old = json.loads(records["expected/tick-jacobians.json"])
    meta, raw, rows, clocks = load(root)
    require(
        meta["schema"] == cfg["schema"] and meta["evidence_level"] == cfg["evidence_level"],
        "evidence level",
    )
    require(
        meta["contract"] == CONTRACT_HASH and meta["members"] == MEMBERS_HASH, "manifest changed"
    )
    require(
        meta["versions"]["python"].startswith("3.12.")
        and meta["versions"]["numpy"] == "2.2.6"
        and meta["versions"]["scipy"] == "1.15.3",
        "unregistered stack",
    )
    check_latches(cfg, meta, raw, records)
    spectrum = check_spectra(cfg, base, old, raw, rows)
    clocks = check_clocks(cfg, base, raw, rows, clocks)
    return dict(spectra=spectrum, clocks=clocks, schedules=meta["schedules"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--members", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = review(args.evidence, args.members)
    text = json.dumps(result, allow_nan=False, indent=2)
    print(text)
    if args.report:
        args.report.write_text(text + "\n", encoding="utf-8")
