"""Make a reproducible offline kit excluding user runs and the large published raw records."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from design import HERE, ROOT, SPEC, check
from verify_loaded import ANCHORS, golden

FILES = """README.md START.md PROTOCOL.md contract.json request.json design.py generate.py
review.py verify_loaded.py export_point.py load_witness.py test_limits.py test_evidence.py
kit_loaded.py""".split()


def pack(path):
    golden()
    names = list(SPEC["pins"]) + [
        "research/reviews/hu-load-prediction.md",
        "research/licenses/SciPy-1.15.3.txt",
    ]
    files = {k: (ROOT / k).read_bytes() for k in names}
    for f in [*FILES, *("evidence/" + k for k in ANCHORS)]:
        files["experiments/hu_load_prediction/" + f] = (HERE / f).read_bytes()
    files["START.md"] = (HERE / "START.md").read_bytes()
    files["SHA256SUMS"] = "".join(
        hashlib.sha256(data).hexdigest() + "  " + k + "\n" for k, data in sorted(files.items())
    ).encode()
    with ZipFile(path, "x") as z:
        for k, data in sorted(files.items()):
            entry = ZipInfo(k)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(path) as z:
        check(
            z.namelist() == sorted(files) and all(z.read(k) == v for k, v in files.items()),
            "kit changed",
        )
    print(len(files), path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    pack(cli.parse_args().output)
