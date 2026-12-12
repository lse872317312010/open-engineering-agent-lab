"""Replay a matched pair of current loops, or the registered 72-case sweep."""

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


def verified(archive, expected):
    with archive.open("rb") as src:
        b = src.read(2_000_001)
    if len(b) > 2_000_000 or hashlib.sha256(b).hexdigest() != expected:
        raise ValueError(f"unexpected digest for {archive.name}")
    return ZipFile(io.BytesIO(b))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--kit", type=Path, default=Path("replay.zip"))
    cli.add_argument("--clock-tool", type=Path, default=Path("controller-clock.zip"))
    cli.add_argument("--clock", type=Path)
    cli.add_argument("--sweep", action="store_true")
    cli.add_argument("--angle", type=float, help="mechanical degrees [0,360), resolution 0.001")
    cli.add_argument("--model", choices=["p6", "typ45", "typ80", "max45"])
    cli.add_argument("--direction", type=int, choices=(-1, 1))
    cli.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    cli.add_argument("--full", action="store_true", help="retain large substep NPZ files")
    cli.add_argument("--out", type=Path, default=Path("angle-run"))
    cli.add_argument("--verify", action="store_true", help="re-score the supplied --out folder")
    cli.add_argument("--expect", type=Path, help="compare against a saved review.json")
    cli.add_argument("--portable", action="store_true", help="use declared cross-host checks")
    args = cli.parse_args()
    settings = {}
    if args.sweep:
        if any(x is not None for x in (args.angle, args.model, args.direction, args.clock)):
            cli.error("--sweep uses the registered grid and early schedule only")
    else:
        settings = dict(
            angle=142.15 if args.angle is None else args.angle,
            model=args.model or "typ45",
            direction=args.direction or -1,
        )
    app = Path(sys.argv[0]).resolve()
    src = app.parent
    out = args.out.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name in ("worker.py", "law.py", "contract.json", "review_angle.py"):
            if app.suffix == ".zip":
                with ZipFile(app) as kit:
                    data = kit.read(name)
            else:
                data = (src / name).read_bytes()
            (root / name).write_bytes(data)
        sys.path.insert(0, str(root))
        from law import grid, plan

        grid(**settings)
        with verified(args.kit, plan["kit_sha256"]) as model:
            model.extractall(root)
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
        digest = None
        if args.clock:
            with verified(args.clock_tool, plan["clock_sha256"]) as tool:
                for name in ("clock.patch", "clock_input.py"):
                    tool.extract(name, root)
            from clock_input import LIMIT, parse

            with args.clock.open("rb") as f:
                raw = f.read(LIMIT + 1)
            parse(raw)
            digest = hashlib.sha256(raw).hexdigest()
            (root / "clock.csv").write_bytes(raw)
            subprocess.run(
                ["patch", "--batch", "--forward", "--fuzz=0", "-p1", "-i", "clock.patch"],
                cwd=root,
                check=True,
            )
        request = dict(
            settings=settings,
            jobs=args.jobs,
            full=args.full,
            clock_sha256=digest,
            portable=args.portable,
            expect=str(args.expect.resolve()) if args.expect else None,
        )
        (root / "request.json").write_text(json.dumps(request))
        if not args.verify:
            out.mkdir(exist_ok=False)
            if digest:
                (out / "clock.csv").write_bytes(raw)
        env = os.environ | {
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "PYTHONPATH": str(root / "src"),
        }
        for step in ([] if args.verify else ["worker.py"]) + ["review_angle.py"]:
            subprocess.run([sys.executable, "-B", step, str(out)], env=env, cwd=root, check=True)


if __name__ == "__main__":
    main()
