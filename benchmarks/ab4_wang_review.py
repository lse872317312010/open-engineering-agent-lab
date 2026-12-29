"""Verify the original AB4 package first, then check Wang's SI data against its case.

Run with python -m benchmarks.ab4_wang_review ROOT. This read-only addition leaves
producer source inventories, the original entry point, ledgers and acceptance intact.
No simulation or fitted tolerance. The residuals refer only to the fixed R4 fixture.
"""

import argparse
import cmath
import json
import math
from pathlib import Path

from benchmarks import ab4_native, ab4_verify
from benchmarks import ab4_wang as trial
from benchmarks import wang_rst_binding as model

# Absolute residual bounds. Commands are within hundreds of volts. The current
# bound uses the existing R4 native vs exact one-step budget. Labels are exact.
V_TOL = 1e-9
A_TOL = 1e-7


def require(condition, message):
    if not condition:
        raise ValueError(message)


def controller(a, b, design):
    """Get the delayed polynomial coefficients by matching low/high orders.

    A S + b x² R = (1-t x)(1-p x)³ fixes S[1] and S[3]. S(1)=0
    fixes S[2]. Use the two middle coefficients to recover R. These
    operations neither call the compiled IR nor its coefficient builder.
    """
    p = model.P
    t = a if design == 1 else abs(a)
    s1, s3 = a - t - 3 * p, -t * p**3 / a
    s2 = -1 - s1 - s3
    r0 = (3 * p * (t + p) - s2 + a * s1) / b
    r1 = (-p * p * (3 * t + p) - s3 + a * s2) / b
    return t, (s1 + t, s2, s3), (r0, r1), (1 - p) ** 3 / b


