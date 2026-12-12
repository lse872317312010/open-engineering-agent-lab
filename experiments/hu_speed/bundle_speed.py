"""Make an offline kit, including native logs, with range-readable simulation records."""

import argparse
import json
import tempfile
from pathlib import Path
from zipfile import ZipFile

from protocol import HERE, ROOT, bind_sources, check

# isort: split
from common import read, write
from package import digest, inspect, pack


def index(archive):
    result = inspect(archive)
    with ZipFile(archive) as z:
        for name, label in [
            ("experiments/hu_speed/contract.json", "contract"),
            ("experiments/hu_speed/followup.json", "followup"),
            ("experiments/hu_motion/contract.json", "drive"),
            ("native/summary.json", "witness"),
        ]:
            result[label] = json.loads(z.read(name))
    return result


def build(results, sources, native, dest):
    bind_sources(sources)
    check(not dest.exists(), "choose a new package directory")
    files = {}

    def collect(folder, prefix):
        for path in sorted(folder.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                files[prefix + path.relative_to(folder).as_posix()] = path.read_bytes()

    for sub in ("hu-source", "p9-source", "carrier"):
        collect(sources / sub, sub + "/")
    files["plant.json.gz"] = (sources / "plant.json.gz").read_bytes()
    collect(native, "native/")
    collect(results, "expected/")
    for group, names in [
        ("benchmarks/hu_recovery", "contract.json run.py verify.py fixture.py package.py"),
        ("benchmarks/hu_field", "contract.json p9-files.json point.py audit_field.py simulate.py"),
        (
            "experiments/hu_motion",
            "drive.py audit.py common.py contract.json bias-contract.json inputs.json",
        ),
    ]:
        for name in names.split():
            path = group + "/" + name
            files[path] = (ROOT / path).read_bytes()
    for folder in (HERE, ROOT / "src/oeal"):
        for path in folder.iterdir() if folder == HERE else folder.rglob("*"):
            if path.suffix in (".py", ".json"):
                files[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    files["README.md"] = (HERE / "README.md").read_bytes()
    files["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    files["PYLEECAN-LICENSE"] = (ROOT / "benchmarks/hu_field/PYLEECAN-LICENSE").read_bytes()
    files["requirements.txt"] = (ROOT / "benchmarks/hu_recovery/requirements.txt").read_bytes()
    files["SHA256SUMS"] = "".join(
        f"{digest(raw)}  {name}\n" for name, raw in sorted(files.items())
    ).encode()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        out = Path(temp) / "ready"
        out.mkdir()
        pack(files, out / "replay.zip")
        write(out / "index.json", index(out / "replay.zip"))
        out.rename(dest)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="operation", required=True)
    parser = sub.add_parser("build")
    for name in ("results", "sources", "native", "destination"):
        parser.add_argument(name, type=Path)
    sub.add_parser("check").add_argument("destination", type=Path)
    args = cli.parse_args()
    folder = args.destination
    if args.operation == "build":
        build(args.results, args.sources, args.native, folder)
    check(index(folder / "replay.zip") == read(folder / "index.json"), "bad index")
    print("Verified archive checksums and waveform ranges")
