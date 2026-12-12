"""Materialize a pinned v77 replay and apply only the loss-port extension."""

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "hu_timing" / "evidence" / "replay.zip"


def expand(out):
    plan = json.loads((HERE / "contract.json").read_bytes())
    if hashlib.sha256(BASE.read_bytes()).hexdigest() != plan["parent_kit_sha256"]:
        raise ValueError("v77 kit digest")
    out.mkdir(exist_ok=False)
    with ZipFile(BASE) as z:
        for k in z.namelist():
            if k not in ("SHA256SUMS", "README.md"):
                z.extract(k, out)
    for k, v in plan["p6_sha256"].items():
        if hashlib.sha256((out / "src/oeal" / k).read_bytes()).hexdigest() != v:
            raise ValueError("unexpected P6 revision")
    subprocess.run(
        ["patch", "--batch", "--forward", "-p1", "--fuzz=0", "-i", HERE / "extension.patch"],
        cwd=out,
        check=True,
    )
    ext = out / "experiments/hu_device"
    ext.mkdir()
    for p in HERE.iterdir():
        if p.suffix in (".py", ".json", ".patch", ".md"):
            shutil.copyfile(p, ext / p.name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    expand(cli.parse_args().out.resolve())
