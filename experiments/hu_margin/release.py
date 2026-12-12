"""Make the zipapp and verify the raw archive against both parent packages."""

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
DEST = HERE / "evidence"
APP = HERE / "margin-study.zip"
ANGLE = HERE.parent / "hu_angle"
MODEL = HERE.parent / "hu_device/evidence/replay.zip"
PLAN = json.loads((HERE / "contract.json").read_bytes())
M = PLAN["matrix"]
SOURCES = (
    "__main__.py",
    "contract.json",
    "margin_protocol.py",
    "margin_worker.py",
    "margin_review.py",
    "anchors.json",
    "test_margin.py",
)


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_dependencies():
    file = ANGLE / "evidence/review.json"
    check(sha(file) == PLAN["anchor_review_sha256"], "v79 controls")
    check(sha(ANGLE / "angle-study.zip") == PLAN["angle_sha256"], "adapter")
    check(sha(MODEL) == PLAN["kit_sha256"], "engine")
    subset = [
        r
        for r in json.loads(file.read_bytes())["cases"]
        if r["initial_mdeg"] == M["anchor_mdeg"] and r["resistance"] == M["profile"]
    ]
    check(
        len(subset) == 8 and subset == json.loads((HERE / "anchors.json").read_bytes()),
        "anchor selection",
    )


def package():
    out = io.BytesIO()
    with ZipFile(out, "w") as z:
        for name in SOURCES:
            z.writestr(
                ZipInfo(name),
                (HERE / name).read_bytes(),
                compress_type=ZIP_DEFLATED,
                compresslevel=9,
            )
    return out.getvalue()


def verify(folder):
    subprocess.run(
        [
            sys.executable,
            str(APP),
            "--kit",
            str(MODEL),
            "--adapter",
            str(ANGLE / "angle-study.zip"),
            "--verify",
            "--out",
            str(folder),
            "--sweep",
        ],
        check=True,
    )


def link(source, target):
    if target.exists():
        raise FileExistsError(target)
    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


def archive(source):
    check(package() == APP.read_bytes(), "source and zipapp disagree")
    if source:
        verify(source)
        DEST.mkdir(exist_ok=False)
        shutil.copyfile(source / "review.json", DEST / "review.json")
    raw = DEST / "review.json"
    doc = json.loads(raw.read_bytes())
    check(len(doc.pop("comparisons")) == 30 and doc.pop("summary")["cases"] == 120, "coverage")
    files = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for r in doc["cases"]:
            name = r["trace"]
            check(name == r["key"] + ".npz" == Path(name).name and name not in files, "filename")
            shared = r["seed"] == M["anchor_seed"] and r["initial_mdeg"] == M["anchor_mdeg"]
            if shared:
                path = ANGLE / "evidence" / name.removeprefix(f"s{M['anchor_seed']}-")
            else:
                path = DEST / name
                if source:
                    link(source / name, path)
            check(sha(path) == r["sha256"], "waveform " + name)
            files[name] = dict(
                path=path.relative_to(HERE.parent).as_posix(), size=path.stat().st_size
            )
            link(path, root / name)
        (root / "report.json").write_text(json.dumps(doc, allow_nan=False))
        shutil.copyfile(raw, root / "review.json")
        verify(root)
    check(len(list(DEST.glob("*.npz"))) == 112, "wrong number of new trajectories")
    manifest = dict(review_sha256=sha(raw), app_sha256=sha(APP), files=files)
    index = DEST / "index.json"
    if source:
        index.write_text(json.dumps(manifest, indent=2) + "\n")
    check(json.loads(index.read_bytes()) == manifest, "manifest drift")
    print("Verified 120 traces, 30 comparisons, 8 shared controls and all registered claims.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--package", action="store_true")
    group.add_argument("--build", type=Path)
    args = cli.parse_args()
    check_dependencies()
    if args.package:
        APP.write_bytes(package())
    else:
        archive(args.build)
