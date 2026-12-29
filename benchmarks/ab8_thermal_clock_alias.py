"""TNN/OLTEM synthetic 2 Hz feature alias and elapsed-time witness.

TNN DOI 10.1016/j.engappai.2022.105537 (Eqs. 8–9) and OLTEM DOI
10.3390/ai6080173 (Eq. 4 and §3.5): supplied constant positive coefficients,
not trained estimators or authors' raw data/weights. Fast inverter junction is
an OEAL research node, not an author motor target. Dropouts, hidden current
ripple, elapsed clock, and quadratic loss are synthetic information boundaries,
not claims about author sampling. SciPy is optional, needed only when executing.
No source fetch, model computation or output on import.
"""

import argparse
import csv
import hashlib
import json
from functools import cache
from pathlib import Path

import numpy as np

from benchmarks.track_f_synthetic import thermal_euler, tnn_euler
from oeal.multiphysics import rk4
from oeal.refined_thermal import CAPACITIES, LINKS, ThermalNetwork

REPO = Path(__file__).resolve().parents[1]
PINNED_SOURCES = {
    "benchmarks/track_f_synthetic.py": (
        "b9843d6fa0f7708ac8f373e535bcb57f02abee00351963b579339f50f5caf2d9"
    ),
    "src/oeal/refined_thermal.py": (
        "ad511884658b082029692348f19a4c918587da11bf89953d62ef4ef8e49755ed"
    ),
    "src/oeal/multiphysics.py": (
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
    ),
}


def verify_sources():
    """Verify all recorded native dependencies before creating any output."""
    for relative, expected in PINNED_SOURCES.items():
        actual = hashlib.sha256((REPO / relative).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"Pinned thermal benchmark source mismatch: {relative}: {actual}")


S = [0, 1, 3, 4]
B = [2, 5]
ORDER = S + B
H = 0.5
D = 0.05
N = 240
BASE = (35.0, 30.0, 38.0, 32.0)


@cache
def graph():
    """Instantiate the frozen research fixture lazily, without author data."""
    net = ThermalNetwork(H)
    g = np.zeros((6, 6))
    for i, j, resistance in LINKS:
        g[i, j] = g[j, i] = 1 / resistance
    g = g[np.ix_(ORDER, ORDER)]
    k = 1 / CAPACITIES[S]
    a = k[:, None] * (g[:4, :4] - np.diag(g[:4].sum(axis=1)))
    f = np.c_[k[:, None] * g[:4, 4:], np.diag(k)]
    return net, g, k, a, f


def thermo_powers(current):
    # Research scale, not prototype calibrated losses. Winding and inverter junction
    # receive independently declared quadratic heat proxy.
    return np.array([0.025 * current**2, 3.0, 0.006 * current**2, 1.5])


def native_rhs(state, b, p):
    temp, full_p = np.empty(6), np.zeros(6)
    temp[S], temp[B], full_p[S] = state, b, p
    return graph()[0].rates(temp, full_p)[S]


@cache
def exact_mats(h):
    from scipy.linalg import expm

    _, _, _, a, f = graph()
    m = np.zeros((10, 10))
    m[:4, :4], m[:4, 4:] = a, f
    mx = expm(m * h)
    return mx[:4, :4], mx[:4, 4:]


def exact(x, b, p, e, z):
    return e @ x + z @ np.r_[b, p]


def native_hold(x, b, p, h, subdivisions=5):
    y = x.copy()
    for k in range(subdivisions):
        y = rk4(lambda _, v: native_rhs(v, b, p), k * h / subdivisions, y, h / subdivisions)
    return y


def current_block(k, amplitude, pattern):
    # Identical visible coarse samples and mean current (including first microinterval).
    base = 20 + 6 * np.sin(k * H / 9)
    if pattern == "early":
        s = np.array([0, 1, 1, 1, 1, -1, -1, -1, -1, 0])
    elif pattern == "late":
        s = np.array([0, -1, -1, -1, -1, 1, 1, 1, 1, 0])
    else:
        s = np.array([0, 1, -1, 1, -1, 1, -1, 1, -1, 0])
    return base + amplitude * s


