"""Replay the archived synthetic Xiang fit. Only --retrain runs Adam.

The optional --sequence accepts exactly the previous phase/sequence.json.
Use --candidate LEDGER/sha.json to replay a separate retraining without fitting.
"""

import argparse
import hashlib
import math
import os
import platform
from dataclasses import asdict
from pathlib import Path

import numpy as np

from benchmarks import cd_xiang as x
from benchmarks.paper_replay_evidence import archive_stream, digest, publish, replay, reviewed
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json

FIXTURE = x.TEXT.with_name("cd_xiang_synthetic_v1.json")
FIXTURE_SHA = "eed09bbee166304348c3b03223c980619d588955edec9eca74f9033451a362db"
STATIC_SHA = "87dea1dcc9d31d42bf097fafa0b4799d3962d2da083ee9f5e72b824c86f745fb"


def environment():
    """Record dispatch separately from the original, more limited environment log."""
    flags = (
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "OMP_NUM_THREADS",
        "OPENBLAS_CORETYPE",
        "NPY_DISABLE_CPU_FEATURES",
        "VECLIB_MAXIMUM_THREADS",
        "BLIS_NUM_THREADS",
    )
    build = np.show_config(mode="dicts").get("Build Dependencies", {}).get("blas") or {}
    introspect = getattr(np.lib, "introspect", None)
    dispatch = (
        introspect.opt_func_info(func_name="^tanh$", signature="float64") if introspect else None
    )
    pools = None
    try:
        import threadpoolctl
    except ImportError:
        pass
    else:
        fields = ("internal_api", "version", "architecture", "threading_layer", "num_threads")
        pools = [
            {k: pool.get(k) for k in fields}
            for pool in threadpoolctl.threadpool_info()
            if pool["user_api"] == "blas"
        ]
    return dict(
        python=platform.python_version(),
        platform=platform.platform(),
        numpy=np.__version__,
        blas_build={k: build.get(k) for k in ("name", "version", "openblas configuration")},
        blas_runtime=pools,
        tanh_float64=dispatch,
        flags={k: os.getenv(k) for k in flags},
    )


def fixture(path=FIXTURE):
    data = read_json(path)
    if document_hash(data) != FIXTURE_SHA:
        raise ValueError("synthetic v1 fixture changed")
    if digest(x.__file__) != data["original"]["binding_sha256"]:
        raise ValueError("expected the reviewed cd_xiang.py")
    return data


def weight_sha(weights):
    w = np.asarray(weights, dtype="<f8")
    if w.shape != (16,) or not np.isfinite(w).all() or max(5 * abs(w[:5]) + abs(w[5:10])) > 32:
        raise ValueError("invalid weights or outside calibrated domain")
    return hashlib.sha256(w.tobytes()).hexdigest()


def samples(data, sequence=None):
    if sequence is not None:
        doc = read_json(sequence)
        if document_hash(doc) != data["original"]["receipt"]["input_sequence_sha256"]:
            raise ValueError("expected the archived 5041-row phase sequence")
        return doc["inputs"]
    # Exact tail of the original sequence. No simulated prefix or geometric grid regeneration.
    amps = [-5.0 + i * 0.005 for i in range(2001)] + [row[0] for row in data["static_v1"]]
    rows = [dict(current=abs(i), sign=(i > 0) - (i < 0)) for i in amps]
    if document_hash({"inputs": rows}) != STATIC_SHA:
        raise ValueError("static calibration input drift")
    return rows


