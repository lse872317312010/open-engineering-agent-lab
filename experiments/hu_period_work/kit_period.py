"""Prepare a portable self-service kit using an explicit list of code, inputs and references."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from period_scope import HERE, ROOT, SPEC, digest, pinned, require, sha
from run_case import PAGE, PAGE_SHA
from verify_period import inventory

FILES = """README.md START.md PROTOCOL.md MATERIAL.md contract.json request.json fingerprints.json
    build_solver.py inventory_model.py period_scope.py scan_period.py period_math.py
    period_records.py material_coverage.py review_period.py compare_backend.py
    verify_period.py export_period.py run_case.py restore_evidence.py native_store.py
    offline_fields.py kit_period.py
    test_period.py test_period_records.py test_material.py test_distribution.py
    workbench.html""".split()
SUPPORT = """LICENSE research/licenses/SciPy-1.15.3.txt research/reviews/hu-period-work.md
    benchmarks/hu_recovery/requirements.txt""".split()


def entries():
    pinned(PAGE, PAGE_SHA)
    names = list(SPEC["pins"]) + SUPPORT
    for k in FILES:
        names.append((HERE / k).relative_to(ROOT).as_posix())
    records = inventory()
    for name, meta in records.items():
        # The working kit contains all pinned templates and program sources.
        # Native solves are optional and recovered from the immutable evidence commit.
        if name.endswith((".zip", ".gz")):
            continue
        path = HERE / "evidence" / name
        pinned(path, meta["sha256"])
        names.append(path.relative_to(ROOT).as_posix())
    require(len(names) == len(set(names)), "duplicated input")
    data = {k: (ROOT / k).read_bytes() for k in names}
    for k in ["START.md", "request.json"]:
        data[k] = (HERE / k).read_bytes()
    checks = "".join(digest(value) + "  " + name + "\n" for name, value in sorted(data.items()))
    data["SHA256SUMS"] = checks.encode()
    return data


def pack(output):
    files = entries()
    with ZipFile(output, "x") as z:
        for key, content in sorted(files.items()):
            info = ZipInfo(key)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(output) as z:
        require(
            z.namelist() == sorted(files) and all(z.read(k) == v for k, v in files.items()),
            "kit mismatch",
        )
    print(len(files), output.stat().st_size, sha(output))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    pack(p.parse_args().output)
