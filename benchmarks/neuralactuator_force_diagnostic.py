"""Exact author NAD force-x independent OLS diagnostic, not NeuralActuator reproduction.

Reads only four operator-supplied CSVs and an exact schema; never author code.
No network or plant/controller run. Use trusted Python, checkout and directories.
"""

import argparse
import csv
import hashlib
import io
import json
import tempfile
from pathlib import Path

import numpy as np

from oeal import algorithm_model, paper_source
from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

BASE = "c2fc817dd39ce5b22c29fec9579bede9829a94b9"
REPO = Path(__file__).resolve().parents[1]
AUTHOR_REF = "d812ba3793e94a65de2315dbd3a845aa09efe082"
PINS = {
    algorithm_model: "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    paper_source: "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
SCHEMA = "docs/dataset.md"
TRAIN = (
    "data/force_sensor/force_x_plus/train/001.csv",
    "data/force_sensor/force_x_plus/train/002.csv",
)
TEST = "data/force_sensor/force_x_plus/test/001.csv"
REFERENCE = "data/force_sensor/force_x_plus_ref/test/001.csv"
SOURCES = {
    SCHEMA: (
        10286,
        "3e640479efad171b3996b0171f00b72020fb25db31756648ab69f4b5e056fc00",
        "cec76fcaf1cc1261e0b95ecd9562d6e043428c3b",
    ),
    TRAIN[0]: (
        195859,
        "737fca14931abf6b8f2ceeee0980ff1eb6328f2ad96afd2dfc433cb9734d6e3a",
        "6b24007a4a3fc749de212a9cc549fc57c41bc1f5",
    ),
    TRAIN[1]: (
        182312,
        "4ad5d58b2b3b42417fa40dae0f48f9bc1de10e1bde1a07f70301e29e8fb32e1f",
        "1170630a9c6c9f98199c792a0434b0fd2502bd1f",
    ),
    TEST: (
        237752,
        "b6f850350f29f7c5fad35e1acd41ba2e1f826343dd36ca166137f3dc3bdaecf1",
        "936fa155032410457692e010aa78260b347a72c6",
    ),
    REFERENCE: (
        225794,
        "0adb6e618c7ba1b6f0119d29733e29dee8721b212be58875cdfd6189bacb8bea",
        "4f8c1b7126b094be246404edf38d9aca80367393",
    ),
}
ROW_COUNTS = dict(zip((*TRAIN, TEST, REFERENCE), (451, 415, 542, 542), strict=True))
NAMES = tuple(
    [f"i{j}_over_one_a" for j in range(1, 5)] + [f"e{j}_over_one_rad" for j in range(1, 5)]
)
SENTINEL = -999.0


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def read_sources(root):
    for module, expected in PINS.items():
        p = REPO / "src/oeal" / (module.__name__.split(".")[-1] + ".py")
        if Path(module.__file__).resolve() != p.resolve() or sha(p.read_bytes()) != expected:
            raise ValueError(f"OEAL source pin mismatch: {module.__name__}")
    result = {}
    for name, expected in SOURCES.items():
        p = Path(root) / name
        if not p.is_file() or p.is_symlink():
            raise ValueError(f"Missing or linked author source: {name}")
        raw = p.read_bytes()
        if (len(raw), sha(raw), blob_sha(raw)) != expected:
            raise ValueError(f"Author source identity mismatch: {name}")
        result[name] = raw
    return result


def load_csv(raw, path):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    rows = list(reader)
    fields = reader.fieldnames or []
    if len(fields) != 44 or len(set(fields)) != 44 or len(rows) != ROW_COUNTS[path]:
        raise ValueError(f"Unexpected schema/rows: {path}")
    z = np.asarray([[float(r[c]) for c in fields] for r in rows])
    t = np.asarray([float(r["timestamp"]) for r in rows])
    if not np.isfinite(z).all() or not np.all(np.diff(t) > 0):
        raise ValueError(f"Invalid/nonmonotone sample in {path}")
    x = np.asarray(
        [
            [float(r[f"current{j}"]) / 1000 for j in range(1, 5)]
            + [float(r[f"goal_pos{j}"]) - float(r[f"pos{j}"]) for j in range(1, 5)]
            for r in rows
        ]
    )
    force = np.asarray([[float(r[c]) for c in ("force_x", "force_y", "force_z")] for r in rows])
    if path == REFERENCE:
        if not np.all(force == SENTINEL):
            raise ValueError("Expected unmeasured reference force sentinel")
    elif np.any(force == SENTINEL):
        raise ValueError("Expected valid measured F/T on contact trajectories")
    return x, force[:, 0], t


def fit(train):
    x = np.vstack([a[0] for a in train])
    y = np.concatenate([a[1] for a in train])
    if len(y) != 866 or np.any(y == SENTINEL):
        raise ValueError("Wrong training split or unmeasured label")
    mu, scale = x.mean(axis=0), x.std(axis=0)
    if not np.all(scale > 0):
        raise ValueError("Degenerate features")
    m = np.c_[np.ones(len(x)), (x - mu) / scale]
    coef, _, rank, _ = np.linalg.lstsq(m, y, rcond=None)
    if rank != 9 or not np.isfinite(coef).all():
        raise ValueError("Nonfull-rank independent OLS")
    raw = np.r_[coef[0] - np.dot(coef[1:] / scale, mu), coef[1:] / scale]
    return raw, int(rank), x.min(axis=0), x.max(axis=0), float(y.mean())


def build_model(coef, schema):
    txt = schema.decode()
    digest = sha(schema)
    start = txt.index("## OpenManipulator-X CSVs")
    end = txt.index("## SO-101 CSVs")
    source = verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": (
                "Dou et al RSS2026 DOI10.15607/RSS.2026.XXII.159; author data schema at "
                + AUTHOR_REF
                + "; independent OLS diagnostic only, not paper architecture."
            ),
            "source_kind": "transcription",
            "source_sha256": digest,
            "extractor": "utf8",
            "pages": [{"page": 1, "text": txt, "sha256": digest}],
        }
    )
    spec = {
        "schema": "oeal.algorithm-spec/1",
        "id": "nad-omx-force-x-diagnostic-ols",
        "source_sha256": digest,
        "period_s": 0.017,
        "assumptions": [
            "Independent OLS diagnostic, not author NeuralActuator transformer.",
            "Inputs divided by 1 A or 1 rad; output represents force_x divided by 1 N.",
            "Fit two author TRAIN trajectories only; separate author TEST trajectory scored.",
            "Reference sentinel -999 = unavailable force, never scored as measured zero.",
            "Marginal train range guard only, not joint distribution support.",
            "17 ms is nominal compiler convention; recorded timestamps are not fixed epochs.",
        ],
        "inputs": dict.fromkeys(NAMES, "1"),
        "parameters": {f"c{j}": {"unit": "1", "value": float(c)} for j, c in enumerate(coef)},
        "states": {},
        "equations": [
            {
                "name": "force_x_over_one_n",
                "unit": "1",
                "expr": "c0+" + "+".join(f"c{j}*{name}" for j, name in enumerate(NAMES, 1)),
                "anchor": {
                    "page": 1,
                    "start": start,
                    "end": end,
                    "sha256": sha(txt[start:end].encode()),
                },
            }
        ],
        "outputs": {"force_x_over_one_n": "force_x_over_one_n"},
        "updates": {},
    }
    return compile_model(spec, source), spec


