"""Verify the extended three-turn source, evidence ZIPs, byte ranges and derived effects."""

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

PLAN = json.loads((HERE / "contract.json").read_bytes())
DEST = HERE / "evidence"
INDEX = DEST / "index.json"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def require(test, label):
    if not test:
        raise ValueError(label)


def gather(kit):
    return {p.relative_to(kit).as_posix(): p.read_bytes() for p in kit.rglob("*") if p.is_file()}


def manifest(group):
    return "SHA256SUMS" if group == "kit" else group + ".sha256"


def path(group):
    return (DEST if group == "kit" else DEST / group) / "replay.zip"


def pack(group, files):
    target = path(group)
    target.parent.mkdir(exist_ok=True, parents=True)
    files[manifest(group)] = "".join(f"{sha(v)}  {k}\n" for k, v in sorted(files.items())).encode()
    with ZipFile(target, "x") as z:
        for k, v in sorted(files.items()):
            item = ZipInfo(k)
            item.external_attr = 0o100644 << 16
            z.writestr(
                item,
                v,
                compress_type=ZIP_STORED if k.endswith(".npz") else ZIP_DEFLATED,
                compresslevel=9,
            )


def build(kit, records):
    require(not DEST.exists(), "choose an unbuilt evidence directory")
    inspect(kit, records, kit.parent / "effects.json")
    files = gather(kit)
    files["expected/timing/effects.json"] = (kit.parent / "effects.json").read_bytes()
    files["expected/timing/report.json"] = (records / "report.json").read_bytes()
    pack("kit", files)
    rows = json.loads(files["expected/timing/report.json"])["cases"]
    for profile in PLAN["profiles"]:
        names = [r["trace"] for r in rows if r["profile"] == profile]
        require(len(names) == 8 and all(Path(k).name == k for k in names), "block trace paths")
        pack(profile, {"expected/timing/" + k: (records / k).read_bytes() for k in names})


def unpack(group, expected, kit):
    # Source files and paths are checked before executing any of the packaged Python.
    target = path(group)
    meta = dict(archive_sha256=sha(target.read_bytes()), archive_bytes=target.stat().st_size)
    hashes = {}
    with ZipFile(target) as z, target.open("rb") as f:
        names = z.namelist()
        require(
            len(set(names)) == len(names) and set(names) == set(expected) | {manifest(group)},
            "unexpected entry",
        )
        ranges = {}
        for k, v in sorted(expected.items()):
            content = z.read(k)
            require(sha(content) == v, "invalid payload " + k)
            hashes[k] = v
            if group != "kit":
                m = z.getinfo(k)
                require(m.compress_type == ZIP_STORED, "range member")
                f.seek(m.header_offset)
                h = f.read(30)
                require(h[:4] == b"PK\x03\x04", "range header")
                start = m.header_offset + 30 + sum(struct.unpack_from("<HH", h, 26))
                f.seek(start)
                require(sha(f.read(m.file_size)) == v, "range payload")
                ranges[Path(k).name] = [start, m.file_size]
        text = "".join(f"{v}  {k}\n" for k, v in hashes.items())
        require(z.read(manifest(group)) == text.encode(), "wrong checksums")
        z.extractall(kit)
        if ranges:
            meta["ranges"] = ranges
    return meta


def inspect(kit, records, dest):
    subprocess.run(
        [sys.executable, "-B", "experiments/hu_timing/inspect_timing.py", records, "--save", dest],
        cwd=kit,
        check=True,
    )


def verify(kit):
    expected = {k: sha(v) for k, v in gather(kit).items()}
    with ZipFile(path("kit")) as z:
        for k in ("report", "effects"):
            name = "expected/timing/" + k + ".json"
            expected[name] = sha(z.read(name))
    meta = {"kit": unpack("kit", expected, kit), "blocks": {}}
    records = kit / "expected/timing"
    report = json.loads((records / "report.json").read_bytes())
    for p in PLAN["profiles"]:
        files = {}
        for r in report["cases"]:
            if r["profile"] != p:
                continue
            require(
                Path(r["trace"]).name == r["trace"] and r["trace"].endswith(".npz"), "bad trace"
            )
            files["expected/timing/" + r["trace"]] = r["sha256"]
        require(len(files) == 8, "block coverage")
        meta["blocks"][p] = unpack(p, files, kit)
    effects = kit.parent / "checked.json"
    inspect(kit, records, effects)
    require((records / "effects.json").read_bytes() == effects.read_bytes(), "effects mismatch")
    return meta


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "kit"
        expand(root)
        if args.build:
            build(root, args.build.resolve())
        index = verify(root)
        if args.build:
            INDEX.write_text(json.dumps(index, indent=2) + "\n")
        require(json.loads(INDEX.read_bytes()) == index, "archive digest or byte ranges")
        print("Verified source and all five waveform blocks")
