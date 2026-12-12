"""Build a self-contained deterministic executable and verify all published records."""

import argparse
import hashlib
import io
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from refinement import FILE, PLAN, ROOT, axes, require

APP = ROOT / "refinement.zip"
DEST = ROOT / "evidence"
PARENT = ROOT.parent / "hu_margin/evidence"
LAUNCHER = runpy.run_path(str(ROOT / "__main__.py"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def pack():
    require(sha(PARENT / "review.json") == PLAN["reference_sha256"], "v80 source")
    keep = set(axes({}))
    ref = [
        r
        for r in read(PARENT / "review.json")["cases"]
        if (r["seed"], r["initial_mdeg"], r["direction"]) in keep
    ]
    require(len(ref) == 16 and ref == read(ROOT / "controls.json"), "changed parent controls")
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        for name in ("__main__.py", *LAUNCHER["SOURCES"], "test_refine.py"):
            z.writestr(
                ZipInfo(name),
                (ROOT / name).read_bytes(),
                compress_type=ZIP_DEFLATED,
                compresslevel=9,
            )
        for name, (source, key) in LAUNCHER["PACKAGES"].items():
            file = ROOT.parent / source
            require(sha(file) == PLAN[key], "changed kit " + name)
            z.writestr(ZipInfo(name), file.read_bytes(), compress_type=ZIP_STORED)
    return buf.getvalue()


def link(src, dst):
    if dst.exists():
        raise FileExistsError(dst)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def verify(folder, *args):
    subprocess.run([sys.executable, str(APP), "--verify", "--out", str(folder), *args], check=True)


def merge(parts, folder):
    require(len(parts) == len(axes({})), "supply all four ordered --block folders")
    header = None
    rows = []
    for i, part in enumerate(parts):
        verify(part, "--block", str(i))
        data = read(part / "report.json")
        block = data.pop("cases")
        require(data.pop("settings") == {"block": i}, "out of order")
        require(header is None or header == data, "different protocols")
        header = data
        for r in block:
            link(part / r["trace"], folder / r["trace"])
            rows.append(r)
    (folder / "report.json").write_text(json.dumps(dict(header, cases=rows, settings={})))
    verify(folder, "--sweep")


def archive(source=None):
    require(APP.read_bytes() == pack(), "executable drift")
    if source:
        verify(source, "--sweep")
        DEST.mkdir(exist_ok=False)
        shutil.copyfile(source / "review.json", DEST / "review.json")
    raw = DEST / "review.json"
    data = read(raw)
    require(len(data.pop("blocks")) == 4 and data.pop("summary")["controls"] == 16, "coverage")
    require(data["contract_sha256"] == sha(FILE), "protocol hash")
    old = read(PARENT / "index.json")["files"]
    files = {}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for r in data["cases"]:
            name = r["trace"]
            require(
                Path(name).name == name == r["key"] + ".npz" and name not in files, "duplicate name"
            )
            if r["n"] <= 2:
                path = ROOT.parent / old[name]["path"]
            else:
                path = DEST / name
                if source:
                    link(source / name, path)
            require(sha(path) == r["sha256"], "trace drift " + name)
            link(path, folder / name)
            files[name] = dict(
                path=path.relative_to(ROOT.parent).as_posix(), size=path.stat().st_size
            )
        (folder / "report.json").write_text(json.dumps(data))
        shutil.copyfile(raw, folder / "review.json")
        verify(folder, "--sweep")
    require(len(list(DEST.glob("*.npz"))) == 16 and len(files) == 32, "waveform count")
    index = dict(files=files, app_sha256=sha(APP), review_sha256=sha(raw))
    file = DEST / "index.json"
    if source:
        file.write_text(json.dumps(index, indent=2) + "\n")
    require(read(file) == index, "release index")
    print("Verified 32 trajectories, 16 v80 controls, all switching lattices and 12 grid pairs")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--package", action="store_true")
    group.add_argument("--build", type=Path)
    group.add_argument("--blocks", type=Path, nargs=4)
    args = cli.parse_args()
    if args.package:
        APP.write_bytes(pack())
    elif args.blocks:
        with tempfile.TemporaryDirectory() as tmp:
            merge(args.blocks, Path(tmp))
            archive(Path(tmp))
    else:
        archive(args.build)
