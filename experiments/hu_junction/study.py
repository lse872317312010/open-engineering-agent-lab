"""T3 junction-to-case study. Commands never connect to a drive."""

import argparse
import csv
import json
import platform
import sys
from pathlib import Path

import numpy as np
import scipy
from heat import (
    DRIVE,
    DT,
    PROTOCOL,
    READINGS,
    ROOT,
    TICKS,
    check,
    evaluate,
    fit,
    load_points,
    read_source,
    sha,
    write_json,
)
from history import fetch, read_power, registry, transfer
from spice import TOOL, compare, executable

POINTS = ROOT / "evidence" / "points.json"
SCHEMA = "oeal.hu.junction.v1"
ENGINE = ("contract.json", "heat.py", "history.py", "spice.py", "study.py", "requirements.txt")
SOURCES = ("s40423-typ45-003750-f", "s67391-typ45-003750-r")
CIRCUITS = ["step", *(f"{p}-{arm}-8" for p in SOURCES for arm in ("pi", "hu_dual"))]


def identity():
    return dict(
        schema=SCHEMA,
        evidence_level="model_simulated",
        parent=DRIVE["parent"],
        review_sha256=DRIVE["review_sha256"],
        index_sha256=DRIVE["index_sha256"],
        points_sha256=READINGS,
        contract_sha256=PROTOCOL,
        implementation={f: sha((ROOT / f).read_bytes()) for f in ENGINE},
        ngspice_sha256=TOOL["executable_sha256"],
    )


def fingerprint(path):
    return dict(size=path.stat().st_size, sha256=sha(path.read_bytes()))


def artifacts(out):
    return {
        p.relative_to(out).as_posix(): fingerprint(p)
        for d in ("waves", "spice")
        for p in sorted((out / d).rglob("*"))
        if p.is_file()
    }


def save_columns(path, columns):
    check(not path.exists(), "new NPZ name required")
    np.savez_compressed(path, **columns)
    with np.load(path, allow_pickle=False) as disk:
        check(
            set(disk.files) == columns.keys()
            and all(np.array_equal(disk[k], a) for k, a in columns.items()),
            "thermal wave round trip",
        )


def verdict(curve, rows, spice):
    check(
        len(rows) == 32 and len({r["key"] for r in rows}) == 32 and set(spice) == set(CIRCUITS),
        "incomplete study",
    )
    gates = dict(
        readings=curve["passed"],
        drive=all(r["passed"] for r in rows),
        spice=all(r["passed"] for r in spice.values()),
    )
    return dict(
        gates=gates,
        passed=all(gates.values()),
        records=len(rows),
        ticks=len(rows) * TICKS,
        peak_lower_k=[min(r["peak_lower_k"] for r in rows), max(r["peak_lower_k"] for r in rows)],
        peak_upper_k=[min(r["peak_upper_k"] for r in rows), max(r["peak_upper_k"] for r in rows)],
        switching_fraction=[
            min(r["switching_j"] / r["device_j"] for r in rows),
            max(r["switching_j"] / r["device_j"] for r in rows),
        ],
        worst_drive={
            k: max(r[k] for r in rows)
            for k in (
                "energy_error_j",
                "fft_error_k",
                "superposition_error_k",
                "diagnostic_tail_error_k",
            )
        },
        max_spice_k=max(r["runs"][-1]["max_abs_k"] for r in spice.values()),
        raw_points=sum(j["raw_points"] for s in spice.values() for j in s["runs"]),
        checked_endpoints=sum(j["points"] for s in spice.values() for j in s["runs"]),
        hardware_validated=False,
        feedback_changed=False,
    )


def run(out, folder, binary):
    out.mkdir(parents=True)
    stage = "setup"
    try:
        binary = executable(binary)
        study = identity()
        study["environment"] = dict(
            python=platform.python_version(),
            scipy=scipy.__version__,
            numpy=np.__version__,
            system=platform.system(),
            machine=platform.machine(),
            ngspice="41",
        )
        check(np.__version__ == "2.2.6" and scipy.__version__ == "1.15.3", "use pinned SciPy/NumPy")
        stage = "readings"
        readings = load_points(POINTS)
        net = fit(readings)
        study["curve"] = evaluate(readings, net)
        write_json(out / "curve.json", study["curve"])
        study["rows"] = []
        inputs = {"step": np.ones(2000)}
        (out / "waves").mkdir()
        for r, spec in registry():
            stage = r["key"]
            row, columns, total = transfer(net, r, spec, folder)
            save_columns(out / "waves" / r["trace"], columns)
            study["rows"].append(row)
            if stage in CIRCUITS:
                inputs[stage] = total[:1024]
            print(stage, row["checks"], flush=True)
        write_json(out / "drive.json", study["rows"])
        study["spice"] = {}
        for name in CIRCUITS:
            stage = "spice:" + name
            result = compare(out / "spice" / name, net, inputs[name], binary)
            study["spice"][name] = result
            print(stage, result["runs"][-1]["max_abs_k"], flush=True)
        study["artifacts"] = artifacts(out)
        study["summary"] = verdict(study["curve"], study["rows"], study["spice"])
        write_json(out / "review.json", study)
        return study
    except Exception as e:
        write_json(
            out / "failure.json", dict(stage=stage, failure=type(e).__name__, message=str(e))
        )
        raise