def check_case(key, m, rows):
    """Test each sampled hold in isolation. No trajectory is propagated."""
    hz, bus, design, mode = (m[k] for k in ("hz", "bus_v", "design", "mode"))
    require(
        all(type(n) is int for n in (hz, bus, design))
        and bus in trial.BUSES.get(hz, ())
        and (design, mode) in ((0, "pi"), (1, "raw"), (2, "raw"), (1, "fig8"), (2, "fig8"))
        and key == f"f{hz}_v{bus}_d{design}_{mode}",
        "Wang case or bus label",
    )
    h, r, ell, psi = model.H, model.RS, model.L, model.PSI
    w = math.tau * hz
    turn = cmath.exp(1j * w * h)
    b0 = -math.expm1(-r * h / ell) / r
    a = math.exp(-r * h / ell) / turn
    pm = -1j * w * psi * (1 - a) / (r + 1j * w * ell)
    ff = -pm * turn**2 / b0
    cap = bus / math.sqrt(3)
    require(abs(ff) < cap, "Wang infeasible preload")
    require(len(rows) == trial.PRE + trial.LENGTH * len(trial.STEPS), "Wang horizon")
    require(
        abs(m["steady_12a_required_bus_v"] - math.sqrt(3) * abs((1 - a) * 12j - pm) / b0) <= V_TOL,
        "Wang equilibrium",
    )
    b = b0 / turn**2
    bw, q = trial.matched()
    require(abs(m["linear_bandwidth_hz"] - bw) < 1e-8, "Wang bandwidth")
    if design:
        t, n_coeff, (r0, r1), t0 = controller(a, b, design)
        require(m["pi_gain_v_per_a"] is None, "Wang unexpected gain")
    else:
        require(abs(m["pi_gain_v_per_a"] - q / b0) < V_TOL, "Wang PI gain")
    previous = ff / turn
    prev_end = 0j
    gaps = {"stage_v": 0.0, "next_a": 0.0, "recall_v": 0.0, "controller_v": 0.0}
    error = []
    demand = []
    last_i = last_ref = last_raw = 0j
    history = [0j, 0j, 0j]
    for k, row in enumerate(rows):
        ref = 0j if k < trial.PRE else trial.STEPS[(k - trial.PRE) // trial.LENGTH]
        require(row["k"] == k and row["applied_issue"] == k - 1, "Wang epoch")
        require(row["ref_q_a"] == ref.imag, "Wang reference schedule")
        x = complex(row["d_a"], row["q_a"])
        end = complex(row["next_d_a"], row["next_q_a"])
        held = complex(row["held_alpha_v"], row["held_beta_v"])
        stage = complex(row["staged_alpha_v"], row["staged_beta_v"])
        raw = complex(row["raw_d_v"], row["raw_q_v"])
        feed = complex(row["ff_d_v"], row["ff_q_v"])
        vs = complex(row["vs_d_v"], row["vs_q_v"])
        recall = complex(row["recalled_d_v"], row["recalled_q_v"])
        require(x == prev_end and abs(held - previous) <= V_TOL, "Wang initial or held word")
        require(abs(feed - ff) <= V_TOL, "Wang preload")
        total = raw + feed
        demand.append(abs(total))
        require(abs(row["demand_v"] - abs(total)) <= V_TOL, "Wang demand")
        require(row["clipped"] == int(abs(total) > cap), "Wang clip flag")
        require(max(abs(stage), abs(held)) <= cap + V_TOL, "Wang physical voltage bound")
        projected = total * (cap / abs(total) if abs(total) > cap else 1.0)
        angle = cmath.exp(1j * w * h * k)
        gaps["stage_v"] = max(gaps["stage_v"], abs(stage - projected * angle))
        gaps["recall_v"] = max(
            gaps["recall_v"],
            abs(vs - (stage / angle - feed)),
            abs(recall - (raw if mode == "raw" else vs)),
        )
        # Stationary alpha-beta word from the preceding issue. Use the end
        # rotor angle for its integral and the current ADC value for its state.
        expected = a * x + pm + b0 * held / (angle * turn)
        gaps["next_a"] = max(gaps["next_a"], abs(expected - end))
        error.append(abs(x - ref))
        require(abs(row["error_a"] - error[-1]) <= 1e-10, "Wang current residual")
        require(0 <= row["exact_gap_a"] < A_TOL, "Wang exact gap")
        require(0 <= row["realization_gap_v"] < V_TOL, "Wang controller gap")
        if design:
            predicted = (
                t0 * (ref - t * last_ref)
                - r0 * x
                - r1 * last_i
                + t * last_raw
                - sum(f * u for f, u in zip(n_coeff, history, strict=True))
            )
        else:
            predicted = history[0] + q / b * ((ref - x) - a * (last_ref - last_i))
        gaps["controller_v"] = max(gaps["controller_v"], abs(raw - predicted))
        last_i, last_ref, last_raw = x, ref, raw
        history = [recall, *history[:2]]
        previous, prev_end = stage, end
    require(gaps["next_a"] <= A_TOL, "Wang stationary hold")
    require(max(gaps["stage_v"], gaps["recall_v"]) <= V_TOL, "Wang voltage projection")
    require(gaps["controller_v"] <= V_TOL, "Wang controller recurrence")
    require(m["max_exact_gap_a"] == max(row["exact_gap_a"] for row in rows), "Wang max gap")
    require(
        m["max_realization_gap_v"] == max(row["realization_gap_v"] for row in rows),
        "Wang max realization gap",
    )
    start = trial.PRE + 2 * trial.LENGTH
    window = error[start : start + trial.LENGTH]
    n = 1 + max((j for j, value in enumerate(window) if value > 0.12), default=-1)
    require(m["release_ticks"] == (n if n < len(window) else None), "Wang release ticks")
    require(abs(m["plateau_error_a"] - error[start - 1]) <= 1e-10, "Wang plateau")
    require(abs(m["release_iae_ams"] - 1000 * h * math.fsum(window)) <= 1e-9, "Wang IAE")
    require(abs(m["peak_demand_v"] - max(demand)) <= V_TOL, "Wang peak demand")
    return gaps


def also_fits_other_design(key, metric, rows):
    """A matched reference-only test need not identify the feedback design."""
    if not metric["design"]:
        return None
    other = 3 - metric["design"]
    alternative = key.replace(f"_d{metric['design']}_", f"_d{other}_")
    try:
        check_case(alternative, metric | {"design": other}, rows)
    except ValueError as error:
        if str(error) != "Wang controller recurrence":
            raise
        return False
    return True


def review(root, *, include_ambiguity=False):
    record = ab4_native.verify(root)["Wang"]
    residuals, ambiguity = {}, {}
    for key, metric in record["metrics"].items():
        rows = ab4_verify.read(root / "Wang", key + ".csv", record["files"][key + ".csv"])
        residuals[key] = check_case(key, metric, rows)
        if include_ambiguity:
            ambiguity[key] = also_fits_other_design(key, metric, rows)
    return (residuals, ambiguity) if include_ambiguity else residuals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    results, ambiguity = review(parser.parse_args().root, include_ambiguity=True)
    print(
        json.dumps(
            {
                "physical_residuals": results,
                "also_fits_other_design": ambiguity,
                "scientific_acceptance": "not_evaluated",
            },
            sort_keys=True,
            allow_nan=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
