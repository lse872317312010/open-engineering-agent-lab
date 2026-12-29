"""Replay the privately archived, independently reviewed Katz nonzero contour gate.

Requires the exact local author PDF/repository, old private author evidence ZIP
and fixed private nonzero contour ZIP. Only the two pinned OEAL-authored scripts
are run, never author code. This is an optional historical replay, not admission.
"""

import argparse
import hashlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from benchmarks import classic_katz_author_data as katz

ARCHIVE_SHA256 = "bad758e48fa3f9693569b601d0d8fed3c1e224b0f3808f5739619a23ebc09ad9"
OLD_ARCHIVE_SHA256 = "3879f1beb8349c4bce2b064dbe67e65317afb8de873f8c5cfecba92cc94b9353"
REVIEWED_NATIVE_COMMIT = "10e2db0705b5af226f26696a48d869e9d37ab7fa"
OUTPUT_PINS = {
    "contour-summary.json": "52677f608af28eef1c8c37f3281c4ee634119ca93c16322556ccaa320de527ce",
    "component-results.json": "175313138840005092c354a33a6519b1ed75c373853ec3ed11328074e11c9699",
    "label-binding.json": "4a923eb68a1c5652ad3255cd5e5b3a7e16a0e9b20dcc7d4eac9061637e73531b",
    "geometry-graph.json": "eb00f5834efb9db3a9884b5f3278a6c781fe9e1d2f9b4aee878677ff52c2f1cb",
    "exclusion-witnesses.json": "38a93645f2a22ae6832f4868810f62120e45ee503f219a6c69fb5f8d3fb8275d",
}
SCRIPT_PINS = {
    "run_contours.py": "d653b5dfdbb78259acff7ec3ce52d0f21b5166f95b9b5ffaf2bfa08c766eb08b",
    "verify_contours.py": "5cbb12061e817e48054ebe1fa1b8aad673e511cc9994c35864e67175eda5a6ac",
}
MEMBERS = (
    set(OUTPUT_PINS)
    | set(SCRIPT_PINS)
    | {
        "README-contour-gate.md",
        "SHA256SUMS.txt",
        "contour-run.log",
        "verify-contours.log",
    }
)
RECEIPT = "replay_receipt.json"
TRUST_SCOPE = (
    "Trusted interpreter, dependencies, parent launcher and clean native checkout/cache required; "
    "no adversarial host or concurrent source mutation attestation. Child uses a fresh cache "
    "prefix and disables bytecode writes."
)
SCOPE = (
    "Conditional author-map geometry and visible-segment envelopes only; "
    "52/56 bound components had at least one conditionally excluded visible segment or "
    "interval; 4 with no identified exclusion are not passes; 49 unlabeled or unresolved "
    "paths across 48 components, 21 unpaired labels; "
    "old four zero-line misses retained; no author error, topology completion, "
    "full source match or hardware validation established."
)


def pinned_bytes(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or linked archive")
    with path.open("rb") as stream:
        data = stream.read(16 * 1024**2 + 1)
    if len(data) > 16 * 1024**2 or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("archive hash mismatch")
    return data


def reviewed_archive(path):
    # Read the bytes once. No extractall, arbitrary paths, duplicate members or
    # caller-supplied scripts; only fixed, internally authored script bytes.
    data = pinned_bytes(path, ARCHIVE_SHA256)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        info = archive.infolist()
        if len(info) != len(MEMBERS) or {item.filename for item in info} != MEMBERS:
            raise ValueError("unexpected contour archive members")
        if any(
            item.is_dir() or stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)
            for item in info
        ):
            raise ValueError("nonregular contour archive member")
        verified = {}
        for name, digest in (OUTPUT_PINS | SCRIPT_PINS).items():
            raw = archive.read(name)
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError(f"contour archive member hash mismatch: {name}")
            if name in SCRIPT_PINS:
                verified[name] = raw
        return verified


def receipt():
    return {
        "schema": "oeal.katz-contour-replay/1",
        "paper_id": "8.3",
        "source_pdf_sha256": katz.SOURCE_PDF_SHA256,
        "author_commit": katz.AUTHOR_COMMIT,
        "author_tree": katz.AUTHOR_TREE,
        "sourcepins": katz.SOURCE_PINS,
        "old_archive_sha256": OLD_ARCHIVE_SHA256,
        "reviewed_contour_archive_sha256": ARCHIVE_SHA256,
        "reviewed_native_commit": REVIEWED_NATIVE_COMMIT,
        "execution_native_checkout_head": katz.native_checkout_head(),
        "native_file_sha256": {m.__name__: katz.sha(Path(m.__file__)) for m in katz.NATIVE_PINS},
        "script_sha256": SCRIPT_PINS,
        "output_sha256": OUTPUT_PINS,
        "scientific_acceptance": "open",
        "scope": SCOPE,
        "trust_scope": TRUST_SCOPE,
    }


