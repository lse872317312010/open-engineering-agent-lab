"""Build the phase-limit replay with pinned field, controllers and two parent records."""

import argparse
from pathlib import Path
from zipfile import ZipFile

from limits_config import HERE, ROOT, check, read, sha, stem, trials, write

# isort: split
from package import digest, inspect, pack

BASE = ROOT / "experiments/hu_speed/evidence/replay.zip"
BASE_HASH = "3d063320f885c1dd85eab2cc73687c3298ce763138eb67c6effa1410fd1ff1e0"


def inputs():
    check(sha(BASE) == BASE_HASH, "parent archive differs")
    paths = (
        "p9-source/",
        "hu-source/",
        "carrier/",
        "src/",
        "benchmarks/",
        "experiments/hu_motion/",
    )
    with ZipFile(BASE) as parent:
        files = {
            k: parent.read(k)
            for k in parent.namelist()
            if k.startswith(paths)
            or k in ("plant.json.gz", "LICENSE", "PYLEECAN-LICENSE", "requirements.txt")
        }
        for n in (1, 2):
            name = f"reverse-speed-codes-n{n}.npz"
            files["parent/" + name] = parent.read("expected/" + name)
    for name in (
        "feedback.py",
        "inspect_speed.py",
        "protocol.py",
        "contract.json",
        "followup.json",
        "controller-files.json",
        "angle_work/compare_work.py",
        "angle_work/contract.json",
    ):
        key = "experiments/hu_speed/" + name
        files[key] = (ROOT / key).read_bytes()
    for path in HERE.iterdir():
        if path.is_file() and path.suffix in (".py", ".json", ".md"):
            files[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    files["README.md"] = (HERE / "README.md").read_bytes()
    return files


def bundle(folder, expected=None):
    archive = folder / "replay.zip"
    index = folder / "index.json"
    files = inputs()
    names = ["manifest.json", "report.json", *(stem(t) + ".npz" for t in trials())]
    if expected is not None:
        for name in names:
            files["expected/" + name] = (expected / name).read_bytes()
        files["SHA256SUMS"] = "".join(
            f"{digest(data)}  {key}\n" for key, data in sorted(files.items())
        ).encode()
        folder.mkdir(parents=True, exist_ok=False)
        pack(files, archive)
        write(index, inspect(archive))
    with ZipFile(archive) as kit:
        check(
            set(kit.namelist()) == set(files) | {"SHA256SUMS"} | {"expected/" + n for n in names},
            "unexpected archive contents",
        )
        for path, content in files.items():
            check(kit.read(path) == content, "replay source changed: " + path)
    check(inspect(archive) == read(index), "incorrect replay index")
    print("Verified replay", sha(archive), archive.stat().st_size, "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    build = actions.add_parser("build")
    build.add_argument("expected", type=Path)
    for sub in (build, actions.add_parser("check")):
        sub.add_argument("folder", type=Path)
    args = parser.parse_args()
    bundle(args.folder, getattr(args, "expected", None))
