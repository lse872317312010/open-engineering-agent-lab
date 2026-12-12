"""Apply the registered extension to an isolated copy of the immutable three-turn source."""

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "hu_turns" / "evidence" / "replay.zip"


def expand(out):
    plan = json.loads((HERE / "contract.json").read_bytes())
    if hashlib.sha256(BASE.read_bytes()).hexdigest() != plan["parent_kit_sha256"]:
        raise ValueError("three-turn source archive changed")
    out.mkdir(exist_ok=False)
    with ZipFile(BASE) as z:
        for k in z.namelist():
            if k.startswith(("expected/", "anchors/")) and k not in (
                "expected/C/report.json",
                "expected/turns/report.json",
            ):
                continue
            if k not in ("SHA256SUMS", "README.md"):
                z.extract(k, out)
    subprocess.run(
        ["patch", "--batch", "--forward", "-p1", "--fuzz=0", "-i", HERE / "extension.patch"],
        cwd=out,
        check=True,
    )
    extension = out / "experiments/hu_timing"
    extension.mkdir()
    for p in HERE.iterdir():
        if p.suffix in (".py", ".json", ".patch", ".md", ".cpp"):
            shutil.copyfile(p, extension / p.name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    expand(cli.parse_args().out.resolve())
