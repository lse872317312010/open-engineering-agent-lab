"""Kotov backlash telemetry: private, operator-authorized static measurement diagnostic."""

import argparse
import csv
import hashlib
import json
import math
import stat
import statistics
import tempfile
from datetime import datetime
from pathlib import Path

from oeal import algorithm_model, paper_source

BASE = "46b511415fd904e5054ecfff65e4a0d7566b7e4e"
REPO = Path(__file__).resolve().parents[1]
DOI = "10.1016/j.ohx.2026.e00767"
DATASET_DOI = "10.5281/zenodo.19261714"
DATA_COMMIT = "5273b56230f38cae1201103dc30d64b2ceebf3ef"
DATA_REPO = "https://github.com/roboninecom/Measuring-Backlash-in-Popular-UART-Servos"
TITLE = "An open-source test stand for backlash measurement in low-cost UART servo motors"
ANCHOR = (
    "Kotov Sec7.1 Eq1-2: absolute separation of mean encoder positions under "
    "reverse load directions. Sec7.2.1 Eq3-7: convert counts to degrees using "
    "360/4096, and arc displacement using radius 0.1 m and radians per count."
)
DEPENDENCIES = {
    algorithm_model: (
        "src/oeal/algorithm_model.py",
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    ),
    paper_source: (
        "src/oeal/paper_source.py",
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    ),
}
# Each record: byte count, SHA256, Git blob SHA1, DUT IDs, puller IDs, stretched targets.
PINS = {
    "single": (
        27163,
        "067ad48c2d18a2e60fe8b1900598ecf52aa40e151780264ab7aee16de6270c2f",
        "f54a8cdfae939f596e9b117b2f2e1e1620a23069", (5,), (3, 4), (2147, 1947),
    ),
    "single_3250": (
        43871,
        "b5adc33ed1d9b83f7bd368630aace485716e9dc293cf14cc3b025374be51c849",
        "eedc5db6024f1b121cc7fce1f8c66a9a8042094d", (4,), (2, 1), (2147, 1947),
    ),
    "nocomp2": (
        34569,
        "11c62dcdcc1550ad4a495fe533b566d5e5f34323e3f074199442cd817ed8eafd",
        "4f2bcc485e8f66e385225e2b51ecc5741e2c4d42", (1, 2), (3, 4), (2247, 1847),
    ),
    "comp2": (
        50536,
        "eca1e69d17376979462e6a208fa649cc4906a82d6efd7d63456cf82166d2eb21",
        "9da4a865f2d134a63b0824e6e3cae682d88437f3", (1, 2), (3, 4), (2247, 1847),
    ),
    "pgain_zero_db": (
        39581,
        "75c484654bbe4b9f767bc10a8d84639c49a16150209c23991434440611956df8",
        "d59c80af80e9758fb04ae4cfaea02352956f24ac", (1, 2), (3, 4), (2247, 1847),
    ),
}
EXPECTED = {
    "single": (273, 12, 0),
    "single_3250": (402, 4, 14),
    "nocomp2": (274, 12, 0),
    "comp2": (402, 18, 0),
    "pgain_zero_db": (318, 14, 1),
}
TABLE4 = {
    "single": {"loaded": 14.78, "unloaded": 7.03},
    "nocomp2": {"loaded": 7.67, "unloaded": 5.33},
    "single_3250": {"loaded": 3.78, "unloaded": 1.48},
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build_model():
    for module, (rel, digest) in DEPENDENCIES.items():
        p = REPO / rel
        if Path(module.__file__).resolve() != p.resolve() or sha(p.read_bytes()) != digest:
            raise ValueError("OEAL source pin mismatch")
    raw = ANCHOR.encode()
    source = {
        "schema": "oeal.paper-source/1",
        "citation": DOI + " VOR HTML technical transcription; PDF bytes unverified",
        "source_kind": "transcription",
        "source_sha256": sha(raw),
        "extractor": "utf8",
        "pages": [{"page": 1, "text": ANCHOR, "sha256": sha(raw)}],
    }
    anchor = {"page": 1, "start": 0, "end": len(ANCHOR), "sha256": sha(raw)}
    equations = [
        {"name": n, "unit": "1", "expr": expr, "anchor": anchor}
        for n, expr in (
            ("counts", "sgn*(p0-p1)"),
            ("deg", "counts*scale"),
            ("mm", "radius_mm*deg*rad_per_deg"),
        )
    ]
    spec = {
        "schema": "oeal.algorithm-spec/1",
        "id": "kotov-encoder-backlash",
        "source_sha256": sha(raw),
        "period_s": 0.1,
        "assumptions": [
            "Static aggregate of encoder plateau means, not a dynamic plant.",
            "Host chooses sign for absolute value; normalized counts, degrees and millimetres.",
            "Nominal telemetry period only, actual timestamps checked for monotonicity.",
        ],
        "inputs": {"p0": "1", "p1": "1", "sgn": "1"},
        "parameters": {
            "scale": {"unit": "1", "value": 360 / 4096},
            "radius_mm": {"unit": "1", "value": 100},
            "rad_per_deg": {"unit": "1", "value": math.pi / 180},
        },
        "states": {},
        "equations": equations,
        "outputs": {k: k for k in ("counts", "deg", "mm")},
        "updates": {},
    }
    return algorithm_model.compile_model(spec, source)


def read_pinned(path, pin):
    size, digest, blob, *_ = pin
    if path.is_symlink() or not path.is_file() or not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("Expected regular operator-provided source file")
    with path.open("rb") as handle:
        data = handle.read(size + 1)
    git_sha = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if len(data) != size or sha(data) != digest or git_sha != blob:
        raise ValueError("Source byte or Git blob identity mismatch")
    return data


def parse_stages(data, duts, pulls):
    reader = csv.DictReader(data.decode("utf-8").splitlines())
    required = {"timestamp"}
    for i in duts + pulls:
        required.update((f"target pos ({i})", f"pos ({i})"))
    if reader.fieldnames is None or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("Missing or duplicate columns")
    if not required.issubset(reader.fieldnames):
        raise ValueError("Missing needed telemetry columns")
    stages = []
    last = None
    count = 0
    startup_missing = 0
    for row in reader:
        timestamp = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
        if timestamp.tzinfo is None or last is not None and timestamp <= last:
            raise ValueError("Timestamp missing timezone or not monotone")
        last = timestamp
        key = tuple(target(row, i) for i in duts + pulls)
        blank = [row[f"pos ({i})"] == "" for i in duts + pulls]
        if any(blank):
            if count != 0 or not all(blank) or all(target(row, i) == 2047 for i in duts):
                raise ValueError("Missing position outside all-blank non-home startup row")
            startup_missing += 1
        for i in duts + pulls:
            if not 0 <= target(row, i) < 4096:
                raise ValueError("Out-of-range target count")
            if not any(blank) and not 0 <= pos(row, i) < 4096:
                raise ValueError("Out-of-range encoder count")
        count += 1
        if stages and stages[-1][0] == key:
            stages[-1][1].append(row)
        else:
            stages.append((key, [row]))
    return count, stages, startup_missing


def pos(row, i):
    return int(row[f"pos ({i})"])


def target(row, i):
    return int(row[f"target pos ({i})"])


def extract_windows(stages, duts, pulls, stretch):
    windows, attempts = [], []
    relax = (1747, 2347)
    for index, ((_, loaded), (_, released)) in enumerate(zip(stages, stages[1:], strict=False)):
        if not all(target(loaded[0], i) == target(released[0], i) == 2047 for i in duts):
            continue
        direction = next(
            (
                j for j, i in enumerate(pulls)
                if target(loaded[0], i) == stretch[j]
                and all(k == j or target(loaded[0], v) == relax[k] for k, v in enumerate(pulls))
            ),
            None,
        )
        if direction is None or any(
            target(released[0], i) != relax[k] for k, i in enumerate(pulls)
        ):
            continue

        def valid_loaded(row, direction=direction):
            return all(
                abs(pos(row, i) - (stretch[k] if k == direction else relax[k]))
                <= (100 if k == direction else 4)
                for k, i in enumerate(pulls)
            )

        def valid_relaxed(row):
            return all(abs(pos(row, i) - relax[k]) <= 4 for k, i in enumerate(pulls))

        a = [r for r in loaded if valid_loaded(r)][-3:]
        b = released[-3:]
        enough = len(loaded) >= 3 and len(released) >= 3
        strict = enough and all(map(valid_loaded, loaded[-3:])) and all(map(valid_relaxed, b))
        reason = (
            "short_stage" if not enough else
            "puller_not_stretched" if not a else
            "puller_not_relaxed" if not all(map(valid_relaxed, b)) else None
        )
        attempts.append({
            "stage_index": index, "direction_puller_index": direction,
            "strict_three_sample_gate": strict,
            "loaded_admissible_sample_count_capped_3": len(a),
            "released_sample_count_capped_3": len(b),
            "outcome": reason or "accepted",
        })
        if reason is None:
            windows.append((
                direction,
                [[statistics.mean(pos(r, i) for r in part) for i in duts] for part in (a, b)],
            ))
    return windows, attempts


def measures(model, windows, duts):
    metrics, max_delta = [], 0.0
    cut = math.ceil(len(windows) / 2)
    train, holdout = windows[:cut], windows[cut:]
    residuals = []
    for split, subset in (("all", windows), ("train", train), ("holdout", holdout)):
        for col, i in enumerate(duts):
            for k, kind in enumerate(("loaded", "unloaded")):
                left, right = [
                    [w[1][k][col] for w in subset if w[0] == direction]
                    for direction in (0, 1)
                ]
                result = None
                if left and right:
                    p0, p1 = statistics.mean(left), statistics.mean(right)
                    result = model.step(
                        {"p0": p0, "p1": p1, "sgn": 1 if p0 >= p1 else -1}
                    )["outputs"]
                    d = abs(p0 - p1)
                    ref = {"counts": d, "deg": d * 360 / 4096, "mm": d * 2 * math.pi / 4096 * 100}
                    max_delta = max(max_delta, *(abs(result[n] - ref[n]) for n in ref))
                metrics.append({
                    "split": split, "dut": i, "kind": kind,
                    "n": [len(left), len(right)], "estimate": result,
                })
    for col, i in enumerate(duts):
        for k, kind in enumerate(("loaded", "unloaded")):
            directions = [
                [w[1][k][col] for w in train if w[0] == direction]
                for direction in (0, 1)
            ]
            error = None
            if all(directions) and holdout:
                e = [w[1][k][col] - statistics.mean(directions[w[0]]) for w in holdout]
                error = math.sqrt(statistics.mean(x*x for x in e))
            residuals.append({"dut": i, "kind": kind, "rms_counts": error})
    if max_delta > 1e-12:
        raise ValueError("Compiler/direct geometry comparison failed")
    return metrics, residuals, max_delta


def render(root):
    model = build_model()
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Missing or linked source root")
    logs = {}
    for name, pin in PINS.items():
        size, digest, blob, duts, pulls, stretch = pin
        data = read_pinned(root / (name + ".csv"), pin)
        count, stages, startup_missing = parse_stages(data, duts, pulls)
        windows, attempts = extract_windows(stages, duts, pulls, stretch)
        rejected = len(attempts) - len(windows)
        if (count, len(windows), rejected) != EXPECTED[name]:
            raise ValueError("Pinned historical window count mismatch")
        metrics, residuals, parity = measures(model, windows, duts)
        comparison = {}
        if name in TABLE4:
            for kind, reported in TABLE4[name].items():
                actual = max(
                    m["estimate"]["counts"]
                    for m in metrics
                    if m["split"] == "all" and m["kind"] == kind and m["estimate"] is not None
                )
                comparison[kind] = {
                    "paper_counts": reported, "diagnostic_counts": actual,
                    "signed_difference_counts": actual-reported,
                }
        logs[name] = {
            "repository_path": f"logs/motor_telemetry_{name}.csv",
            "source": {"bytes": size, "sha256": digest, "git_blob": blob},
            "records": count, "startup_missing_position_rows": startup_missing,
            "accepted": len(windows), "rejected": rejected,
            "attempts": attempts, "metrics": metrics, "holdout": residuals,
            "compiler_reference_max_delta": parity,
            "table4_comparison": comparison,
            "scope": "Table 4 conditional comparison" if comparison else
                     "extra author log; not a paper Table 4 condition",
        }
    return {
        "schema": "oeal.kotov-private-backlash-diagnostic/1",
        "reference_oeal_commit": BASE,
        "paper": {
            "doi": DOI, "title": TITLE, "author": "Boris Kotov",
            "online_date": "2026-03-28", "journal": "HardwareX 26 e00767",
            "edition": "VOR public HTML technical transcription, PDF bytes unverified",
        },
        "dataset_doi": DATASET_DOI, "source_repository": DATA_REPO, "source_commit": DATA_COMMIT,
        "source_log_license_verified": False, "commercial_use_authorized": False,
        "raw_data_exported": False, "private_operator_authorized_input_only": True,
        "author_code_executed": False, "compiler_description": model.description,
        "records": sum(x["records"] for x in logs.values()),
        "attempted_windows": sum(len(x["attempts"]) for x in logs.values()),
        "accepted_windows": sum(x["accepted"] for x in logs.values()),
        "strict_gate_accepted": sum(
            a["strict_three_sample_gate"] for x in logs.values() for a in x["attempts"]
        ),
        "logs": logs,
        "scope": "Static encoder geometry and within-log holdout; no force waveform or plant.",
        "single_3250_warning": "Only 4 of 18 windows admissible; train missing one direction.",
        "native_dynamic_simulation_verified": False, "independent_hardware_verified": False,
        "full_scientific_acceptance": False,
    }


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def run(root, output, *, authorized_private_input=False, verify_only=False):
    if not authorized_private_input:
        raise ValueError("Explicit operator authorization for private research input required")
    target = Path(output)
    if not verify_only and (target.exists() or target.is_symlink()):
        raise ValueError("Output directory already exists")
    if verify_only and (not target.is_dir() or target.is_symlink()):
        raise ValueError("Missing or linked output directory")
    result = json_bytes(render(Path(root)))
    receipt = json_bytes({
        "schema": "oeal.kotov-private-receipt/1", "source_doi": DOI,
        "reference_oeal_commit": BASE, "private_research_only": True,
        "artifacts": {"result.json": {"bytes": len(result), "sha256": sha(result)}},
    })
    files = {"result.json": result, "receipt.json": receipt}
    if verify_only:
        if {p.name for p in target.iterdir()} != set(files):
            raise ValueError("Unexpected receipt inventory")
        for name, data in files.items():
            p = target / name
            if not p.is_file() or p.is_symlink() or p.read_bytes() != data:
                raise ValueError("Receipt replay mismatch")
    else:
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            stage = Path(tmp) / "result"
            stage.mkdir(mode=0o700)
            for name, data in files.items():
                (stage / name).write_bytes(data)
            if target.exists() or target.is_symlink():
                raise ValueError("Output directory already exists")
            stage.rename(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--authorized-private-input", action="store_true", required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    try:
        run(args.source_root, args.out, authorized_private_input=args.authorized_private_input,
            verify_only=args.verify_only)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
