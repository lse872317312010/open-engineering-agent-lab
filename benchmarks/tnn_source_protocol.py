"""Exact TNN author demo and original article protocol audit on measured source data."""
import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import f_tnn_real_data as measured

DOI = "10.1016/j.engappai.2022.105537"
ARTICLE = "https://www.sciencedirect.com/science/article/pii/S0952197622005279/pdf"
AUTHOR_COMMIT = "531f2275adcbb9ad562dd59cb1c8043630ae0e11"
PARSER_SHA = "e13a89f6aaed991dd2b00b4b78b4d4f89d615af0757caf3ef2301ab2e342d73f"
V1, V2, G = (4, 67, 71, 78), (10, 48, 63), (60, 62, 74)
NOTEBOOKS = {
    "pytorch": (465759, "82fbcd40ad88ac38932698fcbe42eb8abab56e82703ceb0320513dd878d005f4"),
    "tensorflow": (467459, "6b3ae2f1919a7d9fe86da343ecd43a2aa8d667f65245f09147f7e01fc25918a1"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path, size, digest):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
        raise ValueError("exact source input path/size mismatch")
    raw = p.read_bytes()
    if sha(raw) != digest:
        raise ValueError("exact source input digest mismatch")
    return raw


def notebook_protocol(path, name):
    """Inspect exact notebook JSON as text; never run author code or load weights."""
    raw = exact(path, *NOTEBOOKS[name])
    d = json.loads(raw)
    cells = ["".join(c.get("source", [])) for c in d["cells"]]
    text = "\n".join(cells)
    # Verify explicit protocol anchors, not notebook outputs or model state.
    anchors = (
        "test_profiles = [60, 62, 74]", "if p not in test_profiles",
        "data.loc[:, temperature_cols] /= 200",
        "data.loc[:, non_temperature_cols].abs().max(axis=0)",
        "i_s", "u_s", "self.sample_time = 0.5", "n_epochs = 100",
        "tbptt_size = 512", "no cross-validation with a validation set",
    )
    if not all(a in text for a in anchors):
        raise ValueError("reviewed notebook protocol anchors differ")
    pytorch = name == "pytorch"
    opt = "optim.Adam" if pytorch else "optimizers.Nadam"
    if opt not in text:
        raise ValueError("reviewed notebook optimizer differs")
    halving = 'group["lr"] *= 0.5' in text and "if epoch == 75" in text
    if halving != pytorch:
        raise ValueError("reviewed learning-rate schedule differs")
    return {
        "notebook_sha256": sha(raw), "name": name, "demo_test_profiles": list(G),
        "demo_has_validation": False, "temperature_divisor_C": 200,
        "non_temperature_scale_fit_scope": "all_rows_before_split",
        "derived_features_after_scaling": ["i_s", "u_s"], "sample_time_s": 0.5,
        "epoch_count": 100, "tbptt_steps": 512, "initial_learning_rate": 0.001,
        "optimizer": "Adam" if pytorch else "Nadam",
        "lr_halved_after_zero_based_epoch75": halving,
        "notebook_introduction_says_no_lr_schedule": "no learning rate scheduling" in text,
        "author_notebook_executed": False,
    }


def actual_protocol(data):
    ids = data[:, -1].astype(int)
    available = sorted(set(map(int, ids)))
    names = tuple(n for n in measured.HEADER if n not in (
        *measured.NAMES, *measured.BOUNDARY, "profile_id",
    ))
    if len(available) != 69 or len(names) != 6:
        raise ValueError("unexpected source profile/feature inventory")
    cols = [measured.HEADER.index(n) for n in names]
    x = np.abs(data[:, cols])
    all_scale = x.max(axis=0)
    counts = {p: int(np.count_nonzero(ids == p)) for p in available}

    def group(label, members):
        members = sorted(members)
        if not set(members) <= set(available):
            raise ValueError("unavailable declared profile")
        count = sum(counts[p] for p in members)
        independent = int(np.count_nonzero(np.isin(ids, members)))
        if count != independent:
            raise ValueError("profile count reference differs")
        return {"label": label, "ids": members, "profiles": len(members),
                "samples": count, "duration_hours_samples_times_Ts": count*0.5/3600,
                "duration_hours_interval_count": (count-len(members))*0.5/3600}

    full = set(available)
    held = set(G)
    demo_train = full-held
    old_train = demo_train-{4}
    hpo_train = full-set(V1)-set(V2)-held
    sets = [
        group("article_V1", V1), group("article_V2", V2), group("article_G", G),
        group("article_two_fold_shared_train_conditional", hpo_train),
        group("demo_train", demo_train), group("OEAL_prior_train", old_train),
        group("OEAL_prior_validation", (4,)),
    ]
    # Independent per-profile aggregation compared with vectorized masked maxima.
    maxima_by_profile = {p: x[ids == p].max(axis=0) for p in available}

    def scales(selection):
        direct = x[np.isin(ids, sorted(selection))].max(axis=0)
        independent = np.array([max(maxima_by_profile[p][j] for p in selection)
                                for j in range(len(names))])
        if not np.array_equal(direct, independent) or np.any(direct <= 0):
            raise ValueError("scale independent reference differs or zero scale")
        return direct

    train_scale = scales(demo_train)
    test_scale = scales(held)
    hpo_scale = scales(hpo_train)
    old_scale = scales(old_train)
    if not np.array_equal(all_scale, scales(full)):
        raise ValueError("all-row scale reference differs")
    rows = []
    for j, name in enumerate(names):
        winning = [p for p in available if maxima_by_profile[p][j] == all_scale[j]]
        rows.append({
            "feature": name, "all_max_abs": float(all_scale[j]),
            "demo_train_max_abs": float(train_scale[j]),
            "demo_test_max_abs": float(test_scale[j]),
            "hpo_shared_train_conditional_max_abs": float(hpo_scale[j]),
            "old_oeal_raw_feature_training_max_abs": float(old_scale[j]),
            "max_profile_ids": winning,
            "demo_test_changes_denominator": bool(all_scale[j] != train_scale[j]),
            "conditional_hpo_train_changes_denominator": bool(all_scale[j] != hpo_scale[j]),
            "prior_OEAL_raw_feature_denominator_changes": bool(all_scale[j] != old_scale[j]),
        })
    return {
        "dataset_sample_count": len(data), "dataset_profile_count": len(available),
        "profile_groups": sets, "six_raw_non_temperature_scales": rows,
        "demo_effective_test_scale_changes": sum(r["demo_test_changes_denominator"] for r in rows),
        "article_V1_V2_G_one_decimal_hours_match": [
            round(v["duration_hours_samples_times_Ts"], 1) == hours
            for v, hours in zip(sets[:3], (9.4, 7.5, 8.9), strict=True)
        ],
        "demo_scaling_code_has_test_input_access": True,
        "demo_actual_scale_difference_on_test_exclusion": not np.array_equal(
            all_scale, train_scale
        ),
    }


def analyze(torch, tf, dataset):
    p = Path(__file__).resolve().parent / "f_tnn_real_data.py"
    if Path(measured.__file__).resolve() != p or sha(p.read_bytes()) != PARSER_SHA:
        raise ValueError("reviewed measured data parser differs")
    notebooks = [notebook_protocol(torch, "pytorch"), notebook_protocol(tf, "tensorflow")]
    data = Path(dataset).absolute()
    if data.resolve() != data or not data.is_file() or data.stat().st_size != 300061411:
        raise ValueError("exact measured CSV path/size mismatch")
    report = actual_protocol(measured.read_source(data))
    return {
        "doi": DOI, "article_vor_indexed_pdf_url": ARTICLE,
        "article_version": "EAAI 117 (2023) 105537; publisher PDF indexed section3.1.2 Table2 Fig7",
        "article_local_pdf_bytes_verified": False,
        "article_two_folds_swap_V1_V2": True, "article_HPO_repeats_per_fold": 10,
        "article_HPO_optimum_tbptt_steps": 1227, "article_HPO_optimum_initial_lr": 0.011,
        "article_HPO_optimum_optimizer": "Nadam",
        "article_exact_train_scaler_or_seed_values_known": False,
        "author_repo": "https://github.com/wkirgsn/thermal-nn",
        "author_demo_commit": AUTHOR_COMMIT, "notebook_protocols": notebooks,
        "source_data_sha256": measured.DATA_SHA256, "source_data_doi": measured.DATA_DOI,
        "source_data_license": "CC BY-SA 4.0", "actual_measured_protocol": report,
        "author_weights_available": False, "author_notebooks_executed": False,
        "author_article_training_reproduced": False,
        "full_paper_acceptance": False, "hardware_acceptance": False,
        "runner_sha256": sha(Path(__file__).read_bytes()),
    }


def encode(report):
    return (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def publish(path, raw, verify):
    p = Path(path).absolute()
    if p.parent.resolve() != p.parent or p.is_symlink():
        raise ValueError("unsafe output path")
    if verify:
        if not p.is_file() or p.read_bytes() != raw:
            raise ValueError("reviewed result differs")
        return
    if p.exists():
        raise ValueError("fresh result required")
    fd, temp = tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.link(temp, p)
    finally:
        os.unlink(temp)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("torch-notebook", "tf-notebook", "dataset", "out"):
        p.add_argument("--"+name, required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.out, encode(analyze(a.torch_notebook, a.tf_notebook, a.dataset)), a.verify_only)
