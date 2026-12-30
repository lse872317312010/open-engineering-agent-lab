"""Article-fold-conditioned independent OEAL thermal-rate measured holdout."""
import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import f_tnn_real_data as base
from benchmarks import tnn_reciprocal_rates as reciprocal

DOI = "10.1016/j.engappai.2022.105537"
BASE_SHA = "e13a89f6aaed991dd2b00b4b78b4d4f89d615af0757caf3ef2301ab2e342d73f"
RECIPROCAL_SHA = "d759dc859d2b71b9397221b0e0a70a8b9119ab941070a8aef005f6c6fe731cf8"
# Exact prior protocol audit (online publisher VOR indexed; no local VOR file).
PROTOCOL_SHA = "6a5b046f71287e93e2cd7cb4e333f827b0d4cf74ee5a2456c5e98c0b5358a0fc"
OLD_SHA = "e152cb275c833f667786892645394891c89f06ef7130bc47aa42278a809c3102"
GROUPS = {"V1": (4,67,71,78), "V2": (10,48,63), "G": (60,62,74)}
ROOT = Path(__file__).resolve().parents[1]
MODELS = ("positive_rate", "reciprocal_rate", "initial_persistence")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path,size,digest):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
        raise ValueError("exact source input path/size mismatch")
    raw = p.read_bytes()
    if sha(raw) != digest:
        raise ValueError("exact source input digest mismatch")
    return raw


def pinned_inputs(protocol, old):
    for mod,digest in ((base,BASE_SHA),(reciprocal,RECIPROCAL_SHA)):
        p = ROOT/"benchmarks"/Path(mod.__file__).name
        if Path(mod.__file__).resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed prior thermal parser/model mismatch")
    reviewed = json.loads(exact(protocol,10812,PROTOCOL_SHA))
    a = reviewed["actual_measured_protocol"]
    if (reviewed["doi"] != DOI or reviewed["source_data_sha256"] != base.DATA_SHA256
            or reviewed["article_local_pdf_bytes_verified"] is not False
            or reviewed["author_article_training_reproduced"] is not False
            or [v["ids"] for v in a["profile_groups"][:3]] != [list(v) for v in GROUPS.values()]):
        raise ValueError("reviewed article protocol differs")
    prior = json.loads(exact(old,7740,OLD_SHA))
    if (prior["source_sha256"] != base.DATA_SHA256 or prior["test_ids"] != list(GROUPS["G"])
            or prior["validation_ids"] != [4] or len(prior["train_ids"]) != 65
            or prior["test_transitions"] != 63901):
        raise ValueError("reviewed old split differs")
    return a["profile_groups"][3], prior


