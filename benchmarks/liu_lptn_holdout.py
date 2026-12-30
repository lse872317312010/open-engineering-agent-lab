"""Liu author-data three-node reciprocal thermal fit with explicit profile holdout."""

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import frontier_liu_lptn as source
from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

PRIOR_CODE = "a426761741e91cb276137c1a92995a6e30f05976696b07568ae62872e9ceedaf"
PRIOR_RESULT = "5005bd431ee718cf4be958d55170eaba9132a22a7f82168b488c92e80e823663"
TRAIN, TEST, EXCLUDED = source.TRAIN, source.TEST, source.EXCLUDED
WINDOW = 60
LOW, HIGH = 0.25, 4.0
NAMES = ("gw", "gc", "gsr", "gra", "pw", "ps", "pr")
TEXT = (
    "Source notebook three-node thermal equations, fixed capacities and reciprocal "
    "winding-stator/stator-rotor heat links. Seven fitted positive multipliers are "
    "independent OEAL conditional corrections, not original identification coefficients."
)


def canonical(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def exact(path, digest):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or sha(p.read_bytes()) != digest:
        raise ValueError("exact source/receipt/code identity differs")
    return p


def inputs(data, duplicate=False):
    j = source.HEADER.index
    truth = np.column_stack(
        (
            (data[:, j("activewind_1")] + data[:, j("activewind_2")]) / 2,
            (data[:, j("slotbottom")] + data[:, j("outer_yoke")]) / 2,
            data[:, j("rotor")],
        )
    )
    cur = (
        np.sqrt(2) * abs(data[:, j("IdRef")])
        if duplicate
        else np.hypot(data[:, j("IdRef")], data[:, j("IqRef")])
    )
    return (
        truth,
        cur,
        data[:, j("speed")] / 4000,
        data[:, j("water_outlet")],
        data[:, j("ambient")],
    )


def vector_terms(t, cur, speed, cool, ambient):
    """Independent vectorized source law at measured beginning-of-interval temperatures."""
    w, s, r = t.T
    q = cur / 370.0
    pw = (
        cur**2
        * 1.5
        * 0.00467
        * (1 + 0.0039 * (w - 20))
        * (1 + 0.02174 * speed + 0.38740 * speed**2)
    )
    p = 4.656e-6 * q + 247.8 * speed + 1151.47 * q * speed
    a = np.clip(0.8910 + 0.0231 * q - 0.0397 * speed - 0.009 * q * speed, 0, 1)
    gsr = 1 / (0.5769 * np.exp((-0.7913 / 4000) * speed) + 0.007967)
    gra = 1 / (5 * np.exp((-0.3128 / 4000) * speed) + 0.0117)
    ps, pr = p * a, p * (1 - a)
    if np.min([pw.min(), ps.min(), pr.min(), gsr.min(), gra.min()]) < 0:
        raise ValueError("source positivity domain")
    g = np.zeros((len(t), 3, 7))
    g[:, 0, 0] = source.GW * (s - w)
    g[:, 1, 0] = -g[:, 0, 0]
    g[:, 1, 1] = source.GC * (cool - s)
    g[:, 1, 2] = gsr * (r - s)
    g[:, 2, 2] = -g[:, 1, 2]
    g[:, 2, 3] = gra * (ambient - r)
    g[:, 0, 4], g[:, 1, 5], g[:, 2, 6] = pw, ps, pr
    return g


def windows(data):
    t, i, w, c, a = inputs(data)
    # Exact notebook right-row exogenous input; left state for interval.
    columns = (
        vector_terms(t[:-1], i[1:], w[1:], c[1:], a[1:])
        / np.array(source.CAP)[None, :, None]
    )
    n = (len(t) - 1) // WINDOW
    g = columns[: n * WINDOW].reshape(n, WINDOW, 3, 7).sum(axis=1)
    target = t[WINDOW : n * WINDOW + 1 : WINDOW] - t[: n * WINDOW : WINDOW]
    return g.reshape(-1, 7), target.reshape(-1), len(t) - 1 - n * WINDOW


def fit(training):
    if tuple(training) != TRAIN:
        raise ValueError("training identity differs")
    from scipy.optimize import lsq_linear
    parts = [windows(training[i]) for i in TRAIN]
    g = np.concatenate([x[0] for x in parts])
    y = np.concatenate([x[1] for x in parts])
    sv = np.linalg.svd(g, compute_uv=False)
    f = lsq_linear(g, y, bounds=(LOW, HIGH), tol=1e-12, lsq_solver="exact")
    if not f.success or not np.all(np.isfinite(f.x)):
        raise ValueError("bounded fit failed")
    x = f.x.copy()
    x.setflags(write=False)
    return x, dict(
        windows=len(y) // 3,
        remainder_intervals=sum(x[2] for x in parts),
        group_windows={
            str(i): len(p[1]) // 3 for i, p in zip(TRAIN, parts, strict=True)
        },
        singular_values=sv.tolist(),
        rank=int(np.linalg.matrix_rank(g)),
        condition=float(sv[0] / sv[-1]),
        original_rms_C=float(np.sqrt(np.mean((g @ np.ones(7) - y) ** 2))),
        fitted_rms_C=float(np.sqrt(np.mean((g @ x - y) ** 2))),
        active_bounds=f.active_mask.tolist(),
    )


def compiler():
    h = sha(TEXT.encode())
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=h)
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=source.DOI,
            source_kind="transcription",
            source_sha256=h,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=h)],
        )
    )
    eq = (
        ("wn", "w+(gw*(s-w)+pw)*dt/cw"),
        ("sn", "s+(gw*(w-s)+gsr*(r-s)+gc*(cool-s)+ps)*dt/cs"),
        ("rn", "r+(gsr*(s-r)+gra*(amb-r)+pr)*dt/cr"),
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="liu-holdout-thermal-step",
            period_s=1.0,
            source_sha256=h,
            assumptions=[
                "Numeric temperature differences are dimensionless at scalar compiler boundary."
            ],
            inputs={
                k: ("1" if k in ("w", "s", "r", "cool", "amb") else "A*V")
                for k in (
                    "w",
                    "s",
                    "r",
                    "cool",
                    "amb",
                    "gw",
                    "gc",
                    "gsr",
                    "gra",
                    "pw",
                    "ps",
                    "pr",
                )
            },
            parameters={
                k: dict(unit=u, value=v)
                for k, u, v in (
                    ("dt", "s", 1.0),
                    ("cw", "A*V*s", source.CAP[0]),
                    ("cs", "A*V*s", source.CAP[1]),
                    ("cr", "A*V*s", source.CAP[2]),
                )
            },
            equations=[dict(name=n, expr=e, unit="1", anchor=anchor) for n, e in eq],
            outputs={n: n for n, _ in eq},
            states={},
            updates={},
        ),
        src,
    )


