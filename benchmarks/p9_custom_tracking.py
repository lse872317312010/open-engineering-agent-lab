"""Screen and simulate a user-selected start angle, direction, load and sensor/controller."""

import argparse
import json
import math
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
FIELDS = {
    "schema",
    "initial_angle_deg",
    "speed_direction",
    "load_magnitude_nm",
    "controller",
    "encoder",
    "dwell_substeps",
}


def recipe_from_bytes(raw):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Duplicate field in recipe")
        return obj

    r = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(r, dict) or set(r) != FIELDS or r["schema"] != "oeal.p9.tracking-case.v1":
        raise ValueError("Expected the tracking-case.v1 recipe exported by the workbench")
    for key in ("initial_angle_deg", "load_magnitude_nm"):
        if type(r[key]) not in (int, float) or not math.isfinite(r[key]):
            raise ValueError(f"{key} requires a finite number")
    if r["load_magnitude_nm"] < 0:
        raise ValueError("load_magnitude_nm must be nonnegative; speed_direction supplies its sign")
    if type(r["speed_direction"]) is not int or r["speed_direction"] not in (-1, 1):
        raise ValueError("speed_direction must be -1 or 1")
    if type(r["dwell_substeps"]) is not int or r["dwell_substeps"] not in (1, 2):
        raise ValueError("dwell_substeps must be 1 or 2")
    if r["controller"] not in ("encoder_map", "encoder_pi", "sensorless_guard"):
        raise ValueError("Unknown controller")
    allowed = ("none",) if r["controller"] == "sensorless_guard" else ("ideal", "digital14")
    if r["encoder"] not in allowed:
        raise ValueError(f"The selected controller accepts these encoder settings: {allowed}")
    return r


def run(recipe_path, table_path, upstream, output):
    from p9_target_loop import TABLE_SHA, prepare, sha
    from p9_target_verify import field_reader
    from p9_tracking_continuation import DigitalEncoder
    from p9_tracking_controller import TorqueMap
    from p9_tracking_experiment import run_case
    from p9_tracking_plan import PROTOCOL, case_screen, torque_curves

    raw = recipe_path.read_bytes()
    r = recipe_from_bytes(raw)
    if output.exists() or output.is_symlink():
        raise ValueError(f"Choose a new output directory: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".tracking-case-") as tmp:
        dest = Path(tmp) / "results"
        table, core, tuned = prepare(table_path, dest)
        c = dict(
            key="user",
            partition="custom",
            initial_deg=math.remainder(r["initial_angle_deg"], 360.0),
            direction=r["speed_direction"],
            load_magnitude_nm=r["load_magnitude_nm"],
        )
        model_zero, field = field_reader(table_path)
        curves, _ = torque_curves(field)
        screen = case_screen(c, field, model_zero, curves, TABLE_SHA, dest)
        commissioned = TorqueMap.from_file(table_path) if r["controller"] == "encoder_map" else None
        sensor = DigitalEncoder() if r["encoder"] == "digital14" else None
        rows, record = run_case(
            table,
            core,
            tuned,
            upstream,
            c,
            r["controller"],
            r["dwell_substeps"],
            dest,
            commissioned=commissioned,
            encoder_adapter=sensor,
        )
        signals = {
            k: [row[k] for row in rows]
            for k in ("t_s", "speed_ref_rad_s", "speed_rad_s", "bus_v", "iq_a")
        }
        signals["peak_phase_a"] = [
            max(abs(row[k]) for k in ("i_a_a", "i_b_a", "i_c_a")) for row in rows
        ]
        view = dict(
            schema="oeal.p9.tracking-case-result.v1",
            recipe=r,
            case_screen=screen,
            tracking=record["tracking"],
            status=record["status"],
            stop_ms=record["stop_ms"],
            signals=signals,
            peak_phase_a=record["bridge_summary"]["edge_peak_a"],
            max_bus_v=record["bridge_summary"]["max_bus_v"],
        )
        (dest / "recipe.json").write_bytes(raw)
        (dest / "report.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
        (dest / "workbench.json").write_text(
            json.dumps(view, separators=(",", ":"), allow_nan=False) + "\n"
        )
        manifest = dict(
            schema="oeal.p9.custom-tracking-provenance.v1",
            field_table_sha256=TABLE_SHA,
            protocol_sha256=sha(PROTOCOL),
            kit_manifest_sha256=sha(KIT / "SHA256SUMS") if (KIT / "SHA256SUMS").is_file() else None,
            files_sha256={
                p.relative_to(dest).as_posix(): sha(p)
                for p in sorted(dest.rglob("*"))
                if p.is_file()
            },
        )
        (dest / "run.json").write_text(json.dumps(manifest, indent=2) + "\n")
        dest.rename(output)
    return view


if __name__ == "__main__":
    sys.path.insert(0, str(KIT / "src"))
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("recipe", type=Path)
    cli.add_argument("--table", type=Path, default=KIT / "inputs/cycle-plant.json")
    cli.add_argument("--upstream", type=Path, default=KIT / "upstream")
    cli.add_argument("--output", type=Path, required=True)
    a = cli.parse_args()
    try:
        result = run(a.recipe, a.table, a.upstream, a.output)
    except (OSError, ValueError, OverflowError) as e:
        cli.error(str(e))
    print(f"{result['status']} at {result['stop_ms']:.2f} ms. Import {a.output / 'workbench.json'}")
