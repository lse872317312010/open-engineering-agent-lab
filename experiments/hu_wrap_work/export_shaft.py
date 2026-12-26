"""Publish every shared time point after independently rebuilding the work balances."""

import argparse
import tempfile
from pathlib import Path

import numpy as np
from read_shaft import load, trace
from scope import CONTRACT, check, points, read, targets
from shaft import evaluate
from verify_shaft import ARCHIVE, verify
from work_study import audit

# isort: split
from design import extract
from export_steps import PREFIX, digital, line
from independent import current
from plan import digest, prior
from review import field

SCHEMA = "oeal.hu.work-view.v1"
# Display only. Report decisions and cursor anchors derive from float64 endpoints.
SCALE = dict(
    angle=10**10,
    speed=10**7,
    torque=10**6,
    zero_nm=10**6,
    electromagnetic=10**10,
    drag=10**11,
    zero=10**10,
    primitive=10**10,
    d=10**6,
    q=10**6,
)


def series(z, p, table, expected):
    report, x = evaluate(z, p, table)
    check(line(report) == line(expected), "mechanical series drift")
    dq = current(z)
    x.update(d=dq.real, q=dq.imag)
    return {k: np.rint(x[k] * s).astype(np.int64) for k, s in SCALE.items()}


def encoded(raw, ref):
    """Store integer differences to a complete natural run of the same case."""
    return {k: (x - ref.get(k, 0)).tolist() for k, x in raw.items()}


def curves(folder, report):
    wave, flags = {}, {}
    local = report["local"]
    samples = points() if local is None else [targets(local)]
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "model"
        extract(src)
        table = field(src)
        for p in samples:
            rows = [
                r for r in report["records"] if r["input"] == p.key and r["status"] == "complete"
            ]
            values, io = {}, {}
            for row in rows:
                key = row["key"]
                z = load(trace(folder, key, row), row["n"])
                values[key] = series(z, p, table, row["work"])
                io[key] = {
                    k: z[k]
                    for k in (*prior.SENSORS, *prior.WORDS, "compare_a", "compare_b", "compare_c")
                }
                del z
            for row in rows:
                key = row["key"]
                ref = f"{p.key}-{row['arm']}-n4"
                if ref == key or ref not in values:
                    ref = None
                wave[key] = dict(ref=ref, data=encoded(values[key], values.get(ref, {})))
            for pair in report["pairs"]:
                if pair["input"] == p.key and pair["complete"]:
                    a, d = [pair["paths"][k] for k in "AD"]
                    flags[a] = digital(io[a], io[d])
                    if pair.get("exchange", {}).get("complete"):
                        for role, recipient in zip("XY", (a, d), strict=True):
                            key = f"{p.key}-{pair['arm']}-4to8-{role}"
                            flags[key] = digital(io[recipient], io[key])
    return dict(
        schema=SCHEMA,
        contract=CONTRACT,
        source=report,
        scale=SCALE,
        wave=wave,
        flags=flags,
        bits=PREFIX,
    )


def local_view(folder, spec, jobs):
    targets(spec)
    report = audit(folder, jobs, spec)
    check(line(read(folder / "report.json")) == line(report), "local report changed")
    body = line(curves(folder, report))
    return dict(schema=SCHEMA, payload=body, sha256=digest(body.encode()))


def registered_view(jobs=1):
    return curves(ARCHIVE, verify(jobs=jobs))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--input", type=Path, required=True)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    args = cli.parse_args()
    result = local_view(args.folder, read(args.input), args.jobs)
    with args.output.open("x", encoding="utf8") as fp:
        fp.write(line(result) + "\n")
    print(result["sha256"], args.output)
