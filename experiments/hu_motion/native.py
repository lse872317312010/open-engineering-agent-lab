"""Resolve the registered moving-trajectory sample using the native public FE geometry."""

import argparse
import math
import tempfile
from pathlib import Path

import numpy as np
from common import CFG, check, filename, read, sha, write
from field_witness import inspect
from simulate import expose_table, use_field


def selected(directory):
    name = filename(("reverse", 0.8, "hu_return_edge", 2, CFG["deadtime_s"]))
    check(
        sha(directory / name) == read(directory / "manifest.json")["files"][name], "trace changed"
    )
    with np.load(directory / name, allow_pickle=False) as z:
        i = int(np.argmax(np.hypot(z["edge_id_a"], z["edge_iq_a"])))
        request = dict(
            angle_deg=math.degrees(z["edge_theta_rad"][i]),
            id_a=float(z["edge_id_a"][i]),
            iq_a=float(z["edge_iq_a"][i]),
        )
        return name, i, float(z["edge_end_s"][i]), request, float(z["edge_torque_nm"][i])


def witness(directory, sources, folder, solver=None):
    use_field(sources / "p9-source", CFG)
    if solver:
        from p9_resistance_point import run

        with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
            p, t = Path(tmp) / "request.json", Path(tmp) / "plant.json"
            write(p, selected(directory)[3])
            expose_table(sources / "plant.json.gz", t, CFG)
            run(p, solver, t, folder)
    result = inspect(directory, folder, select=selected)
    from oeal.transforms import clarke

    with np.load(directory / result["trace"], allow_pickle=False) as z:
        i = result["substep"]
        flux = complex(z["edge_flux_alpha_wb"][i], z["edge_flux_beta_wb"][i])
    point = read(folder / "field-point.json")
    check(
        abs(complex(*clarke(*point["table_flux_abc_wb"])[:2]) - flux) < 2e-10,
        "witness must use the flux at the actual moving endpoint",
    )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path)
    for name in ("sources", "folder", "solver"):
        p.add_argument("--" + name, type=Path, required=name != "solver")
    a = p.parse_args()
    write(a.results / "native.json", witness(a.results, a.sources.resolve(), a.folder, a.solver))
