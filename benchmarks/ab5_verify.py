"""Check every new native sample, action and metric, without invoking SciPy."""

import math

from benchmarks import ab4_verify as audit
from benchmarks import ab5_lan as lan
from benchmarks import ab5_locked as locked
from benchmarks import ab5_shaft as shaft
from benchmarks.ab4_verify import require

INSTRUMENT = ("flux_d_a", "flux_q_a", "flux_speed_rad_s", "flux_angle_rad", "flux_gap_a")


def match(value, expected, name="data"):
    if isinstance(expected, dict):
        require(isinstance(value, dict) and value.keys() == expected.keys(), name + " keys")
        for k, v in expected.items():
            match(value[k], v, k)
    elif isinstance(expected, list):
        require(isinstance(value, list) and len(value) == len(expected), name + " count")
        for a, b in zip(value, expected, strict=True):
            match(a, b, name)
    elif isinstance(expected, float):
        require(
            type(value) in (int, float)
            and math.isclose(value, expected, abs_tol=2e-10, rel_tol=2e-9),
            name + " mismatch",
        )
    else:
        require(type(value) is type(expected) and value == expected, name + " mismatch")


def check_words(mode, case, rows, slots):
    # Reintegrate only the OEAL model. The archived, independently propagated
    # stationary flux is checked against this result, never supplied to the model.
    adc, words = shaft.run_one(mode, case, instrument=False)
    match(rows, adc, "ADC")
    require(len(slots) == len(words), "missing or extra load slot")
    for x, y in zip(slots, words, strict=True):
        require(tuple(x) == (*y, *INSTRUMENT), "slot schema")
        match({k: x[k] for k in y}, y)
        err = math.hypot(x["flux_d_a"] - x["next_d_a"], x["flux_q_a"] - x["next_q_a"])
        require(math.isclose(err, x["flux_gap_a"], abs_tol=1e-13) and err < 1e-7, "flux current")
        require(abs(x["flux_speed_rad_s"] - x["next_speed_rad_s"]) < 1e-8, "flux speed")
        require(abs(x["flux_angle_rad"] - x["next_angle_rad"]) < 1e-9, "flux position")
    stats = shaft.summary(mode, case, rows, slots)
    require(stats["command_gap_v"] < 5e-7, "independent controller equation")
    return stats


def check_shaft(name, files):
    metrics = {}
    for mode in shaft.PAPERS[name]:
        for case in shaft.CASES:
            key = mode + "_" + case
            metrics[key] = check_words(mode, case, files[key], files[key + "_slots"])
        metrics[mode + "_soft"]["sensitivity"] = shaft.sensitivity(
            files[mode + "_soft"], files[mode + "_offset"]
        )
    require(
        set(files) == set(metrics) | {k + "_slots" for k in metrics}, "unknown drive experiment"
    )
    return metrics


def scalar_rank(case, mode, pred, ref):
    """Independent scalar clock grid. Compare physical words, including zero dwell."""
    layout, _ = locked.field(case)
    active = (0, *locked.dg.FULL) if mode == "single" else locked.dg.FULL
    _, a = audit.primary(layout, active, pred, ref)
    if mode == "single":
        return a, 0, 50, 1
    if mode == "adjacent":
        b, n = audit.grid(layout, pred, ref, a)
        return a, b, n, 153
    words = []
    tol = locked.dg.TOL
    vs = layout.vectors
    for other in (0,) if mode == "zero" else (0, (a - 2) % 6 + 1, a % 6 + 1):
        for n in range(51):
            mid = locked.d.exact(pred, vs[a], n * 1e-6)
            end = locked.d.exact(mid, vs[other], (50 - n) * 1e-6)
            if mode == "constrained" and max(abs(pred), abs(mid), abs(end)) > layout.cap + tol:
                continue
            err = end - ref
            words.append((other, n, abs(err.imag), abs(err.real)))
    if not words:
        return 0, 0, 0, 0
    best = min(w[2] for w in words)
    shortlist = [w for w in words if w[2] <= best + tol]
    direct = min(w[3] for w in shortlist)
    b, n = next(w[:2] for w in shortlist if w[3] <= direct + tol)
    return a, b, n, len(words)


def check_locked(name, files):
    if name == "Lan":
        metrics, expected = lan.run()
        trials = [*metrics["pilots"].values(), *metrics["loops"].values()]
    else:
        metrics, expected = locked.run(name)
        trials = list(metrics.values())
    match(files, expected, "locked samples")
    require(max(r["current_gap_a"] for r in trials) < 1e-8, "locked RL check")
    if name == "Dong":
        for key, rows in files.items():
            mode, case = key.split("_")
            for row in rows:
                pred = complex(row["pred_d_a"], row["pred_q_a"])
                ref = complex(row["ref_d_a"], row["ref_q_a"])
                word = tuple(row[x] for x in ("staged_1", "staged_2", "staged_us", "admissible"))
                require(word == scalar_rank(case, mode, pred, ref), "independent grid mismatch")
    return metrics


def check(folder, item, record):
    files = record["files"]
    require(item["traces"] == len(files) > 0, "wrong trace count")
    require({p.name for p in folder.iterdir()} == set(files) | {"ledger"}, "unexpected evidence")
    rows = {}
    for filename, meta in files.items():
        values = audit.read(folder, filename, meta)
        require(all(v != "" for row in values for v in row.values()), "missing measurement")
        rows[filename[:-4]] = values
    name = item["name"]
    expected = check_shaft(name, rows) if name in shaft.PAPERS else check_locked(name, rows)
    match(record["metrics"], expected, "reported metrics")
    return {k: [v["rows"], v["columns"]] for k, v in files.items()}
