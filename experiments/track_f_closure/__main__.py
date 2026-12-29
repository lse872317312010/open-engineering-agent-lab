"""Build, regenerate or independently audit the four isolated Track F checks."""

import argparse
import csv
import json
import re
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments import track_f_checkout as checkout
from experiments.track_f.audit import ROOT, check_checkout, sha
from experiments.track_f_engineering import replay as parent
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.studies import signal_unit, stream

from . import inputs, view
from .sources import MODELS, REVIEWED_HEAD, boundary

HERE = Path(__file__).resolve().parent
LOCAL = ("__main__.py", "encoder.py", "heat.py", "inputs.py", "magnet.py", "oltem.py", "shaft.py",
         "sources.py", "view.py", "Balance.lean", "README.md")
IMPORTS = ("benchmarks/f_tnn_real_data.py", "benchmarks/paper_replay_evidence.py",
           "experiments/track_f_shaft/control.py", "experiments/track_f_shaft/cause.py",
           "experiments/track_f_shaft/interval.py")


def _source(owner, scope, input_info):
    def git(*args):
        return checkout._git(ROOT, *args)

    src = parent._provenance(owner, scope)
    git("merge-base", "--is-ancestor", REVIEWED_HEAD, owner["actual_head"])
    # Pin the imported producer dependencies separately from OEAL's historical native base.
    # Ordinary additions to unrelated modules do not affect this list.
    files = [*(ROOT/p for p in IMPORTS), *(HERE/p for p in LOCAL)]
    local = [p.relative_to(ROOT).as_posix() for p in files if p.parent == HERE]
    if any(p.resolve() != p for p in files):
        raise ValueError("redirected closure source")
    old = git("ls-tree", "-r", REVIEWED_HEAD, "--", *IMPORTS)
    if (git("ls-tree", "-r", "HEAD", "--", *IMPORTS) != old
            or len(old.splitlines()) != len(IMPORTS)
            or git("diff", "--cached", "--name-only", "HEAD", "--", *IMPORTS)):
        raise ValueError("changed imported experiment")
    prior = git("ls-tree", "-r", "HEAD", "--", *local)
    if prior and (len(prior.splitlines()) != len(local)
                  or git("diff", "--cached", "--name-only", "HEAD", "--", *local)):
        raise ValueError("partial or staged closure source")
    lines = old.splitlines()+prior.splitlines()
    paths = [line.split("\t")[1] for line in lines]
    if git("hash-object", "--no-filters", "--", *paths).splitlines() != [
            line.split()[2] for line in lines]:
        raise ValueError("modified closure dependency")
    src["code"].update({p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(files)})
    src.update(reviewed_head=REVIEWED_HEAD, input=input_info,
               frozen_adapter_sha256=checkout.LIVE)
    return src


def _csv(root, name, samples, units, semantics, archive):
    if not re.fullmatch("[a-z_]+", name):
        raise ValueError("invalid stream name")
    rel = "data/"+name+".csv"
    if archive is None:
        with (root/rel).open("x", encoding="utf-8", newline="") as fp:
            writer = csv.DictWriter(fp, fieldnames=list(units), lineterminator="\n")
            writer.writeheader()
            writer.writerows(samples[name])
    else:
        (root/rel).write_bytes((archive/rel).read_bytes())
    rows = parent.read_trace(root/rel)
    if list(rows[0]) != list(units):
        raise ValueError("changed signal layout")
    si = []
    for c, unit in units.items():
        try:
            if signal_unit(c) == unit:
                si.append(c)
        except ValueError:
            continue
    # Custom units such as µK, Wb and per unit remain in the full descriptor.
    study = stream(si, [[r[c] for c in si] for r in rows], semantics) if si else None
    return rows, dict(origin=rel, columns=list(units), units=list(units.values()),
                      sample_count=len(rows), sample_semantics=semantics,
                      sha256=sha(root/rel), si_columns=si,
                      si_sha256=document_hash(study) if si else None)


