"""Scan zero-current torque with two native meshes and a filled-slot control."""

import argparse
import csv
import hashlib
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from p7_live_slotted import DEPTH_M, NATIVE_GRIDS, ORIGIN_DEG, ROTOR_GROUPS, SlottedXFEMM


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def section(lines, name):
    i = next(i for i, line in enumerate(lines) if line.startswith("[" + name + "]"))
    count = int(lines[i].split("=")[1])
    return [line.split() for line in lines[i + 1 : i + 1 + count]]


def geometry(model):
    source = json.loads((model / "SPMSM_001.json").read_text())
    stator, rotor = source["stator"], source["rotor"]
    template = model / "grid1-open/Femm/SPMSM_001_model.fem"
    text = template.read_text()
    lines = text.splitlines()
    nodes = np.array([[float(v) for v in row[:2]] for row in section(lines, "NumPoints")])
    radii = np.linalg.norm(nodes, axis=1)
    mats = re.findall(r'<BlockName>\s*=\s*"([^"]+)"', text)
    labels = section(lines, "NumBlockLabels")
    copper = [row for row in labels if mats[int(row[2]) - 1].startswith("Js")]
    mag = [row for row in labels if mats[int(row[2]) - 1] == rotor["magnet"]["mat_type"]["name"]]
    slots, poles = stator["slot"]["Zs"], rotor["slot"]["Zs"]

    def radius(expected):
        value = float(radii[np.argmin(abs(radii - expected))])
        if abs(expected - value) > 1e-8:
            raise ValueError("expected model radius absent in FEM nodes")
        return value

    ri = radius(stator["Rint"])
    rm = radius(rotor["Rext"] + rotor["slot"]["H0"])
    rr = radius(rotor["Rext"])
    arcs = section(lines, "NumArcSegments")
    slot_arc = (
        sum(
            float(row[2])
            for row in arcs
            if int(row[6]) == 11 and abs(radii[int(row[0])] - ri) < 1e-8
        )
        / slots
    )
    depth = float(next(row.split("=")[1] for row in lines if row.startswith("[Depth]")))
    if (
        len(copper) != 2 * slots
        or len(mag) != poles
        or any(abs(int(row[7])) != stator["winding"]["Ntcoil"] for row in copper)
    ):
        raise ValueError("winding or magnet identity does not match the public model")
    material = re.search(r'<BlockName>\s*=\s*"Magnet3"(.*?)<EndBlock>', text, re.S | re.I)[1]
    hc = float(re.search(r"<H_c>\s*=\s*(\S+)", material)[1])
    if not math.isclose(
        math.radians(slot_arc), stator["slot"]["W0"], abs_tol=1e-8
    ) or not math.isclose(hc, rotor["magnet"]["mat_type"]["mag"]["Hc"]):
        raise ValueError("slot opening or magnet coercivity differs from source")
    if depth != 1 or not (rotor["L1"] == stator["L1"] == DEPTH_M):
        raise ValueError("unsupported native or physical length")
    return dict(
        slots=slots,
        poles=poles,
        period_deg=360 / math.lcm(slots, poles),
        turns=stator["winding"]["Ntcoil"],
        source_gap_mm=1000 * (stator["Rint"] - rotor["Rext"] - rotor["slot"]["H0"]),
        fem_gap_mm=1000 * (ri - rm),
        stator_bore_mm=1000 * ri,
        magnet_outer_mm=1000 * rm,
        rotor_iron_mm=1000 * rr,
        source_open_deg=math.degrees(stator["slot"]["W0"]),
        fem_open_deg=slot_arc,
        length_mm=1000 * DEPTH_M,
        native_depth_m=depth,
        origin_deg=ORIGIN_DEG,
        hc_a_m=hc,
        fill_labels=len(copper),
        iron=stator["mat_type"]["name"],
        source_sha256=sha(model / "SPMSM_001.json"),
    )


