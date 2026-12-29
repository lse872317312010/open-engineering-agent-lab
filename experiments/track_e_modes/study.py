"""Read the pinned E-Joint artifact and generate six independent interventions."""
import hashlib
import io
import json
import platform
import zipfile
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from pathlib import Path

import numpy as np

from benchmarks.track_e import evidence
from benchmarks.track_e.swarm import checkout
from experiments.track_e_joint import drive as d
from experiments.track_e_joint import metrics, reference
from experiments.track_e_joint import study as parent
from experiments.track_e_joint.drive import require
from oeal.agent_tools import record_ledger_object
from oeal.paper_source import read_json

from . import analysis, liu, probe

BASE = "30abaff790eed971b60a5e7352f8bc27dfbc9502"
ARCHIVE = "52f50939b6edea4d9756f2927c6d6d651b828705de489b78f414755c68c8e762"
MANIFEST = "06dfbe08a2a9099a9499f2824d3411491ffb1a552043e45115479a593be5a445"
SOURCE = ("__main__.py", "analysis.py", "linear.py", "liu.py", "probe.py", "study.py",
          "view.html", "README.md", "wang.py")
HERE = Path(__file__).absolute().parent


def identity(owner=None):
    reviewed = parent.identity(list(d.PAPERS), owner)
    require(checkout.ancestor(parent.ROOT, BASE, reviewed["checkout"]["actual_head"]),
            "need reviewed ancestor")
    require(HERE.resolve() == HERE and set(checkout.files(HERE)) == {HERE/k for k in SOURCE},
            "unexpected mode study source")
    return dict(base=BASE, archive_sha256=ARCHIVE, manifest_sha256=MANIFEST,
                joint=reviewed, mode_sources={k: parent.sha(HERE/k) for k in SOURCE})


def archive(path):
    """No extraction. Refuse substitutions before interpreting any archive entry."""
    require(path.is_file() and not path.is_symlink(), "supply OEAL-E-Joint.zip")
    with path.open("rb") as fd:
        digest = hashlib.sha256()
        for part in iter(lambda: fd.read(1024**2), b""):
            digest.update(part)
        require(digest.hexdigest() == ARCHIVE, "different E-Joint archive")
        with zipfile.ZipFile(fd) as zipped:
            used = {}

            def get(name):
                data = zipped.read("OEAL-E-Joint/"+name)
                sha = hashlib.sha256(data).hexdigest()
                require(sha == (MANIFEST if name == "manifest.json" else manifest[name]),
                        "historical digest")
                used[name] = sha
                return data

            manifest = json.loads(get("manifest.json"))
            inputs = json.loads(get("inputs.json"))
            results = json.loads(get("results.json"))
            require(inputs["base"] == parent.PIN and inputs["adapter_sha256"] ==
                    {f: parent.sha(parent.HERE/f) for f in inputs["adapter_sha256"]},
                    "different joint adapter")

            def rows(key, fields, which="inner"):
                raw = io.BytesIO(get(f"traces/{key}/{which}.csv"))
                require(raw.readline().decode().strip().split(",") == fields, "column order")
                return np.loadtxt(raw, delimiter=",", comments=None)

            for law in analysis.HIST:
                key = "nominal_"+law
                item = results["runs"][key]
                x = rows(key, d.INNER)
                ctrl = rows("unloaded_"+law, d.INNER)
                y = rows(key, d.columns(law), "outer") if law in (
                    "modified", "w29", "w29_alt") else None
                other = results["runs"]["limited_"+law]
                effect = metrics.pairs("nominal", law, x, ctrl)
                for field in ("output_effect_peak_rad_s", "motor_effect_peak_rad_s"):
                    reference.check(effect[field], item["intervention"][field], "loaded delta")
                record, series = analysis.observe(law, x, ctrl[d.ON*d.STRIDE:], y)
                ticks = other["intervention"]["common_prefix_ticks"]
                require(record["first_over_075_tick"] == ticks-1, "different limit onset")
                record.update(ledger_source=item["ledger"], metrics=item["metrics"],
                              outcome=item["outcome"], failures=item["failures"], effect=effect,
                              limited=dict(outcome=other["outcome"], failures=other["failures"],
                                           clipped=other["metrics"]["current_limited_ticks"],
                                           freeze=other["intervention"]["on_minus_off_rms"]))
                yield law, record, series
            yield None, dict(selected_sha256=used, old_head=inputs["checkout"]["actual_head"],
                             history={k: dict(gap=m["gap"], layers=m["layers"], url=m["url"])
                                      for k, m in results["by_doi"].items()}), None