def in_domain(x, lower, upper):
    x = np.asarray(x, dtype=float)
    return x.shape == (len(NAMES),) and np.isfinite(x).all() and np.all((x >= lower) & (x <= upper))


def guarded_force(model, x, lower, upper):
    """Only valid within marginal bounds; not safety-certified contact force."""
    if not in_domain(x, lower, upper):
        raise ValueError("Outside marginal training bounds")
    return float(
        model.step(dict(zip(NAMES, map(float, x), strict=True)))["outputs"]["force_x_over_one_n"]
    )


def metrics(p, y):
    if not len(y):
        return None
    e = p - y
    return {
        "rows": len(y),
        "rmse_N": float(np.sqrt(np.mean(e**2))),
        "mae_N": float(np.mean(abs(e))),
    }


def replay(sources):
    records = {p: load_csv(sources[p], p) for p in ROW_COUNTS}
    coef, rank, lower, upper, mean = fit([records[p] for p in TRAIN])
    model, spec = build_model(coef, sources[SCHEMA])
    result, trace = {}, []
    count = 0
    for name, (x, y, t) in records.items():
        pred = coef[0] + x @ coef[1:]
        inside = np.array([in_domain(row, lower, upper) for row in x])
        valid = y != SENTINEL
        compiled = []
        for i, (row, ok, p, label, epoch) in enumerate(zip(x, inside, pred, y, t, strict=True), 1):
            if ok:
                actual = guarded_force(model, row, lower, upper)
                if abs(actual - p) > 1e-10:
                    raise RuntimeError("Compiled scalar differs from independent reference")
                compiled.append(abs(actual - p))
                count += 1
            else:
                try:
                    guarded_force(model, row, lower, upper)
                except ValueError:
                    actual = None
                else:
                    raise RuntimeError("Guard accepted out-of-domain sample")
            trace.append(
                [
                    name,
                    i,
                    float(epoch),
                    bool(ok),
                    bool(label != SENTINEL),
                    float(label) if label != SENTINEL else None,
                    actual,
                    float(p),
                ]
            )
        result[name] = {
            "rows": len(y),
            "label_valid": int(valid.sum()),
            "guard_inside": int(inside.sum()),
            "guard_rejected": int((~inside).sum()),
            "max_compiler_reference_delta_N": max(compiled, default=None),
            "all_offline": metrics(pred[valid], y[valid]),
            "inside": metrics(pred[valid & inside], y[valid & inside]),
            "zero_baseline": metrics(np.zeros(valid.sum()), y[valid]),
            "train_mean_baseline": metrics(np.full(valid.sum(), mean), y[valid]),
            "offline_prediction_mean_abs_N": float(np.mean(abs(pred))),
            "dt_s": list(map(float, [min(np.diff(t)), np.median(np.diff(t)), max(np.diff(t))])),
            "label_range_N": list(map(float, [min(y[valid]), max(y[valid])]))
            if valid.any()
            else None,
        }
    bad = [(lower + upper) / 2 for _ in range(3)]
    bad[0][0] = float("nan")
    bad[1][0] = upper[0] + 0.1
    bad[2][0] = float("inf")
    for row in bad:
        try:
            guarded_force(model, row, lower, upper)
        except ValueError:
            continue
        raise RuntimeError("Negative guard unexpectedly admitted")
    if (
        len(trace) != 1950
        or count != 1840
        or result[TEST]["guard_inside"] != 437
        or result[REFERENCE]["label_valid"] != 0
        or abs(result[TEST]["inside"]["mae_N"] - 0.5014950039471954) > 1e-9
    ):
        raise RuntimeError("Scoped replay regression")
    return {
        "reference_oeal_commit": BASE,
        "paper_doi": "10.15607/RSS.2026.XXII.159",
        "author_expanded_preprint": "https://arxiv.org/html/2607.11734v1",
        "author_repository": "https://github.com/Frank-ZY-Dou/Dynamics-Modeling",
        "author_commit": AUTHOR_REF,
        "dataset_license": "MIT (author schema)",
        "paper_pdf_binary_verified": False,
        "author_transformer_reproduced": False,
        "physical_actuator_torque_verified": False,
        "native_closed_loop_verified": False,
        "scientific_acceptance": False,
        "independent_hardware_verified": False,
        "source_schema_bound": True,
        "train_count": 866,
        "train_rank": rank,
        "training_paths": TRAIN,
        "test_path": TEST,
        "unmeasured_reference_path": REFERENCE,
        "source_hashes": {
            k: dict(bytes=n, sha256=d, git_blob_sha1=h) for k, (n, d, h) in SOURCES.items()
        },
        "records": result,
        "record_count": len(trace),
        "compiled_scalar_count": count,
        "coefficients": coef.tolist(),
        "marginal_bounds": [lower.tolist(), upper.tolist()],
        "sentinel": SENTINEL,
        "negative_guard_probes": len(bad),
        "spec": spec,
        "compiler_description": model.description,
        "scope": "Offline independent scalar force-x OLS diagnostic; not author Transformer, "
        "3D force/gate, physical torque, native dynamic closed-loop or new hardware.",
    }, trace


