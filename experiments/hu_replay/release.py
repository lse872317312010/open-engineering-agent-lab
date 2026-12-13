"""Reproduce the standalone solver and verify records without network access."""

import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from bind_replay import FILES, materialize
from isolates import require, sha

ROOT = Path(__file__).resolve().parent
PREV = ROOT.parent / "hu_refinement"
APP = ROOT / "fixed-pwm.zip"
DEST = ROOT / "evidence"
PLAN = json.loads((ROOT / "contract.json").read_bytes())


def pack():
    stream = io.BytesIO()
    with ZipFile(stream, "w") as z:
        for name in ("__main__.py", "contract.json", *FILES):
            z.writestr(ZipInfo(name), (ROOT / name).read_bytes(), compress_type=ZIP_DEFLATED)
        for filename, path, key in (
            ("refinement.zip", PREV / "refinement.zip", "parent_app_sha256"),
            ("reference.json", PREV / "evidence/review.json", "parent_review_sha256"),
        ):
            raw = path.read_bytes()
            require(sha(raw) == PLAN[key], "parent drift " + filename)
            z.writestr(
                ZipInfo(filename),
                raw,
                compress_type=ZIP_STORED if filename.endswith("zip") else ZIP_DEFLATED,
            )
    return stream.getvalue()


def controls(folder):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        materialize(APP, root)
        env = os.environ | dict(
            PYTHONPATH=str(root / "src"),
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
        )
        subprocess.run(
            [sys.executable, "-B", "test_records.py", str(folder.resolve())],
            env=env,
            cwd=root,
            check=True,
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    command = cli.add_mutually_exclusive_group()
    command.add_argument("--package", action="store_true")
    command.add_argument("--controls", type=Path)
    args = cli.parse_args()
    if args.package:
        APP.write_bytes(pack())
    require(APP.read_bytes() == pack(), "executable drift")
    print("Verified solver", sha(APP.read_bytes()), flush=True)
    if args.controls:
        controls(args.controls)
