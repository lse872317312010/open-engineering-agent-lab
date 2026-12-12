"""Build a deterministic experiment ZIP and bind all replay records without duplicating v78."""

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
APP = HERE / "angle-study.zip"
DEST = HERE / "evidence"
KIT = HERE.parent / "hu_device/evidence"
SOURCES = (
    "__main__.py",
    "worker.py",
    "review_angle.py",
    "law.py",
    "contract.json",
    "test_angle.py",
)


def app():
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        for name in SOURCES:
            z.writestr(
                ZipInfo(name),
                (HERE / name).read_bytes(),
                compress_type=ZIP_DEFLATED,
                compresslevel=9,
            )
    return buf.getvalue()


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check(ok, why):
    if not ok:
        raise ValueError(why)


def run(out):
    subprocess.run(
        [
            sys.executable,
            str(APP),
            "--sweep",
            "--kit",
            str(KIT / "replay.zip"),
            "--verify",
            "--out",
            str(out),
        ],
        check=True,
    )


def link(source, target):
    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


def archive(source):
    check(APP.read_bytes() == app(), "application or sources changed")
    if source:
        run(source)
        DEST.mkdir(exist_ok=False)
        shutil.copyfile(source / "review.json", DEST / "review.json")
    doc = json.loads((DEST / "review.json").read_bytes())
    rows = doc.pop("comparisons")
    check(len(rows) == 50 and len(doc["cases"]) == 72, "sweep size")
    parent = json.loads((KIT / "index.json").read_bytes())["blocks"]["feedback"]
    legacy = KIT / "feedback/replay.zip"
    check(sha(legacy) == parent["archive_sha256"], "anchor source")
    index = {}
    with tempfile.TemporaryDirectory() as tmp, legacy.open("rb") as archive:
        root = Path(tmp)
        for row in doc["cases"]:
            name = row["trace"]
            check(
                Path(name).name == name == row["key"] + ".npz" and name not in index, "trace path"
            )
            dest = root / name
            if row["resistance"] == "p6":
                anchor = "feedback-" + row["original"] + ".npz"
                offset, size = parent["ranges"][anchor]
                archive.seek(offset)
                dest.write_bytes(archive.read(size))
                index[name] = dict(archive="v78-feedback", offset=offset, size=size)
            else:
                if source:
                    link(source / name, DEST / name)
                link(DEST / name, dest)
                index[name] = dict(archive="v79", size=dest.stat().st_size)
            check(sha(dest) == row["sha256"], "hash " + name)
        (root / "report.json").write_text(json.dumps(doc))
        shutil.copyfile(DEST / "review.json", root / "review.json")
        run(root)
    check(len(list(DEST.glob("*.npz"))) == 64, "trace count")
    info = dict(adapter_sha256=sha(APP), review_sha256=sha(DEST / "review.json"), files=index)
    if source:
        (DEST / "index.json").write_text(json.dumps(info, indent=2) + "\n")
    check(json.loads((DEST / "index.json").read_bytes()) == info, "index")
    print("All 72 NPZ digests, 50 paired comparisons and verification checks passed.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--package", action="store_true")
    group.add_argument("--build", type=Path, help="publish the new verified run, once")
    args = cli.parse_args()
    if args.package:
        APP.write_bytes(app())
    else:
        archive(args.build)
