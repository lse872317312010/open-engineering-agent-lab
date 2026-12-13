"""Bundle exact verified sources and registered outcomes, keeping raw NPZ separate."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from binding import HERE, PARENT, PLAN, ROOT, checked, members, require, sha
from compare import MANIFEST, REVIEW


def pack(output):
    files = {"START.md": (HERE / "START.md").read_bytes()}
    for rel in [
        "LICENSE",
        "research/licenses/SciPy-1.15.3.txt",
        "research/reviews/hu-finite.md",
        *PLAN["source_sha256"],
        *PARENT["sources"]["sha256"],
    ]:
        if not rel.endswith(".zip"):
            files[rel] = (ROOT / rel).read_bytes()
    prefix = HERE.relative_to(ROOT).as_posix() + "/"
    for name, raw in members().items():
        files[prefix + "members/" + name] = raw
        if name.startswith("src/"):
            files[name] = raw
    # A user can place an unrelated file, or the export of a private run,
    # beside the scripts. Never distribute files by extension.
    for name in (
        "audit.py",
        "binding.py",
        "compare.py",
        "local.py",
        "measure.py",
        "kit_finite.py",
        "reference.py",
        "simulate.py",
        "test_archive.py",
        "test_identity.py",
        "test_measure.py",
        "test_transitions.py",
        "contract.json",
        "README.md",
        "START.md",
        "PROTOCOL.md",
        "requirements.txt",
    ):
        files[prefix + name] = (HERE / name).read_bytes()
    for name, checksum in [("manifest", MANIFEST), ("review", REVIEW)]:
        path = HERE / "evidence" / (name + ".json")
        files[path.relative_to(ROOT).as_posix()] = checked(path, checksum)
    files["SHA256SUMS"] = "".join(
        sha(v) + "  " + k + "\n" for k, v in sorted(files.items())
    ).encode()
    with ZipFile(output, "x") as archive:
        for k, v in sorted(files.items()):
            item = ZipInfo(k)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, v, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(output) as archive:
        require(archive.namelist() == sorted(files), "incomplete kit")
        require(all(archive.read(k) == v for k, v in files.items()), "content drift")
    print(len(files), output.stat().st_size, sha(output.read_bytes()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    pack(parser.parse_args().output)
