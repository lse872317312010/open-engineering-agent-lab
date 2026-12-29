"""Replay the exact private Zhu/Howe Fig. 10/11 historical source-plot gate.

DOI 10.1109/60.900501. Supply an authorized PDF and the independently reviewed
private anchor/run archive. Neither is downloaded, committed, or redistributed.
This is one immutable historical experiment, not a general-purpose PDF reader.
A/B failed fits and three unreadable anchors remain part of the fixed evidence.
C is only conditional plot compatibility; no hardware/scientific admission.

Run: python -m benchmarks.classic_zhu_source_skew --source-pdf /path/source.pdf
     --anchor-archive /path/private.zip --output /new/evidence
Verify: same arguments plus --verify-only (read-only; no numerical replay).
Requires original numerical dependencies and matching pdftoppm raster for run.
Trust the interpreter, installed dependencies, checkout and output parent; this
is not adversarial attestation and assumes no concurrent file modification.
"""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORICAL_REFERENCE_BASE = "10e2db0705b5af226f26696a48d869e9d37ab7fa"
SOURCE_SHA = "0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db"
ANCHOR_ARCHIVE_SHA = "ec297bfed68904fd7211329c75fef1ff9a1f3cd3f272dae33266dff222814e29"
RUNNER_SHA = "8ccfb58f636e358656d73e8266b54c03542bc7c13c87134af477f768b69d5c0c"
RASTER_SHA = "e12595e30845ff161cf5d1518e2f02433c6a5c6c75e8c72a3a16ff775088256c"
OUTPUT_SHA = {
    "calibration.csv": "1c6ee60f006d152184b233165dab38c3204543746e659800572fc7a4c1e0a74d",
    "peak_holdout.csv": "17c94cb4ba3ef97c1227655eb0689f36e0490f7f56fda517ac66b769d1a16673",
    "summary.json": "c132b9c8c97e8c8a52bb5a2dc2e07edca0bc8b23db02cc37be6fca93856d5511",
    "unreadable.csv": "a4fff19039503d26f9d275c15b1a2a28243ba2d6d11bbf48b7cb0e644c1e0f9a",
    "wave_holdout.csv": "eeee7fb71af9cdb6dacb52e6f503763220418aba615e8f4e8735c65294f58b23",
}
TRACE_HASH_ORDER = ("wave_holdout.csv", "calibration.csv", "peak_holdout.csv", "unreadable.csv")
PINS = {
    "examples/paper/classic_zhu_cogging.md": (
        "1da5c009588e416d9cec227f2f4685107b070a7febff4f56b771f503731180cf"
    ),
    "examples/paper/classic_zhu_cogging.json": (
        "b06852b87bd18c15289e61cba9da94a4dd0ac5c88faefc8ed7e630f8ff3e73b9"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
    "src/oeal/__init__.py": ("c919376461f083fe3128151bba96e468fd115a842f08b2740a824dcb54d148ed"),
}
# -I excludes caller PYTHONPATH and user site. Bind actual imported modules to
# the verified local checkout (not an unrelated installed OEAL distribution).
_BOOTSTRAP = """
import runpy, sys
from pathlib import Path
runner, source, repo, output = sys.argv[1:]
root = Path(repo)
sys.path.insert(0, str(root / "src"))
import oeal.algorithm_model, oeal.paper_source
for module, relative in ((oeal.algorithm_model, "src/oeal/algorithm_model.py"),
                         (oeal.paper_source, "src/oeal/paper_source.py")):
    if Path(module.__file__).resolve() != (root / relative).resolve():
        raise ValueError("Unexpected OEAL import location")
sys.argv = [runner, source, repo, output]
runpy.run_path(runner, run_name="__main__")
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked_bytes(path, expected, label, limit=20 * 1024**2):
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"{label}: expected a regular local file")
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit or digest(data) != expected:
        raise ValueError(f"{label}: SHA-256 mismatch or oversized input")
    return data


def verify_inputs(source, archive, root=ROOT):
    """Return exact input bytes only after independent, fixed expected hashes."""
    pdf = checked_bytes(source, SOURCE_SHA, "Zhu source PDF")
    zip_bytes = checked_bytes(archive, ANCHOR_ARCHIVE_SHA, "Zhu private anchor archive")
    for path, expected in PINS.items():
        checked_bytes(root / path, expected, f"Zhu native pin {path}")
    # No caller-supplied scripts are accepted. This byte-pinned, previously
    # reviewed original script is read only, with no ZIP path extraction.
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        runner = z.read("run.py")
        if digest(runner) != RUNNER_SHA:
            raise ValueError("Archived runner SHA-256 mismatch")
        for name, expected in OUTPUT_SHA.items():
            if digest(z.read(f"evidence/{name}")) != expected:
                raise ValueError(f"Archived historical output mismatch: {name}")
    return pdf, runner


def verify_outputs(output):
    """Reject resealed summaries and any missing/extra/nonregular evidence."""
    if output.is_symlink() or not output.is_dir():
        raise ValueError("Expected an existing regular evidence directory")
    if {p.name for p in output.iterdir()} != set(OUTPUT_SHA):
        raise ValueError("Historical output set mismatch")
    for name, expected in OUTPUT_SHA.items():
        checked_bytes(output / name, expected, f"Historical output {name}")


def normalize_generated_summary(output):
    """Normalize only nondeterministic historical trace-signature key ordering.

    The original runner enumerates glob("*.csv"), whose order varies by FS.
    No data, numeric values or hash values may change. The final file must
    still equal the independent immutable historical summary digest. Never
    do this during verify-only, or on caller-provided evidence.
    """
    p = output / "summary.json"
    raw = p.read_bytes()
    if digest(raw) == OUTPUT_SHA["summary.json"]:
        return
    for name in TRACE_HASH_ORDER:
        checked_bytes(output / name, OUTPUT_SHA[name], f"Generated trace {name}")

    def unique_object(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate generated JSON keys")
        return result

    summary = json.loads(raw, object_pairs_hook=unique_object)
    traces = summary["trace_hashes"]
    if traces != {name: OUTPUT_SHA[name] for name in TRACE_HASH_ORDER}:
        raise ValueError("Generated trace identities differ")
    summary["trace_hashes"] = {name: traces[name] for name in TRACE_HASH_ORDER}
    normalized = (json.dumps(summary, indent=2) + "\n").encode()
    if digest(normalized) != OUTPUT_SHA["summary.json"]:
        raise ValueError("Generated summary does not equal immutable historical values")
    p.write_bytes(normalized)


def runner_command(stage, local_run, local_pdf, root, output):
    """Use fresh cache namespace as -B alone only suppresses cache writes."""
    return [
        sys.executable,
        "-I",
        "-B",
        "-X",
        f"pycache_prefix={stage / 'fresh-pycache'}",
        "-c",
        _BOOTSTRAP,
        str(local_run),
        str(local_pdf),
        str(root),
        str(output),
    ]


def replay(source, archive, output, *, verify_only=False, root=ROOT):
    pdf, runner = verify_inputs(source, archive, root)
    if verify_only:
        verify_outputs(output)
        return
    if output.exists() or output.is_symlink():
        raise ValueError("Replay output must be a new directory")
    # Source and runner live in system temporary storage. Separate output
    # staging is in the destination parent: same-filesystem directory rename
    # after validation means no partial final output even if copying fails.
    if not output.parent.is_dir():
        raise ValueError("Replay output parent must exist")
    with (
        tempfile.TemporaryDirectory(prefix="oeal-zhu-") as tmp,
        tempfile.TemporaryDirectory(prefix=".oeal-zhu-", dir=output.parent) as staging,
    ):
        root = root.resolve()
        stage = Path(tmp)
        local_pdf, local_run = stage / "source.pdf", stage / "run.py"
        local_pdf.write_bytes(pdf)
        local_run.write_bytes(runner)
        generated = Path(staging).resolve() / "evidence"
        env = dict(os.environ, OPENBLAS_NUM_THREADS="1")
        subprocess.run(
            runner_command(stage, local_run, local_pdf, root, generated),
            cwd=stage,
            env=env,
            capture_output=True,
            check=True,
            timeout=120,
        )
        normalize_generated_summary(generated)
        verify_outputs(generated)
        if output.exists() or output.is_symlink():
            raise ValueError("Replay output appeared during staging")
        generated.rename(output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--anchor-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        replay(args.source_pdf, args.anchor_archive, args.output, verify_only=args.verify_only)
    except (ValueError, OSError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Zhu historical gate rejected: {exc}\n")
    print(
        json.dumps(
            {
                "historical_reference_base": HISTORICAL_REFERENCE_BASE,
                "mode": "verify-only" if args.verify_only else "replay",
                "historical_outputs_exact": True,
                "native_pins_exact": True,
                "source_and_anchor_archive_exact": True,
                "source_raster_reference_sha256": RASTER_SHA,
                "scientific_acceptance": False,
                "hardware_acceptance": False,
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
