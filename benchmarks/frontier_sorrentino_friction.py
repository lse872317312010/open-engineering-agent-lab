"""Sorrentino actual ankle data and friction source-port diagnostics."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1109/HUMANOIDS58906.2024.10769966"
SOURCE = "https://arxiv.org/abs/2410.12685v1"
REPO = "https://github.com/ami-iit/paper_sorrentino_2024_humanoids_friction_estimation"
COMMIT = "bd21fa7813ec37475568b067f427197c05f18089"
DATASET = "https://huggingface.co/datasets/ami-iit/sensorless-torque-control"
REV = "9de38d3036dd118e6b01c11b2052c8d0d7a6c76d"
PINS = {
    "left_config_general.toml": (
        566,
        "2452008e1ebae2fb80cc9157ffd8aa467d634b4b94d94fe1dc7e176bb9be2b7a",
        "16cead044d05bd6be7603e75323129107e42d80f",
    ),
    "left_config_training.yaml": (
        305,
        "f9456eff6e5b8a7c15d7aaf65cc1741d8394f59fd84d7545753829d82ed59bba",
        "47bbd72a156290945f8f8b3e79208e05fea64f68",
    ),
    "RobotDatasetLoader.py": (
        16313,
        "f1c80e22b06f2ad3327d215777d96c2413a7d63039496d33b04f91cb18234f76",
        "15d9a6b658bde0f80cd3eb47d8caa977348bdc24",
    ),
    "simple_friction_modeling.py": (
        8277,
        "e8a92c494e8fc93c2d79d337beb18f364de100632ec9e82d8a6748311e817c42",
        "5cc6b8e34a57a96ce41d26349d4cf7c93a95e36b",
    ),
    "utils_functions.py": (
        13225,
        "64eb2a3e7efa74a219443fecdfe901d906914f1a26c8633eb093f84459a94d81",
        "45e7ef92f9d209d70071c35f27d678abe74d8898",
    ),
    "resampled_dataset_fun.m": (
        9981,
        "3762720f243ac6bd3fa4001054b20ae9a0805bac8f0167f9a1c9c19fac8fb5af",
        "58d9820e747514a45379d3d6a4ba850edd04eb3a",
    ),
    "reduce_dataset_fun.m": (
        3044,
        "2d3cae65b8880c3d8db082e8a8c1464e10a74a625cfc9ddbd0685a5bf34730d0",
        "2ee6b9e7ff44724f68c40c4913c747cfd2dc02f2",
    ),
    "article.pdf": (
        1618585,
        "31c880acab84e90576aef423efb076207be6ee6bd7ccd8b458c25dff8121b053",
        None,
    ),
    "sinusoid.mat": (
        15699041,
        "1d1137dd49523e82ec082b58fd76a97690624fd320a222a341f9dbcc0089b37c",
        None,
    ),
    "ramp.mat": (
        52078616,
        "dbdb34e8eaca9ef6493561d2d8ae045821dbe23e8ab6f907995727494d6d81dc",
        None,
    ),
    "sensorless-torque-control.json": (
        36278,
        "7b61c59db97727e2ec8ca967bc920ee817cb69c02f714bc115bd347e75578929",
        None,
    ),
    "l_ankle_tree.json": (
        8321,
        "801bbd003c02bbccda48c020fb0c2598e09e9f4ad172c8133dd5c5dac7c80c07",
        None,
    ),
}

RATIO = -160.0
KT = 0.066468037
CV = (10.53, 1.2, 0.24)
SCV = (2.78, 1.0005, 0.29, 6.0, 0.13, 0.6)
HELPER = (0.24138616025447845, 0.46277737617492676, 0.7721438407897949, 0.019830700010061264)
TEXT = (
    "Sorrentino Eq2 estimated load = signed gear ratio * torque constant * "
    "measured motor current minus friction (motor inertia neglected). Eq3 CV "
    "and Eq4 SCV combine Coulomb, viscous and Stribeck friction. Nonlinear "
    "tanh and exponential values supplied separately to the bounded compiler; "
    "paper fractional power uses explicitly absolute velocity continuation."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_identity(root):
    root = Path(root).absolute()
    if root.resolve() != root:
        raise ValueError("linked Sorrentino source root")
    for n, (size, h, git) in PINS.items():
        p = root / n
        if not p.is_file() or p.is_symlink() or p.stat().st_size != size:
            raise ValueError(f"wrong Sorrentino source identity: {n}")
        b = p.read_bytes()
        if sha(b) != h or (git and hashlib.sha1(f"blob {size}\0".encode() + b).hexdigest() != git):
            raise ValueError(f"wrong Sorrentino source identity: {n}")
    meta = json.loads((root / "sensorless-torque-control.json").read_bytes())
    if meta["sha"] != REV or meta["cardData"]["license"] != "bsd":
        raise ValueError("wrong dataset license/revision")
    tree = json.loads((root / "l_ankle_tree.json").read_bytes())
    for key, suffix in (
        ("sinusoid.mat", "15_11_37_resampled.mat"),
        ("ramp.mat", "15_48_43_resampled.mat"),
    ):
        match = [x for x in tree if x["path"].endswith(suffix)]
        if len(match) != 1 or match[0]["lfs"]["oid"] != PINS[key][1]:
            raise ValueError("wrong dataset LFS binding")


def read(root, name):
    import h5py
    import numpy as np

    with h5py.File(root / name, "r") as f:
        q = f["robot_logger_device"]

        def names(p):
            return [
                "".join(map(chr, np.asarray(f[x]).ravel().astype(int)))
                for x in np.asarray(q[p + "/elements_names"]).ravel()
            ]

        paths = dict(
            s=("joints_state/positions", "data"),
            theta=("motors_state/positions", "data"),
            v=("joints_state/velocities", "filtered_data"),
            vraw=("joints_state/velocities", "data"),
            a=("joints_state/accelerations", "filtered_data"),
            om=("motors_state/velocities", "filtered_data"),
            omraw=("motors_state/velocities", "data"),
            im=("motors_state/currents", "data"),
            goal=("current_control/motors/desired/current", "data"),
            mode=("current_control/motors/control_mode/current", "data"),
        )
        out = {}
        times = None
        chunks = None
        for key, (path, field) in paths.items():
            n = names(path)
            if n.count("l_ankle_roll") != 1:
                raise ValueError("wrong source joint binding")
            if key not in ("s", "theta") and n != ["l_ankle_roll"]:
                raise ValueError("wrong source scalar joint channels")
            idx = n.index("l_ankle_roll")
            g = q[path]
            t = np.asarray(g["timestamps"])[:, 0]
            c = np.asarray(g["chunks"])[:, 0]
            a = np.asarray(g[field])[:, 0, idx]
            if times is None:
                times = t
                chunks = c
            elif not (np.array_equal(times, t) and np.array_equal(chunks, c)):
                raise ValueError("different source sampling epochs")
            if not np.all(np.isfinite(a)) or len(a) != len(t):
                raise ValueError("wrong source field samples")
            out[key] = a
        if np.any(np.diff(times) <= 0) or np.any(out["mode"] != 1):
            raise ValueError("invalid timestamps or current-mode flags")
        edges = np.r_[0, np.flatnonzero(np.diff(chunks) != 0) + 1, len(chunks)]
        if len(np.unique(chunks)) != len(edges) - 1 or np.any(np.diff(chunks) < 0):
            raise ValueError("wrong chunk identity")
        dt = np.diff(times)
        boundary = np.diff(chunks) != 0
        if not (np.all(dt[boundary] > 1) and np.max(abs(dt[~boundary] - 0.001)) < 1e-6):
            raise ValueError("wrong resampled clock")
        out.update(t=times, c=chunks, edges=edges)
        return out


def paper_friction(v, mode):
    import numpy as np

    v = np.asarray(v)
    if mode == "cv":
        ka, kc, kv = CV
        return kc * np.tanh(ka * v) + kv * v
    if mode == "scv_abs":
        ka, kc, kv, ks, vs, alpha = SCV
        return (kc + (ks - kc) * np.exp(-((abs(v) / vs) ** alpha))) * np.tanh(ka * v) + kv * v
    if mode == "helper":
        fc, fs, fv, vs = HELPER
        return (fc + (fs - fc) * np.exp(-((v / vs) ** 2))) * np.tanh(v / 1e-10) + fv * v
    raise ValueError("unconfirmed friction model")


def compile_source():
    h = sha(TEXT.encode())
    a = dict(page=1, start=0, end=len(TEXT), sha256=h)
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=h,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=h)],
        )
    )
    ka, kc, kv, ks, vs, alpha = SCV
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="sorrentino-source-scv-load-port",
            period_s=0.001,
            source_sha256=h,
            assumptions=[
                "Abs velocity continuation; external dimensionless nonlinear factors, "
                "config signed ratio and torque constant; no independent load measurement."
            ],
            inputs=dict(v="1/s", cur="A", tanhsc="1", expabs="1"),
            parameters=dict(
                r=dict(unit="1", value=RATIO),
                kt=dict(unit="V*s", value=KT),
                kc=dict(unit="A*V*s", value=kc),
                ks=dict(unit="A*V*s", value=ks),
                kv=dict(unit="A*V*s**2", value=kv),
            ),
            states={},
            equations=[
                dict(name="fr", expr="(kc+(ks-kc)*expabs)*tanhsc+kv*v", unit="A*V*s", anchor=a),
                dict(name="load", expr="r*kt*cur-fr", unit="A*V*s", anchor=a),
            ],
            outputs=dict(fr="fr", load="load"),
            updates={},
        ),
        src,
    )


def rms(v):
    import numpy as np

    return float(np.sqrt(np.mean(np.asarray(v) ** 2)))


def metrics(a, compiled):
    import numpy as np
    from scipy.signal import butter, sosfilt, sosfilt_zi, sosfiltfilt

    v = a["v"]
    current = a["im"].copy()
    goal = a["goal"]
    edges = a["edges"]
    s = a["s"]
    theta = a["theta"]
    dt = np.diff(a["t"])
    edge_mask = np.zeros(len(s), dtype=bool)
    for e in edges[1:-1]:
        edge_mask[max(0, e - 20) : min(len(s), e + 20)] = True
    # Reproduce author loader's explicit file-end alterations and global filter;
    # compare a chunk-wise zero phase filter on same altered input.
    current[:2] = goal[0]
    current[-3:] = goal[-1]
    sos = butter(5, 0.2, btype="low", output="sos")
    global_zero = sosfiltfilt(sos, current)
    chunk_zero = np.empty_like(current)
    chunk_causal = np.empty_like(current)
    shift = np.empty_like(s)
    for lo, hi in zip(edges[:-1], edges[1:], strict=True):
        z = current[lo:hi]
        chunk_zero[lo:hi] = sosfiltfilt(sos, z)
        chunk_causal[lo:hi], _ = sosfilt(sos, z, zi=sosfilt_zi(sos) * z[0])
        off = theta[lo] - RATIO * s[lo]
        shift[lo:hi] = RATIO * s[lo:hi] - (theta[lo:hi] - off)
    diff = global_zero - chunk_zero
    posratio, offset = np.linalg.lstsq(np.c_[s, np.ones_like(s)], theta, rcond=None)[0]
    velocityratio = float(np.dot(v, a["om"]) / np.dot(v, v))
    rawratio = float(np.dot(a["vraw"], a["omraw"]) / np.dot(a["vraw"], a["vraw"]))
    src_offset = theta[0] - RATIO * s[0]
    src_error = RATIO * s - (theta - src_offset)
    fr = {k: paper_friction(v, k) for k in ("cv", "scv_abs", "helper")}
    # Negative signed fractional exponent is non-real for the printed noninteger branch.
    negative = int(np.sum(v < 0))
    # An exact rational 3/5 signed continuation exists, but yields growth on negative speed.
    rational_signed = (
        SCV[1] + (SCV[3] - SCV[1]) * np.exp(-np.sign(v) * (abs(v) / SCV[4]) ** SCV[5])
    ) * np.tanh(SCV[0] * v) + SCV[2] * v
    # A second negative test treats motor speed as joint speed. No load truth inferred.
    wrong_v = paper_friction(a["om"], "scv_abs")
    infer = {k: RATIO * KT * global_zero - f for k, f in fr.items()}
    n = min(1000, len(v))
    probes = np.linspace(0, len(v) - 1, n, dtype=int)
    error = 0.0
    for k in probes:
        x = float(v[k])
        im = float(global_zero[k])
        ref = (1.0005 + (6.0 - 1.0005) * math.exp(-((abs(x) / 0.13) ** 0.6))) * math.tanh(
            2.78 * x
        ) + 0.29 * x
        out = compiled.step(
            dict(
                v=x, cur=im, tanhsc=math.tanh(2.78 * x), expabs=math.exp(-((abs(x) / 0.13) ** 0.6))
            )
        )["outputs"]
        error = max(error, abs(out["fr"] - ref), abs(out["load"] - (RATIO * KT * im - ref)))
    h20 = 20
    known_history = sum(
        max(0, int(hi - lo) - h20 + 1) for lo, hi in zip(edges[:-1], edges[1:], strict=True)
    )
    # Author utils iterates from index 1, omits chunk-boundary sample, then guards history.
    valid = (abs(a["a"]) < 10) & (abs(global_zero) < 10) & (abs(v) < 10)
    eligible = 0
    for lo, hi in zip(edges[:-1], edges[1:], strict=True):
        eligible += int(sum(valid[lo + h20 - 1 : hi]))
    return dict(
        samples=len(v),
        chunks=len(edges) - 1,
        median_dt_s=float(np.median(dt)),
        max_gap_s=float(max(dt)),
        cross_gap_windows_if_naive=(len(edges) - 2) * (h20 - 1),
        within_chunk_history_windows=known_history,
        partial_eligible_without_load_gate=eligible,
        negative_velocity_literal_float_power_invalid=negative,
        rational_signed_friction_max_Nm=float(max(abs(rational_signed))),
        position_ratio=float(posratio),
        position_offset=float(offset),
        filtered_velocity_ratio=velocityratio,
        raw_velocity_ratio=rawratio,
        velocity_fixed_ratio_rmse_rad_s=rms(a["om"] - RATIO * v),
        source_offset_feature_rms_rad=rms(src_error),
        chunk_offset_feature_rms_rad=rms(shift),
        offset_epoch_max_difference_rad=float(max(abs(src_error - shift))),
        current_raw_goal_rmse_A=rms(a["im"] - goal),
        global_filtered_goal_rmse_A=rms(global_zero - goal),
        chunk_filtered_goal_rmse_A=rms(chunk_zero - goal),
        filter_global_chunk_rms_A=rms(diff),
        filter_boundary_rms_A=rms(diff[edge_mask]),
        filter_boundary_max_A=float(max(abs(diff[edge_mask]))),
        filter_boundary_torque_max_Nm=float(max(abs(diff[edge_mask])) * abs(RATIO * KT)),
        causal_zero_phase_rms_A=rms(chunk_causal - chunk_zero),
        raw_current_abs_max_A=float(max(abs(a["im"]))),
        desired_current_abs_max_A=float(max(abs(goal))),
        model_friction_rms_Nm={k: rms(x) for k, x in fr.items()},
        scv_cv_difference_rms_Nm=rms(fr["scv_abs"] - fr["cv"]),
        helper_scv_difference_rms_Nm=rms(fr["helper"] - fr["scv_abs"]),
        wrong_motor_velocity_friction_max_Nm=float(max(abs(wrong_v))),
        wrong_ratio_load_difference_rms_Nm=rms(2 * RATIO * KT * global_zero),
        desired_measured_load_difference_rms_Nm=rms(RATIO * KT * (global_zero - goal)),
        inferred_load_rms_not_truth_Nm={k: rms(x) for k, x in infer.items()},
        compiler_probes=n,
        compiler_max_abs_Nm=error,
    )


def run(root):
    source_identity(root)
    compiled = compile_source()
    rows = {n: metrics(read(root, n), compiled) for n in ("sinusoid.mat", "ramp.mat")}
    return dict(
        doi=DOI,
        source=SOURCE,
        repo=REPO,
        commit=COMMIT,
        dataset=DATASET,
        revision=REV,
        source_sha256={k: v[1] for k, v in PINS.items()},
        compiler_sha=document_hash(compiled.description),
        gear_ratio=RATIO,
        torque_constant=KT,
        paper_epochs=350,
        public_config_epochs=700,
        paper_cv=CV,
        paper_scv=SCV,
        public_helper=HELPER,
        rows=rows,
        original_joint_torque_recovered=False,
        original_pinn_recovered=False,
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    a = p.parse_args()
    print(json.dumps(run(a.root), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
