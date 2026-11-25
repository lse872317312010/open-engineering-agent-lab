"""Solve an editable three-wire SPMSM point and sample its native XFEMM field."""

import argparse
import csv
import hashlib
import json
import math
import subprocess
from pathlib import Path

from p7_live_field_loop import write_json
from p7_live_slotted import MODELS
from p7_slotted_reversal_report import read_point, solve_point

# SPMSM_001 has a 50 mm outer radius. Coordinates are in metres in the FEM file.
HALF_WIDTH_MM = 50
POINT_SCHEMA = "oeal.field-request.v1"
MAP_SCHEMA = "oeal.field-map.v1"


def parse_request(spec):
    if (not isinstance(spec, dict) or spec.get("schema") != POINT_SCHEMA
            or set(spec) != {"schema", "angle_deg", "current_abc_a", "grid"}
            or spec["grid"] not in MODELS):
        raise ValueError("expected a field request for a supported SPMSM_001 grid")
    angle, phases = spec["angle_deg"], spec["current_abc_a"]
    if (not isinstance(phases, list) or len(phases) != 3
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in (angle, *phases))
            or abs(sum(phases)) > 1e-10):
        raise ValueError("use a finite mechanical angle and three balanced phase currents")
    return angle, phases, spec["grid"]


def sample_field(solver, folder, out, point):
    # Keep the solve log intact. Sample the saved solution through the native postprocessor.
    script = out / "sample-field.lua"
    script.write_text(f'''open("trial.fem")
mi_loadsolution()
mo_smooth("off")
for y=-{HALF_WIDTH_MM},{HALF_WIDTH_MM} do
  for x=-{HALF_WIDTH_MM},{HALF_WIDTH_MM} do
    a,bx,by=mo_getpointvalues(x/1000,y/1000)
    if bx then write(format("B %d %d %.17g %.17g\\n",x,y,bx,by)) end
  end
end
mo_close()
''', encoding="ascii")
    proc = subprocess.run([solver, "--quiet", "--lua-script", script.resolve()],
                          cwd=folder, capture_output=True, text=True, timeout=60)
    (out / "sampling.log").write_text(proc.stdout + proc.stderr, encoding="utf-8")
    proc.check_returncode()
    size = 2 * HALF_WIDTH_MM + 1
    bx_flat, by_flat = [None] * size**2, [None] * size**2
    count = 0
    with (out / "field.csv").open("w", newline="", encoding="utf-8") as stream:
        table = csv.writer(stream)
        table.writerow(("x_mm", "y_mm", "bx_t", "by_t", "magnitude_t"))
        for line in proc.stdout.splitlines():
            if not line.startswith("B "):
                continue
            _, x_text, y_text, bx_text, by_text = line.split()
            x, y = int(x_text), int(y_text)
            bx, by = float(bx_text), float(by_text)
            if (not -HALF_WIDTH_MM <= x <= HALF_WIDTH_MM or not -HALF_WIDTH_MM <= y <= HALF_WIDTH_MM
                    or not math.isfinite(bx) or not math.isfinite(by)):
                raise ValueError("native postprocessor returned an invalid probe")
            i = (y + HALF_WIDTH_MM) * size + x + HALF_WIDTH_MM
            if bx_flat[i] is not None:
                raise ValueError("duplicate probe coordinates")
            bx_flat[i], by_flat[i] = bx, by
            table.writerow((x, y, bx, by, math.hypot(bx, by)))
            count += 1
    if not count:
        raise ValueError("no native field samples were returned")
    result = {"schema": MAP_SCHEMA, "motor": "SPMSM_001", "point": point,
              "origin_mm": -HALF_WIDTH_MM, "spacing_mm": 1, "size": size, "valid": count,
              "bx_t": bx_flat, "by_t": by_flat,
              "solution_sha256": hashlib.sha256((folder / "trial.ans").read_bytes()).hexdigest()}
    write_json(out / "field-map.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--xfemm", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    spec = json.loads(args.request.read_text())
    angle, current, grid = parse_request(spec)
    solver = args.xfemm.resolve(strict=True)
    out = args.output.resolve()
    solve_point(args.bundle, solver, out, angle, current, grid)
    digest = hashlib.sha256(solver.read_bytes()).hexdigest()
    point = read_point(out, grid, digest)
    write_json(out / "request.json", spec)
    from p7_drive_html import field_html

    field = sample_field(solver, out / "field", out, point)
    field_html(field, out / "field.html")
    print(out / "field-map.json")


if __name__ == "__main__":
    main()
