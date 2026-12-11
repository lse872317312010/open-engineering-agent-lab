"""Solve or audit the native xFEMM witness selected from the registered trajectory."""

import argparse
import json
import math
import tempfile
from pathlib import Path

import numpy as np
from simulate import CONTEXT, check, expose_table, read, sha, use_field, write


def selected(directory):
    name = "deg52.3_hu_return_edge_+0.80A_n2.npz"
    check(
        sha(directory / name) == read(directory / "manifest.json")["files"][name],
        "wrong native witness trajectory",
    )
    with np.load(directory / name, allow_pickle=False) as z:
        index = int(np.argmax(np.hypot(z["field_id_a"], z["field_iq_a"])))
        recipe = dict(
            angle_deg=52.3, id_a=float(z["field_id_a"][index]), iq_a=float(z["field_iq_a"][index])
        )
        return name, index, float(z["field_t_s"][index]), recipe, float(z["torque_nm"][index])


def inspect(directory, folder, select=selected):
    from p9_resistance_point import GRID, MODEL_ZERO, MODELS, P, parse_native

    from oeal.transforms import clarke, inverse_clarke, inverse_park

    name, index, t, recipe, torque = select(directory)
    actual = read(folder / "field-point.json")
    check(actual["request"] == recipe, "solver did not use the trajectory-selected currents")
    check(
        actual["solution_sha256"] == sha(folder / "trial.ans")
        and actual["model_sha256"] == MODELS[GRID]
        and actual["table_sha256"] == read(CONTEXT)["table_sha256"],
        "field provenance mismatch",
    )
    theta = math.radians(recipe["angle_deg"])
    phases = inverse_clarke(*inverse_park(recipe["id_a"], recipe["iq_a"], MODEL_ZERO + P * theta))
    flux, native, nodes, elements = parse_native(
        (folder / "query.lua").read_text(), (folder / "last-solver.log").read_text(), theta, phases
    )
    difference = np.linalg.norm(clarke(*(flux - np.array(actual["table_flux_abc_wb"])))[:2])
    check(
        abs(difference - actual["flux_vector_difference_wb"]) < 1e-12
        and np.allclose(flux, actual["native_flux_abc_wb"], rtol=0, atol=1e-12)
        and abs(native - actual["native_torque_nm"]) < 1e-12
        and abs(torque - actual["table_torque_nm"]) < 1e-10
        and (nodes, elements) == (actual["nodes"], actual["elements"]),
        "raw native witness disagrees",
    )
    return dict(
        trace=name,
        substep=index,
        t_s=t,
        request=recipe,
        native_torque_nm=native,
        table_torque_nm=torque,
        torque_difference_nm=native - torque,
        flux_difference_wb=float(difference),
        nodes=nodes,
        elements=elements,
        solution_sha256=actual["solution_sha256"],
        solver_sha256=actual["solver_sha256"],
    )


def capture(directory, source, p9, folder, solver):
    use_field(p9.resolve(), read(CONTEXT))
    if solver:
        from p9_resistance_point import run

        _, _, _, recipe, _ = selected(directory)
        with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
            point, table = Path(tmp) / "point.json", Path(tmp) / "plant.json"
            write(point, recipe)
            expose_table(source, table, read(CONTEXT))
            run(point, solver, table, folder)
    return inspect(directory, folder)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for flag in ("results", "table", "p9", "folder"):
        cli.add_argument("--" + flag, type=Path, required=True)
    cli.add_argument(
        "--solver", type=Path, help="Solve a fresh witness; omit to check the published files"
    )
    cli.add_argument("--report", type=Path)
    a = cli.parse_args()
    result = capture(a.results, a.table, a.p9, a.folder, a.solver)
    if a.report:
        write(a.report, result)
    print(json.dumps(result, allow_nan=False))
