"""Extend the verified #138 input kit with an explicit list. No user-run files."""

import argparse
import io
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from basis import HERE, ROOT, STUDY, b, require, verify_source
from certify import PIN, numerical, proof
from compare_release import MANIFEST, REPORT
from evidence import full_compare

PARENT_ZIP = "0f70e70c35cee02f55ec760a0319060aee946dc3cb155b312631a7f3399177ba"
ALLOWED = (
    "OneStep.lean",
    "PROTOCOL.md",
    "README.md",
    "START.md",
    "axioms.txt",
    "basis.py",
    "certify.py",
    "coefficients.json",
    "compare_release.py",
    "contract.json",
    "evidence.py",
    "independent.py",
    "kit_release.py",
    "policy.py",
    "release_math.json",
    "requirements.txt",
    "run_release.py",
    "test_formula.py",
    "test_kit.py",
    "test_release.py",
    "trial.py",
)


def pack(dest):
    import json

    proof()
    full_compare(numerical(), json.loads((HERE / "coefficients.json").read_bytes()))
    parent = verify_source(HERE.parent / "hu_finite/hu-finite.zip", PARENT_ZIP)
    with ZipFile(io.BytesIO(parent)) as z:
        files = {
            name: z.read(name) for name in z.namelist() if name not in ("START.md", "SHA256SUMS")
        }
    for name, sha in STUDY["sources"].items():
        if name not in files:
            files[name] = verify_source(ROOT / name, sha)
        require(b.sha(files[name]) == sha, "kit source mismatch")
    for name in PIN:
        rel = "formal/hu-fscd/" + name
        files[rel] = (ROOT / rel).read_bytes()
    for name in ("research/licenses/Python-Flint-0.9.0.txt", "research/reviews/hu-release.md"):
        files[name] = (ROOT / name).read_bytes()
    for name in ALLOWED:
        files["experiments/hu_release/" + name] = (HERE / name).read_bytes()
    for name, sha in [("manifest.json", MANIFEST), ("review.json", REPORT)]:
        files["experiments/hu_release/evidence/" + name] = verify_source(
            HERE / "evidence" / name, sha
        )
    files["START.md"] = (HERE / "START.md").read_bytes()
    files["SHA256SUMS"] = "".join(
        b.sha(v) + "  " + k + "\n" for k, v in sorted(files.items())
    ).encode()
    with ZipFile(dest, "x") as out:
        for k, v in sorted(files.items()):
            item = ZipInfo(k)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            out.writestr(item, v, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(dest) as z:
        require(sorted(files) == z.namelist(), "incomplete package")
        require(all(z.read(k) == v for k, v in files.items()), "content drift")
    print(len(files), dest.stat().st_size, b.sha(dest.read_bytes()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    pack(p.parse_args().output)
