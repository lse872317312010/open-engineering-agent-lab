"""Compare the paper-parameter PMSM run to both published Fig. 4 rotor-speed panels."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

REFERENCE_SHA = "c524613bd0a76f08c7aa4a01f3b6f93c60d5e09a0e4461655c117a1df6a71338"
RPM_BASE = 1500.0


def summarize(grid, model, published):
    pairs = [(t, v - p) for t, v, p in zip(grid, model, published, strict=True) if p is not None]
    if not pairs:
        raise ValueError("no common timestamps")
    if not all(math.isfinite(e) for _, e in pairs):
        raise ValueError("nonfinite speed residual")
    peak_t, peak = max(pairs, key=lambda pair: abs(pair[1]))
    n = len(pairs)
    rms = math.sqrt(math.fsum(e * e for _, e in pairs) / n)
    return dict(
        points=n,
        rmse_pu=rms,
        rmse_rpm=rms * RPM_BASE,
        bias_pu=math.fsum(e for _, e in pairs) / n,
        max_abs_pu=abs(peak),
        max_abs_rpm=abs(peak) * RPM_BASE,
        time_of_max_s=peak_t,
        signed_error_at_max_pu=peak,
    )


def score(reference, results):
    raw = reference.read_bytes()
    if hashlib.sha256(raw).hexdigest() != REFERENCE_SHA:
        raise ValueError("expected the fixed ECCE 2022 Fig. 4 digitization")
    data = json.loads(raw)
    trial = results / "paper" / "trace.csv"
    with trial.open() as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 8001 or any(
        not math.isclose(float(r["t_s"]), i / 1000, rel_tol=0, abs_tol=1e-9)
        for i, r in enumerate(rows)
    ):
        raise ValueError("paper/trace.csv must cover 0–8 s at exactly 1 ms intervals")
    grid = data["grid_s"]
    if grid != [i / 100 for i in range(801)]:
        raise ValueError("unexpected figure comparison grid")
    model = {
        key: [float(rows[i * 10][key]) for i in range(len(grid))] for key in ("w_m_pu", "w_ref_pu")
    }
    panels = {}
    for panel, definition in data["panels"].items():
        channels = {c["key"]: c for c in definition["channels"]}
        actual = channels["w_m_pu"]
        midpoint = actual["values"]
        panels[panel] = dict(
            publication_values_pu=midpoint,
            residual_pu=[
                m - v if v is not None else None
                for m, v in zip(model["w_m_pu"], midpoint, strict=True)
            ],
            signed_convention="simulated minus published rotor speed",
            metrics=summarize(grid, model["w_m_pu"], midpoint),
            command_metrics=summarize(grid, model["w_ref_pu"], channels["w_ref_pu"]["values"]),
            half_stroke_time_s=actual["half_stroke_time_s"],
            half_stroke_vertical_pu=actual["half_stroke_vertical"],
            maximum_vertical_intersection_span_pu=max(
                hi - lo
                for lo, hi in zip(actual["low"], actual["high"], strict=True)
                if lo is not None
            ),
        )
    return dict(
        schema="oeal.p9-figure4.score.v1",
        doi=data["doi"],
        pdf_page=data["pdf_page"],
        figure=4,
        reference_sha256=REFERENCE_SHA,
        trial_sha256=hashlib.sha256(trial.read_bytes()).hexdigest(),
        trial="paper",
        unit="p.u.",
        base_rpm=RPM_BASE,
        grid_s=grid,
        simulated_speed_pu=model["w_m_pu"],
        command_speed_pu=model["w_ref_pu"],
        panels=panels,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--reference", type=Path, required=True)
    cli.add_argument("--results", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    args.output.write_text(
        json.dumps(score(args.reference, args.results), separators=(",", ":"), allow_nan=False)
        + "\n"
    )
