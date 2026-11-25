"""Solve the open slotless PMSM with an external XFEMM CLI at supplied states."""

import argparse
import json
import math
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from p7_slotless_model import PHASES, build_motor


class LuaProgram:
    """Generate numeric Lua commands from the shared trusted geometry."""

    def __init__(self):
        self.lines = []
        self.smart_mesh = True

    def mi_smartmesh(self, enabled):
        # The CLI has no Lua binding for this setting. Write its documented
        # FEM file property after exporting the shared geometry.
        self.smart_mesh = bool(enabled)

    def __getattr__(self, name):
        if name != "newdocument" and not name.startswith("mi_"):
            raise AttributeError(name)

        def call(*values):
            arguments = ",".join(json.dumps(value) if isinstance(value, str) else repr(float(value))
                                 for value in values)
            self.lines.append(f"{name}({arguments})")

        return call


@dataclass(frozen=True)
class FieldSample:
    current_abc_a: np.ndarray
    flux_abc_wb: np.ndarray
    torque_nm: float
    gap_b_t: np.ndarray
    nodes: int
    elements: int


class LiveXFEMM:
    solver_timeout_s = 30

    def __init__(self, executable, folder, mesh_mm=1.0, *, template=None):
        if not math.isfinite(mesh_mm) or mesh_mm <= 0:
            raise ValueError("mesh size must be finite and strictly positive")
        self.executable = Path(executable).resolve(strict=True)
        self.folder = Path(folder).resolve()
        self.folder.mkdir(parents=True)
        self.mesh_mm = mesh_mm
        self.attempts = 0
        if template is not None:
            shutil.copyfile(template, self.folder / "motor.fem")
            return
        program = LuaProgram()
        build_motor(program, mesh_mm, mesh_mm / 4, 2 * mesh_mm)
        program.mi_saveas("motor.fem")
        self.run("geometry.lua", "\n".join(program.lines))
        model = self.folder / "motor.fem"
        if not model.is_file():
            raise RuntimeError("XFEMM did not write the open motor geometry")
        lines = model.read_text(encoding="ascii").splitlines()
        lines = [line for line in lines if not re.match(r"\[dosmartmesh\]", line, re.I)]
        lines.insert(1, f"[DoSmartMesh] = {int(program.smart_mesh)}")
        model.write_text("\n".join(lines) + "\n", encoding="ascii")

    def run(self, name, script):
        path = self.folder / name
        path.write_text(script + "\n", encoding="ascii")
        result = subprocess.run([str(self.executable), "--quiet", "--lua-script", name],
                                cwd=self.folder, capture_output=True, text=True,
                                timeout=self.solver_timeout_s)
        (self.folder / "last-solver.log").write_text(result.stdout + result.stderr,
                                                     encoding="utf-8")
        if result.returncode:
            log = self.folder / "last-solver.log"
            raise RuntimeError(f"XFEMM exit {result.returncode}; see {log}")
        return result.stdout

    def solve(self, current_abc, theta_rad, *, mesh=False):
        current_abc = np.asarray(current_abc, dtype=float)
        if (current_abc.shape != (3,) or not np.isfinite(current_abc).all()
                or not math.isfinite(theta_rad)):
            raise ValueError("field solve requires three finite phase currents and a finite angle")
        self.attempts += 1
        (self.folder / "trial.ans").unlink(missing_ok=True)
        phase_commands = "\n".join(f'mi_modifycircprop("{phase}",1,{value:.17g})'
                                   for phase, value in zip(PHASES, current_abc, strict=True))
        circuit_commands = "\n".join(
            f'i{p},v{p},l{p}=mo_getcircuitproperties("{p}")' for p in PHASES)
        script = f'''open("motor.fem")
mi_selectlabel(0,0)
mi_setblockprop("pm",0,{self.mesh_mm:.17g},"",{math.degrees(theta_rad):.17g},1,0)
mi_clearselected()
{phase_commands}
mi_saveas("trial.fem")
mi_analyze(1)
mi_loadsolution()
mo_groupselectblock(1)
tau=mo_blockintegral(22)
mo_clearblock()
{circuit_commands}
az,bx,by=mo_getpointvalues(21,0)
write(format("OEAL %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %d %d\\n",
             iA,iB,iC,lA,lB,lC,tau,bx,by,mo_numnodes(),mo_numelements()))
'''
        if mesh:
            script += '''f=openfile("nodes.csv","w")
for k=1,mo_numnodes() do
    x,y=mo_getnode(k)
    write(f,format("%.17g,%.17g\\n",x,y))
end
closefile(f)
f=openfile("triangles.csv","w")
for k=1,mo_numelements() do
    a,b,c,x,y,area,g=mo_getelement(k)
    write(f,format("%d,%d,%d,%d\\n",a,b,c,g))
end
closefile(f)
'''
        result = self.run("query.lua", script + "mo_close()")
        lines = [line.removeprefix("OEAL ") for line in result.splitlines()
                 if line.startswith("OEAL ")]
        values = np.fromstring(lines[0], sep=" ") if len(lines) == 1 else np.empty(0)
        if (values.shape != (11,) or not np.isfinite(values).all()
                or not (self.folder / "trial.ans").is_file()
                or not np.allclose(values[:3], current_abc, atol=1e-12, rtol=0)):
            raise RuntimeError(f"invalid XFEMM result; see {self.folder / 'last-solver.log'}")
        return FieldSample(values[:3], values[3:6], float(values[6]), values[7:9],
                           int(values[9]), int(values[10]))

    def save_field(self, destination):
        """Save the most recent converged external solve for independent inspection."""
        destination.mkdir(parents=True)
        for name in ("trial.fem", "trial.ans", "query.lua", "last-solver.log"):
            shutil.copyfile(self.folder / name, destination / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xfemm", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="new field run directory")
    parser.add_argument("--current-abc", type=float, nargs=3, default=(0., 0., 0.))
    parser.add_argument("--angle-deg", type=float, default=0.)
    parser.add_argument("--mesh-mm", type=float, default=1.)
    args = parser.parse_args()
    solver = LiveXFEMM(args.xfemm, args.output, args.mesh_mm)
    sample = solver.solve(args.current_abc, math.radians(args.angle_deg), mesh=True)
    result = {
        "angle_deg": args.angle_deg, "mesh_mm": args.mesh_mm,
        "current_abc_a": sample.current_abc_a.tolist(),
        "flux_abc_wb": sample.flux_abc_wb.tolist(), "torque_nm": sample.torque_nm,
        "gap_b_t": sample.gap_b_t.tolist(), "nodes": sample.nodes, "elements": sample.elements,
    }
    metadata = json.dumps(result, allow_nan=False, indent=2)
    (args.output / "field.json").write_text(metadata + "\n", encoding="utf-8")
    print(metadata)


if __name__ == "__main__":
    main()