def replay(data, x, model, duplicate=False):
    t, i, w, c, a = inputs(data, duplicate)
    state = t[0].copy()
    states = [state.copy()]
    cap = np.array(source.CAP)
    reference_diff = energy = probe_gap = 0.0
    for k in range(1, len(t)):
        tw, ts, tr = state
        pw, ps, pr, gsr, gra = source.source_terms(
            state, float(i[k]), float(w[k]), c[k], a[k], "source"
        )
        gw, gc, gsr, gra, pw, ps, pr = x * np.array(
            [source.GW, source.GC, gsr, gra, pw, ps, pr]
        )
        v = dict(
            w=tw,
            s=ts,
            r=tr,
            cool=c[k],
            amb=a[k],
            gw=gw,
            gc=gc,
            gsr=gsr,
            gra=gra,
            pw=pw,
            ps=ps,
            pr=pr,
        )
        # Native typed OEAL scalar step (all intervals), independent vector heat-link reference.
        got = model.step({k: float(z) for k, z in v.items()})["outputs"]
        nxt = np.array([got[n] for n in ("wn", "sn", "rn")])
        ref = (
            vector_terms(
                state[None, :], i[k : k + 1], w[k : k + 1], c[k : k + 1], a[k : k + 1]
            )[0]
            @ x
        )
        probe_gap = max(probe_gap, float(np.max(abs(nxt - state - ref / cap))))
        external = pw + ps + pr + gc * (c[k] - ts) + gra * (a[k] - tr)
        energy = max(energy, abs(float(ref.sum()) - external))
        reference_diff = max(
            reference_diff, float(np.max(abs(ref / cap - (nxt - state))))
        )
        if not np.all(np.isfinite(nxt)) or np.min(nxt) < -50 or np.max(nxt) > 300:
            raise ValueError("rollout outside predeclared numerical guard")
        state = nxt
        states.append(state.copy())
    y = np.array(states)
    error = y - t
    return dict(
        samples=len(t),
        ticks=len(t) - 1,
        rmse_C=np.sqrt(np.mean(error**2, axis=0)).tolist(),
        mae_C=np.mean(abs(error), axis=0).tolist(),
        max_abs_C=np.max(abs(error), axis=0).tolist(),
        terminal_error_C=error[-1].tolist(),
        max_native_reference_C=probe_gap,
        max_energy_residual_W=energy,
        max_state_delta_reference_C=reference_diff,
    )


