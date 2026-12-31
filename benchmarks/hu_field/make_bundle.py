"""Package the public-motor data, pinned field dependencies and native solution for offline use."""

import argparse
import gzip
import json
import tempfile
import zipfile
from pathlib import Path

from simulate import CONTEXT, HERE, ROOT, check, read, sha, use_field, write


def package_index(path):
    from package import digest as digest_image
    from package import inspect

    result = inspect(path)
    with zipfile.ZipFile(path) as archive:
        result["field_png_sha256"] = digest_image(archive.read("native/flux-density.png"))
        result["witness"] = json.loads(archive.read("expected/native.json"))
        result["field_contract"] = json.loads(archive.read("benchmarks/hu_field/contract.json"))
    return result


def build(args):
    from package import digest

    use_field(args.p9.resolve(), read(CONTEXT))
    check(not args.dest.exists(), "choose a new package directory")
    check(
        sha(args.table) == read(CONTEXT)["table_sha256"], "expected uncompressed public field map"
    )
    args.dest.parent.mkdir(parents=True, exist_ok=True)
    files = {}
    for directory, prefix, extensions in (
        (args.results, "expected", {".npz", ".json"}),
        (args.native, "native", {".json", ".lua", ".log", ".fem", ".ans", ".png"}),
        (HERE, "benchmarks/hu_field", {".py", ".json"}),
        (HERE.parent / "hu_recovery", "benchmarks/hu_recovery", {".py", ".json", ".txt"}),
    ):
        for f in directory.iterdir():
            if f.is_file() and f.suffix in extensions:
                files[prefix + "/" + f.name] = f.read_bytes()
    for f in (ROOT / "src/oeal").rglob("*"):
        if f.suffix in (".py", ".json"):
            files[f.relative_to(ROOT).as_posix()] = f.read_bytes()
    for name in read(HERE / "p9-files.json"):
        files["p9-source/" + name] = (args.p9 / name).read_bytes()
    hu = args.hu_source / "benchmarks/reproduce_hu_fscd.py"
    check(
        sha(hu) == read(HERE.parent / "hu_recovery/contract.json")["hu_source_sha256"],
        "upstream hash differs",
    )
    files["hu-source/benchmarks/reproduce_hu_fscd.py"] = hu.read_bytes()
    files["PYLEECAN-LICENSE"] = (HERE / "PYLEECAN-LICENSE").read_bytes()
    files["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    files["README.md"] = (ROOT / "docs/t3-public-field.md").read_bytes()
    files["requirements.txt"] = (HERE.parent / "hu_recovery/requirements.txt").read_bytes()
    files["plant.json.gz"] = gzip.compress(args.table.read_bytes(), mtime=0)
    files["replay.py"] = (HERE / "replay_cli.py").read_bytes()
    files["SHA256SUMS"] = "".join(f"{digest(v)}  {k}\n" for k, v in sorted(files.items())).encode()
    with tempfile.TemporaryDirectory(dir=args.dest.parent) as tmp:
        dest = Path(tmp) / "ready"
        dest.mkdir()
        with zipfile.ZipFile(dest / "replay.zip", "w") as z:
            for name, v in sorted(files.items()):
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                z.writestr(
                    info,
                    v,
                    compress_type=zipfile.ZIP_STORED
                    if name.endswith(".npz")
                    else zipfile.ZIP_DEFLATED,
                )
        (dest / "flux-density.png").write_bytes(files["native/flux-density.png"])
        write(dest / "index.json", package_index(dest / "replay.zip"))
        dest.rename(args.dest)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    b = sub.add_parser("build")
    for flag in ("results", "native", "p9", "hu-source", "table", "dest"):
        b.add_argument("--" + flag, type=Path, required=True)
    sub.add_parser("check").add_argument("dest", type=Path)
    args = cli.parse_args()
    if args.action == "build":
        build(args)
    check(
        read(args.dest / "index.json") == package_index(args.dest / "replay.zip"),
        "field package index mismatch",
    )
