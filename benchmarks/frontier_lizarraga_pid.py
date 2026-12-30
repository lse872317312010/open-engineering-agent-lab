"""Replay a pinned, measured DC actuator rejection cohort; no motor/model fit."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np

from oeal.robustness import tracking_metrics

DOI = "10.3390/eng7080397"
SOURCE_URL = "https://www.mdpi.com/2673-4117/7/8/397"
REPO = (
    "https://github.com/lizarragaxyz/Closed-Loop-Learning-Based-PID-Tuning-for-DC-Motor-Actuators"
)
COMMIT = "8c74893a15c2c110e880d41eabd0d648bd2dcc93"
SOURCE_FOLDER = "data/data_experiments_DC_L298N_A90"
STATE = (
    "gen_001_state.mat",
    3411,
    "cab2bb11d9cb160b0036315abb7ac26b829a1ace93f91690a084bc35b0c6897d",
    "6d7ab21cfe3fc77843eed82ca10a1c7fc3dab47d",
)
LOGS = (
    (
        "experiment_2026_06_01_23_13_30_L298N.mat",
        4200,
        "254d6c024aa2728b20aa63054a886c6d265b9af302b228be2c911ae833157d6b",
        "537088c29bbfd33b6183fdab22091d07ddd54890",
    ),
    (
        "experiment_2026_06_01_23_13_37_L298N.mat",
        4428,
        "121b495c10b00260c5cdfa92c3905714a6036116b72eae2b36b121fded353aa8",
        "c8dfcc54339689cbf1d9998b158d3a2b23504497",
    ),
    (
        "experiment_2026_06_01_23_13_43_L298N.mat",
        4146,
        "badc59d750eec6ceb619461f00c358744b678baf9d984e4508bee3fe471ae7e3",
        "7f2cb5ca4593d76fe92adec17db945dcb154c71e",
    ),
    (
        "experiment_2026_06_01_23_13_50_L298N.mat",
        4462,
        "289dbba984f9ea5d9e9fee66223adf37d811cfa5dfb46c1ec9219d793a54e134",
        "0fd3824b1fb5bf35c34228c03779097d10d985ef",
    ),
    (
        "experiment_2026_06_01_23_13_56_L298N.mat",
        4355,
        "81fe94ea0cbb070e551d671f1ba5af4922e68d093534652f68740ef1416afbfc",
        "a2ff312c1736db79b8ab586a8d31651b04b5d2a4",
    ),
    (
        "experiment_2026_06_01_23_14_02_L298N.mat",
        4417,
        "9c4d85f05c538fa9a26d1d6ab7860af12efd51627dce02f167c1d5404c912c10",
        "367a4b9abfb3fada2944374fdb8ef185e25c80f0",
    ),
    (
        "experiment_2026_06_01_23_14_08_L298N.mat",
        4432,
        "528a5e3fbd979e621c8b4ba1a76d92e2247a18ca21e5dbf095ad6126478e569c",
        "cdd272bac9f9192f579014272e08f5a450c72100",
    ),
    (
        "experiment_2026_06_01_23_14_15_L298N.mat",
        4472,
        "73f530d220fc5c896f96fdbebf8581c305820f28ce6f47d82a5654e87ccb2556",
        "16f83e0bb2f275f687eeffb3d90ee18f6943e0ea",
    ),
    (
        "experiment_2026_06_01_23_14_21_L298N.mat",
        4493,
        "42d9b101769cb57a0fb48bac7339197f70be3d3872febb6a3053b7d72fdd8b29",
        "d9bd970f1f2f6e1f46f02e2e77afe16827fa8fd1",
    ),
    (
        "experiment_2026_06_01_23_14_27_L298N.mat",
        4196,
        "4efc4affb44f3944403690610d4950da514801d9aefb13f761f88549acc12795",
        "14d26377550668a058b8a3ba02ce269e00120c1d",
    ),
    (
        "experiment_2026_06_01_23_14_33_L298N.mat",
        4457,
        "4b66d3b4d952a39354d84f09fadd2b907ad6d45b9de8e1bf94079b3dd13db695",
        "fb88498a4bab023987b31fc56b62313038862873",
    ),
    (
        "experiment_2026_06_01_23_14_39_L298N.mat",
        4477,
        "8e2f46b7f742bd856e29fccf8e7e6cabaff6868b6a8ca2b52a18edbd3883f57a",
        "5b9cd1954922cfd36babf0ee7f35dc668c4c1f81",
    ),
    (
        "experiment_2026_06_01_23_14_45_L298N.mat",
        4205,
        "9a7548d53dd0adeab7f8399f0e1f7870d21700bd6f0d789fe3142027924f771a",
        "876ff6670079833ad2c83c73da62051387d34af2",
    ),
    (
        "experiment_2026_06_01_23_14_52_L298N.mat",
        4467,
        "b1be655f88843f43b986fc8a3144efee428ff41079f221268ad788321eee0a31",
        "24ba6da32096ecbd80763e380d09db0684795db4",
    ),
    (
        "experiment_2026_06_01_23_14_58_L298N.mat",
        4189,
        "4f58ebf2b84adc05f6003e172e94a03be11f47c69149af59557c13a167eab8be",
        "9c9ba4c812c81d9e975519292696a103e52f079c",
    ),
    (
        "experiment_2026_06_01_23_15_04_L298N.mat",
        4214,
        "e87d4f261b578618afb660a5fa3ee116fe7e608126edc3b2402542b043d922aa",
        "381262146053333854e072c01b45ff36a43399bf",
    ),
    (
        "experiment_2026_06_01_23_15_10_L298N.mat",
        4470,
        "3eadcb4975194f7deec3fa4a658c2749ae8a675ccfb25f1265a87004cb3e51e4",
        "69ce3ed363cd3428bbdd8cee6e3ef1215c042aae",
    ),
    (
        "experiment_2026_06_01_23_15_16_L298N.mat",
        4468,
        "3c17e86db0a931af347eab894178a13a6ae53867ffd52b3083f6a3992d9ca2d8",
        "9c3889bf70a5ceb7b42615e3a254b447ff4ac1cd",
    ),
    (
        "experiment_2026_06_01_23_15_22_L298N.mat",
        4220,
        "854b1eb04cb224da30d22b8843b6abae0f7034ee01ee0c24566770d1fffc8c93",
        "d925bc6c6725fccaf63c83ec6d3bb7a8f38d551a",
    ),
    (
        "experiment_2026_06_01_23_15_28_L298N.mat",
        4474,
        "803189678e8da3a86a3380d711acf0b0fa731a10db002ac23b8a2bfa1090f482",
        "26549b7f27817abb8b7038137604c3939e31e698",
    ),
)


def _checked_bytes(data, descriptor):
    _, size, digest, blob_id = descriptor
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("source size/SHA-256 mismatch")
    git_blob = b"blob " + str(size).encode() + b"\0" + data
    if hashlib.sha1(git_blob).hexdigest() != blob_id:
        raise ValueError("source git blob mismatch")
    return data


def _read_bound(path, descriptor):
    if path.stat().st_size != descriptor[1]:
        raise ValueError("source file has unexpected size")
    return _checked_bytes(path.read_bytes(), descriptor)


def _parse(data):
    try:
        from scipy.io import loadmat
    except ImportError as exc:
        raise ValueError("optional SciPy MAT reader is required; no MATLAB execution") from exc
    return loadmat(io.BytesIO(data), simplify_cells=True)


def _metrics(t, r, y, u, obj, pen):
    """Source Eq.13-29 and exact repo implementation branches, not motor inference."""
    t, r, y, u = (np.asarray(v, dtype=float) for v in (t, r, y, u))
    if (
        not all(v.shape == (121,) and np.isfinite(v).all() for v in (t, r, y, u))
        or not np.allclose(t, np.arange(121) * 0.025, rtol=0, atol=1e-12)
        or np.max(np.abs(u)) > 255
    ):
        raise ValueError("outside complete pinned 25ms 3s angular DC log domain")
    dt = float(np.mean(np.diff(t)))
    err, du = r - y, np.r_[0, np.diff(u)]
    je, ju, jdu = [float(dt * np.sum(v * v)) for v in (err, u, du)]
    reference = [dt * math.fsum(float(q) ** 2 for q in v) for v in (err, u, du)]
    j = float(obj["w_e"] * je + obj["w_u"] * ju + obj["w_du"] * jdu)
    bound, maxy = float(pen["y_abs_max"]), float(np.max(np.abs(y)))
    if not maxy > bound:
        raise ValueError("no admission of a nondivergent cohort in this pinned diagnostic")
    p = float(pen["Jfail"] + pen["lambda_y"] * (maxy - bound) ** 2)
    # Exact repo mean uses 11 final reference samples (MATLAB end-10:end);
    # final absolute tracking error uses the last 10 samples.
    rf = float(r[-11:].mean())
    if not 89.99 < rf < 90.01:
        raise ValueError("not the source positive 90 degree step")
    mp = max(0.0, 100 * (float(np.max(y)) - rf) / abs(rf))
    ef = float(np.mean(np.abs(err[-10:])))
    # Source objective code uses 254.5 counts; penalty cfg uses 255 counts.
    sat = float(np.mean(np.abs(u) >= 254.5))
    inside = np.abs(y - rf) <= 0.02 * max(abs(rf), 1e-9)
    idx = np.flatnonzero(inside)
    legacy = float(t[idx[0]]) if len(idx) and inside[idx[0] :].all() else None
    suffix = np.flatnonzero(np.logical_and.accumulate(inside[::-1])[::-1])
    paper = float(t[suffix[0]]) if len(suffix) else None
    # Separate SI, continuous piecewise-linear metric; not author rectangular sum.
    native = tracking_metrics(
        t,
        np.deg2rad(y),
        np.deg2rad(r),
        duration_s=3.0,
        hold_start_s=0.5,
    )
    return {
        "Je": je,
        "Ju": ju,
        "Jdu": jdu,
        "Jobj": j,
        "P": p,
        "J": j + p,
        "Mp": mp,
        "ef": ef,
        "sat": sat,
        "max_abs_y_deg": maxy,
        "final_y_deg": float(y[-1]),
        "min_y_deg": float(np.min(y)),
        "max_y_deg": float(np.max(y)),
        "source_reference_final_deg": rf,
        "settling_source_formula_s": paper,
        "settling_repo_first_hit_s": legacy,
        "scalar_reference_max_error": max(
            abs(a - b) for a, b in zip([je, ju, jdu], reference, strict=True)
        ),
        "oeal_tracking_metric": native,
        "admissible": False,
        "reason": "divergence",
    }


def replay_bytes(state_bytes, log_bytes):
    """In-memory source-pinned witness; source data comes from caller only."""
    state = _parse(_checked_bytes(state_bytes, STATE))
    if len(log_bytes) != len(LOGS):
        raise ValueError("exactly 20 ordered source logs required")
    hist, obj, pen = state["History"], state["obj"], state["pen"]
    if (
        obj != {"w_e": 1, "w_u": 0.0001, "w_du": 0.001}
        or pen["Jfail"] != 1e12
        or pen["lambda_y"] != 50000
        or pen["y_abs_max"] != 135
    ):
        raise ValueError("unknown source checkpoint objective/penalty configuration")
    rows = []
    gains = np.column_stack([hist[k] for k in ("Kp", "Ki", "Kd")])
    found = set()
    for descriptor, blob in zip(LOGS, log_bytes, strict=True):
        e = _parse(_checked_bytes(blob, descriptor))["E"]
        data, app, req = e["data"], e["applied"], e["request"]
        gain = np.array([req[k] for k in ("Kp", "Ki", "Kd")])
        indices = np.flatnonzero(np.max(np.abs(gains - gain), axis=1) < 1e-12)
        if len(indices) != 1:
            raise ValueError("raw gain vector lacks unique checkpoint row")
        ix = int(indices[0])
        if ix in found or hist["gen"][ix] != 1:
            raise ValueError("duplicate or wrong generation row")
        found.add(ix)
        if (
            e["command"]["endLine"] != "END,3000"
            or e["summary"]["nSamples"] != 121
            or app["Ts_ms"] != 25
            or app["CPR"] != 1336
            or app["u_min"] != -255
            or app["u_max"] != 255
            or not np.array_equal(data["t_ms"], np.arange(121) * 25)
            or np.max(np.abs(gain - [app[k] for k in ("Kp", "Ki", "Kd")])) >= 5.01e-7
        ):
            raise ValueError("source command/ACK/timestamps disagree with pinned domain")
        m = _metrics(*(data[k] for k in ("t_s", "r", "y", "u")), obj, pen)
        diffs = {
            k: float(m[k] - hist[k][ix])
            for k in ("Je", "Ju", "Jdu", "Jobj", "P", "J", "Mp", "ef", "sat")
        }
        if (
            m["settling_repo_first_hit_s"] is not None
            or m["settling_source_formula_s"] is not None
            or not math.isinf(hist["Ts"][ix])
            or max(abs(v) for v in diffs.values()) > 1e-8
        ):
            raise ValueError("checkpoint replay disagrees")
        rows.append(
            {
                "filename": descriptor[0],
                "bytes": descriptor[1],
                "sha256": descriptor[2],
                "git_blob_sha1": descriptor[3],
                "checkpoint_generation": 1,
                "checkpoint_index": int(hist["idx"][ix]),
                "samples": 121,
                "checkpoint_valid_flag": bool(hist["valid"][ix]),
                "applied_encoder_dir": int(app["dir"]),
                "metrics": m,
                "checkpoint_differences": diffs,
            }
        )
    if found != set(range(20)):
        raise ValueError("checkpoint coverage not complete")
    return {
        "doi": DOI,
        "source_url": SOURCE_URL,
        "source_repository": REPO,
        "source_commit": COMMIT,
        "source_folder": SOURCE_FOLDER,
        "source_license": "MIT (repository code and data); paper CC BY",
        "checkpoint_sha256": STATE[2],
        "coverage": {"physical_logs": 20, "samples": 2420},
        "scope": "historical additional DC position-control generation 1 rejection replay",
        "source_raw_serial_lines": (
            "MATLAB MCOS strings not decoded with SciPy; parsed E.data and ACK/END only"
        ),
        "original_paper_numerical_reproduction": "not_evaluated",
        "native_closed_loop": "not_evaluated",
        "independent_hardware_validation": "not_evaluated",
        "scientific_validation": "not_independently_validated",
        "max_abs_checkpoint_difference": max(
            abs(v) for r in rows for v in r["checkpoint_differences"].values()
        ),
        "rows": rows,
    }


def replay(folder):
    base = Path(folder)
    state = _read_bound(base / STATE[0], STATE)
    blobs = [_read_bound(base / "gen_001" / row[0], row) for row in LOGS]
    return replay_bytes(state, blobs)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_folder", type=Path, help="exact local source cohort folder")
    args = parser.parse_args(argv)
    try:
        result = replay(args.source_folder)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
