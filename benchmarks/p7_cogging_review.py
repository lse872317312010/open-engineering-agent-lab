"""Recompute no-load periodicity, native geometry evidence and energy-gradient torque."""

import argparse
import json
import math
import re
from pathlib import Path

import numpy as np
from p7_cogging_scan import geometry, section, sha
from p7_cycle_envelope import CycleEnvelope
from p7_live_slotted import DEPTH_M, ORIGIN_DEG

PUBLIC_SHA = "beba1fd4ed50e8c1d13743209a7e345ecd21a0ee9e64960c22a08924511cea06"


def energy_gradient(energy, step_deg):
    """Centered fourth-order derivative on interior nodes; keep the endpoints unestimated."""
    u = np.asarray(energy)
    if len(u) < 5 or not step_deg > 0 or not np.isfinite(u).all():
        raise ValueError("need five finite uniformly spaced energies and a positive angular step")
    return -1000 * (u[:-4] - 8 * u[1:-3] + 8 * u[3:-1] - u[4:]) / (12 * math.radians(step_deg))


def audit(scan_dir, model):
    study = json.loads((scan_dir / "scan.json").read_text())
    g = geometry(model)
    if g != study["geometry"] or g["source_sha256"] != PUBLIC_SHA:
        raise ValueError("public machine or geometry mismatch")
    public = json.loads((model / "SPMSM_001.json").read_text())
    template = model / "grid1-open/Femm/SPMSM_001_model.fem"
    text = template.read_text()
    for name, component in (("Stator-0 Iron", "stator"), ("Rotor-0 Iron", "rotor")):
        block = text.split(f'<BlockName> = "{name}"')[1].split("<EndBlock>")[0]
        raw = block.split("<BHPoints> = ")[1].strip().splitlines()
        bh = np.array([list(map(float, line.split()))[::-1] for line in raw[1 : 1 + int(raw[0])]])
        ref = public[component]["mat_type"]["mag"]["BH_curve"]["value"]
        if not np.array_equal(bh, ref):
            raise ValueError("B-H reference mismatch")
    g["bh_n"] = len(bh)
    g["slot_outer_mm"] = 1000 * (public["stator"]["Rint"] + public["stator"]["slot"]["H2"])
    g["stator_outer_mm"] = 1000 * public["stator"]["Rext"]
    g["shaft_mm"] = 1000 * public["rotor"]["Rint"]
    lines = text.splitlines()
    pts = [[float(r[0]) * 1000, float(r[1]) * 1000] for r in section(lines, "NumPoints")]
    geom = dict(
        nodes=pts,
        lines=[[int(r[0]), int(r[1]), int(r[5])] for r in section(lines, "NumSegments")],
        arcs=[
            [int(r[0]), int(r[1]), float(r[2]), int(r[6])] for r in section(lines, "NumArcSegments")
        ],
    )
    rows = study["points"]
    for r in rows:
        folder = scan_dir / r["mode"] / f"{r['angle_deg']:.9f}"
        if (
            sha(folder / "query.lua") != r["query_sha"]
            or sha(folder / "last-solver.log") != r["log_sha"]
        ):
            raise ValueError("source log or query changed")
        # Check the angle actually saved by the native solver (inner boundary field in .fem).
        saved = (folder / "trial.fem").read_text()
        block = saved.split('<BdryName> = "bc_ag2"')[1].split("<EndBdry>")[0]
        value = float(re.search(r"<InnerAngle>\s*=\s*(\S+)", block, re.I)[1])
        if abs(value - ORIGIN_DEG - r["angle_deg"]) > 1e-8:
            raise ValueError("saved sliding angle mismatch")
        values = [
            float(v)
            for v in next(
                line
                for line in (folder / "last-solver.log").read_text().splitlines()
                if line.startswith("NOLOAD ")
            ).split()[1:]
        ]
        if (
            values[:3] != [0, 0, 0]
            or values[-2] != 1
            or not np.allclose(
                np.array(values[3:7]) * DEPTH_M,
                [r["stress_mnm"] / 1000, r["gap_mnm"] / 1000, r["domain_j"], r["band_j"]],
                rtol=0,
                atol=1e-12,
            )
        ):
            raise ValueError("field readout mismatch")
    groups = {}
    axis = study["axis"]
    for mode in ("original", "filled", "refined"):
        group = [r for r in rows if r["mode"] == mode and r["angle_deg"] in axis]
        if [r["angle_deg"] for r in group] != axis or not np.allclose(np.diff(axis), 0.5):
            raise ValueError("invalid uniform scan")
        stress = np.array([r["stress_mnm"] for r in group])
        gap = np.array([r["gap_mnm"] for r in group])
        # FEMM block integration covers meshed material regions; AGE energy is evaluated separately.
        energy = [r["domain_j"] + r["band_j"] for r in group]
        virtual = energy_gradient(energy, 0.5)

        def rms(values):
            return float(np.sqrt(np.mean(np.square(values))))

        groups[mode] = dict(
            peak_to_peak=float(np.ptp(gap)),
            peak_abs=float(max(abs(gap))),
            rms=rms(gap[:-1]),
            mean=float(np.trapezoid(gap, axis) / 15),
            integral_delta=float(max(abs(stress - gap))),
            energy_error_rms=rms(virtual - gap[2:-2]),
            energy_error_max=float(max(abs(virtual - gap[2:-2]))),
            gap=gap.tolist(),
            stress=stress.tolist(),
            virtual=[None, None, *virtual, None, None],
            energy_j=energy,
            nodes=group[0]["nodes"],
        )
    gap = np.array(groups["original"]["gap"])
    ref = np.array(groups["refined"]["gap"])
    twist = [
        abs(r["gap_mnm"] - gap[round((r["angle_deg"] - 15) * 2)])
        for r in rows
        if r["mode"] == "original" and r["angle_deg"] in (16.5, 18.5, 22.5, 26.5)
    ]
    envelope = CycleEnvelope(json.loads((model / "cycle-envelope.json").read_text()))
    native_axis = np.arange(180) * 0.5
    envelope_zero = np.array([1000 * envelope.nodes(a)[0][1, 0] for a in native_axis])
    harmonics = 2 * np.abs(np.fft.rfft(envelope_zero - envelope_zero.mean())) / 180
    harmonics[-1] /= 2
    spectrum = sorted(
        [dict(order=4 * k, amplitude_mnm=float(v)) for k, v in enumerate(harmonics) if k],
        key=lambda p: -p["amplitude_mnm"],
    )[:8]
    return dict(
        schema="oeal.cogging-review.v1",
        geometry=g,
        drawing=geom,
        axis=axis,
        groups=groups,
        mesh_max=float(max(abs(gap - ref))),
        repeat_max=max(twist),
        spectrum=spectrum,
        field_table_sha256=sha(model / "cycle-envelope.json"),
        scan_sha256=sha(scan_dir / "scan.json"),
        solver_sha256=study["solver_sha256"],
        sweep90=envelope_zero.tolist(),
        probes=[
            {k: r[k] for k in ("angle_deg", "mode", "gap_mnm", "stress_mnm")}
            for r in rows
            if r["angle_deg"] in study["probes"]
        ],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("scan", "model", "output"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    a.output.write_text(
        json.dumps(audit(a.scan, a.model), separators=(",", ":"), allow_nan=False) + "\n"
    )
