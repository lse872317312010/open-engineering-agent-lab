"""One synthetic inverse problem and two native thermal readouts. No training."""

import csv
import hashlib
from pathlib import Path

import numpy as np

from benchmarks import track_f_synthetic as bench
from oeal import refined_thermal as rc

H, TA = 0.5, 25.0
S, B = [0, 1, 3, 4], [2, 5]
PAPERS = {"tnn": "10.1016/j.engappai.2022.105537", "oltem": "10.3390/ai6080173"}
SOURCES = {
    "benchmarks/track_f_synthetic.py": (
        "b9843d6fa0f7708ac8f373e535bcb57f02abee00351963b579339f50f5caf2d9"
    ),
    "src/oeal/refined_thermal.py": (
        "ad511884658b082029692348f19a4c918587da11bf89953d62ef4ef8e49755ed"
    ),
    "benchmarks/validate_open_models.py": (
        "be621498eb961ff5f13977f2dbe415389fb9d1ce52a5b46ae0fc5b8986e1f103"
    ),
}


def peak(x):
    return float(np.max(np.abs(x)))


def profile(initial, powers, substeps):
    plant = rc.ThermalNetwork(H / substeps, TA)
    plant.temperatures = np.array(initial, dtype=float)
    records = [plant.temperatures.copy()]
    for power in powers:
        for _ in range(substeps):
            plant.advance(power)
        records.append(plant.temperatures.copy())
    return np.array(records)


def identify(train, powers):
    from scipy.linalg import logm

    # Twelve independent rows, no target data or scaler from the evaluation record.
    x = train - TA
    scale = np.max(abs(powers), axis=0)
    if np.any(scale <= 0):
        raise ValueError("unexcited power port")
    design = np.column_stack([x[:-1], powers / scale])
    if np.linalg.matrix_rank(design) != 12:
        raise ValueError("rank deficient")
    maps = np.linalg.solve(design, x[1:]).T
    a, b = maps[:, :6], maps[:, 6:] / scale
    lap = np.linalg.solve(b, np.eye(6) - a)
    generator = logm(a) / H
    if not np.isrealobj(generator) or np.any(np.linalg.eigvals(a).real <= 0):
        raise ValueError("passive RC logarithm unavailable")
    capacities = -lap.diagonal() / generator.diagonal()
    return a, b, lap, capacities, scale, float(np.linalg.cond(design))


def rollout(label, caps, lap, powers, boundaries, initial, factor=1.0):
    # Known edge topology only. All magnitudes come from the calibration record.
    g = np.zeros_like(lap)
    for i, j, _ in rc.LINKS:
        g[i, j] = g[j, i] = -factor * (lap[i, j] + lap[j, i]) / 2
    g = g[np.ix_(S + B, S + B)]
    inv = 1 / (factor * caps[S])
    x, rows = initial.copy(), []
    for u, p in zip(boundaries, powers[:, S], strict=True):
        if label == "tnn":
            x = 100 * bench.tnn_euler(
                x / 100, u / 100, g[np.triu_indices(6, 1)], np.log10(inv), p / 100
            )
        else:
            x = bench.thermal_euler(x, u, g[:4], inv, p, H)
        rows.append(x)
    return np.array(rows)


def write_csv(path, units, values):
    if values.shape[1] != len(units) or not np.isfinite(values).all():
        raise ValueError("invalid numeric trace")
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(units)
        writer.writerows(values)


