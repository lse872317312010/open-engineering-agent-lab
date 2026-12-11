"""Run a user-specified moving SPMSM_001 case against a pinned extracted replay kit."""

import argparse
import base64
import hashlib
import io
import json
import math
import os
import sys
import tempfile
from pathlib import Path

SCHEMA = "oeal.hu.motion-user.v1"
KIT_SUMS = "b123ce353949ca90f838b4b9cbf65aef51e515895a8fb299c8f88acd86421e8d"
MODES = ("hu_dual", "hu_tracking", "hu_return_edge", "hu_bias_return")
FIELDS = (
    "angle_deg",
    "initial_rad_s",
    "load_nm",
    "winding_c",
    "target_a",
    "deadtime_ns",
    "refinement",
    "controllers",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def validated(recipe):
    require(
        isinstance(recipe, dict) and set(recipe) == set(FIELDS),
        "unexpected or missing recipe field",
    )
    for key in FIELDS[:-1]:
        x = recipe[key]
        require(type(x) in (float, int) and math.isfinite(x), "expected a finite number in " + key)
    require(0 <= recipe["angle_deg"] <= 360, "mechanical angle must be in [0,360] degrees")
    require(0 <= recipe["winding_c"] <= 125, "winding initialization is outside the bridge model")
    require(0 < abs(recipe["target_a"]) <= 0.88, "pulse magnitude must be in (0,0.88] A")
    require(
        type(recipe["refinement"]) is int and recipe["refinement"] in (1, 2),
        "choose one or two integration steps per gate dwell",
    )
    require(
        type(recipe["deadtime_ns"]) is int and 0 <= recipe["deadtime_ns"] < 25000,
        "choose integer dead time in [0,25000) ns for the 25 us half-carrier",
    )
    modes = recipe["controllers"]
    require(
        isinstance(modes, list)
        and 0 < len(modes) <= len(MODES)
        and all(isinstance(m, str) and m in MODES for m in modes)
        and len(modes) == len(set(modes)),
        "choose distinct supported controllers",
    )
    return recipe


def load_kit(root):
    # Pin the source before importing it. Large waveform files are unnecessary for a custom run.
    sums = (root / "SHA256SUMS").read_bytes()
    require(checksum(sums) == KIT_SUMS, "this runner needs the published loaded-drive replay kit")
    for line in sums.decode().splitlines():
        digest, name = line.split("  ", 1)
        if name.endswith((".py", ".json", ".gz", ".zip")) and not name.startswith(
            ("expected/", "native/")
        ):
            require(
                checksum((root / name).read_bytes()) == digest,
                "kit source or plant differs: " + name,
            )
    sys.path.insert(0, str(root / "experiments/hu_motion"))


def execute(root, recipe, provided=None):
    import numpy as np
    from audit import MapCheck, Reference, audit_case
    from common import BIAS, CFG, SCENARIOS, filename
    from drive import prepare, simulate
    from run import calibrate
    from simulate import expose_table

    validated(recipe)
    hu = prepare(root)
    from p9_target_loop import DomainStop
    from replay import same_report

    ident = checksum(json.dumps(recipe, sort_keys=True, separators=(",", ":")).encode())
    name = "user_" + ident[:16]
    setup = {k: recipe[k] for k in FIELDS[:4]}
    require(
        abs(4 * setup["initial_rad_s"] * CFG["flux_wb"]) < CFG["bus_v"] / math.sqrt(3),
        "initial back EMF exceeds the nominal linear SVPWM limit",
    )
    freq = 4 * setup["initial_rad_s"] / (2 * math.pi)
    nominal, rate, _ = calibrate(hu, CFG, freq)
    _, h, emf = nominal.substep()
    require(
        abs(emf * 1j * nominal.w * CFG["flux_wb"] / h) < CFG["bus_v"] / math.sqrt(3),
        "initial holding voltage exceeds the nominal linear SVPWM limit",
    )
    if provided is not None:
        require(
            provided.get("evidence_level") == "model_simulated"
            and provided["schema"] == SCHEMA
            and provided["recipe_id"] == ident
            and provided["field_sha256"] == CFG["field_sha256"],
            "user result metadata differs",
        )
        require(
            [r["controller"] for r in provided["cases"]] == recipe["controllers"],
            "controller list differs",
        )
    # The frozen engine uses a process-local named scenario registry. This CLI runs one recipe.
    SCENARIOS[name] = setup
    records = []
    try:
        field = MapCheck(root / "plant.json.gz", CFG)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            table = folder / "plant.json"
            expose_table(root / "plant.json.gz", table, CFG)
            for index, mode in enumerate(recipe["controllers"]):
                case = (
                    name,
                    recipe["target_a"],
                    mode,
                    recipe["refinement"],
                    recipe["deadtime_ns"] * 1e-9,
                )
                original = provided["cases"][index] if provided is not None else None
                try:
                    if original is None or original["status"] == "domain_stop":
                        simulate(case, sources=root, table_path=table, output=folder)
                        raw = (folder / filename(case)).read_bytes()
                        require(original is None, "reported domain stop did not reproduce")
                    else:
                        require(original["status"] == "complete", "unsupported result status")
                        raw = base64.b64decode(original["npz_base64"], validate=True)
                        require(
                            checksum(raw) == original["sha256"], "raw waveform checksum differs"
                        )
                except DomainStop as stop:
                    item = dict(controller=mode, status="domain_stop", detail=stop.detail)
                    if original is not None:
                        same_report(item, original)
                    records.append(item)
                    continue
                with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
                    z = dict(archive)
                adaptive = mode == BIAS["candidate"]
                ref = Reference(CFG, freq, 1, "hu_return_edge" if adaptive else mode, rate)
                if adaptive:
                    ref.back_calculation = 0.0
                metrics = audit_case(z, case, field, ref)
                item = dict(
                    controller=mode,
                    status="complete",
                    metrics=metrics,
                    sha256=checksum(raw),
                    npz_base64=base64.b64encode(raw).decode(),
                )
                if original is not None:
                    same_report(metrics, original["metrics"])
                records.append(item)
    finally:
        del SCENARIOS[name]
    return dict(
        schema=SCHEMA,
        recipe_id=ident,
        recipe=recipe,
        field_sha256=CFG["field_sha256"],
        evidence_level="model_simulated",
        cases=records,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path, help="recipe JSON, or an existing result with --check")
    cli.add_argument("--kit", type=Path, default=Path("."), help="extracted registered replay kit")
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--output", type=Path)
    group.add_argument("--check", action="store_true")
    a = cli.parse_args()
    if a.output is not None and a.output.exists():
        cli.error("choose a new output file")
    root = a.kit.resolve()
    sys.path.insert(0, str(root))
    load_kit(root)
    data = json.loads(a.input.read_bytes())
    result = execute(root, data["recipe"] if a.check else data, data if a.check else None)
    if a.output is not None:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=a.output.parent) as tmp:
            path = Path(tmp) / "result.json"
            path.write_text(json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n")
            os.link(path, a.output)
    print(
        json.dumps(
            [
                {
                    "controller": r["controller"],
                    "status": r["status"],
                    "joint_pass": r.get("metrics", {}).get("joint_pass"),
                }
                for r in result["cases"]
            ]
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError) as error:
        raise SystemExit(str(error)) from error
