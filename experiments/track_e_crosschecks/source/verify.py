"""Replay the four independent Track E cross-checks from the pinned OEAL root."""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from package_check import ROOT, checkout, digest, need, verify

PAPERS = ("zhang", "liu", "wang", "kahsay")


def call(*args):
    files = list(map(str, args))
    print("python", *files, file=sys.stderr, flush=True)
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=os.pathsep.join(("src", ".", "tests")))
    subprocess.run([sys.executable, *files], check=True, env=env)


def compare(folder):
    return {f.relative_to(folder).as_posix(): digest(f)
            for f in folder.rglob("*") if f.is_file()}


def run(name):
    d = ROOT / name
    old = ROOT / "legacy"
    call("-m", "unittest", "discover", "-s", d, "-v")
    if name == "zhang":
        call(d/"replay.py", "--output", d/"output", "--verify", "--lean")
        call(d/"rounding.py", "--verify")
    elif name == "liu":
        with tempfile.TemporaryDirectory(prefix="track-e-liu-check-") as tmp:
            dest = Path(tmp)/"native"
            call(d/"replay.py", "--old", old, "--output", d/"evidence", "--verify",
                 "--proof", "--materialize", dest)
            need(compare(dest) == compare(d/"native"), "Liu re-export mismatch")
    elif name == "wang":
        call(d/"wang_timing.py", "--output", d/"evidence", "--verify", "--lean")
        call(d/"observer/check.py", "--output", d/"observer/evidence", "--verify")
    else:
        call(d/"replay.py", "--old", old, "--output", d/"output",
             "--verify", "--recheck-lean")
    print(name, "passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", choices=PAPERS, help="verify one study")
    args = parser.parse_args()
    need(not verify(), "expected cross-check archive")
    checkout()
    call(ROOT/"index_results.py", "--verify")
    for paper in [args.paper] if args.paper else PAPERS:
        run(paper)