def receipt_bytes():
    return (json.dumps(receipt(), indent=2) + "\n").encode()


def verify_output(output):
    if output.is_symlink() or not output.is_dir():
        raise ValueError("missing or linked output directory")
    if {p.name for p in output.iterdir()} != set(OUTPUT_PINS) | {RECEIPT}:
        raise ValueError("unexpected contour output inventory")
    for name, digest in OUTPUT_PINS.items():
        katz.require_hash(output / name, digest)
    r = output / RECEIPT
    if r.is_symlink() or not r.is_file() or r.read_bytes() != receipt_bytes():
        raise ValueError("contour receipt or scientific scope mismatch")
    return receipt()


def isolated_python_command(source, script, cache):
    if cache.exists() or cache.is_symlink():
        raise ValueError("child cache prefix must be fresh")
    bootstrap = "import runpy,sys;sys.path.insert(0,sys.argv[1]);runpy.run_path(sys.argv[2])"
    return [
        sys.executable,
        "-I",
        "-B",
        "-X",
        f"pycache_prefix={cache}",
        "-c",
        bootstrap,
        str(source),
        str(script),
    ]


def replay(pdf, author, old_bytes, scripts, work, output):
    # Staging links are internally constructed only after strict original source
    # verification. The archived script verifies source hashes yet again.
    (work / "source.pdf").symlink_to(pdf.resolve())
    (work / "author-exact").symlink_to(author.resolve(), target_is_directory=True)
    (work / "katz-author-map-source-evidence.zip").write_bytes(old_bytes)
    for name, content in scripts.items():
        (work / name).write_bytes(content)
    source = Path(katz.algorithm_model.__file__).resolve().parents[1]
    # Fresh prefix prevents even timestamp-valid stale local pyc reads; -B disables writes.
    cache = work / "fresh-child-cache"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "GIT_"))}
    env.update(
        OPENBLAS_NUM_THREADS="1",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_NO_LAZY_FETCH="1",
        GIT_ALLOW_PROTOCOL="",
    )
    for name in SCRIPT_PINS:
        katz.require_hash(work / name, SCRIPT_PINS[name])
        subprocess.run(
            isolated_python_command(source, work / name, cache),
            cwd=work,
            env=env,
            check=True,
            capture_output=True,
            timeout=120,
        )
    for name, digest in OUTPUT_PINS.items():
        katz.require_hash(work / name, digest)
        (output / name).write_bytes((work / name).read_bytes())


def run(pdf, author, old_archive, archive, output, *, verify_only=False):
    katz.check_inputs(pdf, author)
    old = pinned_bytes(old_archive, OLD_ARCHIVE_SHA256)
    scripts = reviewed_archive(archive)
    if verify_only:
        return verify_output(output)
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise ValueError("contour output directory must be new with existing parent")
    with tempfile.TemporaryDirectory(prefix=".katz-contour-", dir=output.parent) as temp:
        root = Path(temp).resolve()
        work, stage = root / "work", root / "results"
        work.mkdir()
        stage.mkdir()
        replay(pdf, author, old, scripts, work, stage)
        (stage / RECEIPT).write_bytes(receipt_bytes())
        verify_output(stage)
        katz.check_inputs(pdf, author)
        # Reject input mutation between the start and the evidence commit.
        pinned_bytes(old_archive, OLD_ARCHIVE_SHA256)
        reviewed_archive(archive)
        if output.exists() or output.is_symlink():
            raise ValueError("contour output directory appeared during replay")
        stage.rename(output)
    return verify_output(output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--author-repo", type=Path, required=True)
    parser.add_argument("--old-evidence-zip", type=Path, required=True)
    parser.add_argument("--contour-evidence-zip", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = run(
            args.source_pdf,
            args.author_repo,
            args.old_evidence_zip,
            args.contour_evidence_zip,
            args.output_dir,
            verify_only=args.verify_only,
        )
    except (ValueError, OSError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Katz contour replay blocked: {exc}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
