"""Reproducible calculation kit. No run directory is walked or copied."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from scope import HERE, KIT, ROOT, check
from verify_shaft import REFERENCE, reference

# isort: split
from plan import digest

FILES = """README.md START.md PROTOCOL.md contract.json scope.py generate_shaft.py
read_shaft.py shaft.py work_study.py verify_shaft.py kit_shaft.py
test_shaft.py test_work_records.py export_shaft.py""".split()


def pack(output):
    reference()
    # Parent files are exactly those covered by the pinned #143 archive. Keep
    # the original too, so scope.py can verify all upstream code before importing.
    with ZipFile(KIT) as parent:
        entries = {
            name: parent.read(name)
            for name in parent.namelist()
            if name not in ("START.md", "SHA256SUMS")
        }
    for name in [str(KIT.relative_to(ROOT)), "research/reviews/hu-wrap-work.md"]:
        raw = (ROOT / name).read_bytes()
        check(entries.get(name, raw) == raw, "duplicated parent name")
        entries[name] = raw
    for name in [*FILES, *("evidence/" + k for k in REFERENCE)]:
        entries["experiments/hu_wrap_work/" + name] = (HERE / name).read_bytes()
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