def json_bytes(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def render(source_root):
    report, trace = replay(read_sources(source_root))
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        [
            "source",
            "row",
            "timestamp_s",
            "within_marginal_bounds",
            "measured_label",
            "measured_force_x_N",
            "guarded_compiled_N",
            "offline_diagnostic_N",
        ]
    )
    writer.writerows(trace)
    files = {"result.json": json_bytes(report), "trace.csv": stream.getvalue().encode()}
    receipt = {
        "schema": "oeal.neuralactuator-independent-diagnostic/1",
        "author_commit": AUTHOR_REF,
        "reference_oeal_commit": BASE,
        "artifacts": {k: dict(bytes=len(v), sha256=sha(v)) for k, v in files.items()},
        "scope": "Exact source-data diagnostic replay, not author model acceptance.",
    }
    files["receipt.json"] = json_bytes(receipt)
    return files


def run(source_root, out, verify_only=False):
    target = Path(out)
    if not verify_only and (target.exists() or target.is_symlink()):
        raise ValueError("Output directory already exists")
    if verify_only and (not target.is_dir() or target.is_symlink()):
        raise ValueError("Missing or linked output directory")
    files = render(source_root)
    if verify_only:
        if {p.name for p in target.iterdir()} != set(files):
            raise ValueError("Unexpected receipt inventory")
        for name, data in files.items():
            p = target / name
            if not p.is_file() or p.is_symlink() or p.read_bytes() != data:
                raise ValueError(f"Receipt replay mismatch: {name}")
    else:
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            stage = Path(temp) / "result"
            stage.mkdir()
            for name, data in files.items():
                (stage / name).write_bytes(data)
            if target.exists() or target.is_symlink():
                raise ValueError("Output directory already exists")
            stage.rename(target)
    return json.loads(files["result.json"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    try:
        run(args.source_root, args.out, args.verify_only)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