def alias(amplitude, pattern):
    _, G, K, A, F = graph()
    E_D, P_D = exact_mats(D)
    E_H, P_H = exact_mats(H)
    x = np.array(BASE)
    native = x.copy()
    estimated_sample = x.copy()
    estimated_mean_power = x.copy()
    eu_tnn = x.copy()
    eu_oltem = x.copy()
    err = rate_err = eo = 0.0
    rows = []
    j_actual = j_coarse = 0.0
    for k in range(N):
        b = np.array([28 + 3 * (k >= N // 2), 26 + 1 * np.sin(k / 40)])
        cur = current_block(k, amplitude, pattern)
        p = np.array([thermo_powers(i) for i in cur])
        pm = p.mean(axis=0)
        ps = thermo_powers(cur[0])
        j_actual += float(p.sum()) * D
        j_coarse += float(ps.sum()) * H
        # Higher-rate physical reference and existing native thermal RHS+RK4.
        for power in p:
            xx = exact(x, b, power, E_D, P_D)
            native = native_hold(native, b, power, D)
            err = max(err, np.max(abs(native - xx)))
            rate_err = max(
                rate_err, np.max(abs(native_rhs(x, b, power) - (A @ x + F @ np.r_[b, power])))
            )
            x = xx
        estimated_sample = exact(estimated_sample, b, ps, E_H, P_H)
        estimated_mean_power = exact(estimated_mean_power, b, pm, E_H, P_H)
        # Source form operators at nominal clock; TNN scaling in original recurrence.
        eu_tnn = (
            tnn_euler(eu_tnn / 100, b / 100, G[np.triu_indices(6, 1)], np.log10(K), pm / 100) * 100
        )
        eu_oltem = thermal_euler(eu_oltem, b, G[:4], K, pm, H)
        eo = max(eo, float(np.max(abs(eu_tnn - eu_oltem))))
        rows.append(
            [
                k,
                (k + 1) * H,
                cur[0],
                np.mean(cur),
                np.sqrt(np.mean(cur**2)),
                *pm,
                *x,
                *native,
                *estimated_sample,
                *estimated_mean_power,
                *eu_tnn,
                *eu_oltem,
            ]
        )
    a = np.array(rows)
    ref, sampled, mean, euler = a[:, 9:13], a[:, 17:21], a[:, 21:25], a[:, 25:29]
    return {
        "amplitude_a": amplitude,
        "pattern": pattern,
        "steps": N,
        "native_max_k": float(err),
        "native_rhs_max_k_s": float(rate_err),
        "tnn_oltem_max_k": float(eo),
        "input_energy_actual_j": j_actual,
        "input_energy_coarse_j": j_coarse,
        "input_energy_missing_j": j_actual - j_coarse,
        "sample_power_max_error_k": np.max(abs(ref - sampled), axis=0).tolist(),
        "mean_power_max_error_k": np.max(abs(ref - mean), axis=0).tolist(),
        "mean_power_euler_max_error_k": np.max(abs(ref - euler), axis=0).tolist(),
        "final_reference_k": ref[-1].tolist(),
        "final_sample_k": sampled[-1].tolist(),
        "final_mean_k": mean[-1].tolist(),
    }, a


def gap(gap_size, mode):
    """Known held input separate from unobserved changing inputs across missing rows."""
    _, G, K, A, _ = graph()
    E_H, P_H = exact_mats(H)
    intervals = N // gap_size
    x, native, nominal, one, sub, elapsed = [np.array(BASE) for _ in range(6)]
    h = gap_size * H
    e, z = exact_mats(h)
    spectral_radius = max(abs(np.linalg.eigvals(np.eye(4) + h * A)))
    rows = []
    max_native = 0.0
    row_sum = -h * np.diag(A)
    for n in range(intervals):
        # Unknown interior changes (not a real autoresampling scheme).
        k0 = n * gap_size
        b0 = np.array([28.0, 26.0])
        p0 = thermo_powers(16 + 4 * np.sin(k0 / 8))
        for m in range(gap_size):
            k = k0 + m
            p = p0 if mode == "known_held" or m == 0 else thermo_powers(30 + 4 * np.cos(k / 11))
            b = b0 if mode == "known_held" or m == 0 else b0 + [2.0, 3.0]
            x = exact(x, b, p, E_H, P_H)
            native = native_hold(native, b, p, H, subdivisions=50)
            max_native = max(max_native, float(np.max(abs(native - x))))
        nominal = thermal_euler(nominal, b0, G[:4], K, p0, H)
        one = thermal_euler(one, b0, G[:4], K, p0, h)
        for _ in range(gap_size):
            sub = thermal_euler(sub, b0, G[:4], K, p0, H)
        elapsed = exact(elapsed, b0, p0, e, z)
        rows.append([n, (k0 + gap_size) * H, *x, *native, *nominal, *one, *sub, *elapsed])
    a = np.array(rows)
    ref = a[:, 2:6]

    def stats(y):
        # unstable but finite numerical candidate retained.
        return {
            "max_abs_k": np.max(abs(y - ref), axis=0).tolist(),
            "max_temperature_abs_k": float(np.max(abs(y))),
        }

    return {
        "gap_ticks": gap_size,
        "mode": mode,
        "elapsed_s": h,
        "observed_intervals": intervals,
        "euler_single_step_spectral_radius": float(spectral_radius),
        "euler_single_step_row_sum": row_sum.tolist(),
        "native_max_k": max_native,
        "nominal_once": stats(a[:, 10:14]),
        "elapsed_euler_once": stats(a[:, 14:18]),
        "nominal_substeps": stats(a[:, 18:22]),
        "elapsed_exact_hold": stats(a[:, 22:26]),
    }, a


def export(p: Path):
    verify_sources()
    # Instantiate before directory creation so an unavailable optional SciPy fails cleanly.
    graph()
    exact_mats(D)
    exact_mats(H)
    p.mkdir(parents=True, exist_ok=False)
    rec = {
        "source": {
            "TNN": "10.1016/j.engappai.2022.105537 Eq8-9",
            "OLTEM": "10.3390/ai6080173 Eq4 and §3.5 recurrent update",
            "native_graph": "OEAL refined_thermal research RC, not author calibration",
            "source_dataset_used": False,
            "author_weights_used": False,
        },
        "nominal_s": H,
        "micro_s": D,
        "steps": N,
        "alias": [],
        "gaps": [],
    }
    alias_return = []
    cols = ["k", "time_s", "sample_i_a", "mean_i_a", "rms_i_a"]
    nodes = ["winding", "core", "junction", "board"]
    cols += ["mean_power_" + n + "_w" for n in nodes]
    for prefix in ["ref", "native", "sample_power", "mean_power", "tnn", "oltem"]:
        cols += [prefix + "_" + n + "_c" for n in nodes]
    with (p / "alias_trace.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["amplitude_a", "pattern"] + cols)
        for amp in (0.0, 6.0, 12.0):
            for pattern in ("early", "late", "alternating"):
                d, a = alias(amp, pattern)
                rec["alias"].append(d)
                alias_return.append((amp, pattern, a))
                w.writerows([[amp, pattern, *row] for row in a])
    ref0 = alias_return[0][2]
    max_input_diff = max(float(np.max(abs(a[:, 2:4] - ref0[:, 2:4]))) for _, _, a in alias_return)
    ambiguity = []
    for amp in (6.0, 12.0):
        alt = next(a for x, s, a in alias_return if x == amp and s == "alternating")
        early = next(a for x, s, a in alias_return if x == amp and s == "early")
        late = next(a for x, s, a in alias_return if x == amp and s == "late")
        ambiguity.append(
            {
                "amplitude_a": amp,
                "same_mean_and_sample_distinct_true_max_k": np.max(
                    abs(alt[:, 9:13] - ref0[:, 9:13]), axis=0
                ).tolist(),
                "same_mean_energy_distinct_order_max_k": np.max(
                    abs(early[:, 9:13] - late[:, 9:13]), axis=0
                ).tolist(),
                "same_mean_energy_power_difference_w": float(
                    np.max(abs(early[:, 5:9] - late[:, 5:9]))
                ),
            }
        )
    rec["visible_current_max_diff_a"] = max_input_diff
    rec["ambiguity"] = ambiguity
    with (p / "gap_trace.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        cols = ["n", "time_s"]
        for prefix in [
            "ref",
            "native",
            "nominal_once",
            "elapsed_euler_once",
            "nominal_substeps",
            "elapsed_exact_hold",
        ]:
            cols += [prefix + "_" + n + "_c" for n in nodes]
        w.writerow(["gap_ticks", "mode"] + cols)
        for g in (1, 2, 4, 8):
            for mode in ("known_held", "hidden_changes"):
                d, a = gap(g, mode)
                rec["gaps"].append(d)
                w.writerows([[g, mode, *row] for row in a])
    assert rec["visible_current_max_diff_a"] < 1e-10
    assert max(d["native_max_k"] for d in rec["alias"]) < 1e-6
    assert max(d["native_max_k"] for d in rec["gaps"]) < 1e-6
    assert max(d["tnn_oltem_max_k"] for d in rec["alias"]) < 1e-9
    assert (
        max(
            max(d["elapsed_exact_hold"]["max_abs_k"])
            for d in rec["gaps"]
            if d["mode"] == "known_held"
        )
        < 1e-9
    )
    (p / "summary.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    print("alias", len(rec["alias"]), "gaps", len(rec["gaps"]), "rows", len(alias_return) * N)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        export(args.output_dir)
    except ModuleNotFoundError as exc:
        if exc.name and exc.name.startswith("scipy"):
            parser.error("This optional benchmark requires SciPy.")
        raise
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