def filled_copy(path):
    # Change only the material and electrical assignment of the copper labels in the private copy.
    text = path.read_text()
    mats = re.findall(r'<BlockName>\s*=\s*"([^"]+)"', text)
    iron = mats.index("Stator-0 Iron") + 1
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("[NumBlockLabels]"))
    count = int(lines[start].split("=")[1])
    changes = 0
    for i in range(start + 1, start + 1 + count):
        cols = lines[i].split()
        if mats[int(cols[2]) - 1].startswith("Js"):
            cols[2], cols[4], cols[7] = str(iron), "0", "0"
            lines[i] = "\t".join(cols)
            changes += 1
    if changes != 24:
        raise ValueError("expected 24 copper region labels")
    # The cached original must never change, including when a local copy is a symlink.
    path.unlink()
    path.write_text("\n".join(lines) + "\n")


def solve(model, xfemm, output, mode, angle):
    grid = "grid2-open" if mode == "refined" else "grid1-open"
    folder = output / mode / f"{angle:.9f}"
    driver = SlottedXFEMM(xfemm, folder, model, grid)
    if mode == "filled":
        filled_copy(folder / "motor.fem")
    rotor = "\n".join(f"mo_groupselectblock({g})" for g in ROTOR_GROUPS)
    fields = "a,b,c,stress,gap,energy,gapenergy,depth,mo_numnodes()"
    script = f"""open("motor.fem")
mi_modifyboundprop("bc_ag2",10,{ORIGIN_DEG + angle:.17g})
mi_modifycircprop("Circs0",1,0)
mi_modifycircprop("Circs1",1,0)
mi_modifycircprop("Circs2",1,0)
mi_saveas("trial.fem")
mi_analyze(1)
mi_loadsolution()
{rotor}
stress=mo_blockintegral(22)
mo_clearblock()
mo_groupselectblock()
energy=mo_blockintegral(2)
gapenergy=mo_gapintegral("bc_ag2",2)
gap=mo_gapintegral("bc_ag2",0)
kind,hz,depth,units=mo_getprobleminfo()
a=mo_getcircuitproperties("Circs0")
b=mo_getcircuitproperties("Circs1")
c=mo_getcircuitproperties("Circs2")
write(format("NOLOAD %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %d\\n",{fields}))
mo_close()"""
    log = driver.run("query.lua", script)
    vals = [line.split()[1:] for line in log.splitlines() if line.startswith("NOLOAD ")]
    if len(vals) != 1 or len(vals[0]) != 9:
        raise ValueError(f"missing native readout: {folder}")
    a, b, c, stress, gap, energy, band, depth, nodes = map(float, vals[0])
    if (
        max(abs(a), abs(b), abs(c)) > 1e-12
        or depth != 1
        or not np.isfinite([stress, gap, energy, band, nodes]).all()
    ):
        raise ValueError("invalid zero-current solution")
    return dict(
        mode=mode,
        angle_deg=angle,
        stress_mnm=1000 * DEPTH_M * stress,
        gap_mnm=1000 * DEPTH_M * gap,
        domain_j=DEPTH_M * energy,
        band_j=DEPTH_M * band,
        nodes=int(nodes),
        template_sha=sha(folder / "motor.fem"),
        log_sha=sha(folder / "last-solver.log"),
        query_sha=sha(folder / "query.lua"),
    )


def scan(model, xfemm, out, jobs):
    g = geometry(model)
    if g["period_deg"] != 15:
        raise ValueError("this angle plan is for the 12-slot, 8-pole machine")
    axis = [i * 0.5 for i in range(31)]
    probes = [18.36804942231195, 26.626432161346756, 14.817173740774152]
    pairs = [(mode, a) for mode in ("original", "filled", "refined") for a in axis]
    pairs += [(mode, a) for mode in ("original", "filled") for a in probes]
    # Repeat the same phase one cogging period later to test numerical periodicity directly.
    pairs += [("original", a + 15) for a in (1.5, 3.5, 7.5, 11.5)]
    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows = list(pool.map(lambda t: solve(model, xfemm, out, *t), pairs))
    with (out / "scan.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (out / "scan.json").write_text(
        json.dumps(
            dict(
                geometry=g,
                points=rows,
                axis=axis,
                probes=probes,
                solver_sha256=sha(xfemm),
                model_sha256={k: NATIVE_GRIDS[k] for k in ("grid1-open", "grid2-open")},
            ),
            allow_nan=False,
        )
        + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("model", "xfemm", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    scan(a.model.resolve(), a.xfemm.resolve(), a.output.resolve(), a.jobs)
