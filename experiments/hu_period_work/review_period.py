"""Reconstruct the field curves from raw logs. Save all SI signals plus the diagnostic summary."""

import argparse
import csv
import io
import math
from pathlib import Path

from period_math import curve, study
from period_records import audit_post, parse_all
from period_scope import CONTRACT, ENGINE, PLAN, REGISTRATION, dump, read, require, sha

SCHEMA = "oeal.hu.period-audit.v1"


def match(a, b, where="root"):
    """Allow numerical roundoff between SciPy builds, never different screens."""
    if type(a) is not type(b):
        raise ValueError(where + " type")
    if type(a) is dict:
        require(set(a) == set(b), where + " keys")
        for k in a:
            match(a[k], b[k], where + "." + str(k))
    elif type(a) is list:
        require(len(a) == len(b), where + " length")
        for i, item in enumerate(a):
            match(item, b[i], f"{where}[{i}]")
    elif type(a) is float:
        require(math.isclose(a, b, abs_tol=2e-13, rel_tol=1e-12), where + " value")
    else:
        require(a == b, where + " different")


def reconstruct(folder, local=None, solver=None, write_post=False):
    post = folder / "post"
    rows, solver_hash = parse_all(folder, local, solver, post if write_post else None)
    if post.exists():
        audit_post(post, rows)
    report = dict(
        schema=SCHEMA,
        contract=CONTRACT,
        registration=REGISTRATION,
        manifest_sha256=sha(folder / "manifest.json"),
        solver_sha256=solver_hash,
        pinned_solver=solver_hash == ENGINE["solver_sha256"],
        local=local,
        evidence="model_simulated",
        results=study(rows, local),
    )
    return report, rows


def curve_csv(rows, local=None):
    """One row per sample per subset. Derivatives are absent within two steps of a boundary."""
    s = io.StringIO(newline="")
    writer = csv.writer(s, lineterminator="\n")
    cols = [
        "stress_nm",
        "gap_nm",
        "domain_j",
        "band_j",
        "stress_j",
        "gap_j",
        "virtual_j",
        "stress_defect_j",
        "gap_defect_j",
    ]
    writer.writerow(
        [
            "key",
            "grid",
            "step_deg",
            "angle_deg",
            "aperture_deg",
            "angle_rad",
            "nodes",
            "elements",
            "newton_iterations",
            *cols,
            "virtual_nm",
            "retained",
            "answer_sha256",
        ]
    )
    for g in sorted({r["grid"] for r in rows}):
        batch = [r for r in rows if r["grid"] == g]
        for step in [local["step_deg"]] if local is not None else PLAN["subsets_deg"]:
            samples = batch if local is not None else batch[:: round(4 * step)]
            _, y = curve(samples)
            for i, r in enumerate(samples):
                a = r["angle_deg"]
                vd = float(y["virtual_nm"][i - 2]) if 2 <= i < len(samples) - 2 else ""
                writer.writerow(
                    [
                        r["key"],
                        g,
                        step,
                        a,
                        ENGINE["origin_deg"] + a,
                        math.radians(a),
                        r["nodes"],
                        r["elements"],
                        r["newton_iterations"],
                        *(float(y[k][i]) for k in cols),
                        vd,
                        int(r["retained"]),
                        r["solution"],
                    ]
                )
    return s.getvalue().encode("ascii")


def review(folder, local=None, solver=None, *, check=False, write_post=False):
    require(not (check and write_post), "check is read-only")
    require(not write_post or solver is not None, "--save-post requires --solver")
    if not check:
        require(
            not any((folder / n).exists() for n in ("report.json", "curves.csv")),
            "already reviewed, use --check",
        )
    report, rows = reconstruct(folder, local, solver, write_post)
    target = folder / "report.json"
    series = folder / "curves.csv"
    data = curve_csv(rows, local)
    if check:
        match(read(target), report)
        require(series.read_bytes() == data, "different curve export")
    else:
        series.write_bytes(data)
        target.write_bytes(dump(report))
    return report, rows


def show(report):
    body = report["results"]
    print(
        f"{body['points']} field solutions, {body['retained']} retained. Solver SHA-256",
        report["solver_sha256"],
    )
    print("grid   step    torque    work_mJ   peak|W+dU|_mJ   consistent")
    for r in body["scans"]:
        for k, v in r["channels"].items():
            ok = v["screen"]["consistent"]
            verdict = "partial" if ok is None else "yes" if ok else "no"
            print(
                f"{r['grid']:4} {r['step_deg']:6g} {k:>9} {v['work_j'] * 1e3:10.6f} "
                f"{v['prefix']['abs'] * 1e3:15.6f} {verdict:>12}"
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--input", type=Path)
    p.add_argument(
        "--solver", type=Path, help="also reopen retained solutions with the pinned xFEMM build"
    )
    p.add_argument(
        "--save-post", action="store_true", help="archive replay scripts and solver output"
    )
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    result, _ = review(
        a.folder,
        read(a.input) if a.input else None,
        a.solver,
        check=a.check,
        write_post=a.save_post,
    )
    show(result)
