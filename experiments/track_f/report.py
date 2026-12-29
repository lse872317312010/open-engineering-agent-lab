"""Render a verified replay as a self-contained, read-only page with OEAL's P6 chart."""

import argparse
import json
from pathlib import Path

from experiments.track_f.audit import HERE, ROOT
from experiments.track_f.replay import MODELS, replay
from oeal.paper_source import read_json


def _chart():
    template = (ROOT / "reports/p6-dashboard.html").read_text(encoding="utf-8")
    start = template.index("function format(n,d=3)")
    code = template[start:template.index("function initNativeView(V)", start)]
    # P6 uses integer seconds above one second. These studies have subsecond
    # endpoints, fractional currents, and a few very small residuals.
    return code.replace("xmax<1?3:0", "xmax<=1?4:xmax<=20?2:1").replace(
        "Math.abs(y)<.001", "Math.abs(y)<.01"
    ).replace("l:57,r:15", "l:78,r:28")


def build(root: Path, keys=tuple(MODELS)):
    results = replay(root, keys, verify=True)
    studies = {}
    for r in results:
        key = r["key"]
        out = root / key
        record = read_json(root / "ledger" / (r["ledger_object_sha256"] + ".json"))
        files = {name: (out / name).read_bytes().decode("utf-8")
                 for name in r["files"] if name.endswith(".csv")}
        for path in (out / "result.json", out / "view.json", HERE / key / "source.md",
                     HERE / key / "input.json"):
            files[path.name] = path.read_bytes().decode("utf-8")
        studies[key] = {"streams": record["streams"], "files": files}
    payload = {"studies": studies, "license": (ROOT / "LICENSE").read_text(encoding="utf-8"),
               "authorLicense": (HERE / "thermal/AUTHOR-LICENSE.txt").read_text(encoding="utf-8")}
    page = (HERE / "template.html").read_text(encoding="utf-8")
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    page = page.replace("/* OEAL_P6 */", _chart()).replace("<!-- EVIDENCE -->",
                                                         data.replace("<", "\\u003c"))
    with (root / "index.html").open("x", encoding="utf-8", newline="") as output:
        output.write(page)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="existing replay directory")
    parser.add_argument("--paper", choices=MODELS, help="same selection as the replay")
    args = parser.parse_args()
    build(args.output, [args.paper] if args.paper else tuple(MODELS))
