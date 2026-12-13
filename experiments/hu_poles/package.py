"""Make a small deterministic, offline-input study kit from authenticated members."""

import argparse
import hashlib
import zipfile
from pathlib import Path

from inputs import HERE, ROOT, config, read_inputs, require
from proof import attest


def pack(destination, page):
    attest(False)
    records = read_inputs(config())
    files = {}
    for name in (
        "LICENSE",
        "research/reviews/hu-poles.md",
        "research/licenses/Python-Flint-0.9.0.txt",
        "research/licenses/SciPy-1.15.3.txt",
        "benchmarks/hu_recovery/requirements.txt",
    ):
        files[name] = (ROOT / name).read_bytes()
    for rel in config()["sources"]["sha256"]:
        if not rel.endswith(".zip"):
            files[rel] = (ROOT / rel).read_bytes()
    for name, raw in records.items():
        if name.startswith("src/"):
            files[name] = raw
        files["experiments/hu_poles/members/" + name] = raw
    formal = ROOT / "formal/hu-fscd"
    paths = [p for p in formal.iterdir() if p.is_file()] + list((formal / "HuFSCD").glob("*.lean"))
    paths += [
        p
        for p in HERE.iterdir()
        if p.is_file() and p.suffix in (".py", ".json", ".md", ".txt", ".sha256")
    ]
    paths += [
        p
        for p in (HERE / "evidence").rglob("*")
        if p.is_file() and p.suffix in (".json", ".npz", ".txt")
    ]
    for p in paths:
        files[p.relative_to(ROOT).as_posix()] = p.read_bytes()
    if page:
        files["index.html"] = page.read_bytes()
    files["START.md"] = (HERE / "START.md").read_bytes()
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(v).hexdigest()}  {k}\n" for k, v in sorted(files.items())
    ).encode()
    with zipfile.ZipFile(destination, "x") as out:
        for k, v in sorted(files.items()):
            item = zipfile.ZipInfo(k)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            out.writestr(item, v, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(destination) as z:
        require(sorted(z.namelist()) == sorted(files), "incomplete archive")
        require(all(z.read(k) == v for k, v in files.items()), "member drift")
    print(
        len(files), destination.stat().st_size, hashlib.sha256(destination.read_bytes()).hexdigest()
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    p.add_argument("--html", type=Path, help="self-contained workbench export")
    args = p.parse_args()
    pack(args.destination, args.html)
