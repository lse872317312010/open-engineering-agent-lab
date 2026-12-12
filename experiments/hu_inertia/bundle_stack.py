"""Build a standalone replay and verify its source, raw waveforms and native logs."""

import argparse
import io
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from design import DESIGN, HERE, ROOT, check, read, sha, write

# isort: split
from package import digest, inspect, pack

PARENT = ROOT / "experiments/hu_limits/evidence/replay.zip"


def hashes(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: [z[k].dtype.str, list(z[k].shape), digest(z[k].tobytes())] for k in z.files}


def parent_check(folder, reference):
    for name, channels in reference.items():
        trace = hashes((folder / name).read_bytes())
        for k, signature in channels.items():
            check(trace[k] == signature, "parent signal differs " + k)
        print("Parent", name, len(channels), "channels verified")


def sources():
    check(sha(PARENT) == DESIGN["archive_sha256"], "wrong historical archive")
    original = {}
    with ZipFile(PARENT) as z:
        files = {
            k: z.read(k)
            for k in z.namelist()
            if not k.startswith(("expected/", "parent/")) and k not in ("SHA256SUMS", "README.md")
        }
        for policy in ("pi", "feedforward"):
            for n in (1, 2):
                old = f"reverse-{policy}-n{n}.npz"
                original[f"parent-{policy}-n{n}.npz"] = hashes(z.read("expected/" + old))
    for key in ("experiments/hu_motion/drive.py", "experiments/hu_motion/audit.py"):
        files[key] = (ROOT / key).read_bytes()
    for file in HERE.iterdir():
        if file.is_file() and file.suffix in (".md", ".json", ".py"):
            files[file.relative_to(ROOT).as_posix()] = file.read_bytes()
    files["README.md"] = (HERE / "README.md").read_bytes()
    files["parent.json"] = json.dumps(original, sort_keys=True, indent=2).encode()
    return files


def build(folder, run, native):
    files = sources()
    parent_check(run, json.loads(files["parent.json"]))
    for prefix, source in [("expected", run), ("native", native)]:
        for path in source.rglob("*"):
            if path.is_file() and path.suffix in (".npz", ".json", ".ans", ".lua", ".log", ".fem"):
                files[prefix + "/" + path.relative_to(source).as_posix()] = path.read_bytes()
    files["SHA256SUMS"] = "".join(
        f"{digest(data)}  {k}\n" for k, data in sorted(files.items())
    ).encode()
    folder.mkdir(parents=True, exist_ok=False)
    archive = folder / "replay.zip"
    pack(files, archive)
    write(folder / "index.json", inspect(archive))


def validate(folder):
    archive = folder / "replay.zip"
    index = inspect(archive)
    check(index == read(folder / "index.json"), "range index differs")
    with ZipFile(archive) as z:
        for path, content in sources().items():
            check(z.read(path) == content, "source mismatch " + path)
        for name, channels in json.loads(z.read("parent.json")).items():
            trace = hashes(z.read("expected/" + name))
            check(all(trace[k] == sig for k, sig in channels.items()), "parent mismatch")
    print(index["archive_sha256"], index["archive_bytes"], "bytes")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    make = sub.add_parser("build")
    make.add_argument("results", type=Path)
    make.add_argument("native", type=Path)
    for p in (make, sub.add_parser("check"), sub.add_parser("parent")):
        p.add_argument("folder", type=Path)
    args = cli.parse_args()
    if args.action == "parent":
        parent_check(args.folder, read(args.folder.parent / "parent.json"))
    else:
        if args.action == "build":
            build(args.folder, args.results, args.native)
        validate(args.folder)
