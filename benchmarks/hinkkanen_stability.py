"""Sample the stability regions of Figs. 2–3 using two pole representations."""

import argparse
import csv
import math
from pathlib import Path

import numpy as np

from benchmarks.paper_replay_evidence import digest
from benchmarks.reproduce_hinkkanen import DOI, EYE, LQ, R, gains, plant
from oeal.agent_tools import record_ledger_object
from oeal.paper_pipeline import _write_json


def radii(f, g, controllers):
    """Actual delayed feedback vs the Eq. 29 cubic companion, batched by bandwidth."""
    _, ki, k1, k2 = controllers.transpose(1, 0, 2, 3)
    n = len(ki)
    zeros = np.zeros_like(ki)
    eye = np.broadcast_to(EYE, (n, 2, 2))
    actual = np.block(
        [
            [np.broadcast_to(f, eye.shape), np.broadcast_to(g, eye.shape), zeros],
            [-k1, -k2, ki],
            [-eye, zeros, eye],
        ]
    )
    feedback = k2 @ np.linalg.inv(g)
    a0 = g @ (feedback @ f + ki - k1)
    a1 = f + g @ (k1 - feedback @ (EYE + f))
    a2 = g @ feedback - EYE - f
    companion = np.block([[-a2, -a1, -a0], [eye, zeros, zeros], [zeros, eye, zeros]])
    return [np.max(abs(np.linalg.eigvals(matrix)), axis=1) for matrix in (actual, companion)]


def run(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    panels = [
        ("2a", 0, 1000),
        ("2b", 0, 2000),
        ("2c", 200, 1000),
        ("2d", 200, 2000),
        ("3", 200, 1000),
    ]
    bandwidths = np.arange(5, 501, 5)
    ratios = np.arange(1, 51) / 20
    path = root / "poles.csv"
    worst, disagreements = 0.0, 0
    stats = {}
    with path.open("x", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle)
        out.writerow(
            [
                "figure",
                "electrical_hz",
                "sampling_hz",
                "design",
                "varied",
                "ratio",
                "bandwidth_hz",
                "radius_state",
                "radius_cubic",
                "stable",
            ]
        )
        for panel, hz, fs in panels:
            speed = hz * math.tau
            kind = "Rs" if panel == "3" else "Lq"
            plants = [
                plant(1 / fs, speed, LQ * x if kind == "Lq" else LQ, R * x if kind == "Rs" else R)
                for x in ratios
            ]
            stats[panel] = {}
            for design in range(1, 5):
                controllers = np.array(
                    [gains(design, 1 / fs, speed, math.tau * b) for b in bandwidths]
                )
                summary = {"stable_points": 0, "grid_points": len(plants) * len(bandwidths)}
                for ratio, (f, g) in zip(ratios, plants, strict=True):
                    state, companion = radii(f, g, controllers)
                    if not np.isfinite([state, companion]).all():
                        raise ValueError("nonfinite stability metric")
                    worst = max(worst, float(max(abs(state - companion))))
                    disagreements += int(np.count_nonzero((state < 1) != (companion < 1)))
                    summary["stable_points"] += int(np.sum(state < 1))
                    if ratio == 1:
                        stable = bandwidths[state < 1]
                        summary["max_stable_grid_hz_at_unity"] = (
                            int(stable.max()) if stable.size else None
                        )
                    for b, x, y in zip(bandwidths, state, companion, strict=True):
                        out.writerow([panel, hz, fs, design, kind, ratio, b, x, y, int(x < 1)])
                stats[panel][str(design)] = summary
    record = dict(
        doi=DOI,
        evidence_level="model_simulated",
        scientific_acceptance="not_evaluated",
        source_sha256=digest(__file__),
        design_sha256=digest(Path(__file__).with_name("reproduce_hinkkanen.py")),
        csv_sha256=digest(path),
        panels=stats,
        domain="5:5:500 Hz and 0.05:0.05:2.50. No singular inductance or zero bandwidth.",
        method="State vs cubic companion unit-circle test. Shared linearization and gains.",
        scope="Grid only. Design 2 follows the equations despite its unresolved Appendix B check.",
        worst_radius_difference=worst,
        class_disagreements=disagreements,
        checks_passed=disagreements == 0 and worst <= 1e-7,
    )
    ledger = root / "ledger"
    ledger.mkdir()
    sha = record_ledger_object(ledger, record)
    record_ledger_object(ledger, record, verify_existing=True)
    _write_json(root / "evidence.json", record | {"ledger_object_sha256": sha})
    print(sha, worst, disagreements)
    return int(not record["checks_passed"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
