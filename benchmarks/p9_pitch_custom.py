"""Run one user-selected pitch or precision case and export its full-resolution waveforms."""

import argparse
import json
import os
import tempfile
from pathlib import Path

import numpy as np
from p9_pitch_drive import CONFIG
from p9_pitch_experiment import single
from p9_target_loop import TABLE_SHA, sha

METHODS = {
    "pitch": (*CONFIG["crossing_policies"], "swing14"),
    "precision": (*CONFIG["sensor_variants"], *CONFIG["stress_variants"]),
}
CHANNELS = (
    "t_s",
    "theta_rad",
    "speed_rad_s",
    "speed_ref_rad_s",
    "encoder_speed_rad_s",
    "iq_reference_a",
    "id_a",
    "iq_a",
    "torque_nm",
    "load_nm",
    "i_a_a",
    "i_b_a",
    "i_c_a",
    "bus_v",
    "winding_c",
    "case_c",
    "flux_alpha_wb",
    "flux_beta_wb",
    "requested_duty_a",
    "applied_duty_a",
    "copper_power_w",
    "drive_mode",
)


def validate(recipe):
    keys = {"schema", "angle_deg", "direction", "load_nm", "method", "group", "substeps"}
    if (
        not isinstance(recipe, dict)
        or set(recipe) != keys
        or recipe["schema"] != "oeal.p9.pitch-case.v1"
        or not isinstance(recipe["group"], str)
        or recipe["group"] not in METHODS
        or recipe["method"] not in METHODS[recipe["group"]]
    ):
        raise ValueError("expected a pitch or precision case with a supported feedback policy")
    for key, lo, hi in (("angle_deg", 0, 90), ("load_nm", 0, 0.1)):
        if type(recipe[key]) not in (int, float) or not lo <= recipe[key] <= hi:
            raise ValueError(f"{key} must be between {lo} and {hi}")
    for key, allowed in (("direction", (-1, 1)), ("substeps", (1, 2))):
        if type(recipe[key]) is not int or recipe[key] not in allowed:
            raise ValueError(f"unsupported {key}")
    return recipe


def run(table, upstream, recipe_path, output):
    recipe = validate(json.loads(recipe_path.read_bytes()))
    if output.exists() or output.is_symlink() or sha(table) != TABLE_SHA:
        raise ValueError("use a new output directory and the registered motor table")
    case = dict(
        key="custom",
        partition="custom",
        initial_deg=recipe["angle_deg"],
        direction=recipe["direction"],
        load_magnitude_nm=recipe["load_nm"],
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        dest = Path(scratch) / "result"
        score = single(
            (table, upstream, dest, recipe["group"], case, recipe["method"], recipe["substeps"])
        )
        with np.load(dest / score["key"] / "signals.npz") as data:
            channels = {
                k: [float(v) if np.isfinite(v) else None for v in data[k]]
                for k in CHANNELS
                if k in data
            }
        result = dict(
            schema="oeal.p9.pitch-result.v1",
            field_sha256=TABLE_SHA,
            recipe=recipe,
            score=score,
            channels=channels,
        )
        (dest / "workbench.json").write_text(
            json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n"
        )
        os.rename(dest, output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("table", "upstream", "recipe", "output"):
        cli.add_argument("--" + k, required=True, type=Path)
    a = cli.parse_args()
    run(a.table, a.upstream, a.recipe, a.output)
