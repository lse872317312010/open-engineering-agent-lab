"""Export a verified local curve to a browser without bundling executable code."""

import argparse
import json
from pathlib import Path

from period_scope import CONTRACT, digest, dump, read, require
from review_period import review

SCHEMA = "oeal.hu.period-view.v1"
COLUMNS = (
    "angle_deg",
    "stress_nm",
    "gap_nm",
    "domain_j",
    "band_j",
    "elements",
    "newton_iterations",
)


def export(report, rows):
    # The full manifest and native ANS digests live in the evidence, not the chart.
    return dict(
        contract=CONTRACT,
        solver=report["solver_sha256"],
        request=report["local"],
        manifest=report["manifest_sha256"],
        columns=COLUMNS,
        anchors={r["key"]: r["solution"] for r in rows if r["retained"]},
        grids={
            str(g): [[r[k] for k in COLUMNS] for r in rows if r["grid"] == g]
            for g in sorted({r["grid"] for r in rows})
        },
        scans=report["results"]["scans"],
    )


def local_view(folder, local):
    require(local is not None, "use a local input")
    report, rows = review(folder, local, check=True)
    values = json.dumps(
        export(report, rows), allow_nan=False, separators=(",", ":"), sort_keys=True
    )
    return dump(dict(schema=SCHEMA, sha256=digest(values.encode()), body=values))


def registered_view():
    from verify_period import archived

    report, rows = archived()
    body = export(report, rows)
    body["study"] = {k: v for k, v in report["results"].items() if k != "scans"}
    return body


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--input", type=Path, required=True)
    a = p.parse_args()
    data = local_view(a.folder, read(a.input))
    with a.output.open("xb") as f:
        f.write(data)
    print(a.output, len(data), digest(data))