def run(root, previous):
    root = Path(root).absolute()
    source.source_identity(root)
    prior = json.loads(exact(previous, PRIOR_RESULT).read_bytes())
    exact(source.__file__, PRIOR_CODE)
    training = {i: source.read(root / f"id_{i}.csv", source.HEADER) for i in TRAIN}
    x, stats = fit(training)
    freeze_sha = sha(canonical(x.tolist()))
    model = compiler()
    rows = []
    for i in TEST:
        a = source.read(root / f"id_{i}.csv", source.HEADER)
        original = replay(a, np.ones(7), model)
        recorded = next(q["source"]["rmse"] for q in prior["rows"] if q["profile"] == i)
        if not np.allclose(original["rmse_C"], recorded, rtol=0, atol=1e-8):
            raise ValueError("original fixed baseline differs")
        fitted = replay(a, x, model)
        wrong = replay(a, x, model, duplicate=True)
        # Heldout measured-state windows scored independently, never used for fitting.
        g, y, tail = windows(a)
        rows.append(
            dict(
                profile=i,
                original=original,
                fitted=fitted,
                fitted_duplicate_d=wrong,
                windows=len(y) // 3,
                remainder_intervals=tail,
                original_window_rms_C=float(
                    np.sqrt(np.mean((g @ np.ones(7) - y) ** 2))
                ),
                fitted_window_rms_C=float(np.sqrt(np.mean((g @ x - y) ** 2))),
            )
        )
    return dict(
        doi=source.DOI,
        repo=source.REPO,
        commit=source.COMMIT,
        prior_code_sha=PRIOR_CODE,
        prior_result_sha=PRIOR_RESULT,
        assets={k: v[2] for k, v in source.PINS.items()},
        train=list(TRAIN),
        test=list(TEST),
        excluded=list(EXCLUDED),
        window_samples=WINDOW,
        source_dt_assumed_s=1.0,
        bounds=[LOW, HIGH],
        train_rows=sum(len(a) for a in training.values()),
        fit_names=list(NAMES),
        fit_multipliers=x.tolist(),
        freeze_sha=freeze_sha,
        training=stats,
        rows=rows,
        source_vor_bytes_recovered=False,
        source_clock_timestamp_available=False,
        source_lstm_weights_recovered=False,
        heldout_fit_or_selection=False,
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
    )


def publish(path, raw, verify):
    p = Path(path).absolute()
    if verify:
        if exact(p, sha(raw)).read_bytes() != raw:
            raise ValueError("result differs")
        return
    if p.exists() or p.is_symlink():
        raise FileExistsError(p)
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(raw)
    try:
        os.link(tmp, p)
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
