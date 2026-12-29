"""Replay the additive Track E studies. Each host runs in its own interpreter."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from importlib.util import find_spec
from pathlib import Path

if __package__:
    from .checkout import PAPERS, ROOT, receipt, review
else:
    from checkout import PAPERS, ROOT, receipt, review

PROJECT = ROOT
HERE = Path(__file__).absolute().parent

ENV = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
           PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=os.pathsep.join(["src", "."]))


def call(*args):
    paths = list(map(str, args))
    print("python", *paths, file=sys.stderr, flush=True)
    subprocess.run([sys.executable, *paths], cwd=PROJECT, env=ENV, check=True)


def preflight():
    return review()


def tests(names):
    call("-m", "unittest", "discover", "-s", HERE, "-p", "test_projection.py", "-v")
    for name in names:
        if name == "wang" and find_spec("scipy") is None:
            print("Skipped Wang suite (optional scipy.linalg.expm unavailable)", file=sys.stderr)
            continue
        call("-m", "unittest", "discover", "-s", HERE/name/"closed", "-v")


def extra(name, root, verify, lean):
    d = HERE/name/"closed"
    path = root/"evidence"/name
    c = root/"checks"
    flags = ["--verify"] if verify else []
    if name in ("wang", "zhang"):
        script = "energy_check.py" if name == "wang" else "work_check.py"
        call(d/script, "--output", path, "--report", c/(name+"-energy.json"), *flags)
    if name == "zhang":
        params = [d/"refine.py", "--output", c/"zhang-fine"]
        if not verify:
            call(*params)
        call(*params, "--against", path, "--report", c/"zhang-delta.json", *flags)
    if name == "kahsay":
        params = [d/"precision.py", "--output", c/"kahsay-fine"]
        if not verify:
            call(*params)
        call(*params, "--verify-against", path)
        if lean:
            call(d/"witness.py", "--output", path, "--report", c/"kahsay-pi.json", *flags)
        else:
            print("Kahsay extra PI/Lean witness not invoked. Pass --lean to rerun it.",
                  file=sys.stderr, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=("preflight", "test", "generate", "verify"))
    ap.add_argument("--root", type=Path, help="new root for generation, existing for verification")
    ap.add_argument("--paper", choices=tuple(PAPERS), help="select one paper")
    ap.add_argument("--lean", action="store_true", help="also run Kahsay's PI and Lean witness")
    ap.add_argument("--ui", action="store_true", help="also run headless Chromium regression")
    opts = ap.parse_args()
    if (opts.mode in ("generate", "verify")) != bool(opts.root):
        ap.error("specify --root for generate or verify only")
    names = [opts.paper] if opts.paper else list(PAPERS)
    active = preflight()
    print(json.dumps({"checkout": active}), flush=True)
    if opts.mode == "preflight":
        return
    if opts.mode == "test":
        tests(names)
        return
    if "wang" in names and find_spec("scipy") is None:
        ap.error("Wang generate/verify requires SciPy (recorded 1.15.3) for scipy.linalg.expm")
    root = opts.root.resolve()
    verify = opts.mode == "verify"
    if verify:
        print(json.dumps({"producer": receipt(root, active, True)}), flush=True)
    else:
        root.mkdir(parents=True, exist_ok=False)
        (root/"checks").mkdir()
        (root/"evidence").mkdir()
    flags = ["--verify"] if verify else []
    for name in names:
        call(HERE/name/"closed"/"run.py", "--output", root/"evidence"/name, *flags)
        extra(name, root, verify, opts.lean)
    report = [HERE/"report.py", "--evidence", root/"evidence", "--output", root/"reports"]
    if opts.paper:
        report.extend(["--paper", opts.paper])
    call(*report, *flags)
    if opts.ui:
        with tempfile.TemporaryDirectory(prefix="track-e-ui-") as scratch:
            output = Path(scratch)/"ui.json" if verify else root/"checks"/"ui.json"
            one = ["--paper", opts.paper] if opts.paper else []
            call(HERE/"check_view.py", "--reports", root/"reports", "--output", output, *one)
            print(output.read_text(encoding="utf-8"))
    if preflight() != active:
        raise ValueError("checkout changed during study")
    if not verify:
        receipt(root, active, False)


if __name__ == "__main__":
    main()
