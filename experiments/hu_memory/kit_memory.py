"""Distribute only fixed inputs. No user-generated waveforms or workspace traversal."""

import argparse
import io
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from compare_memory import MANIFEST, REVIEW
from frozen import HOME, ROOT, SPEC, b, pin, require

ALLOWED = (
    "README.md",
    "PROTOCOL.md",
    "START.md",
    "requirements.txt",
    "contract.json",
    "frozen.py",
    "test_limits.py",
    "joules.py",
    "test_energy.py",
    "pairs.py",
    "review_memory.py",
    "run_memory.py",
    "test_memory.py",
    "compare_memory.py",
    "question.py",
    "kit_memory.py",
    "test_bundle.py",
)


def pack(dest):
    key = "experiments/hu_release/hu-release.zip"
    parent = pin(ROOT / key, SPEC["sources"][key])
    with ZipFile(io.BytesIO(parent)) as z:
        files = {k: z.read(k) for k in z.namelist() if k not in ("START.md", "SHA256SUMS")}
    for name, sha in SPEC["sources"].items():
        if name not in files:
            files[name] = pin(ROOT / name, sha)
        require(b.sha(files[name]) == sha, "source mismatch")
    review = "research/reviews/hu-memory.md"
    files[review] = (ROOT / review).read_bytes()
    for name in ALLOWED:
        files["experiments/hu_memory/" + name] = (HOME / name).read_bytes()
    for name, sha in (("manifest.json", MANIFEST), ("review.json", REVIEW)):
        files["experiments/hu_memory/evidence/" + name] = pin(HOME / "evidence" / name, sha)
    files["START.md"] = (HOME / "START.md").read_bytes()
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
