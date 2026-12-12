"""Paired Hu and PI sensitivity test. No network or agent required."""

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


def pinned(path, digest):
    with path.open("rb") as f:
        b = f.read(2_000_001)
    if len(b) > 2_000_000 or hashlib.sha256(b).hexdigest() != digest:
        raise ValueError(f"wrong SHA-256 for {path}")
    return ZipFile(io.BytesIO(b))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--kit", type=Path, default=Path("replay.zip"))
    cli.add_argument("--adapter", type=Path, default=Path("angle-study.zip"))
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--sweep", action="store_true")
    group.add_argument("--block", type=int, help="one pre-registered seed, for independent replay")
    cli.add_argument("--seed", type=int)
    cli.add_argument(
        "--angle", type=float, help="mechanical degrees [0,360) with 0.001 degree resolution"
    )
    cli.add_argument("--direction", type=int, choices=(-1, 1))
    cli.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    cli.add_argument("--out", type=Path, default=Path("margin-run"))
    cli.add_argument("--full", action="store_true", help="also save substeps and edges")
    cli.add_argument("--verify", action="store_true")
    cli.add_argument("--expect", type=Path, help="saved review.json to compare")
    cli.add_argument(
        "--portable", action="store_true", help="v79 cross-host tolerances with identical verdicts"
    )
    args = cli.parse_args()
    if args.sweep or args.block is not None:
        if any(k is not None for k in (args.seed, args.angle, args.direction)):
            cli.error("custom settings cannot modify the registered matrix")
        settings = {} if args.sweep else dict(seed=args.block)
    else:
        settings = dict(
            seed=args.seed if args.seed is not None else 40423,
            angle=args.angle if args.angle is not None else 3.75,
            direction=args.direction or 1,
        )
    out = args.out.resolve()
    app = Path(sys.argv[0]).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name in (
            "contract.json",
            "margin_protocol.py",
            "margin_worker.py",
            "margin_review.py",
            "anchors.json",
        ):
            if app.suffix == ".zip":
                with ZipFile(app) as src:
                    b = src.read(name)
            else:
                b = (app.parent / name).read_bytes()
            (root / ("margin.json" if name == "contract.json" else name)).write_bytes(b)
        sys.path.insert(0, str(root))
        from margin_protocol import PLAN, axes

        axes(settings)
        with pinned(args.adapter, PLAN["angle_sha256"]) as z:
            for name in ("worker.py", "law.py", "review_angle.py", "contract.json"):
                z.extract(name, root)
        with pinned(args.kit, PLAN["kit_sha256"]) as z:
            z.extractall(root)
        # Same two unambiguous v79 port bindings. No changes to the solver.
        engine = root / "experiments/hu_paired/engine.py"
        body = engine.read_text()
        for old, new in [
            ("from device import Bridge", "from law import package as Bridge"),
            ("Bridge(cell.arm, count)", "Bridge(cell.resistance, count)"),
        ]:
            if body.count(old) != 1:
                raise ValueError("unknown v78 bridge port")
            body = body.replace(old, new)
        engine.write_text(body)
        req = dict(
            settings=settings,
            jobs=args.jobs,
            full=args.full,
            portable=args.portable,
            expect=str(args.expect.resolve()) if args.expect else None,
        )
        (root / "request.json").write_text(json.dumps(req))
        if not args.verify:
            out.mkdir(exist_ok=False)
        env = os.environ | dict(
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            PYTHONPATH=str(root / "src"),
        )
        for name in ([] if args.verify else ["margin_worker.py"]) + ["margin_review.py"]:
            subprocess.run([sys.executable, "-B", name, str(out)], env=env, cwd=root, check=True)


if __name__ == "__main__":
    main()
