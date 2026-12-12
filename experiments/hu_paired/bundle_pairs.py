"""Package one reproducible study and six separately downloadable waveform blocks."""

import argparse
import io
import json
import struct
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from paired import HERE, PLAN, ROOT, cells, check, read, selection, sha, write

# isort: split
from check_pairs import validate
from effects import matched, verify_base
from package import digest, pack

PARENT = ROOT / "experiments/hu_inertia/evidence/replay.zip"
BLOCKS = ("Af", "Ar", "Bf", "Br", "G", "C")


def source_files():
    check(sha(PARENT) == PLAN["archive_sha256"], "parent archive")
    with ZipFile(PARENT) as parent:
        files = {
            k: parent.read(k)
            for k in parent.namelist()
            if not k.startswith(("expected/", "native/"))
            and k not in ("SHA256SUMS", "README.md", "parent.json")
        }
        for c in cells():
            if c.anchor == 4020:
                files["anchors/" + c.key + ".npz"] = parent.read(
                    f"expected/holdout-feedforward-n{c.n}.npz"
                )
    for path in HERE.iterdir():
        if path.is_file() and path.suffix in (".py", ".cpp", ".json", ".md"):
            files[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    files["README.md"] = (HERE / "README.md").read_bytes()
    return files


def archive(files, path, manifest):
    files[manifest] = "".join(f"{digest(raw)}  {k}\n" for k, raw in sorted(files.items())).encode()
    path.parent.mkdir(exist_ok=True, parents=True)
    pack(files, path)


def describe(path, manifest):
    result = dict(archive_sha256=sha(path), archive_bytes=path.stat().st_size)
    with ZipFile(path) as z, path.open("rb") as stream:
        names = z.namelist()
        check(len(names) == len(set(names)), "duplicate archive member")
        hashes = {
            k: v
            for v, k in (line.split("  ", 1) for line in z.read(manifest).decode().splitlines())
        }
        check(set(hashes) == set(names) - {manifest}, "missing checksums")
        for k, h in hashes.items():
            check(h == digest(z.read(k)), "bad checksum " + k)
        if path.parent.name in BLOCKS:
            ranges = {}
            for c in selection(path.parent.name):
                if c.key.startswith(path.parent.name):
                    f = c.key + ".npz"
                    member = (
                        "expected/"
                        + (path.parent.name + "/" if path.parent.name in ("G", "C") else "")
                        + f
                    )
                    m = z.getinfo(member)
                    check(m.compress_type == 0, "stored NPZ required")
                    stream.seek(m.header_offset)
                    head = stream.read(30)
                    check(head[:4] == b"PK\x03\x04", "local header")
                    start = m.header_offset + 30 + sum(struct.unpack_from("<HH", head, 26))
                    stream.seek(start)
                    check(digest(stream.read(m.file_size)) == hashes[member], "range differs")
                    ranges[f] = [start, m.file_size]
            check(len(ranges) == len(hashes) == 32, "block completeness")
            result["ranges"] = ranges
    return result


def index(folder):
    return dict(
        kit=describe(folder / "replay.zip", "SHA256SUMS"),
        native=describe(folder / "fields.zip", "FIELDS.sha256"),
        blocks={k: describe(folder / k / "replay.zip", k + ".sha256") for k in BLOCKS},
    )


def build(folder, records, native, anchors, g, c):
    verify_base(records / "report.json")
    extras = {"G": g, "C": c}
    reports = {k: validate(d, k) for k, d in extras.items()}
    report = validate(records)
    check(report["transfer"], "solver mismatch")
    folder.mkdir(exist_ok=False, parents=True)
    files = source_files()
    for c in cells():
        if c.anchor == 820:
            files["anchors/" + c.key + ".npz"] = (anchors / (c.key + ".npz")).read_bytes()
        if c.witness:
            k = c.key + ".json"
            files["expected/" + k] = (records / k).read_bytes()
    files["expected/report.json"] = (records / "report.json").read_bytes()
    for k, d in extras.items():
        files[f"expected/{k}/report.json"] = (d / "report.json").read_bytes()
    files["expected/effects.json"] = json.dumps(
        matched(report, reports["G"], reports["C"]), allow_nan=False
    ).encode()
    archive(files, folder / "replay.zip", "SHA256SUMS")
    for b in BLOCKS:
        root = "expected/" + (b + "/" if b in extras else "")
        signals = {
            root + r["trace"]: (extras.get(b, records) / r["trace"]).read_bytes()
            for r in reports.get(b, report)["cases"]
            if r["key"].startswith(b)
        }
        archive(signals, folder / b / "replay.zip", b + ".sha256")
    files = {
        "native/" + file.relative_to(native).as_posix(): file.read_bytes()
        for file in native.rglob("*")
        if file.is_file()
    }
    archive(files, folder / "fields.zip", "FIELDS.sha256")
    write(folder / "index.json", index(folder))


def verify(folder):
    check(index(folder) == read(folder / "index.json"), "archive identifier or ranges")
    with ZipFile(folder / "replay.zip") as z:
        for k, content in source_files().items():
            check(z.read(k) == content, "stale source " + k)
        report = json.loads(z.read("expected/report.json"))
        check(
            digest(z.read("expected/report.json"))
            == read(HERE / "response.json")["baseline_sha256"],
            "baseline changed",
        )
        reports = {k: json.loads(z.read(f"expected/{k}/report.json")) for k in ("G", "C")}
        check(
            matched(report, reports["G"], reports["C"])
            == json.loads(z.read("expected/effects.json")),
            "response pairs",
        )
        for r in report["cases"]:
            if "sectors" in r:
                check(json.loads(z.read("expected/" + r["key"] + ".json")) == r, "stale sector")
            if "anchor" in r:
                ref = z.read("anchors/" + r["trace"])
                with np.load(io.BytesIO(ref), allow_pickle=False) as data:
                    check(len(data["t_s"]) == r["anchor"]["ticks"], "reference length")
    for b in BLOCKS:
        with ZipFile(folder / b / "replay.zip") as z:
            root = "expected/" + (b + "/" if b in reports else "")
            for r in reports.get(b, report)["cases"]:
                if r["key"].startswith(b):
                    check(digest(z.read(root + r["trace"])) == r["sha256"], "record changed")
    print("Verified sources, six range indexes and record hashes")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument(
        "--build", nargs=5, type=Path, metavar=("RESULTS", "FIELDS", "ANCHORS", "AB", "C")
    )
    args = cli.parse_args()
    if args.build:
        build(args.folder, *args.build)
    verify(args.folder)
