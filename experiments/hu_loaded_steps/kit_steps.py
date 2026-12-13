"""Reproducible calculation kit. No run directory is walked or copied."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from plan import HERE, PACKAGE, ROOT, STUDY, check, digest
from verify_steps import REFERENCE, reference

FILES = """README.md START.md PROTOCOL.md contract.json plan.py refine_drive.py
independent.py contrasts.py step_review.py verify_steps.py kit_steps.py
test_protocol.py test_steps.py export_steps.py""".split()


def pack(output):
    reference()
    # Parent files are exactly those covered by the pinned #142 archive. Keep
    # the original too, so plan.py can verify all upstream code before importing.
    with ZipFile(PACKAGE) as parent:
        entries = {
            name: parent.read(name)
            for name in parent.namelist()
            if name not in ("START.md", "SHA256SUMS")
        }
    for name in [*STUDY["pins"], "research/reviews/hu-loaded-steps.md"]:
        raw = (ROOT / name).read_bytes()
        check(entries.get(name, raw) == raw, "duplicated parent name")
        entries[name] = raw
    for name in [*FILES, *("evidence/" + k for k in REFERENCE)]:
        entries["experiments/hu_loaded_steps/" + name] = (HERE / name).read_bytes()
    entries["START.md"] = (HERE / "START.md").read_bytes()
    entries["SHA256SUMS"] = "".join(
        digest(v) + "  " + k + "\n" for k, v in sorted(entries.items())
    ).encode()
    with ZipFile(output, "x") as z:
        for k, v in sorted(entries.items()):
            info = ZipInfo(k)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, v, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(output) as z:
        check(
            z.namelist() == sorted(entries) and all(z.read(k) == v for k, v in entries.items()),
            "kit mismatch",
        )
    print(len(entries), output.stat().st_size, digest(output.read_bytes()))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    pack(cli.parse_args().output)