def select(data, env, *, retrain=False, candidate=None):
    if retrain and candidate is not None:
        raise ValueError("choose one weight source")
    parent = None
    if candidate is not None:
        record = read_json(candidate)
        parent = record_ledger_object(candidate.parent, record, verify_existing=True)
        cfg = record.get("settings", {})
        if (
            candidate.name != parent + ".json"
            or record.get("doi") != x.DOI
            or record["binding_sha256"] != digest(__file__)
            or cfg.get("mode") != "trained_candidate"
            or cfg["original"] != data["original"]
            or cfg["network"]["generation"] != cfg["runtime"]
            or record["scientific_acceptance"] != "not_evaluated"
            or record["closed_loop_admission"] != "blocked"
            or record["full_paper_admission"] != "blocked"
            or cfg["fixture_sha256"] != FIXTURE_SHA
        ):
            raise ValueError("expected a retraining ledger from this benchmark")
        network = cfg["network"]
        params = record["models"]["xiang-synthetic-calibration"]["parameters"]
        if [params[k]["value"] for k in data["order"]] != network["weights"] or (
            params["zero"]["value"] != network["zero_v"]
        ):
            raise ValueError("candidate differs from recorded model")
        mode = "candidate_replay"
    elif retrain:
        w, rows, fit = x.train()
        network = dict(
            version="candidate-" + weight_sha(w),
            weights=w.tolist(),
            weights_le_f64_sha256=weight_sha(w),
            zero_v=float(x.predict(w, 0.0)),
            generation=env,
            fit={k: v for k, v in fit.items() if k != "weights"},
            static=np.array(rows)[:, 2:5].tolist(),
        )
        mode = "trained_candidate"
    else:
        network = {
            key: data[key] for key in ("version", "weights", "weights_le_f64_sha256", "zero_v")
        }
        network["generation"] = data["original"]["environment"]
        mode = "frozen_v1"
    if any(type(item) is not float for item in network["weights"]):
        raise ValueError("expected binary64 weights")
    w = np.asarray(network["weights"], dtype=float)
    sha = weight_sha(w)
    if sha != network["weights_le_f64_sha256"] or (
        mode != "frozen_v1" and network["version"] != "candidate-" + sha
    ):
        raise ValueError("weight identity mismatch")
    if not math.isclose(network["zero_v"], x.predict(w, 0.0), rel_tol=0, abs_tol=1e-12):
        raise ValueError("zero calibration mismatch")
    return mode, parent, network, w


def calibration(root, inputs, w, zero):
    src = reviewed(x.TEXT, f"Xiang {x.DOI}, §§3–5 Eqs17–25", x.SHA)
    spec = x.approximation(src, w)
    # The offset is a learned model constant too. Do not recompute it on another BLAS.
    spec["parameters"]["zero"]["value"] = zero
    receipt, cols, rows = replay(root / "phase", x.TEXT, src, spec, inputs)

    def scalar(i):
        return math.fsum(w[j + 10] * math.tanh(w[j] * i + w[j + 5]) for j in range(5)) + w[-1]

    amps = np.array([s["sign"] * s["current"] for s in inputs])
    ref = np.array([scalar(abs(i)) for i in amps])
    dt = np.sign(amps) * (ref - scalar(0.0)) * x.T / x.CTRL.vdc_v
    actual = np.array(rows)[:, [cols.index("output." + s) for s in ("out", "deltat")]]
    np.savetxt(
        root / "phase/independent.csv",
        np.c_[amps, ref, dt],
        delimiter=",",
        comments="",
        header="phase_a,scalar_tanh_v,delta_s",
    )
    return dict(
        receipt=receipt,
        max_error_v=float(max(abs(ref - actual[:, 0]))),
        max_error_s=float(max(abs(dt - actual[:, 1]))),
        runtime_zero_delta_v=float(x.predict(w, 0.0) - zero),
    )


def common(root, data, w):
    current, request, target = np.array(data["static_v1"]).T
    native = np.array([x.lock(i) for i in current])
    y = np.array([x.predict(w, i) for i in current])
    rows = np.c_[np.arange(40), np.arange(40) >= 20, current, request, target, y]
    streams = {
        "network": archive_stream(
            root,
            "network",
            "duty_index enabled current_a requested_v target_v prediction_v",
            rows.tolist(),
            "Fixed v1 equilibria. enabled=1 denotes the 20 common holdout rows.",
        )
    }
    a = current[20:]
    pole = x.CTRL.vdc_v * x.INV.deadtime_s * x.FS + x.INV.device_drop_v
    phase = pole * np.tanh(a / x.INV.sign_smoothing_a)
    direct, solved = x.predict(w, a) - x.predict(w, 0.0), x.recover(w, a)
    streams["transfer"] = archive_stream(
        root,
        "transfer",
        "duty_index current_a phase_v direct_v recovered_v",
        np.c_[np.arange(len(a)), a, phase, direct, solved].tolist(),
        "Independent odd phase law on the common holdout. Compare direct and dyadic transfer.",
    )
    return streams, dict(
        native_request_error_v=float(max(abs(native - request))),
        holdout_max_v=float(max(abs(target[20:] - y[20:]))),
        odd_direct_max_v=float(max(abs(direct - phase))),
        recovered_phase_max_v=float(max(abs(solved - phase))),
        R_ohm=data["R_ohm"],
    )


