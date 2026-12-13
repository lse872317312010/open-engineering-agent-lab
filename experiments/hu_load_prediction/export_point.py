"""Export an inspected physical endpoint to the existing public-motor FEMM point tool."""

import argparse
import math
import tempfile
from pathlib import Path

from design import HERE, Cell, check, extract, points, read, request, verify
from review import inspect, load_trace

# isort: split
from common import write


def export(folder, case, arm, n, index, output, custom=None):
    manifest = read(folder / "manifest.json")
    check(manifest["local"] == custom, "case source mismatch")
    options = points() if custom is None else [request(custom)]
    selected = next((p for p in options if p.key == case), None)
    check(selected is not None, "unknown case")
    cell = Cell(selected, arm, n)
    path = folder / (cell.key + ".npz")
    check(path.name in manifest["files"], "missing or stopped case")
    verify(path, manifest["files"][path.name])
    z = load_trace(path)
    with tempfile.TemporaryDirectory() as tmp:
        kit = Path(tmp) / "field"
        extract(kit)
        inspect(z, cell, kit)
    check(0 <= index < len(z["edge_end_s"]), "requested endpoint out of range")
    req = dict(
        angle_deg=float(math.degrees(z["edge_theta_rad"][index]) % 360),
        id_a=float(z["edge_id_a"][index]),
        iq_a=float(z["edge_iq_a"][index]),
    )
    check(not output.exists() and not output.is_symlink(), "choose a new output")
    write(output, req)
    print(cell.key, index, "t_s", z["edge_end_s"][index], req)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, default=HERE / "evidence/raw")
    p.add_argument("case", help="input key, or local with --input")
    p.add_argument("index", type=int, help="zero-based integrated endpoint")
    p.add_argument("output", type=Path)
    p.add_argument("--input", type=Path)
    p.add_argument(
        "--arm", choices=("raw_on", "raw_off", "pred_on", "pred_off"), default="pred_off"
    )
    p.add_argument("--n", choices=(1, 2), type=int, default=2)
    a = p.parse_args()
    data = read(a.input) if a.input else None
    if a.input:
        request(data)
    export(a.folder, a.case, a.arm, a.n, a.index, a.output, data)
