"""Track E crosschecks. Archive-free samples or one pinned historical readback."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path

from benchmarks.track_e.swarm import checkout

from . import archive_audit as audit
from .archive import (
    CLOSED,
    CROSS,
    HERE,
    SUFFIXES,
    checked_zip,
    compare,
    locked,
    stage_sources,
)

ROOT = checkout.ROOT


def env(*paths):
    clean = {k: v for k, v in os.environ.items()
             if not k.startswith(("GIT_", "PYTHON", "OEAL_"))}
    return dict(clean, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
                OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1",
                PYTHONPATH=os.pathsep.join(map(str, paths)))


def ready():
    active = checkout.review()
    meta = locked()
    current = {n: audit.digest((HERE / n).read_bytes())
               for n in ("__main__.py", "archive.py", "samples.py", "archive.json")}
    return active | {"entry_sha256": checkout.seal(current)}, meta


def sample(paper, lean):
    command = [sys.executable, HERE / "samples.py", paper]
    if lean:
        command.append("--lean")
    with tempfile.TemporaryDirectory(prefix="oeal-e-sample-") as tmp:
        stage_sources(Path(tmp))
        settings = env(Path(tmp) / paper, ROOT / "src", ROOT)
        return json.loads(subprocess.check_output(command, cwd=ROOT, env=settings))


def replay(z, paper):
    # No argument path ever selects generation. Keep the archive's original HEAD check.
    with tempfile.TemporaryDirectory(prefix="oeal-e-") as tmp:
        stage = Path(tmp)
        work = stage / "oeal"
        code = stage / CROSS
        stage_sources(code)
        for info in z.infolist():
            dest = stage / info.filename
            rel = dest.relative_to(code)
            audit.require(".." not in rel.parts, "invalid path")
            if rel.suffix not in SUFFIXES:
                z.extract(info, stage)
        settings = env("src", ".", "tests")
        subprocess.run(["git", "clone", "-q", "--no-checkout", "--local", "--no-hardlinks",
                        ROOT, work], check=True, env=settings)
        subprocess.run(["git", "checkout", "-q", "--detach", audit.PIN],
                       cwd=work, env=settings, check=True)
        subprocess.run([sys.executable, code / "verify.py", "--paper", paper], cwd=work,
                       env=settings, check=True, stdout=sys.stderr)
        return dict(verified_at=audit.PIN, paper=paper, action="historical_verify")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("preflight", "smoke", "check", "replay"))
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--paper", choices=checkout.PAPERS)
    group.add_argument("--doi", help="one exact Track E DOI")
    parser.add_argument("--lean", action="store_true", help="rerun proofs with smoke")
    parser.add_argument("--archive", type=Path, help="original OEAL-E-Crosschecks.zip")
    parser.add_argument("--closed", type=Path, help="also link the original OEAL-E-Closed.zip")
    args = parser.parse_args()
    if args.mode in ("check", "replay") and not args.archive:
        parser.error("--archive is required for check and replay")
    if args.mode == "preflight" and args.archive:
        parser.error("use check to read an external archive")
    if args.closed and args.mode != "check":
        parser.error("--closed is for check only")
    if args.lean and args.mode != "smoke":
        parser.error("--lean is for smoke only. Historical replay always uses Lean")
    if args.mode == "replay" and not (args.paper or args.doi):
        parser.error("select one paper or DOI for historical replay")
    active, meta = ready()
    papers = {doi: p for doi, p in meta["by_doi"].items()
              if args.doi in (None, doi) and args.paper in (None, p["name"])}
    if not papers:
        parser.error("unknown Track E DOI")
    if args.archive and sys.version_info < (3, 11):
        parser.error("archive checks require Python 3.11+")
    deps = []
    if args.mode in ("smoke", "replay"):
        names = {item["name"] for item in papers.values()}
        if "kahsay" in names or (args.mode == "replay" and "zhang" in names):
            deps.append(("scipy", "SciPy 1.15.3"))
        if names & {"wang", "kahsay"} or args.mode == "replay":
            deps.append(("PIL", "Pillow 13.0.0"))
        for dep, label in deps:
            if find_spec(dep) is None:
                parser.error("selected research checks require " + label)
        if (args.lean or args.mode == "replay") and not shutil.which("lean"):
            parser.error("selected checks require Lean 4.29.0")
        if "liu" in names and not shutil.which("patch"):
            parser.error("Liu pulse checks require GNU patch")
    out = dict(mode=args.mode, checkout=active, expected_archives=meta["archives"],
               original_adapter=meta["original_adapter"], scientific_acceptance="not_evaluated",
               author_reproduction=False, hardware_experiment=False,
               historical_by_doi=papers, checked_members={}, samples={})
    if args.mode in ("smoke", "replay"):
        packages = ["numpy", "jsonschema"]
        packages.extend("Pillow" if dep == "PIL" else dep for dep, _ in deps)
        out["runtime"] = dict(python=sys.version.split()[0], **{p: version(p) for p in packages})
    if args.mode == "smoke":
        for doi, item in papers.items():
            data = sample(item["name"], args.lean)
            audit.require(data["doi"] == doi and data["adapter_base"] == meta["original_adapter"],
                          "wrong sample")
            out["samples"][doi] = data["sample"]
    for path, stem in ((args.archive, CROSS), (args.closed, CLOSED)):
        if path:
            with checked_zip(path, meta, stem) as (z, count):
                out["checked_members"][stem] = count
                if args.mode == "smoke":
                    out["compared_to_archive"] = {
                        doi: compare(z, papers[doi]["name"], data)
                        for doi, data in out["samples"].items()}
                if args.mode == "replay":
                    out["readback"] = replay(z, next(iter(papers.values()))["name"])
    audit.require(ready() == (active, meta), "source changed during run")
    print(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