def analyze(dataset,protocol,old):
    declared, prior = pinned_inputs(protocol, old)
    p = Path(dataset).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != 300061411:
        raise ValueError("exact measured CSV path/size mismatch")
    data = base.read_source(p)
    ids = data[:,-1].astype(int)
    held = set().union(*map(set,GROUPS.values()))
    train_ids = sorted(set(map(int,ids))-held)
    train = data[np.isin(ids,train_ids)]
    # Separate split identity before fitting, no held-out target or input passed to either fit.
    if (set(train_ids)&held or train_ids != declared["ids"]
            or len(train_ids) != 59 or len(train) != 1145345
            or set(map(int,train[:,-1])) != set(train_ids)
            or sum(np.count_nonzero(ids==i) for i in train_ids) != len(train)):
        raise ValueError("article-conditioned train split mismatch")
    a0,b0,scales,metrics = base.fit(train)
    # Independent per-profile max on training only; no held-out scaling.
    per_profile = [base.ports(train[train[:,-1]==pid])[2].max(axis=0) for pid in train_ids]
    independent_scales = np.array([max(v[k] for v in per_profile) for k in range(5)])
    if not np.array_equal(scales,independent_scales):
        raise ValueError("training-only scale reference mismatch")
    designs = reciprocal.windows(train,scales)
    c,g,a,b,fit = reciprocal.fit_reciprocal(designs,a0,b0)
    original_sse = sum(float(np.sum((x @ col[:-1]-y)**2))
                       for (x,y),col in zip(designs,reciprocal.coefficients(a0,b0),strict=True))
    if fit["training_sse"] < original_sse-1e-10:
        raise ValueError("constrained optimum unexpectedly improves NNLS training target")
    del train
    transitions = [base.transition(a0,b0),base.transition(a,b)]
    eigen = [float(max(np.linalg.eigvals(x).real)) for x in (a0,a)]
    symmetry_gap = float(np.max(abs(c[:,None]*a-(c[:,None]*a).T)))
    if max(eigen) >= 0 or symmetry_gap >= 1e-12 or max(x[2] for x in transitions) >= 1e-12:
        raise ValueError("unstable or independently inconsistent rate model")
    groups = []
    for name,members in GROUPS.items():
        per_profile = []
        pooled = np.zeros((3,4))
        max_abs = np.zeros((3,4))
        count = 0
        for pid in members:
            temp,bound,proxies = base.ports(data[ids==pid])
            inp = np.c_[bound,proxies/scales]
            # No measured target beyond first point in prediction.
            pred = [base.rollout(z,inp,temp[0]) for z,_,_ in transitions]
            check = [float(np.max(abs(x-base.rollout(series,inp,temp[0]))))
                     for x,(_,series,_) in zip(pred,transitions,strict=True)]
            if max(check) >= 1e-8:
                raise ValueError("independent exact rollout mismatch")
            e = np.asarray([x[1:]-temp[1:] for x in pred]+[temp[0]-temp[1:]])
            sq = np.sum(e*e,axis=1)
            maximum = np.max(abs(e),axis=1)
            n = len(temp)-1
            pooled += sq
            max_abs = np.maximum(max_abs,maximum)
            count += n
            per_profile.append({
                "profile":pid,"samples":len(temp),"transitions":n,
                "rmse_C":np.sqrt(sq/n).tolist(),
                "max_abs_C":maximum.tolist(),
                "end_error_C":e[:,-1,:].tolist(),
                "exact_series_max_C":check,
            })
        groups.append({"label":name,"profiles":list(members),"transitions":count,
                       "sample_weighted_rmse_C":np.sqrt(pooled/count).tolist(),
                       "max_abs_C":max_abs.tolist(),"per_profile":per_profile})
    if [g["transitions"] for g in groups] != [67656,53904,63901]:
        raise ValueError("unexpected actual heldout transition counts")
    return {
        "doi":DOI,"source_pdf_binary_verified":False,"source_protocol_result_sha256":PROTOCOL_SHA,
        "prior_OEAL_result_sha256":OLD_SHA,"source_dataset_sha256":base.DATA_SHA256,
        "source_dataset_doi":base.DATA_DOI,"source_dataset_license":"CC BY-SA 4.0",
        "train_ids":train_ids,"train_rows":1145345,
        "conditional_source_article_HPO_training_complement":True,
        "heldout_model_selection_or_tuning":False,"heldout_used_for_scaling":False,
        "source_author_model_or_training_reproduced":False,"hardware_acceptance":False,
        "sample_time_s":base.DT,"node_order":base.NAMES,"model_order":MODELS,
        "train_only_proxy_scales":scales.tolist(),"positive_fit":metrics,
        "one_sided_edges":reciprocal.reciprocity_audit(a0)["one_sided_edges"],
        "relative_capacity":c.tolist(),"relative_conductance":g.tolist(),
        "reciprocal_fit":fit,"positive_training_sse":original_sse,
        "max_stable_eigenvalue_real_per_s":eigen,"reciprocal_balance_gap":symmetry_gap,
        "native_independent_transition_max": [x[2] for x in transitions],
        "positive_A":a0.tolist(),"positive_B":b0.tolist(),"reciprocal_A":a.tolist(),
        "reciprocal_B":b.tolist(),"heldout_measured_groups":groups,
        "prior_65_train_context_G_rmse_C":prior["test_sample_weighted_rmse_C"],
        "prior_65_train_context_same_training":False,
        "runner_sha256":sha(Path(__file__).read_bytes()),
    }


def encode(r):
    return (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def publish(path,raw,verify):
    p = Path(path).absolute()
    if p.parent.resolve() != p.parent or p.is_symlink():
        raise ValueError("unsafe output path")
    if verify:
        if not p.is_file() or p.read_bytes() != raw:
            raise ValueError("reviewed result differs")
        return
    if p.exists():
        raise ValueError("fresh output required")
    fd,temp=tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.link(temp,p)
    finally:
        os.unlink(temp)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("dataset","protocol-result","prior-result","out"):
        p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args()
    publish(a.out,encode(analyze(a.dataset,a.protocol_result,a.prior_result)),a.verify_only)