def run(output, *, sequence=None, retrain=False, candidate=None):
    data = fixture()
    inputs = samples(data, sequence)
    if output.exists():
        raise FileExistsError(output)
    env = environment()
    mode, parent, net, w = select(data, env, retrain=retrain, candidate=candidate)
    output.mkdir(parents=True, exist_ok=False)
    phase = calibration(output, inputs, w, net["zero_v"])
    original = data["original"]
    if mode == "frozen_v1":
        for key in ("generated_model_sha256", "source_manifest_sha256"):
            if phase["receipt"][key] != original["receipt"][key]:
                raise ValueError("frozen model or source drift")
    streams, metrics = common(output, data, w)
    z, case = x.drive(
        w, True, True, hot=True, refresh=True, phase_law=True, quantize=True, delay=True, align=True
    )
    streams["aligned"] = archive_stream(
        output,
        "aligned",
        x.COLUMNS,
        z.tolist(),
        "Original aligned case. Start ADC, prior 20 us then current 80 us hold, terminal mean, "
        "next sample projected onto estimated starting d axis. True angle is diagnostic only.",
    )
    v = z[-x.N :]
    case["base"] = x.identify(v[:, 9], v[:, 7], v[:, 19])
    case["scheduled"] = x.identify(v[:, 27], v[:, 7], v[:, 19])
    checks = dict(
        scalar_forward=phase["max_error_v"] < 1e-12 and phase["max_error_s"] < 1e-16,
        common_lock=metrics["native_request_error_v"] < 1e-11,
        transfer_gap=metrics["holdout_max_v"] < 0.05
        and metrics["odd_direct_max_v"] > 0.1
        and metrics["recovered_phase_max_v"] < 0.03,
        aligned_observer=case["limited"] == 0
        and case["native_error_a"] < 1e-6
        and case["peak_phase_error_rad"] < 0.5
        and case["max_abs_dt_s"] < x.T
        and case["peak_a"] < 5
        and case["late_rms_rad"] < 0.05,
        aligned_fft=case["base"]["fft_max_error"] < 1e-9,
    )
    settings = dict(
        mode=mode,
        candidate_ledger=parent,
        fixture_sha256=FIXTURE_SHA,
        runtime=env,
        original=original,
        network=net,
        order=data["order"],
        common=metrics,
        seed=data["seed"],
        adam_iterations=data["adam_iterations"],
        recipe="1-5-1 tanh, linear output. default_rng(129) normal(0,.4). Full-batch MSE, "
        "Adam .01, betas .9/.999, eps 1e-8, 4000 steps. Last six training points set R. "
        "20 train .01–5 A, 20 holdout .02–4.7 A. Calibration order and labels fixed at v1.",
        aligned=case,
        motor=asdict(x.MOTOR),
        hot_R_ohm=2.204,
        inverter=asdict(x.INV),
        pi=asdict(x.PI),
        bus_v=x.CTRL.vdc_v,
        rpm=300,
        fs_hz=x.FS,
        injection_hz=x.FH,
        amplitude_v=5.0,
        phase_rad=0.31,
        warm=x.WARM,
        n=x.N,
        rk4_parts_per_hold=4,
        clocks="12-bit ±6 A ADC, 20 us latch, refresh at 1000, late from 2000. PLL 150/5625, "
        "lag 2.5 ms, LPF 50 Hz, q*=.02 A. Known initial electrical speed 20 Hz, zero angle.",
        archive_match=dict(
            full_receipt=phase["receipt"] == original["receipt"] if sequence else None,
            network_csv=streams["network"]["csv_sha256"] == original["network_csv_sha256"],
            aligned_csv=streams["aligned"]["csv_sha256"] == original["aligned_csv_sha256"],
        ),
    )
    return publish(
        output,
        __file__,
        x.DOI,
        {"phase": phase},
        streams,
        settings,
        [
            "Synthetic fit and observer. No author weights, raw holdout, SMO or hardware.",
            "Aligned drive and finite samples only. No cross-BLAS trace guarantee.",
            "The dyadic phase law extrapolates below .01 A and assumes identical odd leg errors.",
        ],
        checks,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--sequence", type=Path, help="Pinned original 5041-row phase/sequence.json")
    group = cli.add_mutually_exclusive_group()
    group.add_argument(
        "--retrain", action="store_true", help="Create a distinct candidate with Adam"
    )
    group.add_argument("--candidate", type=Path, help="Replay a training ledger without fitting")
    raise SystemExit(run(**vars(cli.parse_args())))
