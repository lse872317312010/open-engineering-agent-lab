"""Replay the four-grid Hu / PI study from pinned OEAL packages."""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

SOURCES = ("contract.json", "refinement.py", "refine_run.py", "refine_review.py", "controls.json")
PACKAGES = {
    "replay.zip": ("hu_device/evidence/replay.zip", "model_sha256"),
    "angle-study.zip": ("hu_angle/angle-study.zip", "angle_sha256"),
    "margin-study.zip": ("hu_margin/margin-study.zip", "margin_sha256"),
}


def source(app, name):
    if app.suffix == ".zip":
        with ZipFile(app) as z:
            return z.read(name)
    if name in PACKAGES:
        return (app.parent.parent / PACKAGES[name][0]).read_bytes()
    return (app.parent / name).read_bytes()


def adapt(root):
    # The 4x clock resolution is shared by capture, its independent check, and
    # the balance audit. Guard each binding against unexpected source changes.
    old = "204800"
    new = "819200"

    def bind(name, a, b, n=1):
        path = root / name
        txt = path.read_text()
        if txt.count(a) != n:
            raise ValueError(f"unrecognized binding {name} {a}")
        path.write_text(txt.replace(a, b))

    drive = "experiments/hu_paired/engine.py"
    bind(drive, "from device import Bridge", "from law import package as Bridge")
    bind(drive, "Bridge(cell.arm, count)", "Bridge(cell.resistance, count)")
    bind(drive, "cell.n in (1, 2)", "cell.n in (1, 2, 4, 8)")
    bind("experiments/hu_paired/dwell.cpp", "(n!=1 && n!=2)", "(n!=1 && n!=2 && n!=4 && n!=8)")
    check = "experiments/hu_motion/audit.py"
    bind(check, "case[-2] in (1, 2)", "case[-2] in (1, 2, 4, 8)")
    bind(check, old, new, 2)
    bind("experiments/hu_timing/probe.cpp", old, new)
    bind("experiments/hu_timing/probe_check.py", old, new, 2)
    bind("experiments/hu_timing/timing_kernel.py", old, new)
    bind("experiments/hu_timing/timing_kernel.py", "* 10240", "* 40960")
    # v79 uses v78 only as a schema for typ45. Fine grids have no v78 anchor.
    for name in ("worker.py", "review_angle.py"):
        bind(
            name,
            "REF[BASE[c.direction, c.inner, c.n].key]",
            "REF[BASE[c.direction, c.inner, min(c.n, 2)].key]",
        )
    bind(
        "worker.py",
        "    z = bench.run(c)",
        "    from refinement import subdivisions\n    z = bench.run(c)\n"
        "    times = subdivisions(z['edge_end_s'], c.n)",
    )
    bind(
        "worker.py",
        "        original=c.original,",
        "        lattice=times,\n        original=c.original,",
    )


def stage(app, root):
    for name in SOURCES:
        (root / ("refinement.json" if name == "contract.json" else name)).write_bytes(
            source(app, name)
        )
    plan = json.loads((root / "refinement.json").read_bytes())
    for name, (_, key) in PACKAGES.items():
        data = source(app, name)
        if hashlib.sha256(data).hexdigest() != plan[key]:
            raise ValueError("SHA-256 mismatch " + name)
        with ZipFile(io.BytesIO(data)) as z:
            if name == "replay.zip":
                z.extractall(root)
            elif name == "angle-study.zip":
                for file in ("worker.py", "review_angle.py", "contract.json", "law.py"):
                    z.extract(file, root)
            else:
                for file in (
                    "margin_worker.py",
                    "margin_review.py",
                    "margin_protocol.py",
                    "anchors.json",
                ):
                    z.extract(file, root)
                (root / "margin.json").write_bytes(z.read("contract.json"))
    adapt(root)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    matrix = cli.add_mutually_exclusive_group()
    matrix.add_argument("--sweep", action="store_true")
    matrix.add_argument("--block", type=int, choices=range(4), help="one registered block")
    cli.add_argument("--angle", type=float, help="mechanical degrees, millidegree precision")
    cli.add_argument("--seed", type=int)
    cli.add_argument("--direction", type=int, choices=(-1, 1))
    cli.add_argument("--jobs", type=int, choices=(1, 2), default=1)
    cli.add_argument("--full", action="store_true", help="also save all edge arrays, large")
    cli.add_argument("--verify", action="store_true", help="re-score saved traces in --out")
    cli.add_argument("--expect", type=Path, help="compare against reference review.json")
    cli.add_argument("--portable", action="store_true", help="apply v80 cross-host controls")
    cli.add_argument("--out", type=Path, default=Path("refinement-run"))
    a = cli.parse_args()
    if a.sweep or a.block is not None:
        if any(v is not None for v in (a.angle, a.seed, a.direction)):
            cli.error("cannot alter a registered block")
        settings = {} if a.sweep else {"block": a.block}
    else:
        settings = dict(
            angle=a.angle if a.angle is not None else 3.75,
            seed=a.seed if a.seed is not None else 67391,
            direction=a.direction or 1,
        )
    out = a.out.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        stage(Path(sys.argv[0]).resolve(), root)
        sys.path.insert(0, str(root))
        from refinement import axes

        axes(settings)
        request = dict(
            settings=settings,
            full=a.full,
            jobs=a.jobs,
            portable=a.portable,
            expect=str(a.expect.resolve()) if a.expect else None,
        )
        (root / "request.json").write_text(json.dumps(request))
        if not a.verify:
            out.mkdir(exist_ok=False)
        env = os.environ | dict(
            PYTHONPATH=str(root / "src"),
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
        )
        for file in ([] if a.verify else ["refine_run.py"]) + ["refine_review.py"]:
            subprocess.run([sys.executable, "-B", file, str(out)], cwd=root, env=env, check=True)


if __name__ == "__main__":
    main()
