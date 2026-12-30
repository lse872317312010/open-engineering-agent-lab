"""Bauer source-scoped two-node thermal model replay on one public held-out log.

Trusted checkout/interpreter and private output parent required. Exact source identity
is checked before parsing. No author code, full Table II, friction fit, KF, or hardware
acceptance. The source observer is discretized with measured inputs held over 25 ms.
"""

import argparse
import csv
import hashlib
import io
import json
import tempfile
from pathlib import Path

import numpy as np

from oeal import multiphysics

BASE = "83b1d5979d25245c1b502a1c8b1b190599795238"
NATIVE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
SOURCE_SHA = "99b2e1b1d1f74eef3afa19c7c87fe2a6cd28a94dc1774628cad45c4f5c1d3f46"
SOURCE_BYTES = 5413972
HEADER = ("t", "T_L", "T_H", "T_E", "theta_dot", "tau_f")
ROWS, DT = 86401, 0.025
CL, CH, KLH, KHE = 168.6251, 95.8339, 0.2132, 0.0661
L = np.array([0.1675, 0.0368])
CAP = np.array([CL, CH])
LABELS = ("model_correct", "luenberger_correct", "model_wrong", "luenberger_wrong")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_source(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("Missing or linked local author CSV")
    raw = path.read_bytes()
    if len(raw) != SOURCE_BYTES or sha(raw) != SOURCE_SHA:
        raise ValueError("Author CSV identity mismatch")
    return parse_csv(raw)


def parse_csv(raw, rows=ROWS):
    records = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    if not records or tuple(records[0]) != HEADER:
        raise ValueError("Author CSV header mismatch")
    if len(records) != rows + 1 or any(len(row) != 6 for row in records[1:]):
        raise ValueError("Author CSV dimensions mismatch")
    data = np.array(records[1:], dtype=float)
    if not np.isfinite(data).all():
        raise ValueError("Nonfinite author CSV field")
    if not np.allclose(data[:, 0], np.arange(rows) * DT, rtol=0, atol=1e-9):
        raise ValueError("Author CSV cadence mismatch")
    return data


def heat_power(data):
    signed = data[:, 4] * data[:, 5]
    if not np.isfinite(signed).all() or np.any(signed < 0):
        raise ValueError("Author friction sign convention violated")
    return signed, np.abs(signed)


def rhs(x, p, te, th):
    flux = KLH * (x[:, 0] - x[:, 1])
    out = np.column_stack([(p - flux) / CL, (flux - KHE * (x[:, 1] - te)) / CH])
    out[[1, 3]] += (th - x[[1, 3], 1])[:, None] * L[None, :]
    return out


def exact_mats(a, b):
    # Independent closed-form real 2x2 matrix exponential using Cayley-Hamilton.
    mid = np.trace(a) / 2
    d = a - mid * np.eye(2)
    z = float(d[0, 0] ** 2 + d[0, 1] * d[1, 0])
    w = np.sqrt(complex(z))
    f = np.exp(mid * DT) * (np.cosh(w * DT) * np.eye(2) + (np.sinh(w * DT) / w if w else DT) * d)
    if np.max(np.abs(f.imag)) > 1e-13:
        raise RuntimeError("Independent reference not real")
    f = f.real
    g = np.linalg.solve(a, (f - np.eye(2)) @ b)
    return f, g


def verify_native():
    root = Path(__file__).resolve().parents[1]
    source = root / "src/oeal/multiphysics.py"
    if Path(multiphysics.__file__).resolve() != source or sha(source.read_bytes()) != NATIVE_SHA:
        raise ValueError("OEAL native rk4 source pin mismatch")


def replay(data):
    signed, power = heat_power(data)
    a = np.array([[-KLH / CL, KLH / CL], [KLH / CH, -(KLH + KHE) / CH]])
    b = np.array([[1 / CL, 0], [0, KHE / CH]])
    ao = a - np.outer(L, [0.0, 1.0])
    bo = np.column_stack([b, L])
    f, g = exact_mats(a, b)
    fo, go = exact_mats(ao, bo)
    target = data[:, 1:3]
    init = target[0]
    wrong = init + [-10, 0]
    x = np.array([init, init, wrong, wrong])
    ref = x.copy()
    states = np.empty((len(data), 4, 2))
    states[0] = x
    diff = energy_res = 0.0
    for n in range(len(data) - 1):
        t, _, th, te, _, _ = data[n]
        u = np.array([power[n], te])
        uo = np.r_[u, th]
        rate = rhs(x, power[n], te, th)
        energy = power[n] - KHE * (x[[0, 2], 1] - te)
        energy_res = max(energy_res, float(np.max(np.abs(rate[[0, 2]] @ CAP - energy))))
        x = multiphysics.rk4(lambda tt, xx, p=power[n], te=te, th=th: rhs(xx, p, te, th), t, x, DT)
        ref[[0, 2]] = ref[[0, 2]] @ f.T + g @ u
        ref[[1, 3]] = ref[[1, 3]] @ fo.T + go @ uo
        diff = max(diff, float(np.max(np.abs(x - ref))))
        states[n + 1] = x
    if diff >= 1e-7 or energy_res >= 1e-12:
        raise RuntimeError("Scoped replay numeric regression")
    if max(abs(np.linalg.eigvals(f))) >= 1 or max(abs(np.linalg.eigvals(fo))) >= 1:
        raise RuntimeError("Independent reference unstable")
    err = states - target[:, None, :]
    metrics = {}
    for j, label in enumerate(LABELS):
        s = err[:, j]
        metrics[label] = {
            "mae_K": np.mean(np.abs(s), axis=0).tolist(),
            "max_abs_K": np.max(np.abs(s), axis=0).tolist(),
            "end_err_K": s[-1].tolist(),
            "first_60s_mae_K": np.mean(np.abs(s[:2401]), axis=0).tolist(),
            "after_5min_mae_K": np.mean(np.abs(s[12000:]), axis=0).tolist(),
        }
    convergence = {}
    for j in (0, 1):
        hit = np.flatnonzero(np.linalg.norm(states[:, j + 2] - states[:, j], axis=1) < 1)
        convergence[LABELS[j]] = float(data[hit[0], 0]) if len(hit) else None
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        ["t_s", "T_L_meas_C", "T_H_meas_C", "T_E_C", "omega_rad_s", "tau_f_Nm", "power_W"]
        + [f"{a}_{b}" for a in LABELS for b in ("TL_C", "TH_C")]
    )
    for i in range(0, len(data), 40):
        writer.writerow(
            [format(float(v), ".17g") for v in [*data[i], power[i], *states[i].reshape(-1)]]
        )
    trace = buf.getvalue().encode()
    e = np.full((4, 2), 30.0)
    sign_probe = {
        "physical_abs_W": float(rhs(e, 2.0, 30.0, 30.0)[0] @ CAP),
        "literal_signed_W": float(rhs(e, -2.0, 30.0, 30.0)[0] @ CAP),
    }
    if sign_probe != {"physical_abs_W": 2.0, "literal_signed_W": -2.0}:
        raise RuntimeError("Friction sign negative comparator regression")
    result = {
        "schema": "oeal.bauer.thermal-holdout/1",
        "reference_oeal_commit": BASE,
        "native_source_sha256": NATIVE_SHA,
        "paper_doi": "10.1109/IECON58223.2025.11221072",
        "author_text": "https://arxiv.org/html/2610.23881v1",
        "dataset_doi": "10.18419/DARUS-5015",
        "dataset_license": "CC BY 4.0",
        "source_file": "validation/heat-up/theta_dot=0p6283.csv",
        "source_file_id": 381729,
        "source_sha256": SOURCE_SHA,
        "source_bytes": SOURCE_BYTES,
        "sample_s": DT,
        "rows": len(data),
        "native_steps": len(data) - 1,
        "native_state_transitions": 4 * (len(data) - 1),
        "source_eq1_abs_vs_eq7_9_signed": "same on exact input; negative comparator retained",
        "negative_sign_samples": int(np.sum(signed < 0)),
        "friction_energy_abs_J": float(np.sum(power[:-1]) * DT),
        "friction_energy_signed_J": float(np.sum(signed[:-1]) * DT),
        "sign_probe": sign_probe,
        "max_native_vs_independent_K": diff,
        "max_energy_rate_resid_W": energy_res,
        "initial_C": init.tolist(),
        "wrong_initial_C": wrong.tolist(),
        "metrics": metrics,
        "initialization_residual_lt1_s": convergence,
        "trace_sha256": sha(trace),
        "trace_bytes": len(trace),
        "trace_rows": (len(data) - 1) // 40 + 1,
        "measured_friction_holdout_only": True,
        "source_table_ii_reproduced": False,
        "full_friction_model_confirmed": False,
        "kalman_filter_confirmed": False,
        "native_closed_loop_verified": False,
        "independent_hardware_verified": False,
        "scientific_acceptance": False,
    }
    return result, trace


def run(source, out, verify_only=False):
    out = Path(out)
    if not verify_only and (out.exists() or out.is_symlink()):
        raise ValueError("Output directory must be fresh")
    verify_native()
    result, trace = replay(load_source(source))
    receipt = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    files = {"result.json": receipt, "trace.csv": trace}
    if verify_only:
        if out.is_symlink() or not out.is_dir():
            raise ValueError("Missing or linked output directory")
        for name, expected in files.items():
            p = out / name
            if p.is_symlink() or not p.is_file() or p.read_bytes() != expected:
                raise ValueError(f"Replay output differs: {name}")
        return result
    with tempfile.TemporaryDirectory(prefix=".bauer-stage-", dir=out.parent) as temp:
        stage = Path(temp) / "result"
        stage.mkdir()
        for name, payload in files.items():
            (stage / name).write_bytes(payload)
            if (stage / name).read_bytes() != payload:
                raise RuntimeError(f"Staged bytes differ: {name}")
        if out.exists() or out.is_symlink():
            raise ValueError("Output directory must remain fresh")
        stage.rename(out)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-csv", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        run(args.source_csv, args.output_dir, args.verify_only)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
