"""Run one user-configured SPMSM field, PWM, DC-link and thermal experiment."""

import argparse
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
SCHEMA = "oeal.p9.user-drive-case.v1"
FIELDS = {
    "schema",
    "initial_angle_deg",
    "speed_direction",
    "signed_load_nm",
    "winding_initial_c",
    "controller",
    "dwell_substeps",
}


def parse_recipe(raw):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Duplicate field in experiment recipe")
        return obj

    recipe = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(recipe, dict) or set(recipe) != FIELDS or recipe.get("schema") != SCHEMA:
        raise ValueError(
            f"Expected {SCHEMA} with exactly these fields: {', '.join(sorted(FIELDS))}"
        )
    if recipe["controller"] not in ("target_gain", "alignment_guard"):
        raise ValueError("Select controller target_gain or alignment_guard")
    for field, allowed in (("speed_direction", (-1, 1)), ("dwell_substeps", (1, 2))):
        if type(recipe[field]) is not int or recipe[field] not in allowed:
            raise ValueError(f"{field} must be one of {allowed}")
    for field in ("initial_angle_deg", "signed_load_nm", "winding_initial_c"):
        if type(recipe[field]) not in (float, int) or not math.isfinite(recipe[field]):
            raise ValueError(f"{field} requires a finite number")
    if not 0 <= recipe["winding_initial_c"] <= 125:
        raise ValueError("winding_initial_c must be within the modeled range of 0 to 125 °C")
    return recipe


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(recipe_path, output, upstream, table_path):
    from p9_startup_multiphysics import coupled_run
    from p9_target_loop import prepare

    raw = recipe_path.read_bytes()
    recipe = parse_recipe(raw)
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Choose a new result directory: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".p9-custom-", dir=output.parent) as temp:
        result = Path(temp) / "result"
        table, core, tuned = prepare(table_path, result)
        angle = math.remainder(recipe["initial_angle_deg"], 360)
        case = ("user", angle, recipe["signed_load_nm"], recipe["speed_direction"])
        rows, rec = coupled_run(
            table,
            core,
            tuned,
            upstream,
            case,
            recipe["controller"],
            "user",
            recipe["winding_initial_c"],
            recipe["dwell_substeps"],
            result,
        )
        summary = rec["bridge_summary"]
        signals = {
            key: [row[key] for row in rows] for key in ("t_s", "speed_rad_s", "bus_v", "winding_c")
        }
        signals["peak_phase_a"] = [
            max(abs(row[key]) for key in ("i_a_a", "i_b_a", "i_c_a")) for row in rows
        ]
        view = {
            "schema": "oeal.p9.user-drive-result.v1",
            "recipe": recipe,
            "status": rec["status"],
            "stop_ms": rec["stop_ms"],
            "sampled_peak_a": rec["metrics"]["peak_phase_a"],
            "edge_peak_a": summary["edge_peak_a"],
            "min_bus_v": summary["min_bus_v"],
            "max_bus_v": summary["max_bus_v"],
            "end_speed_rad_s": rows[-1]["speed_rad_s"],
            "tracking": rec["tracking"],
            "signals": signals,
        }
        (result / "recipe.json").write_bytes(raw)
        for file, data in (("workbench.json", view), ("report.json", rec)):
            (result / file).write_text(json.dumps(data, allow_nan=False) + "\n", encoding="utf-8")
        cfg = rec["controller_config"]
        manifest = {
            "schema": "oeal.p9.custom-drive-provenance.v1",
            "paper_doi": "10.1109/ECCE50734.2022.9947858",
            "field_table_sha256": digest(table_path),
            "recipe_sha256": digest(result / "recipe.json"),
            "effective_initial_angle_deg": angle,
            "upstream_commit": cfg["upstream_commit"],
            "upstream_python_tree_sha256": cfg["source_tree_sha256"],
            "kit_manifest_sha256": digest(KIT / "SHA256SUMS")
            if (KIT / "SHA256SUMS").is_file()
            else None,
            "run_files": {
                p.relative_to(result).as_posix(): digest(p)
                for p in sorted(result.rglob("*"))
                if p.is_file()
            },
        }
        (result / "run.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        result.rename(output)
    return view


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--table", type=Path, default=KIT / "inputs/cycle-plant.json")
    parser.add_argument("--upstream", type=Path, default=KIT / "upstream")
    args = parser.parse_args()
    try:
        result = run(args.recipe, args.output, args.upstream, args.table)
    except (OSError, ValueError, OverflowError) as exc:
        parser.error(str(exc))
    print(
        f"{result['status']} at {result['stop_ms']:.3f} ms. Import {args.output / 'workbench.json'}"
    )


if __name__ == "__main__":
    sys.path.insert(0, str(KIT / "src"))
    main()