def _paper(root, src, key, info, data, archive):
    name, primary, title = MODELS[key]
    model = import_module(f"{__package__}.{name}")
    args = (data,) if key in ("thermal", "sheng") else ()
    path = "data/"+name+".json"
    if archive is None:
        samples, report = model.run(*args)
        if set(samples) != set(report["units"]):
            raise ValueError("unexpected generated streams")
    else:
        samples, report = None, read_json(archive/path)
    _write_json(root/path, report)
    report = read_json(root/path)
    rows, desc = {}, {}
    for stem, units in report["units"].items():
        clock = view.STREAMS[stem][1]
        rows[stem], desc[stem] = _csv(root, stem, samples, units, clock, archive)
    checks = model.verify(rows, report, *args)
    if not checks or report.get("doi", info["doi"]) != info["doi"]:
        raise ValueError("missing independent reference or wrong DOI")
    entry = parent.LIMITS | boundary(key, info, src["input"]) | dict(
        schema="oeal.track-f-closure/1", key=key, doi=info["doi"], title=title,
        backend="oeal.native", study=name, actual_head=src["checkout"]["actual_head"],
        base_commit=src["checkout"]["evidence_base"], reviewed_head=REVIEWED_HEAD,
        provenance_sha256=document_hash(src), report=path, report_sha256=sha(root/path),
        native_csv=desc[primary]["origin"], native_trace_sha256=desc[primary]["sha256"],
        sample_count=len(rows[primary]), raw_sha256=document_hash(desc),
        scope=report["scope"], reference=model.__name__+".verify", csv_rechecked=True,
        findings=view.findings(key, report),
    )
    record = entry | dict(streams=desc)
    digest = record_ledger_object(root/"ledger", record)
    record_ledger_object(root/"ledger", record, verify_existing=True)
    result = entry | dict(ledger_object_sha256=digest, ledger=f"ledger/{digest}.json",
                          html=key+"/index.html", result=key+"/result.json", view=key+"/view.json")
    (root/key).mkdir()
    _write_json(root/result["result"], result)
    _write_json(root/result["view"], view.project(result, desc))
    (root/result["html"]).write_bytes(view.page(result, report, desc, rows).encode())
    return result, checks


def _build(root, src, scope, data, archive=None):
    root.mkdir(parents=True, exist_ok=False)
    (root/"data").mkdir()
    (root/"ledger").mkdir()
    # Preserve the producer's environment labels only during portable CSV consumption.
    # All source digests, data identity, views, descriptors and ledgers are re-bound.
    if archive is not None:
        previous = read_json(archive/"provenance.json")
        for name in ("python", "numpy", "scipy"):
            if not isinstance(previous[name], str) or not previous[name]:
                raise ValueError("missing producer version")
            src[name] = previous[name]
    _write_json(root/"provenance.json", src)
    results, checks = {}, {}
    for key, info in scope.items():
        results[info["doi"]], checks[key] = _paper(root, src, key, info, data, archive)
    index = dict(schema="oeal.track-f-closure-index/1", by_doi=results, input=src["input"],
                 actual_head=src["checkout"]["actual_head"], reviewed_head=REVIEWED_HEAD)
    _write_json(root/"index.json", index)
    (root/"index.html").write_bytes(view.index(index).encode())
    _write_json(root/"manifest.json", parent.base._files(root))
    return results, checks


def replay(root, doi=None, *, notebook=None, dataset=None, action="run"):
    if (action not in {"run", "verify", "audit"} or Path.cwd().resolve() != ROOT
            or root.is_symlink() or any(root.resolve().is_relative_to(ROOT/p)
                                        for p in ("experiments", "src", ".git"))):
        raise ValueError("invalid action or choose separate evidence outside the source")
    receipt = check_checkout()
    if not receipt["synthetic_benchmark"]:
        raise ValueError("requires the reviewed Track F benchmark")
    scope, _ = parent.base.catalogue(doi)
    if (notebook or dataset) and not ({"thermal", "sheng"} & scope.keys()):
        raise ValueError("temperature source with non-thermal DOI")
    data, source = inputs.load(notebook=notebook, dataset=dataset)
    if action == "run":
        owner = receipt
    else:
        manifest = parent.base._files(root)
        if manifest != read_json(root/"manifest.json"):
            raise ValueError("changed closure evidence")
        previous = read_json(root/"provenance.json")
        if source != previous["input"]:
            raise ValueError("supply the same verified observation source")
        owner = checkout.producer(receipt, previous["checkout"]["actual_head"])
    src = _source(owner, scope, source)
    env = {k: src[k] for k in ("python", "numpy", "scipy")}
    if action == "run":
        results, checks = _build(root, src, scope, data)
    else:
        with TemporaryDirectory() as folder:
            fresh = Path(folder)/"fresh"
            results, checks = _build(fresh, src, scope, data, root if action == "audit" else None)
            if (manifest != parent.base._files(fresh)
                    or sha(root/"manifest.json") != sha(fresh/"manifest.json")):
                raise ValueError("closure evidence differs from "+action)
    return dict(action=action, consumer=env, actual_head=receipt["actual_head"],
                producer=owner["actual_head"], observations=source, independent=checks,
                ledgers={d: r["ledger_object_sha256"] for d, r in results.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--doi", help="one of the four Track F papers")
    src = parser.add_mutually_exclusive_group()
    src.add_argument("--notebook", type=Path, help="exact pinned printed data notebook")
    src.add_argument("--dataset", type=Path, help="exact measures_v2.csv")
    task = parser.add_mutually_exclusive_group()
    task.add_argument("--verify", action="store_const", dest="action", const="verify",
                      help="fresh generation and exact file comparison")
    task.add_argument("--audit", action="store_const", dest="action", const="audit",
                      help="independent numeric CSV checks and artifact bindings")
    args = parser.parse_args()
    result = replay(args.output, args.doi, notebook=args.notebook, dataset=args.dataset,
                    action=args.action or "run")
    print(json.dumps(result, indent=2, allow_nan=False, ensure_ascii=False))


if __name__ == "__main__":
    main()