def job(item):
    root, key, cfg, verify = item
    folder = root/"traces"/key
    if not verify:
        folder.mkdir()
        direct = probe.simulate(cfg)
    streams, bodies = {}, []
    for offset, prefix in enumerate(("", "off_")):
        for j, (name, fields) in enumerate((("inner", d.INNER), ("outer", probe.header(
                cfg["law"])))):
            path = folder/(prefix+name+".csv")
            if not verify:
                parent.write_csv(path, fields, direct[offset*3+j])
            data = parent.read_csv(path, fields)
            if not verify:
                require(np.array_equal(data, direct[offset*3+j]), "CSV round trip")
            streams[path.name] = parent.stream_meta(fields, data, path, d.H if j else d.TS)
            bodies.append(data)
        path = folder/(prefix+"terminal.json")
        if not verify:
            parent.dump(path, direct[offset*3+2].tolist(), False)
        bodies.append(np.array(json.loads(path.read_bytes())))
    evidence._contents(folder, {*streams, "terminal.json", "off_terminal.json"})
    checks = probe.inspect(cfg, bodies)
    record, series = analysis.observe(key, bodies[0], bodies[3], cfg=cfg)
    return key, record | checks | dict(streams=streams, design=cfg), series


def math_checks():
    return dict(liu=liu.result(), **analysis.constraints(),
                ideal_dob=analysis.ideal_dob(), designs=probe.design())


def run(root, source, jobs, verify=False):
    require(root.absolute() == root.resolve(), "linked output path")
    if verify:
        evidence._contents(root, {"inputs.json", "results.json", "index.html", "ledger",
                                  "traces", "manifest.json"})
        saved = read_json(root/"inputs.json")
    else:
        root.mkdir(parents=True)
        (root/"traces").mkdir()
        (root/"ledger").mkdir()
    owner = saved["joint"]["checkout"]["actual_head"] if verify else None
    origin = identity(owner)
    checks = math_checks()
    runs, signals = {}, {}
    for key, record, series in archive(source):
        if key:
            runs[key], signals[key] = record, series
        else:
            old = record
    runtime = dict(python=platform.python_version(), numpy=version("numpy"),
                   scipy=version("scipy"), jsonschema=version("jsonschema"))
    parent.dump(root/"inputs.json", origin | old | dict(
        designs=checks["designs"], runtime=saved["runtime"] if verify else runtime), verify)
    with ProcessPoolExecutor(jobs) as pool:
        tasks = [(root, k, spec, verify) for k, spec in checks["designs"].items()]
        for key, record, series in pool.map(job, tasks):
            runs[key], signals[key] = record, series
    evidence._contents(root/"traces", set(probe.NEW))
    inputs_sha = parent.sha(root/"inputs.json")
    papers = {}
    for name, keys in analysis.PAPERS.items():
        doi = evidence.PAPERS[name].DOI
        info = old["history"][doi] | dict(name=name, cases=list(keys), **parent.SCOPE)
        body = dict(doi=doi, info=info, inputs_sha256=inputs_sha,
                    cases={k: runs[k] for k in keys}, math=checks)
        tag = record_ledger_object(root/"ledger", body, verify_existing=verify)
        papers[doi] = info | dict(ledger=tag)
    evidence._contents(root/"ledger", {p["ledger"]+".json" for p in papers.values()})
    doc = dict(inputs_sha256=inputs_sha, by_doi=papers, runs=runs, math=checks, **parent.SCOPE)
    parent.dump(root/"results.json", doc, verify)
    inline = json.dumps(dict(summary=doc, series=signals), separators=(",", ":"),
                        ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    html = (HERE/"view.html").read_text(encoding="utf-8").replace("<!--DATA-->", inline)
    if verify:
        require((root/"index.html").read_bytes() == html.encode(), "view mismatch")
    else:
        (root/"index.html").write_bytes(html.encode())
    require(identity(owner) == origin, "source changed during study")
    manifest = {p.relative_to(root).as_posix(): parent.sha(p) for p in sorted(root.rglob("*"))
                if p.is_file() and p != root/"manifest.json"}
    parent.dump(root/"manifest.json", manifest, verify)
    return dict(producer=origin["joint"]["checkout"]["actual_head"],
                execution=checkout.review()["actual_head"], verified=verify, runtime=runtime,
                historical_cases=len(analysis.HIST), interventions=len(probe.NEW),
                new_inner_rows=sum(v["rows"] for r in runs.values()
                                   for k, v in r.get("streams", {}).items()
                                   if k.endswith("inner.csv")),
                manifest_sha256=parent.sha(root/"manifest.json"), **parent.SCOPE)
