"""Build a portable reproduction and index the independently checked raw time series."""

import argparse
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from common import HERE, ROOT, check, read, sha, write
from package import digest, inspect


def index(path):
    result = inspect(path)
    with ZipFile(path) as z:
        import json

        for name, key in [
            ("expected/native.json", "witness"),
            ("experiments/hu_motion/contract.json", "contract"),
            ("experiments/hu_motion/bias-contract.json", "observer"),
        ]:
            result[key] = json.loads(z.read(name))
        result["field_png_sha256"] = digest(z.read("native/flux-density.png"))
    return result


def build(results, sources, native, dest):
    check(not dest.exists(), "choose a new package directory")
    files = {}

    def add(name, path):
        files[name] = path.read_bytes()

    for directory, prefix in [(sources, ""), (results, "expected/"), (native, "native/")]:
        for path in directory.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                add(prefix + path.relative_to(directory).as_posix(), path)
    for sub, names in [
        ("benchmarks/hu_recovery", ["fixture.py", "run.py", "verify.py", "contract.json"]),
        (
            "benchmarks/hu_field",
            [
                "simulate.py",
                "contract.json",
                "p9-files.json",
                "audit_field.py",
                "field_witness.py",
                "point.py",
                "field_figure.py",
            ],
        ),
        (
            "experiments/hu_motion",
            [
                "drive.py",
                "common.py",
                "audit.py",
                "native.py",
                "contract.json",
                "bias-contract.json",
                "inputs.json",
                "test_motion.py",
                "compare.py",
            ],
        ),
    ]:
        for name in names:
            add(sub + "/" + name, ROOT / sub / name)
    for path in (ROOT / "src/oeal").rglob("*"):
        if path.suffix in (".py", ".json"):
            add(path.relative_to(ROOT).as_posix(), path)
    add("replay.py", HERE / "replay.py")
    add("LICENSE", ROOT / "LICENSE")
    add("PYLEECAN-LICENSE", ROOT / "benchmarks/hu_field/PYLEECAN-LICENSE")
    add("requirements.txt", ROOT / "benchmarks/hu_recovery/requirements.txt")
    add("README.md", HERE / "README.md")
    files["SHA256SUMS"] = "".join(
        f"{digest(raw)}  {n}\n" for n, raw in sorted(files.items())
    ).encode()
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp) / "ready"
        out.mkdir()
        with ZipFile(out / "replay.zip", "w") as z:
            for name, data in sorted(files.items()):
                item = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                item.create_system = 3
                item.external_attr = 0o100644 << 16
                z.writestr(
                    item,
                    data,
                    compress_type=ZIP_STORED if name.endswith(".npz") else ZIP_DEFLATED,
                    compresslevel=9,
                )
        write(out / "index.json", index(out / "replay.zip"))
        (out / "flux-density.png").write_bytes(files["native/flux-density.png"])
        out.rename(dest)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="command", required=True)
    make = subs.add_parser("build")
    for name in ("results", "sources", "native", "dest"):
        make.add_argument(name, type=Path)
    verify = subs.add_parser("check")
    verify.add_argument("dest", type=Path)
    a = cli.parse_args()
    if a.command == "build":
        build(a.results, a.sources, a.native, a.dest)
    else:
        indexed = read(a.dest / "index.json")
        check(index(a.dest / "replay.zip") == indexed, "different public index")
        check(
            sha(a.dest / "flux-density.png") == indexed["field_png_sha256"], "native image mismatch"
        )
