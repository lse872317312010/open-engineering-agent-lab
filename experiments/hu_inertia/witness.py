"""Select fixed worst-error endpoints and replay all axial positions through native xFEMM."""

import argparse
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from design import HERE, ROOT, START, check, fixture, offsets, read, sha, write

# isort: split
from common import same_report

PROTOCOL = read(HERE / "witness.json")


def select(folder, row):
    key = row["key"]
    path = folder / row["trace"]
    check(sha(path) == row["sha256"], "witness source digest")
    with np.load(path, allow_pickle=False) as z:
        last = np.r_[np.flatnonzero(np.diff(z["edge_half"] // 2)), len(z["edge_half"]) - 1]
        error = z["edge_speed_rad_s"][last] - z["reference_rad_s"]
        tick = START + int(np.argmax(abs(error[START:])))
        j = int(last[tick])
        check(abs(abs(error[tick]) - row["worst_peak_rad_s"]) < 1e-12, "peak selection")
        theta = math.degrees(z["edge_theta_rad"][j])
        dq = complex(z["edge_id_a"][j], z["edge_iq_a"][j])
        phase = [float(z["edge_i" + p + "_a"][j]) for p in "abc"]
        ref_flux = complex(z["edge_flux_alpha_wb"][j], z["edge_flux_beta_wb"][j])
        record = dict(
            key=key,
            trace=row["trace"],
            tick=tick,
            edge=j,
            time_ms=float(z["edge_end_s"][j]) * 1000,
            speed_error_rad_s=float(error[tick]),
            angle_deg=theta,
            phase_current_a=phase,
            table_nm=float(z["edge_torque_nm"][j]),
        )
        requests = []
        for deg in offsets(row["packets"]) * fixture(key).get("spacing_scale", 1):
            local = dq * np.exp(-4j * math.radians(deg))
            requests.append(
                dict(
                    angle_deg=float((theta + deg) % 360),
                    id_a=float(local.real),
                    iq_a=float(local.imag),
                )
            )
        return record, ref_flux, requests


def point(directory, req, kit, solver):
    with tempfile.TemporaryDirectory() as tmp:
        recipe = Path(tmp) / "request.json"
        write(recipe, req)
        subprocess.run(
            [
                sys.executable,
                ROOT / "benchmarks/hu_field/point.py",
                recipe,
                "--kit",
                kit,
                "--output",
                directory,
                *(["--solver", solver] if solver else ["--check"]),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    row = read(directory / "field-point.json")
    check(row["solver_sha256"] == PROTOCOL["xfemm_sha256"], "native solver differs")
    return row


def vector(rows, name):
    ab = np.exp(2j * np.pi * np.arange(3) / 3)
    return complex(2 / 3 * np.mean([np.asarray(r[name]) @ ab for r in rows]))


def witness(folder, dest, kit, solver):
    if solver:
        check(sha(solver) == PROTOCOL["xfemm_sha256"], "wrong native binary")
    report = read(folder / "report.json")
    cases = [
        r for r in report["cases"] if r["key"] in ("nominal", "holdout") and r["refinement"] == 2
    ]
    check(len(cases) == 2, "missing extended records")
    result = []
    for c in cases:
        base, ref, requests = select(folder, c)
        points = [
            point(dest / c["key"] / str(i), req, kit, solver) for i, req in enumerate(requests)
        ]
        for r in points:
            check(
                max(abs(np.array(r["phase_currents_a"]) - base["phase_current_a"])) < 2e-12,
                "phase current must be common",
            )

        def mean(k, points=points):
            return float(np.mean([r[k] for r in points]))

        check(abs(mean("table_torque_nm") - base["table_nm"]) < 2e-9, "mean torque")
        check(abs(vector(points, "table_flux_abc_wb") - ref) < 3e-10, "mean flux")
        native = mean("native_torque_nm")
        result.append(
            dict(
                **base,
                native_nm=native,
                difference_nm=native - base["table_nm"],
                flux_difference_wb=abs(vector(points, "native_flux_abc_wb") - ref),
                packets=[
                    {
                        k: v[k]
                        for k in (
                            "request",
                            "native_torque_nm",
                            "table_torque_nm",
                            "flux_vector_difference_wb",
                            "solution_sha256",
                            "nodes",
                            "elements",
                        )
                    }
                    for v in points
                ],
            )
        )
        print(c["key"], len(points), "slices", result[-1]["difference_nm"], "N m", flush=True)
    if solver:
        write(dest / "summary.json", result)
    else:
        same_report(result, read(dest / "summary.json"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("results", type=Path)
    cli.add_argument("native", type=Path)
    cli.add_argument("--sources", type=Path, default=Path.cwd())
    cli.add_argument("--solver", type=Path)
    a = cli.parse_args()
    witness(a.results, a.native, a.sources.resolve(), a.solver)
