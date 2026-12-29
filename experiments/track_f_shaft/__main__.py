"""Rebuild only the Wróbel stress-transfer diagnosis and engineering candidates."""

import argparse
import csv
import json
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments import track_f_checkout as checkout
from experiments.track_f.audit import ROOT, check_checkout, sha
from experiments.track_f.wrobel.model import DOI
from experiments.track_f_engineering import replay as parent
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.studies import signal_unit, stream

from . import cause, control, reach, reference, view

HERE = Path(__file__).resolve().parent
DRIVE = "452862b56de8547e36a8e6e0f033923a0600fad1578a67d1f0fbaa4e15a0230b"
ARCHIVE = "7c8321ab7b121b79ba500d75212879a875d4f4a3e50ad35aafe52c11cb2d1d52"
CLOCKS = {
    "native": "At k record issued/applied command and held load. SI and pu states at k+1.",
    "decisions": "MPC at k. Next shaft at k+1. Margin over all monitored stages. No PI.",
    "monitor": "Original proposal before handover. Only the first command is committed.",
    "contrasts": "Delayed legacy pre-state k, one-step shaft at k+1. Mask when completed=0.",
    "feasibility": "Question at k. Only future endpoints. Pending ignored when queued=0.",
    "windows": "Plan at k, stage j covers [k+j-1,k+j]. Only the queued input is applied now.",
}


def _source(owner, scope):
    src = parent._provenance(owner, scope)
    if src["code"]["experiments/track_f_engineering/drive.py"] != DRIVE:
        raise ValueError("unreviewed transfer baseline")
    files = [HERE/p for p in ("__main__.py", "bounds.py", "cause.py", "control.py",
                               "interval.py", "panel.js", "reach.py", "reference.py", "view.py")]
    names = [p.relative_to(ROOT).as_posix() for p in files]
    # As in the parent entry, allow a complete review overlay or fully tracked sources.
    tracked = checkout._git(ROOT, "ls-tree", "-r", "HEAD", "--", *names).splitlines()
    if (any(p.resolve() != p for p in files) or (tracked and (
            [line.split()[2] for line in tracked] !=
            checkout._git(ROOT, "hash-object", "--no-filters", "--", *names).splitlines()
            or checkout._git(ROOT, "diff", "--cached", "--name-only", "HEAD", "--", *names)))):
        raise ValueError("modified or partial shaft source")
    src["code"].update({k: sha(p) for k, p in zip(names, files, strict=True)})
    src["historical_drive_csv_sha256"] = ARCHIVE
    return src


def _save(root, name, samples):
    path = f"data/{name}.csv"
    cols = list(samples[0])
    with (root/path).open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=cols, lineterminator="\n")
        writer.writeheader()
        writer.writerows(samples)
    rows = parent.read_trace(root/path)
    si = [c for c in cols if c.endswith(("_s", "_nm", "_rad"))]
    units = [signal_unit(c) if c in si else "pu" if c.endswith("_pu") else "1" for c in cols]
    projection = stream(si, [[r[c] for c in si] for r in rows], CLOCKS[name])
    return rows, dict(origin=path, columns=cols, units=units, sample_count=len(rows),
                      sample_semantics=CLOCKS[name], sha256=sha(root/path),
                      si_columns=si, si_sha256=document_hash(projection))


def _metrics(traces, stops):
    result = {}
    pi = [r for r in traces["native"] if r["mode"] == control.MODES.index("pi")]

    def scores(rows):
        return dict(peak_shaft_pu=max(abs(r["shaft_pu"]) for r in rows),
                    speed_violations=sum(r["speed_margin_pu"] < 0 for r in rows),
                    shaft_violations=sum(r["shaft_margin_pu"] < 0 for r in rows),
                    load_mae_pu=sum(abs(r["w2_pu"]-r["target_pu"]) for r in rows)/len(rows))

    for i, mode in enumerate(control.MODES):
        rows = [r for r in traces["native"] if r["mode"] == i]
        dec = [r for r in traces["decisions"] if r["mode"] == i]
        win = [r for r in traces["windows"] if r["mode"] == i]
        info = dict(ticks=len(rows), complete=mode not in stops, **scores(rows))
        if mode != "legacy_d0" and mode != "pi":
            info["same_prefix_pi"] = scores(pi[:len(rows)])
        if dec:
            info["min_forecast_margin_pu"] = min(min(r["shaft_margin_pu"], r["speed_margin_pu"])
                                                 for r in dec)
        if win:
            info.update(filtered_pairs=int(sum(r["center_pairs"]-r["feasible_pairs"] for r in dec)),
                        vertex_peak_pu=max(r["corner_peak_shaft_pu"] for r in win),
                        envelope_peak_pu=max(r["bound_shaft_pu"] for r in win))
            for c in ("sensor_sufficient_pu", "sensor_contact_pu"):
                critical = min(win, key=lambda row, col=c: row[col])
                info[c] = {field: critical[field] for field in ("tick", "stage", c)}
        result[mode] = info
    return result


