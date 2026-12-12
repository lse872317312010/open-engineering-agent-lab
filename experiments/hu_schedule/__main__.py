"""Validate and replay externally supplied task timings without modifying the source kit."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from clock_input import LIMIT, example, parse, summary


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--example", type=Path, help="write a synthetic clock CSV and exit")
    cli.add_argument("--check", type=Path, help="audit an input CSV without running the plant")
    cli.add_argument("--kit", type=Path, default=Path("replay.zip"))
    cli.add_argument("--clock", type=Path, default=Path("clock.csv"))
    cli.add_argument("--out", type=Path, default=Path("board-run"))
    cli.add_argument("--inner", choices=["pi", "hu_dual"], default="hu_dual")
    cli.add_argument("--direction", type=int, choices=[-1, 1], default=-1)
    cli.add_argument("--full", action="store_true")
    args = cli.parse_args()
    if args.example:
        with args.example.open("xb") as f:
            f.write(example())
        print("Synthetic schedule written", args.example)
        return
    with (args.check or args.clock).open("rb") as f:
        raw = f.read(LIMIT + 1)
    print(json.dumps(summary(parse(raw))), flush=True)
    if args.check:
        return
    app = Path(sys.argv[0]).resolve()
    if not app.is_file() or app.suffix != ".zip":
        raise ValueError("use python controller-clock.zip")
    with ZipFile(app) as files, tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        spec = json.loads(files.read("contract.json"))
        with args.kit.open("rb") as f:
            data = f.read(2 * 1024 * 1024)
            if f.read(1) or digest(data) != spec["kit_sha256"]:
                raise ValueError("wrong v78 kit SHA-256")
        from io import BytesIO

        with ZipFile(BytesIO(data)) as source:
            source.extractall(root)
        for name in ["worker.py", "clock_input.py", "clock.patch"]:
            files.extract(name, root)
        subprocess.run(
            ["patch", "--batch", "--forward", "--fuzz=0", "-p1", "-i", "clock.patch"],
            cwd=root,
            check=True,
        )
        (root / "clock.csv").write_bytes(raw)
        out = args.out.resolve()
        out.mkdir(exist_ok=False)
        (out / "clock.csv").write_bytes(raw)
        cmd = [
            sys.executable,
            "-B",
            "worker.py",
            str(out),
            str(args.direction),
            args.inner,
            digest(data),
            digest(app.read_bytes()),
        ]
        env = os.environ | {
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "PYTHONPATH": str(root / "src"),
        }
        subprocess.run(cmd + (["--full"] if args.full else []), env=env, cwd=root, check=True)
        print("Simulated record only", out / "result.json")


if __name__ == "__main__":
    main()
