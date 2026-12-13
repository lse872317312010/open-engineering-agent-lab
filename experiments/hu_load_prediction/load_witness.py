"""Bind native xFEMM queries to the two preselected physical extrema in each new fixture."""

import argparse
import math
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
from design import (
    CFG,
    CONTRACT,
    RELEASE,
    ROOT,
    SPEC,
    TS,
    Cell,
    check,
    extract,
    points,
    read,
    sha,
    verify,
)
from review import RULE, load_trace, phase_envelope

# isort: split
from audit import close
from common import write

POINT = ROOT / "benchmarks/hu_field/point.py"


def selection(folder):
    manifest = read(folder / "manifest.json")
    check(
        manifest["contract"] == CONTRACT and manifest["local"] is None, "expected registered suite"
    )
    records = []
    incomplete = []
    for fixture in SPEC["fresh"]:
        best = {}
        group = [Cell(p, SPEC["candidate"], 2) for p in points() if p.fixture == fixture]
        for cell in group:
            name = cell.key + ".npz"
            if cell.key + ".json" in manifest["files"]:
                verify(folder / (cell.key + ".json"), manifest["files"][cell.key + ".json"])
                incomplete.append(fixture)
                break
            verify(folder / name, manifest["files"][name])
            z = load_trace(folder / name)
            t = z["edge_end_s"]
            late = np.flatnonzero(t >= RELEASE * TS + RULE["deadline_s"])
            dq = z["edge_id_a"] + 1j * z["edge_iq_a"]
            for criterion, signal, ids in (
                ("phase", phase_envelope(z), np.arange(len(t))),
                ("late", np.abs(dq), late),
            ):
                i = int(ids[np.argmax(signal[ids])])
                if criterion in best and signal[i] <= best[criterion]["peak_a"]:
                    continue
                req = dict(
                    angle_deg=float(math.degrees(z["edge_theta_rad"][i]) % 360),
                    id_a=float(dq[i].real),
                    iq_a=float(dq[i].imag),
                )
                best[criterion] = dict(
                    key=fixture + "-" + criterion,
                    criterion=criterion,
                    fixture=fixture,
                    trace=name,
                    trace_sha256=manifest["files"][name],
                    index=i,
                    t_s=float(t[i]),
                    peak_a=float(signal[i]),
                    request=req,
                    phase_a=[float(z["edge_i" + p + "_a"][i]) for p in "abc"],
                    flux_ab_wb=[float(z["edge_flux_" + p + "_wb"][i]) for p in ("alpha", "beta")],
                    torque_nm=float(z["edge_torque_nm"][i]),
                    gap_t=[float(z["edge_b" + p + "_t"][i]) for p in "rt"],
                )
        else:
            records.extend(best.values())
    return records, incomplete


def check_native(folder, selection, registered=True):
    field = read(folder / "field-point.json")
    check(
        field["request"] == selection["request"] and field["stack_m"] == 0.05,
        "native excitation or stack",
    )
    if registered:
        check(field["solver_sha256"] == SPEC["native"]["executable_sha256"], "wrong solver")
    verify(folder / "motor.fem", field["model_sha256"])
    verify(folder / "trial.ans", field["solution_sha256"])
    # Compare the independent mesh record itself with the counts returned by Lua.
    lines = (folder / "trial.ans").read_text(encoding="ascii").splitlines()
    marker = lines.index("[Solution]")
    n = int(lines[marker + 1])
    check(
        n == field["nodes"] and int(lines[marker + 2 + n]) == field["elements"], "ANS mesh counts"
    )
    close(field["phase_currents_a"], selection["phase_a"], 2e-12, "native phase sign")
    rotation = np.exp(2j * np.pi * np.arange(3) / 3)
    flux = 2 / 3 * (rotation @ np.array(field["table_flux_abc_wb"]))
    actual = 2 / 3 * (rotation @ np.array(field["native_flux_abc_wb"]))
    close([flux], [complex(*selection["flux_ab_wb"])], CFG["map_flux_tolerance_wb"], "trace flux")
    close(
        [field["table_torque_nm"]],
        [selection["torque_nm"]],
        CFG["checks"]["field_torque_nm"],
        "trace torque",
    )
    close([abs(actual - flux)], [field["flux_vector_difference_wb"]], 1e-12, "flux norm")
    lines = (folder / "last-solver.log").read_text().splitlines()
    records = [list(map(float, line.split()[1:])) for line in lines if line.startswith("OEAL ")]
    check(len(records) == 1 and len(records[0]) == 12, "log record count")
    native_gap = 100 * np.array(records[0][7:9])  # pinned xFEMM AGE convention
    close(field["native_gap_radial_tangential_t"], native_gap, 1e-12, "native AGE field")
    return dict(
        **selection,
        result=field,
        delta_torque_nm=field["native_torque_nm"] - field["table_torque_nm"],
        delta_gap_t=(native_gap - np.array(selection["gap_t"])).tolist(),
        hashes={p.name: sha(p) for p in sorted(folder.iterdir())},
    )


def solve(record, *, target, kit, solver):
    path = target / record["key"]
    recipe = target / (record["key"] + ".json")
    if solver:
        write(recipe, record["request"])
    check(
        read(recipe) == record["request"], "point request different from selected current and angle"
    )
    cmd = [sys.executable, POINT, recipe, "--kit", kit, "--output", path]
    if solver:
        subprocess.run(
            [*cmd, "--solver", solver], check=True, stdout=subprocess.DEVNULL, timeout=270
        )
    subprocess.run([*cmd, "--check"], check=True, stdout=subprocess.DEVNULL, timeout=120)
    return check_native(path, record)


def run(folder, target, jobs, solver):
    records, incomplete = selection(folder)
    if solver:
        verify(solver, SPEC["native"]["executable_sha256"])
        target.mkdir()
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=jobs) as pool:
        kit = Path(tmp) / "kit"
        extract(kit)
        fn = partial(solve, target=target, kit=kit, solver=solver)
        result = list(pool.map(fn, records))
    index = dict(
        schema="oeal.hu.loaded-native.v1",
        contract=CONTRACT,
        manifest=sha(folder / "manifest.json"),
        incomplete=incomplete,
        points=result,
    )
    expected = {"index.json"} | {p["key"] + ext for p in records for ext in ("", ".json")}
    if solver:
        write(target / "index.json", index)
    check(
        expected == {p.name for p in target.iterdir()} and index == read(target / "index.json"),
        "native selection or proof files changed",
    )
    return index


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--solver", type=Path)
    mode.add_argument("--check", action="store_true")
    args = cli.parse_args()
    index = run(args.folder.resolve(), args.output.resolve(), args.jobs, args.solver)
    for p in index["points"]:
        print(
            p["key"],
            p["trace"],
            p["index"],
            "N m",
            p["delta_torque_nm"],
            "Wb",
            p["result"]["flux_vector_difference_wb"],
        )