def _generate(root, owner):
    scope, _ = parent.base.catalogue(DOI)
    info = scope["wrobel"]
    src = _source(owner, scope)
    root.mkdir(parents=True, exist_ok=False)
    (root/"data").mkdir()
    (root/"ledger").mkdir()
    _write_json(root/"provenance.json", src)
    traces, stops, params, contrasts = control.run()
    descriptors = {}
    traces["feasibility"], certs = reach.run(traces, stops)
    for name in traces:
        traces[name], descriptors[name] = _save(root, name, traces[name])
    _write_json(root/"data/witnesses.json", {"by_csv_row": certs})
    # All independent checks consume round-tripped numeric files.
    checks, windows = reference.check(traces, stops, params)
    checks["contrasts"] = cause.verify(traces["contrasts"])
    checks["reachability"] = reach.verify(traces, stops,
        read_json(root/"data/witnesses.json")["by_csv_row"])
    traces["windows"], descriptors["windows"] = _save(root, "windows", windows)
    report = dict(parameters=params, rejections=stops, metrics=_metrics(traces, stops),
                  contrasts=contrasts, independent=checks, protocol=view.PROTOCOL)
    _write_json(root/"data/report.json", report)
    entry = dict(schema="oeal.track-f-shaft/1", key="wrobel", doi=DOI, **parent.LIMITS,
                 backend="oeal.native", actual_head=owner["actual_head"],
                 base_commit=owner["evidence_base"], provenance_sha256=document_hash(src),
                 source_sha256=info["source_sha256"], input_sha256=info["component_input_sha256"],
                 native_csv="data/native.csv", native_trace_sha256=descriptors["native"]["sha256"],
                 sample_count=len(traces["native"]), raw_sha256=document_hash(descriptors),
                 report="data/report.json", report_sha256=sha(root/"data/report.json"),
                 witnesses="data/witnesses.json", witnesses_sha256=sha(root/"data/witnesses.json"),
                 scope=view.SCOPE, missing=info["missing"], sources=info["sources"])
    record = entry | dict(streams=descriptors)
    digest = record_ledger_object(root/"ledger", record)
    record_ledger_object(root/"ledger", record, verify_existing=True)
    result = entry | dict(ledger_object_sha256=digest, ledger=f"ledger/{digest}.json",
                          html="index.html", view="view.json", result="result.json")
    _write_json(root/"result.json", result)
    _write_json(root/"index.json", dict(schema="oeal.track-f-shaft-index/1", by_doi={DOI: result}))
    _write_json(root/"view.json", view.project(result, descriptors))
    (root/"index.html").write_bytes(view.page(result, report, traces).encode("utf-8"))
    _write_json(root/"manifest.json", parent.base._files(root))
    return result


def replay(root, *, verify=False):
    if (Path.cwd().resolve() != ROOT or root.is_symlink()
            or any(root.resolve().is_relative_to(ROOT/p) for p in ("experiments", "src"))):
        raise ValueError("choose separate output from OEAL root")
    owner = check_checkout()
    if not owner["synthetic_benchmark"] or find_spec("scipy") is None:
        raise ValueError("requires benchmark checkout and optional SciPy dependency")
    if not verify:
        return _generate(root, owner)
    files = parent.base._files(root)
    if files != read_json(root/"manifest.json"):
        raise ValueError("changed shaft evidence")
    receipt = checkout.producer(owner, read_json(root/"provenance.json")["checkout"]["actual_head"])
    with TemporaryDirectory() as directory:
        fresh = Path(directory)/"recomputed"
        result = _generate(fresh, receipt)
        if files != parent.base._files(fresh) or sha(root/"manifest.json") != sha(
                fresh/"manifest.json"):
            raise ValueError("shaft evidence differs from source-bound replay")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay(args.output, verify=args.verify)
    print(json.dumps(dict(actual_checkout=check_checkout()["actual_head"],
                          producer=result["actual_head"], verified=args.verify,
                          doi=DOI, native_holds=result["sample_count"],
                          ledger=result["ledger_object_sha256"]), indent=2))


if __name__ == "__main__":
    main()
