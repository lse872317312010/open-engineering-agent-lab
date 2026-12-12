"""Bind a self-contained, range-readable three-turn archive to its source and raw records."""

import argparse
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from prepare import HERE, expand

DEST = HERE / "evidence"
ARCHIVE = DEST / "replay.zip"
INDEX = DEST / "index.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inspect(folder):
    with ZipFile(ARCHIVE) as z, ARCHIVE.open("rb") as stream:
        names = z.namelist()
        require(len(names) == len(set(names)), "duplicate entry")
        report = json.loads(z.read("expected/turns/report.json"))
        root = "expected/turns/"
        expected = {root + "report.json"}
        ranges = {}
        for row in report["cases"]:
            trace = row["trace"]
            require(Path(trace).name == trace and trace.endswith(".npz"), "trace name")
            name = root + trace
            info = z.getinfo(name)
            require(info.compress_type == ZIP_STORED, "need stored npz")
            stream.seek(info.header_offset)
            head = stream.read(30)
            require(head[:4] == b"PK\x03\x04", "bad header")
            start = info.header_offset + 30 + sum(struct.unpack_from("<HH", head, 26))
            stream.seek(start)
            require(digest(stream.read(info.file_size)) == row["sha256"], "range hash")
            ranges[trace] = [start, info.file_size]
            expected.add(name)
        require(len(ranges) == 24, "missing cases")
        sources = {f.relative_to(folder).as_posix(): f for f in folder.rglob("*") if f.is_file()}
        require(set(names) == set(sources) | expected | {"SHA256SUMS"}, "unbound archive entry")
        manifest = ""
        for name in sorted(set(names) - {"SHA256SUMS"}):
            payload = z.read(name)
            if name in sources:
                require(payload == sources[name].read_bytes(), "stale source " + name)
            manifest += f"{digest(payload)}  {name}\n"
        require(z.read("SHA256SUMS") == manifest.encode(), "incomplete checksums")
        z.extractall(folder)
    subprocess.run(
        [sys.executable, "-B", "experiments/hu_turns/review.py", "expected/turns"],
        cwd=folder,
        check=True,
    )
    return dict(
        archive_sha256=digest(ARCHIVE.read_bytes()),
        archive_bytes=ARCHIVE.stat().st_size,
        ranges=ranges,
    )


def build(folder, records):
    paths = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file()}
    paths["expected/turns/report.json"] = records / "report.json"
    for name in json.loads((records / "report.json").read_bytes())["cases"]:
        file = name["trace"]
        require(file == Path(file).name and file.endswith(".npz"), "bad trace")
        paths["expected/turns/" + file] = records / file
    DEST.mkdir(exist_ok=False)
    with ZipFile(ARCHIVE, "x") as z:

        def put(k, b):
            item = ZipInfo(k)
            item.external_attr = 0o100644 << 16
            z.writestr(
                item,
                b,
                compress_type=ZIP_STORED if k.endswith(".npz") else ZIP_DEFLATED,
                compresslevel=9,
            )

        manifest = ""
        for k, f in sorted(paths.items()):
            b = f.read_bytes()
            manifest += f"{digest(b)}  {k}\n"
            put(k, b)
        put("SHA256SUMS", manifest.encode())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        kit = Path(tmp) / "kit"
        expand(kit)
        if args.build:
            build(kit, args.build)
        index = inspect(kit)
        if args.build:
            INDEX.write_text(json.dumps(index, indent=2) + "\n")
        require(json.loads(INDEX.read_bytes()) == index, "index or digest")
        print(index["archive_sha256"], index["archive_bytes"])
