"""Direct static xfemm witnesses at the actual currents and positions of the 20-bit runs."""

import argparse
import json
import math
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from p7_live_slotted import MODEL_FILE, MODELS, SlottedXFEMM
from p9_hold_experiment import read_wave
from p9_hold_plan import operating_cases
from p9_tracking_field_witness import EVIDENCE, EVIDENCE_SHA, GRID, parse_native
from p9_tracking_plan import TABLE_SHA, digest

from oeal.transforms import clarke

ARCHIVE = Path(__file__).with_name("assets") / "p9-hold-field.zip"
TICKS = (2500, 5000)


def excitation(primary):
    records = json.loads((primary / "report.json").read_bytes())
    if records["table_sha256"] != TABLE_SHA or records["substeps"] != 1:
        raise ValueError("direct field witnesses require the primary coupled-drive traces")
    index = {r["key"]: r for r in records["runs"]}
    for c in operating_cases():
        case = c["key"]
        trial = index[case + "-selected-enc20"]
        path = primary / trial["trace"]
        if digest(path) != trial["trace_sha256"]:
            raise ValueError("field witness input trace digest mismatch")
        rows = read_wave(path)
        for tick in TICKS:
            row = rows[tick]
            if int(row["tick"]) != tick:
                raise ValueError("physical sample missing")
            yield case, tick, row, trial["native_trace_sha256"]


def capture(primary, solver, archive, sample_points=excitation):
    if archive.exists():
        raise FileExistsError(archive)
    if digest(EVIDENCE) != EVIDENCE_SHA:
        raise ValueError("wrong native motor geometry bundle")
    with tempfile.TemporaryDirectory() as tmp, ZipFile(EVIDENCE) as source:
        tmp = Path(tmp)
        fem = Path(GRID) / MODEL_FILE
        (tmp / fem).parent.mkdir(parents=True)
        (tmp / fem).write_bytes(source.read(fem.as_posix()))
        if digest(tmp / fem) != MODELS[GRID]:
            raise ValueError("unexpected model geometry")
        samples = {}
        material = {}
        for case, tick, row, trace_hash in sample_points(primary):
            key = f"{case}-{tick}"
            driver = SlottedXFEMM(solver, tmp / key, tmp, GRID)
            driver.solve([float(row[f"i_{p}_a"]) for p in "abc"], float(row["theta_rad"]))
            for name in ("query.lua", "last-solver.log"):
                material[f"{key}/{name}"] = (driver.folder / name).read_bytes()
            samples[key] = dict(
                native_trace_sha256=trace_hash, solution_sha256=digest(driver.folder / "trial.ans")
            )
        meta = dict(
            field_sha256=TABLE_SHA,
            model_sha256=MODELS[GRID],
            solver_sha256=digest(solver),
            samples=samples,
        )
        with ZipFile(archive, "x", compression=ZIP_DEFLATED) as result:
            for name, data in material.items():
                result.writestr(name, data)
            result.writestr("manifest.json", json.dumps(meta, indent=2) + "\n")


def verify(primary, archive, sample_points=excitation):
    points = []
    with ZipFile(archive) as source:
        meta = json.loads(source.read("manifest.json"))
        if meta["field_sha256"] != TABLE_SHA or meta["model_sha256"] != MODELS[GRID]:
            raise ValueError("archived field model mismatch")
        for case, tick, row, trace_digest in sample_points(primary):
            key = f"{case}-{tick}"
            # Exact native reproducibility and calculation on compatible platforms may differ
            # at the last bit. parse_native verifies the actual currents and position below.
            theta = float(row["theta_rad"])
            phases = [float(row[f"i_{p}_a"]) for p in "abc"]
            flux, torque, nodes, elements = parse_native(
                source.read(f"{key}/query.lua").decode(),
                source.read(f"{key}/last-solver.log").decode(),
                theta,
                phases,
            )
            af, bf, _ = clarke(*flux)
            table_torque = float(row["torque_nm"])
            points.append(
                dict(
                    case=case,
                    tick=tick,
                    time_ms=tick * 0.05,
                    theta_deg=math.degrees(theta),
                    phase_a=phases,
                    table_torque_nm=table_torque,
                    native_torque_nm=torque,
                    torque_difference_nm=torque - table_torque,
                    flux_vector_difference_wb=math.hypot(
                        af - float(row["flux_alpha_wb"]), bf - float(row["flux_beta_wb"])
                    ),
                    nodes=nodes,
                    elements=elements,
                    same_native_trace_sha256=trace_digest
                    == meta["samples"][key]["native_trace_sha256"],
                )
            )
    return dict(
        schema="oeal.p9.hold-field.v1",
        field_sha256=TABLE_SHA,
        model_sha256=MODELS[GRID],
        solver_sha256=meta["solver_sha256"],
        archive_sha256=digest(archive),
        points=points,
        peak_torque_difference_nm=max(abs(x["torque_difference_nm"]) for x in points),
        peak_flux_difference_wb=max(x["flux_vector_difference_wb"] for x in points),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--primary", type=Path, required=True)
    cli.add_argument("--archive", type=Path, default=ARCHIVE)
    cli.add_argument("--solver", type=Path, help="capture a new archive using native femmcli")
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    if args.solver:
        capture(args.primary, args.solver, args.archive)
    args.output.write_text(
        json.dumps(verify(args.primary, args.archive), indent=2, allow_nan=False) + "\n"
    )