def export_case(directory, folder, key, target):
    study = json.loads((directory / "review.json").read_bytes())
    check(all(study[k] == v for k, v in identity().items()), "model version mismatch")
    values = [pair for pair in registry() if pair[0]["key"] == key]
    check(len(values) == 1, "expected a natural case identifier")
    r, spec = values[0]
    sw, series, tj = read_power(r, spec, folder)
    rel = "waves/" + r["trace"]
    check(fingerprint(directory / rel) == study["artifacts"][rel], "wave fingerprint")
    with np.load(directory / rel, allow_pickle=False) as f:
        columns = dict(
            tick=np.arange(TICKS),
            endpoint_s=DT * np.arange(1, TICKS + 1),
            series_w=series,
            switch_w=sw,
            p6_junction_c=tj,
            lower_k=f["lower_k"],
            upper_k=f["upper_k"],
            upper_switch_k=f["upper_switch_k"],
            upper_series_k=f["upper_series_k"],
        )
    with target.open("x", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(zip(*columns.values(), strict=True))


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="task", required=True)
    reading = subs.add_parser("read", help="re-extract numerical points from a local pinned PDF")
    reading.add_argument("--pdf", type=Path, required=True)
    reading.add_argument("--out", type=Path)
    source = subs.add_parser("fetch", help="get exactly the 32 authenticated main power histories")
    source.add_argument("--out", type=Path, required=True)
    source.add_argument("--jobs", type=int, choices=range(1, 5), default=3)
    source.add_argument("--count", action="store_true")
    pulse = subs.add_parser("pulse", help="constant-power endpoint relative to a fixed case")
    pulse.add_argument("--us", type=float, required=True)
    pulse.add_argument("--watts", type=float, required=True)
    pulse.add_argument("--duty-pct", type=float, default=0)
    for name in ("run", "verify", "csv"):
        job = subs.add_parser(name)
        job.add_argument("--inputs", type=Path, help="flat directory from fetch, or use repository")
        job.add_argument("--out", type=Path, required=True, help="result directory")
        if name == "run":
            job.add_argument("--ngspice", type=Path, required=True)
        elif name == "verify":
            job.add_argument("--expect", type=Path, help="also check a registered review.json")
        else:
            job.add_argument("--key", required=True)
            job.add_argument("--file", type=Path, required=True)
    a = parser.parse_args()
    if a.task == "read":
        rows = read_source(a.pdf)
        check(rows == load_points(POINTS), "source readings differ")
        if a.out:
            write_json(a.out, rows)
        print(len(rows), "targets, immutable source and pixels verified", READINGS)
    elif a.task == "pulse":
        check(
            np.isfinite(a.watts) and a.watts >= 0 and 10 <= a.us <= 1e6, "watts >= 0 and 10..1e6 us"
        )
        from heat import RJC

        rows = load_points(POINTS)
        net = fit(rows)
        z = float(net.z(a.us / 1e6, a.duty_pct / 100))
        print(
            json.dumps(
                dict(
                    model="detached_rc",
                    pulse_us=a.us,
                    duty_pct=a.duty_pct,
                    power_w=a.watts,
                    normalized=z,
                    impedance_k_w=z * RJC,
                    rise_k=a.watts * z * RJC,
                    calibrated_hardware=False,
                ),
                allow_nan=False,
            )
        )
    elif a.task == "fetch":
        if a.count:
            print("32 histories,", sum(s["size"] for _, s in registry()), "bytes")
        else:
            fetch(a.out, a.jobs)
    elif a.task == "csv":
        export_case(a.out, a.inputs, a.key, a.file)
    else:
        if a.task == "verify":
            from audit import verify

            result = verify(a.out, a.inputs, a.expect)
        else:
            result = run(a.out, a.inputs, a.ngspice)
        print(json.dumps(result["summary"], indent=2))
        if not result["summary"]["passed"]:
            sys.exit(2)


if __name__ == "__main__":
    cli()