def run(out):
    if any(hashlib.sha256(Path(k).read_bytes()).hexdigest() != h for k, h in SOURCES.items()):
        raise ValueError("unexpected OEAL source")
    if (
        Path(bench.__file__).resolve() != Path("benchmarks/track_f_synthetic.py").resolve()
        or Path(rc.__file__).resolve() != Path("src/oeal/refined_thermal.py").resolve()
    ):
        raise ValueError("wrong import path")
    out.mkdir(parents=True, exist_ok=False)
    train_p = np.zeros((12, 6))
    train_p[::2] = np.diag([8, 6, 1, 4, 2, 0.5])
    train = profile([TA] * 6, train_p, 1)
    a, b, lap, caps, scale, cond = identify(train, train_p)
    # The holdout is constructed only after freezing all coefficients.
    test_p = np.tile([20.0, 5.0, 2.0, 15.0, 0.0, 0.0], (200, 1))
    test = profile([90, 80, 50, 110, 60, 40], test_p, 5)
    all_max = np.maximum(scale, test_p.max(axis=0))
    held_design = np.column_stack([test[:-1] - TA, test_p / scale])
    rank = int(np.linalg.matrix_rank(held_design))
    one_step = (test[:-1] - TA) @ a.T + test_p @ b.T + TA
    native = rc.ThermalNetwork(H, TA)
    errors = {
        "capacity_j_per_k": peak(caps - rc.CAPACITIES),
        "conductance_w_per_k": peak(lap - native.conductance),
        "held_one_step_k": peak(one_step - test[1:]),
        "native_transition": peak(a - native.transition),
        "native_input_k_per_w": peak(b - native.power_transition),
    }
    checks = {
        "native_coefficients": max(errors.values()) < 1e-8,
        "constant_load_rank_deficient": rank < 12,
        "all_profile_scaler_differs": bool(np.any(all_max != scale)),
    }
    units = {
        "time_s": "s",
        "next_time_s": "s",
        **{f"power_{n}_w": "W" for n in rc.NAMES},
        **{f"{k}_{n}_c": "degC" for k in ("start", "next") for n in rc.NAMES},
    }
    tables = {}
    for key, x, p in (("calibration", train, train_p), ("holdout", test, test_p)):
        t = H * np.arange(len(p))
        tables[key] = np.column_stack([t, t + H, p, x[:-1], x[1:]])
    write_csv(out / "calibration.csv", units, tables["calibration"])
    records, predictions, test_units = {}, {}, units.copy()
    truth = test[1:, S]
    for label, doi in PAPERS.items():

        def predict(seed, factor=1.0, power=test_p, name=label):
            return rollout(name, caps, lap, power, test[:-1, B], seed, factor)

        measured = predict(test[0, S])
        blind = predict(np.full(4, TA))
        # Independent native SI derivative on each predicted pre-state.
        hybrid = test[:-1].copy()
        hybrid[1:, S] = measured[:-1]
        rates = np.array([native.rates(row, p)[S] for row, p in zip(hybrid, test_p, strict=True)])
        rate_error = peak((measured - hybrid[:, S]) / H - rates)
        checks[label + "_native_rates"] = rate_error < 1e-8
        shared = peak(predict(test[0, S], 2, 2 * test_p) - measured)
        anchored = peak(predict(test[0, S], 2) - measured)
        checks[label + "_scale_ambiguity"] = shared < 1e-9 and anchored > 1
        records[doi] = {
            "operator": label,
            "status": "synthetic_identification_only",
            "paper_reproduced": False,
            "scientific_acceptance": "not_evaluated",
            "closed_loop_admission": "blocked",
            "weights_used": False,
            "max_native_rate_error_k_s": rate_error,
            "measured_rmse_k": float(np.sqrt(np.mean((measured - truth) ** 2))),
            "target_free_start_rmse_k": float(np.sqrt(np.mean((blind - truth) ** 2))),
            "measured_max_gap_k": peak(measured - truth),
            "joint_scale_gap_k": shared,
            "fixed_power_scale_gap_k": anchored,
        }
        for mode, values in (("measured", measured), ("target_free", blind)):
            predictions[label, mode] = values
            test_units.update({f"{label}_{mode}_{rc.NAMES[i]}_c": "degC" for i in S})
    agreement = max(
        peak(predictions["tnn", m] - predictions["oltem", m]) for m in ("measured", "target_free")
    )
    checks["shared_operator_agreement"] = agreement < 1e-9
    # This is an indexing contrast on the same physical operator only.
    prior = predictions["tnn", "measured"]
    shifted = rollout("tnn", caps, lap, test_p, test[:-1, B], test[1, S])
    checks["shifted_seed_detected"] = peak(shifted - prior) > 1
    test_units.update({f"tnn_shifted_{rc.NAMES[i]}_c": "degC" for i in S})
    write_csv(
        out / "holdout.csv",
        test_units,
        np.column_stack([tables["holdout"], *predictions.values(), shifted]),
    )
    result = {
        "scope": "Known SI heat inputs, all six node temperatures and fixed OEAL topology. "
        "Synthetic data only. Both operators share measured case and sink histories.",
        "source_sha256": SOURCES,
        "native_reference_commit": "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f",
        "demo_alignment_revision": "wkirgsn/thermal-nn@531f2275adcbb9ad562dd59cb1c8043630ae0e11",
        "papers": records,
        "checks": checks,
        "units": {"calibration.csv": units, "holdout.csv": test_units},
        "time_semantics": "Separate 0.5 s profiles. Hold input on [time_s,next_time_s). "
        "Predictions and scores use post-update states at next_time_s.",
        "ambient_c": TA,
        "node_order": rc.NAMES,
        "calibration_rank": 12,
        "calibration_condition": cond,
        "constant_profile_rank": rank,
        "train_power_max_w": scale.tolist(),
        "all_profiles_power_max_w": all_max.tolist(),
        "capacities_j_per_k": caps.tolist(),
        "conductance_matrix_w_per_k": lap.tolist(),
        "maximum_errors": errors,
        "operator_agreement_k": agreement,
        "shifted_seed_effect_k": peak(shifted - prior),
    }
    return result
