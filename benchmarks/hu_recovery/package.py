"""Build or validate the independently replayable archive and browser byte-range index."""

import argparse
import hashlib
import json
import struct
import tempfile
import zipfile
from pathlib import Path

from fixture import CONTRACT, HERE, check, read, sha, write

ROOT = HERE.parents[1]
ARCHIVE = "replay.zip"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def payload(results, source):
    items = {}
    for file in sorted(results.rglob("*")):
        if file.is_file() and file.suffix in (".json", ".npz"):
            items["expected/" + file.relative_to(results).as_posix()] = file.read_bytes()
    for file in sorted(HERE.iterdir()):
        if file.suffix in (".py", ".json", ".txt"):
            items["benchmarks/hu_recovery/" + file.name] = file.read_bytes()
    for file in sorted((ROOT / "src/oeal").rglob("*")):
        if file.suffix in (".py", ".json"):
            items[file.relative_to(ROOT).as_posix()] = file.read_bytes()
    hu = source / "benchmarks/reproduce_hu_fscd.py"
    check(sha(hu) == read(CONTRACT)["hu_source_sha256"], "incorrect upstream producer")
    items["hu-source/benchmarks/reproduce_hu_fscd.py"] = hu.read_bytes()
    items["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    study = ROOT / "docs/t3-fscd-recovery.md"
    items["README.md"] = (study if study.is_file() else ROOT / "README.md").read_bytes()
    items["requirements.txt"] = (HERE / "requirements.txt").read_bytes()
    items["SHA256SUMS"] = "".join(
        f"{digest(data)}  {name}\n" for name, data in sorted(items.items())
    ).encode()
    return items


def pack(files, path):
    """Store checksummed records with uncompressed, range-addressable NPZ members."""
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            method = zipfile.ZIP_STORED if name.endswith(".npz") else zipfile.ZIP_DEFLATED
            archive.writestr(info, data, compress_type=method, compresslevel=9)


def build(results, source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    check(not destination.exists(), "choose a new archive directory")
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        output = Path(temp) / "ready"
        output.mkdir()
        pack(payload(results, source), output / ARCHIVE)
        write(output / "index.json", inspect(output / ARCHIVE))
        validate(output)
        output.rename(destination)


def inspect(archive_path):
    ranges = {}
    with zipfile.ZipFile(archive_path) as archive, archive_path.open("rb") as raw:
        names = archive.namelist()
        check(len(set(names)) == len(names), "duplicate member name")
        sums = {}
        for line in archive.read("SHA256SUMS").decode().splitlines():
            checksum, name = line.split("  ", 1)
            check(name not in sums, "duplicate member checksum")
            sums[name] = checksum
        check(set(sums) == set(names) - {"SHA256SUMS"}, "incomplete archive checksums")
        for name, checksum in sums.items():
            check(digest(archive.read(name)) == checksum, "archive checksum differs: " + name)
        report = json.loads(archive.read("expected/report.json"))
        for case in report["cases"]:
            filename = case["trace"]
            info = archive.getinfo("expected/" + filename)
            check(info.compress_type == zipfile.ZIP_STORED, "range requires stored NPZ")
            raw.seek(info.header_offset)
            header = raw.read(30)
            check(header[:4] == b"PK\x03\x04", "invalid local header")
            name_size, extra_size = struct.unpack_from("<HH", header, 26)
            start = info.header_offset + 30 + name_size + extra_size
            raw.seek(start)
            check(digest(raw.read(info.file_size)) == case["sha256"], "range checksum mismatch")
            check(filename not in ranges, "duplicate waveform record")
            ranges[filename] = [start, info.file_size]
    return {
        "archive_sha256": sha(archive_path),
        "archive_bytes": archive_path.stat().st_size,
        "ranges": ranges,
        "report": report,
    }


def validate(directory):
    check(read(directory / "index.json") == inspect(directory / ARCHIVE), "waveform index differs")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    parser = sub.add_parser("build")
    parser.add_argument("results", type=Path)
    parser.add_argument("hu_source", type=Path)
    parser.add_argument("destination", type=Path)
    sub.add_parser("check").add_argument("destination", type=Path)
    args = cli.parse_args()
    if args.command == "build":
        build(args.results, args.hu_source, args.destination)
    else:
        validate(args.destination)
    print(f"Verified all archive members and waveform ranges in {args.destination}")
