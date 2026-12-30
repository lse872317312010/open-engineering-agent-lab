"""Wohlleben source-held-out Stair1 whole signal family, without coefficient selection."""

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import frontier_wohlleben_fourbar as prior

PRIOR_SHA = "7651d8b56587797d7fd672691d7f51043b187c0ad69121bd73daff505928f7e2"
PRIOR_CODE_SHA = "4f2661432dfeb4524ec44ab5478e8a8f2ceec6946434b3c0524b5d576b76edfb"
NEW_PINS = {
    "input-Stair_1.txt": (
        290226,
        130,
        "eace719d28776699e89bf41f0a45ad4f",
        "e80a172d88106350d924a21370652cca441e8a71323270c6992c3ec4575ac703",
    ),
    "output_empty-Stair_1_output_00.txt": (
        290234,
        972134,
        "3f907746d4f9f0eab4bce89e145b14be",
        "20874f23871f7979fa145c2854cec7ed79fb141f76efb84db60a6c9df194f8a5",
    ),
    "output_empty-Stair_1_output_01.txt": (
        290264,
        972229,
        "2ab7895c26527ff0cae4be01a4f043ab",
        "042a8fe1fd352c880237db96de48fc61f9ab9447b6b27c42e2b7796a3456008b",
    ),
    "output_empty-Stair_1_output_02.txt": (
        290268,
        972197,
        "948fada53746290291c7b664bfdc6b1a",
        "46f119844fb0dc63008972270e4436d4b97b371ff0a91cd0c1b0ab7f380f2e14",
    ),
    "output_honey-Stair_1_output_00.txt": (
        290235,
        972243,
        "1d5af5a9857ebdc12a99d4db942137c6",
        "603be1949b6889d8dc5d7068a35753fdfd80c5b9d0d8326cd805f017c6fc6a1d",
    ),
    "output_honey-Stair_1_output_01.txt": (
        290218,
        972301,
        "533f927ecf4be617c63adf3693d03e46",
        "22e14b88045991c3d8140c5dac85f902322945a89e4bf205390361008a5ba222",
    ),
    "output_honey-Stair_1_output_02.txt": (
        290236,
        972240,
        "c83e91f533b4e10634a419943920e9de",
        "d4d8465cb262c6e64da235ff66a7ff663ff331b67f58a7eba744c0d2dadcd105",
    ),
}
PORTS = ("signed", "goal", "raw")
TRAIN = ("Stair_0", "Sine_0")
HORIZONS = (1, 10, 100)


def canonical(value):
    return (
        json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_file(path, digest):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file():
        raise ValueError("missing or linked source")
    raw = p.read_bytes()
    if sha(raw) != digest:
        raise ValueError("source hash mismatch")
    return raw


def freeze(root, previous):
    # Training identities and original receipt verified before reading new measurements.
    prior.source_identity(root)
    receipt = json.loads(exact_file(previous, PRIOR_SHA))
    exact_file(prior.__file__, PRIOR_CODE_SHA)
    raw = {
        n: np.loadtxt(root / n, delimiter=",", comments="%")
        for n in sorted(prior.PINS)
        if n.startswith("output") and "_02" not in n
    }
    if len(raw) != 8 or any("Stair_1" in n or "_02" in n for n in raw):
        raise ValueError("training admission differs")
    frozen = {}
    for port in PORTS:
        logs = {n: prior.sample_log(a, port) for n, a in raw.items()}
        b = prior.base_fit([v for n, v in logs.items() if "empty" in n])
        reference = next(x["base"] for x in receipt["coeff"] if x["port"] == port)
        if not np.allclose(b, reference, atol=1e-12, rtol=1e-12):
            raise ValueError("prior base coefficients differ")
        res = {}
        for train in TRAIN:
            rows = [v for n, v in logs.items() if "honey" in n and train in n]
            for kind in ("continuous", "discrete"):
                res[(train, kind)] = prior.residual_fit(rows, b, kind)
        b.setflags(write=False)
        for values in res.values():
            values.setflags(write=False)
        frozen[port] = (b, res)
    return frozen, sorted(raw)


def test_source(root):
    meta = json.loads(exact_file(root / "metadata.json", prior.METADATA_SHA))
    records = {
        x["dataFile"]["id"]: x["dataFile"]
        for x in meta["data"]["latestVersion"]["files"]
    }
    for name, (i, size, md5, digest) in NEW_PINS.items():
        raw = exact_file(root / name, digest)
        if (
            len(raw) != size
            or hashlib.md5(raw).hexdigest() != md5
            or records[i]["filesize"] != size
            or records[i]["md5"] != md5
        ):
            raise ValueError("Stair1 official identity mismatch")


def run(root, previous):
    root = Path(root).absolute()
    frozen, train_names = freeze(root, previous)
    coefficients = {
        port: {
            "base": b.tolist(),
            "residual": {f"{t}/{k}": v.tolist() for (t, k), v in res.items()},
        }
        for port, (b, res) in frozen.items()
    }
    freeze_sha = sha(canonical(coefficients))
    test_source(root)
    schedule = np.loadtxt(root / "input-Stair_1.txt", delimiter=",", comments="%")
    metrics, rows, probes = {}, [], []
    for name in sorted(NEW_PINS):
        if not name.startswith("output"):
            continue
        raw = np.loadtxt(root / name, delimiter=",", comments="%")
        metrics[name] = prior.raw_signature(raw)
        metrics[name]["schedule"] = prior.schedule_check(raw, schedule)
        for port, (b, res) in frozen.items():
            a = prior.sample_log(raw, port)
            branches = [(None, "base", None)]
            if "honey" in name:
                branches += [(t, k, v) for (t, k), v in res.items()]
            for train, kind, v in branches:
                if port == "signed" and kind in ("base", "continuous"):
                    probe = prior.compiler_probe(prior.compile_surrogate(b, v), b, v, a)
                    probes.append(dict(file=name, train=train, branch=kind, **probe))
                for h in HORIZONS:
                    rows.append(
                        dict(
                            file=name,
                            port=port,
                            train=train,
                            branch=kind,
                            horizon=h,
                            **prior.replay(a, b, v, kind, h),
                        )
                    )
    return {
        "doi": prior.DOI,
        "dataset": prior.DATASET,
        "pdf_sha": prior.PDF_SHA,
        "metadata_sha": prior.METADATA_SHA,
        "prior_result_sha": PRIOR_SHA,
        "prior_code_sha": PRIOR_CODE_SHA,
        "assets": {n: p[3] for n, p in NEW_PINS.items()},
        "train_names": train_names,
        "frozen_coefficients": coefficients,
        "frozen_sha": freeze_sha,
        "test_names": sorted(metrics),
        "source_rows": sum(v["rows"] for v in metrics.values()),
        "source_metrics": metrics,
        "compiler_probes": probes,
        "results": rows,
        "new_family_fit_or_selection": False,
        "original_model_recovered": False,
        "original_split_recovered": False,
        "original_closed_loop_acceptance": False,
        "independent_hardware_acceptance": False,
    }


def publish(path, raw, verify):
    path = Path(path).absolute()
    if verify:
        if exact_file(path, sha(raw)) != raw:
            raise ValueError("reviewed output differs")
        return
    if path.exists() or path.is_symlink():
        raise FileExistsError(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(raw)
    try:
        os.link(tmp, path)
    finally:
        tmp.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("prior", type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.out, canonical(run(a.root, a.prior)), a.verify_only)


if __name__ == "__main__":
    main()
