"""Compare mechanical speed and current responses to three loads in the Fig. 13 model."""

import argparse
import csv
import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np
from p9_motulator_fig13 import (
    CASE_ID,
    LABELS,
    SAMPLED,
    load_upstream,
    signal_at,
    simulate,
    write_native_csvs,
)

LOAD_MULTIPLIERS = (0.5, 1.0, 1.5)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def nominal_trajectories(folder, pilot):
    data = {}
    for filename, labels in (
        ("plant.csv", ("speed", "torque", "flux")),
        ("control.csv", ("id", "iq", "voltage")),
    ):
        series = np.genfromtxt(folder / filename, delimiter=",", names=True)
        for key in labels:
            data[key] = (series["time_s"], series[key + "_pu"])
    if [s["key"] for s in pilot["channels"]] != list(LABELS):
        raise ValueError("missing baseline channels")
    for s in pilot["channels"]:
        key = s["key"]
        same = signal_at(*data[key], s["time_s"], hold=key in SAMPLED)
        if not np.allclose(same, s["simulated"], atol=1e-12, rtol=0):
            raise ValueError("baseline CSV does not match recorded figure replay")
    return data


def response(cfg, bases, raw, multiplier):
    load_edge = cfg["schedule"]["load_step_s"]
    speed_base = 60 * cfg["nominal"]["f_nom"] / cfg["motor"]["n_p"]
    speed_ref = cfg["schedule"]["speed_step_pu"] * speed_base
    t, speed_pu = raw["speed"]
    speed_rpm = speed_pu * speed_base
    speed_before = float(signal_at(t, speed_rpm, [load_edge])[0])
    mask = t >= load_edge
    post_t, post_speed = t[mask], speed_rpm[mask]
    low = int(np.argmin(post_speed))
    tc, ids = raw["id"]
    if not np.array_equal(tc, raw["iq"][0]):
        raise ValueError("current sample clocks differ")
    if not np.isclose(t[-1], cfg["solver"]["stop_s"], atol=1e-10, rtol=0):
        raise ValueError("incomplete observation interval")
    samples = tc >= load_edge
    current = np.hypot(ids[samples], raw["iq"][1][samples]) * bases["current_peak_a"]
    high = int(np.argmax(current))
    return dict(
        load_multiplier=multiplier,
        load_nm=cfg["schedule"]["load_step_nm"],
        pre_speed_rpm=speed_before,
        min_speed_rpm=float(post_speed[low]),
        min_speed_time_s=float(post_t[low]),
        speed_dip_rpm=max(0.0, speed_before - post_speed[low]),
        final_speed_rpm=float(speed_rpm[-1]),
        final_offset_rpm=float(speed_rpm[-1] - speed_ref),
        peak_current_a=float(current[high]),
        peak_current_time_s=float(tc[samples][high]),
        final_torque_nm=float(raw["torque"][1][-1] * bases["torque_nm"]),
    )


def run(recipe_path, upstream, baseline_pilot_path, output_dir):
    recipe_path, upstream, baseline_pilot_path, output_dir = map(
        Path, (recipe_path, upstream, baseline_pilot_path, output_dir)
    )
    if output_dir.exists():
        raise FileExistsError(f"choose a new sweep output directory: {output_dir}")
    cfg = json.loads(recipe_path.read_bytes())
    pilot = json.loads(baseline_pilot_path.read_bytes())
    if (
        cfg["case_id"] != CASE_ID
        or pilot["case_id"] != CASE_ID
        or pilot["schema"] != "oeal.paper-figure-replay.v1"
        or cfg["upstream"] != pilot["sources"]["upstream"]
        or cfg["reference"]["sha256"] != pilot["sources"]["reference_sha256"]
        or cfg["paper"] != pilot["sources"]["paper"]
        or any(
            pilot["setup"][k] != cfg[k]
            for k in ("nominal", "motor", "J_kgm2", "dc_v", "controller", "schedule", "solver")
        )
    ):
        raise ValueError("sweep needs the matching nominal Fig. 13 replay")
    mt = load_upstream(upstream, cfg["upstream"])
    baseline = nominal_trajectories(baseline_pilot_path.parent, pilot)
    rows = []
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output_dir.parent) as scratch:
        work = Path(scratch) / "result"
        work.mkdir()
        for factor in LOAD_MULTIPLIERS:
            schedule = cfg["schedule"] | {"load_step_nm": cfg["schedule"]["load_step_nm"] * factor}
            case = cfg | {"schedule": schedule}
            if factor == 1:
                raw = baseline
            else:
                _, raw = simulate(mt, case)
                variant = work / f"load-{factor:g}x"
                variant.mkdir()
                write_native_csvs(variant, raw)
            rows.append(response(case, pilot["base"], raw, factor))
        with (work / "sweep.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        report = dict(
            schema="oeal.paper-load-sensitivity.v1",
            case_id=CASE_ID,
            kind="exploratory_simulation",
            rows=rows,
            load_step_s=cfg["schedule"]["load_step_s"],
            stop_s=cfg["solver"]["stop_s"],
            speed_reference_rpm=cfg["schedule"]["speed_step_pu"]
            * 60
            * cfg["nominal"]["f_nom"]
            / cfg["motor"]["n_p"],
            definition=(
                "Speed dip is the fall from actual speed at load application to the lowest "
                "subsequent model speed. Final offset equals actual minus commanded RPM. "
                "Current is sampled d-q vector magnitude."
            ),
            sources=dict(
                recipe_sha256=sha(recipe_path),
                upstream_sha256=cfg["upstream"]["source_sha256"],
                reference_sha256=cfg["reference"]["sha256"],
                baseline_sha256=sha(baseline_pilot_path),
                baseline_raw={
                    f: sha(baseline_pilot_path.parent / f) for f in ("plant.csv", "control.csv")
                },
            ),
        )
        (work / "sweep.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
        work.rename(output_dir)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("recipe", "upstream", "baseline", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.recipe, args.upstream, args.baseline, args.output)
