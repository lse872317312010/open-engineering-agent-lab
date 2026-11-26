"""Probe field torque directly at the two extreme misses and an interior operating angle."""

import argparse
import json
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from p7_cycle_envelope import CycleEnvelope
from p7_live_slotted import DEPTH_M, SlottedXFEMM
from p7_slotted_reversal_report import check_field_angle, logged_sample, sample_record
from p7_torque_authority import digest

from oeal.transforms import inverse_clarke, inverse_park


def gap_torque(folder, xfemm):
    """Read the existing magnetic solution using the sliding-band DC torque integral."""
    query = folder / "gap-check.lua"
    query.write_text(
        'open("trial.fem")\nmi_loadsolution()\n'
        "kind,hz,depth,units=mo_getprobleminfo()\n"
        't=mo_gapintegral("bc_ag2",0)\n'
        'write(format("GAP_TORQUE %.17g %.17g\\n",re(t),depth))\nmo_close()\n'
    )
    result = subprocess.run(
        [str(xfemm), "--quiet", "--lua-script", query.name],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=180,
        check=True,
    )
    (folder / "gap-check.log").write_text(result.stdout + result.stderr)
    match = [
        line.split()[1:] for line in result.stdout.splitlines() if line.startswith("GAP_TORQUE ")
    ]
    if len(match) != 1 or len(match[0]) != 2:
        raise ValueError("sliding-band torque or solution depth missing")
    torque, depth_m = map(float, match[0])
    if depth_m != 1.0 or not math.isfinite(torque):
        raise ValueError("unexpected solution depth or non-finite sliding-band torque")
    return torque * DEPTH_M / depth_m


def probe(audit, model, xfemm, output, jobs):
    report = json.loads(audit.read_text())
    enclosure = model / "cycle-envelope.json"
    if report["hashes"]["envelope"] != digest(enclosure):
        raise ValueError("using a different reference envelope")
    env = CycleEnvelope(json.loads(enclosure.read_text()))
    limit = report["request"]["current_limit_a"]
    grid = "grid1-open"

    def solve(task):
        name, portion = task
        row = report["rows"][report["picks"][name]]
        angle = row[report["columns"].index("preview_deg")] % 90
        q = portion * limit
        theta = math.radians(angle)
        abc = inverse_clarke(*inverse_park(0, q, env.zero + 4 * theta))
        folder = output / name / f"q{portion:+.1f}"
        solver = SlottedXFEMM(xfemm, folder, model, grid)
        sample = solver.solve(abc, theta)
        check_field_angle(folder, theta)
        if sample_record(sample) != sample_record(logged_sample(folder)):
            raise ValueError("field solution and solver log disagree")
        curve = env.sample(angle, q)[0][0]
        gap = gap_torque(folder, xfemm)
        return dict(
            gap_mnm=1000 * gap,
            gap_log=digest(folder / "gap-check.log"),
            gap_query=digest(folder / "gap-check.lua"),
            name=name,
            angle_deg=angle,
            tick=row[0],
            iq_a=q,
            abc_a=list(abc),
            native_mnm=1000 * sample.torque_nm,
            table_mnm=1000 * curve,
            log=digest(folder / "last-solver.log"),
            query=digest(folder / "query.lua"),
        )

    tasks = [(name, p) for name in report["picks"] for p in (-1, -0.5, 0, 0.5, 1)]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        records = list(pool.map(solve, tasks))
    (output / "probes.json").write_text(
        json.dumps(
            dict(
                grid=grid,
                model_sha256=digest(model / grid / "Femm/SPMSM_001_model.fem"),
                solver_sha256=digest(xfemm),
                audit_sha256=digest(audit),
                points=records,
            ),
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("audit", "model", "xfemm", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("--jobs", type=int, default=1)
    a = p.parse_args()
    probe(a.audit, a.model, a.xfemm.resolve(), a.output, a.jobs)
