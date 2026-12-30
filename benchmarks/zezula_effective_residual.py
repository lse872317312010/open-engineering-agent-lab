"""Zezula paired six-turn data: frozen effective issued-voltage residual transfer.

Not a physical resistance identification or hardware/controller reproduction.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks import frontier_zezula_fault as z
from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

PINS = {
    "benchmarks/frontier_zezula_fault.py": (
        "839225667d891bba4cd62b186a8265d1dba68b75e25b13644d8369c217969a00"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
}
ROOT = Path(__file__).resolve().parents[1]
TRAIN = (6.25, 6.85)
HOLD = ((0.3, 1.7), (2.3, 3.7), (4.3, 5.7), (7.05, 7.65))
NOTE = "Conditional effective fit, not source physical Eq2. next_f = a*f+b*v+c"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_runtime():
    for name, digest in PINS.items():
        path = ROOT / name
        if path.resolve() != path or sha(path.read_bytes()) != digest:
            raise ValueError("reviewed decoder/compiler bytes differ")


def window(t, tf, bounds):
    low, high = bounds
    if not (math.isfinite(tf) and 0 <= low < high <= 8):
        raise ValueError("invalid fixed post-detection window")
    # Both candidate lags and the scored next-state target stay inside this window.
    all_k = np.flatnonzero((t >= tf + low) & (t < tf + high))
    if len(all_k) < 4 or np.any(np.diff(all_k) != 1):
        raise ValueError("empty/noncontiguous source window")
    k = all_k[1:-1]
    if not ((t[k - 1] >= tf + low).all() and (t[k + 1] < tf + high).all()):
        raise ValueError("window boundary leakage")
    return k


def series(data, suffix):
    t, f = data["if_" + suffix]
    others = [data[name + "_" + suffix] for name in ("sincos", "udq", "sgm", "we")]
    if not all(np.array_equal(t, a) for a, _ in others):
        raise ValueError("source controller clocks differ")
    sc, u, sg, speed = (a for _, a in others)
    v = sc[:, 1] * u[:, 0] - sc[:, 0] * u[:, 1]
    tf = data["tf_" + suffix]
    post = (t >= tf) & (t < tf + 8)
    norm = np.abs(np.linalg.norm(sc, axis=1) - 1)
    angle_speed = float(np.median(np.diff(np.unwrap(np.arctan2(sc[post, 0], sc[post, 1]))) / z.TS))
    logged_speed = float(np.median(speed[post]))
    if not (np.max(norm[post]) < 1e-5 and abs(angle_speed - logged_speed) < 20):
        raise ValueError("source sin/cos order or speed differs")
    check = dict(
        post_max_norm_error=float(np.max(norm[post])),
        full_record_max_norm_error=float(np.max(norm)),
        post_angle_speed_rad_s=angle_speed,
        post_logged_speed_rad_s=logged_speed,
    )
    return t, float(tf), f[:, 0], v, sg[:, 0], speed[:, 0], check


def design(f, v, k, lag, affine):
    if lag not in (0, 1):
        raise ValueError("only fixed issued-voltage shifts 0 and 1 permitted")
    cols = [f[k], v[k - lag]]
    if affine:
        cols.append(np.ones(len(k)))
    return np.column_stack(cols)


def fit(f, v, k, lag, affine=True):
    x = design(f, v, k, lag, affine)
    y = f[k + 1]
    scale = np.linalg.norm(x, axis=0)
    if np.any(scale <= 1e-10) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("unexcited/nonfinite regression")
    q = x / scale
    p, _, rank, sv = np.linalg.lstsq(q, y, rcond=None)
    condition = float(sv[0] / sv[-1]) if sv[-1] else math.inf
    if rank != q.shape[1] or condition > 1e4:
        raise ValueError("rank/conditioning gate")
    # Independent QR in the original regressor scale.
    qr, rr = np.linalg.qr(x, mode="reduced")
    independent = np.linalg.solve(rr, qr.T @ y)
    coef = p / scale
    delta = float(np.max(np.abs(coef - independent)))
    if delta > 1e-10:
        raise ValueError("scaled SVD versus QR differs")
    a, b = map(float, coef[:2])
    c = float(coef[2]) if affine else 0.0
    return dict(
        lag=lag,
        affine=affine,
        a=a,
        b_a_per_v=b,
        c_a=c,
        rank=int(rank),
        scaled_condition=condition,
        raw_condition=float(np.linalg.cond(x)),
        qr_max_coef_error=delta,
        train_rms_a=float(np.sqrt(np.mean((x @ coef - y) ** 2))),
        stable_positive_gain=bool(0 <= a < 1 and b > 0),
    )


def errors(pred, target):
    err = pred - target
    s = float(np.sqrt(np.mean(err**2)))
    denom = float(np.dot(err, err))
    return dict(
        rms_a=s,
        mae_a=float(np.mean(abs(err))),
        bias_a=float(np.mean(err)),
        max_abs_a=float(np.max(abs(err))),
        residual_lag1=None if denom == 0 else float(np.dot(err[:-1], err[1:]) / denom),
    )


def score(f, v, k, p):
    a, b, c, lag = (p[x] for x in ("a", "b_a_per_v", "c_a", "lag"))
    vi = v[k - lag]
    pred = a * f[k] + b * vi + c
    # Frozen conditional forced replay: only first state from the window,
    # actual future issued commands are supplied, not a closed-loop forecast.
    state = float(f[k[0]])
    forced = np.empty(len(k))
    for n, u in enumerate(vi):
        state = a * state + b * float(u) + c
        forced[n] = state
    if not np.isfinite(forced).all():
        raise ValueError("nonfinite forced transfer")
    return dict(one_step=errors(pred, f[k + 1]), forced=errors(forced, f[k + 1]))


def fixed():
    out = {}
    for i, r in enumerate(z.RSC, 1):
        _, _, a, b = z.coefficients(z.SIGMA, r)
        for lag in (0, 1):
            out[f"printed_{i}_lag{lag}"] = dict(a=a, b_a_per_v=b, c_a=0.0, lag=lag)
    out["persistence"] = dict(a=1.0, b_a_per_v=0.0, c_a=0.0, lag=0)
    return out


def compiled_mapping(p):
    digest = sha(NOTE.encode())
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=z.DOI + " effective numerical fit",
            source_kind="transcription",
            source_sha256=digest,
            extractor="utf8",
            pages=[dict(page=1, text=NOTE, sha256=digest)],
        )
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="zezula-effective-issued-transfer",
            period_s=z.TS,
            source_sha256=digest,
            assumptions=["Regression coefficients from frozen fault-only train; not physical Rsc."],
            inputs=dict(v="V"),
            parameters=dict(
                a=dict(unit="1", value=p["a"]),
                b=dict(unit="A/V", value=p["b_a_per_v"]),
                c=dict(unit="A", value=p["c_a"]),
            ),
            states=dict(f=dict(unit="A", initial=0.0)),
            equations=[
                dict(
                    name="n",
                    expr="a*f+b*v+c",
                    unit="A",
                    anchor=dict(page=1, start=0, end=len(NOTE), sha256=digest),
                )
            ],
            outputs=dict(next_f="n"),
            updates=dict(f="n"),
        ),
        source,
    )


def evaluate(data):
    t, tf, f, v, _, _, _ = series(data, "flt")
    train = window(t, tf, TRAIN)
    candidates = [fit(f, v, train, lag) for lag in (0, 1)]
    selected = min(candidates, key=lambda p: (p["train_rms_a"], p["lag"]))
    no_bias = [fit(f, v, train, lag, False) for lag in (0, 1)]
    if not selected["stable_positive_gain"]:
        raise ValueError("unstable/nonpositive effective transfer; no forced replay")
    models = fixed() | {
        "selected_affine": selected,
        "selected_lag_no_bias": no_bias[selected["lag"]],
        "other_lag_affine": candidates[1 - selected["lag"]],
    }
    model = compiled_mapping(selected)
    result = []
    max_compile = 0.0
    probes = 0
    angle_checks = {}
    for suffix in ("flt", "comp"):
        ts, event, state, voltage, sigma, speed, check = series(data, suffix)
        angle_checks[suffix] = check
        bounds = [TRAIN, *HOLD] if suffix == "flt" else list(HOLD)
        for bound in bounds:
            k = window(ts, event, bound)
            split = "train" if bound == TRAIN else "holdout"
            scores = {name: score(state, voltage, k, p) for name, p in models.items()}
            for j in k[np.linspace(0, len(k) - 1, 32, dtype=int)]:
                inp = float(voltage[j - selected["lag"]])
                got = model.step({"v": inp}, {"f": float(state[j])})
                expect = selected["a"] * state[j] + selected["b_a_per_v"] * inp + selected["c_a"]
                max_compile = max(
                    max_compile,
                    abs(got["outputs"]["next_f"] - expect),
                    abs(got["state"]["f"] - expect),
                )
                probes += 1
            result.append(
                dict(
                    run=suffix,
                    split=split,
                    relative_bounds_s=list(bound),
                    detected_event_s=event,
                    rows=len(k),
                    first_k=int(k[0]),
                    last_k=int(k[-1]),
                    sigma_proxy_mean=float(sigma[k].mean()),
                    speed_mean_rad_s=float(speed[k].mean()),
                    current_rms_a=float(np.sqrt(np.mean(state[k] ** 2))),
                    voltage_rms_v=float(np.sqrt(np.mean(voltage[k] ** 2))),
                    scores=scores,
                )
            )
    if max_compile > 1e-10:
        raise ValueError("compiled effective mapping differs")
    return dict(
        schema="oeal.zezula-effective-residual/1",
        doi=z.DOI,
        source_pins=z.PINS,
        runtime_pins=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        cc_by_dataset=z.DATASET,
        sample_period_s=z.TS,
        train_fault_only_bounds_s=list(TRAIN),
        heldout_bounds_s=[list(x) for x in HOLD],
        train_candidates=candidates,
        train_no_bias=no_bias,
        frozen_selected=selected,
        train_delay_difference_percent=100
        * abs(candidates[0]["train_rms_a"] - candidates[1]["train_rms_a"])
        / candidates[0]["train_rms_a"],
        model_scope=(
            "effective ARX of projected issued commands; lag selected only on fault-only train"
        ),
        source_step_scope=(
            "nominal 2s steps relative to detected event, exact resistance epochs unknown"
        ),
        source_angle_checks=angle_checks,
        forced_scope="conditional future recorded issued voltage; no closed-loop prediction",
        compiled=dict(probes=probes, max_error_a=max_compile),
        windows=result,
        physical_rsc_identified=False,
        terminal_voltage_measured=False,
        original_algorithm_acceptance=False,
        hardware_acceptance=False,
    )


def encode(r):
    return (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def run(root):
    verify_runtime()
    root = Path(root).absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError("exact unlinked source directory required")
    return evaluate(z.decode(root))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    out = a.out.absolute()
    if out.parent.resolve() != out.parent or out.exists() or out.is_symlink():
        raise ValueError("fresh unlinked output required")
    raw = encode(run(a.source_root))
    with out.open("xb") as f:
        f.write(raw)


if __name__ == "__main__":
    main()
