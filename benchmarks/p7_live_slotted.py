"""Reuse the exact PYLEECAN SPMSM_001 native FEMM models and the moving air-gap element."""

import hashlib
import json
import math
from pathlib import Path

import numpy as np
from p7_live_xfemm import FieldSample, LiveXFEMM

MODEL_FILE = "Femm/SPMSM_001_model.fem"
REFERENCE_SHA = "b1414b2934de67b7d6d39efcc6b384571d4de0ecd844076f9a89954234ea0b0f"
ORIGIN_DEG = 22.5
DEPTH_M = .05
POLE_PAIRS = 4
# The pinned XFEMM writes AGE ri/ro in cm, then uses that radius in dA/dr.
AGE_FIELD_SCALE = 100.
MODELS = {
    "grid1-open": "f343ef7c3f881555c29aa7216d50711685e69dafb5ef5a57d150328f57633d29",
    "grid0-open": "7cd5ec4d0306fe3781cfa0bcf10382ad3afcc931134f1b2dddcf1b3118cf8a05",
}
NATIVE_GRIDS = {
    **MODELS,
    "grid2-open": "fc1d6ecd52820dc7d00f53af2505590ebfd5a8a0af773f8f1d97affbf284eb2f",
}
ROTOR_GROUPS = (20, 21, 22, 23, 24, 25, 26, 27, 28, 220, 221, 222, 223, 224, 225, 226, 227)


def checked(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"unexpected native PYLEECAN evidence bytes in {path}")
    return path


def cross_check(bundle, solved):
    path = checked(Path(bundle) / "grid0-open/result.json", REFERENCE_SHA)
    original = json.loads(path.read_text(encoding="utf-8"))
    flux = np.asarray(original["flux_wb"])
    flux_error = float(np.linalg.norm(solved.flux_abc_wb - flux) / np.linalg.norm(flux))
    torque_error = abs(solved.torque_nm - original["torque_nm"])
    gap_error = float(np.max(np.abs(solved.gap_b_t - original["field"][0])))
    result = {"flux_relative_difference": flux_error, "torque_absolute_difference_nm": torque_error,
              "gap_b_max_difference_t": gap_error}
    if flux_error > .002 or torque_error > .005 or gap_error > .005:
        raise RuntimeError(f"same native model at zero current differs from FEMM: {result}")
    return result


class SlottedXFEMM(LiveXFEMM):
    def __init__(self, executable, folder, bundle, grid):
        template = checked(Path(bundle) / grid / MODEL_FILE, NATIVE_GRIDS[grid])
        if grid in ("grid1-open", "grid2-open"):
            self.solver_timeout_s = 180
        super().__init__(executable, folder, template=template)

    def solve(self, current_abc, theta_rad):
        current = np.asarray(current_abc, dtype=float)
        if (current.shape != (3,) or not np.isfinite(current).all()
                or not math.isfinite(theta_rad)):
            raise ValueError("field solve requires finite phase currents and angle")
        self.attempts += 1
        (self.folder / "trial.ans").unlink(missing_ok=True)
        phase_commands = "\n".join(f'mi_modifycircprop("Circs{i}",1,{v:.17g})'
                                   for i, v in enumerate(current))
        rotor = "\n".join(f"mo_groupselectblock({group})" for group in ROTOR_GROUPS)
        angle = ORIGIN_DEG + math.degrees(theta_rad)
        script = f'''open("motor.fem")
mi_modifyboundprop("bc_ag2",10,{angle:.17g})
{phase_commands}
mi_saveas("trial.fem")
mi_analyze(1)
mi_loadsolution()
iA,vA,lA=mo_getcircuitproperties("Circs0")
iB,vB,lB=mo_getcircuitproperties("Circs1")
iC,vC,lC=mo_getcircuitproperties("Circs2")
{rotor}
torque=mo_blockintegral(22)
mo_clearblock()
nh=mo_getgapharmonics("bc_ag2")
assert(nh>0)
br,bt=0,0
for n=0,nh do
    ac,as,brc,brs,btc,bts=mo_getgapharmonics("bc_ag2",n)
    br=br+brc
    bt=bt+btc
end
typ,freq,depth,units=mo_getprobleminfo()
write(format("OEAL %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %d %d %.17g\\n",
             iA,iB,iC,lA,lB,lC,torque,br,bt,mo_numnodes(),mo_numelements(),depth))
mo_close()
'''
        output = self.run("query.lua", script)
        lines = [line.removeprefix("OEAL ") for line in output.splitlines()
                 if line.startswith("OEAL ")]
        values = np.fromstring(lines[0], sep=" ") if len(lines) == 1 else np.empty(0)
        if (values.shape != (12,) or not np.isfinite(values).all() or values[-1] != 1.
                or not (self.folder / "trial.ans").is_file()
                or not np.allclose(values[:3], current, atol=1e-12, rtol=0)):
            raise RuntimeError(f"invalid native slotted result; see {self.folder}")
        return FieldSample(values[:3], DEPTH_M * values[3:6], DEPTH_M * float(values[6]),
                           AGE_FIELD_SCALE * values[7:9], int(values[9]), int(values[10]))

    def stator_mesh(self):
        from p7_live_thermal import StatorMesh

        # The solution's element region index addresses the native zero-based block label.
        lines = (self.folder / "trial.ans").read_text(encoding="ascii").splitlines()
        labels = next(i for i, line in enumerate(lines) if line.startswith("[NumBlockLabels]"))
        groups = int(lines[labels].split("=")[1])
        blocks = [line.split() for line in lines[labels + 1:labels + 1 + groups]]
        wind = [int(block[4]) - 1 if int(block[6]) == 11 else -1 for block in blocks]
        keep = [int(block[6]) in (10, 11) for block in blocks]
        marker = lines.index("[Solution]")
        n = int(lines[marker + 1])
        end = marker + 2 + n
        xy = np.loadtxt(lines[marker + 2:end], usecols=(0, 1))
        elements = np.loadtxt(lines[end + 1:end + 1 + int(lines[end])], dtype=int,
                              usecols=(0, 1, 2, 3))
        regions = elements[:, 3]
        selected = np.asarray(keep)[regions]
        return StatorMesh(xy, elements[selected, :3], np.asarray(wind)[regions[selected]],
                          DEPTH_M, .02785, .05, 2.5e-5)
