"""Run or check a workbench-selected field point using the extracted public motor kit."""

import argparse
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("request", type=Path)
    cli.add_argument("--kit", type=Path, default=Path.cwd(), help="extracted public motor kit")
    operation = cli.add_mutually_exclusive_group(required=True)
    operation.add_argument("--solver", type=Path, help="path to the native femmcli executable")
    operation.add_argument(
        "--check", action="store_true", help="audit an existing result directory"
    )
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    kit = args.kit.resolve()
    sys.path.insert(0, str(kit / "benchmarks/hu_field"))
    from simulate import CONTEXT, check, expose_table, read, sha, use_field

    use_field(kit / "p9-source", read(CONTEXT))
    from p9_resistance_point import GRID, MODEL_ZERO, MODELS, TABLE_SHA, P, parse_native, run

    from oeal.transforms import clarke, inverse_clarke, inverse_park

    req = read(args.request)
    limits = {"angle_deg": (0, 360), "id_a": (-0.6, 0.6), "iq_a": (-1.5, 1.5)}
    check(
        isinstance(req, dict)
        and set(req) == set(limits)
        and all(
            type(req[k]) in (int, float) and math.isfinite(req[k]) and a <= req[k] <= b
            for k, (a, b) in limits.items()
        ),
        "invalid public motor request",
    )
    folder = args.output
    from p7_cycle_plant import CyclePlant

    theta = math.radians(req["angle_deg"])
    ab = inverse_park(req["id_a"], req["iq_a"], MODEL_ZERO + P * theta)
    with tempfile.TemporaryDirectory() as tmp:
        table = Path(tmp) / "plant.json"
        expose_table(kit / "plant.json.gz", table, read(CONTEXT))
        if args.solver:
            run(args.request, args.solver.resolve(), table, folder)
        mapped = CyclePlant(table, MODEL_ZERO).sample(ab, theta)
    values = read(folder / "field-point.json")
    check(
        values["schema"] == "oeal.p9.user-field.v1"
        and values["request"] == req
        and values["solution_sha256"] == sha(folder / "trial.ans")
        and values["table_sha256"] == TABLE_SHA
        and values["model_sha256"] == MODELS[GRID],
        "native result does not match request or source",
    )
    phases = inverse_clarke(*ab)
    check(
        np.allclose(mapped.flux_abc_wb, values["table_flux_abc_wb"], rtol=0, atol=1e-12)
        and np.allclose(phases, values["phase_currents_a"], rtol=0, atol=1e-12)
        and abs(mapped.torque_nm - values["table_torque_nm"]) < 1e-12,
        "field map result differs",
    )
    flux, torque, nodes, elements = parse_native(
        (folder / "query.lua").read_text(), (folder / "last-solver.log").read_text(), theta, phases
    )
    if args.solver:
        check(values["solver_sha256"] == sha(args.solver), "reported solver hash differs")
    delta = float(np.linalg.norm(clarke(*(flux - np.array(values["table_flux_abc_wb"])))[:2]))
    check(
        np.allclose(flux, values["native_flux_abc_wb"], rtol=0, atol=1e-12)
        and abs(torque - values["native_torque_nm"]) < 1e-12
        and (nodes, elements) == (values["nodes"], values["elements"])
        and abs(delta - values["flux_vector_difference_wb"]) < 1e-12,
        "native field log mismatch",
    )
    print(
        json.dumps(
            {
                "native_torque_nm": torque,
                "flux_difference_wb": delta,
                "result": str(folder / "field-point.json"),
                "solution": str(folder / "trial.ans"),
            }
        )
    )


if __name__ == "__main__":
    main()
