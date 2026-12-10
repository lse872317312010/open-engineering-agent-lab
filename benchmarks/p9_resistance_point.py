"""Run a user-selected magnetostatic operating point on the verified public xFEMM geometry."""

import argparse
import json
import math
import tempfile
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from p7_cycle_plant import CyclePlant
from p7_live_slotted import MODEL_FILE, MODELS, SlottedXFEMM
from p9_target_loop import MODEL_ZERO, TABLE_SHA, P, sha
from p9_tracking_field_witness import EVIDENCE, EVIDENCE_SHA, GRID, parse_native

from oeal.transforms import clarke, inverse_clarke, inverse_park


def run(recipe, solver, table, output):
    request = json.loads(recipe.read_bytes())
    limits = {"angle_deg": (0.0, 360.0), "id_a": (-0.6, 0.6), "iq_a": (-1.5, 1.5)}
    if (
        not isinstance(request, dict)
        or set(request) != set(limits)
        or any(
            type(request[k]) not in (int, float)
            or not math.isfinite(request[k])
            or not lo <= request[k] <= hi
            for k, (lo, hi) in limits.items()
        )
    ):
        raise ValueError("angle must be 0–360 deg, id ±0.6 A and iq ±1.5 A")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    if sha(table) != TABLE_SHA or sha(EVIDENCE) != EVIDENCE_SHA:
        raise ValueError("unregistered field geometry or map")
    theta = math.radians(request["angle_deg"])
    ab = inverse_park(request["id_a"], request["iq_a"], MODEL_ZERO + P * theta)
    phases = inverse_clarke(*ab)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        temp = Path(tmp)
        model = Path(GRID) / MODEL_FILE
        (temp / model).parent.mkdir(parents=True)
        with ZipFile(EVIDENCE) as z:
            (temp / model).write_bytes(z.read(model.as_posix()))
        dest = temp / "point"
        driver = SlottedXFEMM(solver.resolve(), dest, temp, GRID)
        point = driver.solve(phases, theta)
        native_flux, torque, nodes, elements = parse_native(
            (dest / "query.lua").read_text(), (dest / "last-solver.log").read_text(), theta, phases
        )
        mapped = CyclePlant(table, MODEL_ZERO).sample(ab, theta)
        diff = clarke(*(native_flux - mapped.flux_abc_wb))[:2]
        values = dict(
            schema="oeal.p9.user-field.v1",
            request=request,
            phase_currents_a=list(phases),
            native_flux_abc_wb=native_flux.tolist(),
            native_torque_nm=torque,
            table_torque_nm=mapped.torque_nm,
            native_gap_radial_tangential_t=point.gap_b_t.tolist(),
            table_flux_abc_wb=mapped.flux_abc_wb.tolist(),
            flux_vector_difference_wb=float(np.linalg.norm(diff)),
            nodes=nodes,
            elements=elements,
            stack_m=0.05,
            model_sha256=MODELS[GRID],
            solver_sha256=sha(solver),
            table_sha256=TABLE_SHA,
            solution_sha256=sha(dest / "trial.ans"),
        )
        (dest / "field-point.json").write_text(json.dumps(values, indent=2, allow_nan=False) + "\n")
        dest.rename(output)
    return values


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("recipe", "solver", "table", "output"):
        cli.add_argument("--" + name, type=Path, required=True)
    a = cli.parse_args()
    run(a.recipe, a.solver, a.table, a.output)
