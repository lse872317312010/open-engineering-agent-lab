"""Wohlleben four-bar measured current integrity and independent discrepancy benchmark."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1002/pamm.202400027"
DATASET = "10.18419/DARUS-4152"
SOURCE = "https://d-nb.info/1347963278/34"
MANUAL = "https://emanual.robotis.com/docs/en/dxl/x/xh430-w350/"
PDF_SHA = "4dbf68c5da43203b332cd8ed235479b260cc9a3753a55ed109e6bc894e09b7db"
PDF_SIZE = 1474697
METADATA_SHA = "e78997e9a23f3e5b2c57c8395fe0c39e58d56eef32c1422c8b217a0b991311f3"
PINS = {
    "input-Sine_0.txt": (
        290228,
        907,
        "981362f7d13dd6e500f72a00f3403c49",
        "4b4b197bb90ca29e72a589072c2a99b8852b8cf446361e5e3931135cae48a6e4",
    ),
    "input-Stair_0.txt": (
        290276,
        88,
        "3ab995768373cba29952ca5f4faa5eaa",
        "d6ab386c933570912a54a1adb1323a143f758bb55780a8b98c9a7cceb45d71fa",
    ),
    "output_empty-Sine_0_output_00.txt": (
        290225,
        933124,
        "831e2475849dd02634a89b63ef5c177e",
        "3f540b79e39237be950f26436dde089deb4556f7b2e5323ccbc105e7b48b4298",
    ),
    "output_empty-Sine_0_output_01.txt": (
        290229,
        933381,
        "0cd4c518ab33a1ef86cffaf07398a1eb",
        "4f2eaa575c9020b2d1832d9ab6d4506a5cc1f80b28b67f8fd1918a56a408e662",
    ),
    "output_empty-Sine_0_output_02.txt": (
        290223,
        933364,
        "18fb019d69580b1425411c1b472b0528",
        "c966587b2d3e8bb38f2b916181fda9872129f513c4df5e85f26eef848f6d8fad",
    ),
    "output_empty-Stair_0_output_00.txt": (
        290215,
        626002,
        "907aac1f2565e755f3698447759923f1",
        "9afa21751066a54310bb670780e557bed1371879abfa63fbdb1f20a72987f90c",
    ),
    "output_empty-Stair_0_output_01.txt": (
        290207,
        626018,
        "3ba3f2759b2b14aefc640b12af06e2c2",
        "bbb7e11769c4f0db9641212ff282e6edf41dea9a08403b9b0ca33167441d6d3e",
    ),
    "output_empty-Stair_0_output_02.txt": (
        290210,
        626054,
        "553fb239d52ab71ed21c9f1aaac1e175",
        "64a3cc29b741dc1e4432e4c705b19072260af157fe0f3158e0f88dd3c38050c7",
    ),
    "output_honey-Sine_0_output_00.txt": (
        290232,
        935922,
        "6e6d5480ed70177a2bf4acdff540648d",
        "5c3e990738eceecf3d82cf699eed3b8221ac864ac270235e05a695a228ff0e69",
    ),
    "output_honey-Sine_0_output_01.txt": (
        290239,
        932589,
        "eda68d04643b3edebb0f208f9a079616",
        "70a3e833f321b16f22b70e1ebdeb97a392dd89f607eb3c21472927c341e93b6b",
    ),
    "output_honey-Sine_0_output_02.txt": (
        290214,
        930652,
        "41047e174f0b6c438f0e81b78fb65eab",
        "3f42e9c105ab326e052e79cd8049df1fe63be7dd6190870f1d3591ede6eb337d",
    ),
    "output_honey-Stair_0_output_00.txt": (
        290267,
        625916,
        "4fbf829a59af14ac41a9dddc64d9fee2",
        "e5ee81573c3112cac253427a7c429b0b92eccf1df9e8bfe73113b1b11814ad14",
    ),
    "output_honey-Stair_0_output_01.txt": (
        290278,
        625985,
        "7d49cde78634c1f743053e4036667e9f",
        "7de1f8beb9b4dffe5602e8c8151e9e751ce1193d9e03e7743b2ed0f39a59e17a",
    ),
    "output_honey-Stair_0_output_02.txt": (
        290273,
        626005,
        "1ce6cb6106b8ec222592cd6497ee6149",
        "f3507caa3c2ee528955f78a42c476a73795e8cb22e56d0aa3da473e0119ab9ce",
    ),
}

DT = 0.1
SCALE = 2.69
COUNT_MOD = 65536


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_identity(root):
    root = Path(root).absolute()
    if root.resolve() != root:
        raise ValueError("linked Wohlleben source root")

    def get(name):
        p = root / name
        if p.is_symlink() or p.resolve() != p or not p.is_file():
            raise ValueError(f"wrong Wohlleben source identity: {name}")
        return p.read_bytes()

    b = get("article.pdf")
    if len(b) != PDF_SIZE or sha(b) != PDF_SHA:
        raise ValueError("wrong Wohlleben VOR")
    b = get("metadata.json")
    if sha(b) != METADATA_SHA:
        raise ValueError("wrong Wohlleben metadata")
    meta = json.loads(b)["data"]["latestVersion"]
    if meta["license"]["name"] != "CC BY 4.0":
        raise ValueError("wrong Wohlleben data license")
    records = {x["dataFile"]["id"]: x["dataFile"] for x in meta["files"]}
    for name, (i, size, md5, h) in PINS.items():
        b = get(name)
        if (
            len(b) != size
            or hashlib.md5(b).hexdigest() != md5
            or sha(b) != h
            or records[i]["md5"] != md5
            or records[i]["filesize"] != size
        ):
            raise ValueError(f"wrong Wohlleben source identity: {name}")


def signed_current(raw):
    """Decode only quantized two-byte values; tolerate decimal float32 export rounding."""
    import numpy as np

    raw = np.asarray(raw, dtype=float)
    nearest = np.round(raw / SCALE)
    if not np.all(np.isfinite(raw)) or np.any(abs(raw - nearest * SCALE) > 0.03):
        raise ValueError("current is not a register count")
    if np.any(nearest < -32768) or np.any(nearest >= COUNT_MOD):
        raise ValueError("current count outside signed/unsigned 16-bit domain")
    repaired = nearest >= 32768
    corrected = np.where(repaired, nearest - COUNT_MOD, nearest) * SCALE
    # official configured family current limit cannot exceed 648 counts; reject others.
    if np.any(abs(corrected) > 648 * SCALE):
        raise ValueError("current outside XH430-W350 family range")
    return corrected, repaired


def raw_signature(a):
    import numpy as np

    if (
        a.ndim != 2
        or a.shape[1] != 6
        or not np.all(np.isfinite(a))
        or np.any(np.diff(a[:, 0]) <= 0)
    ):
        raise ValueError("invalid measured log")
    cur, repaired = signed_current(a[:, 2])
    unwrap = np.unwrap(a[:, 4])
    dt = np.diff(a[:, 0])
    velocity = np.diff(unwrap) / dt
    return dict(
        rows=len(a),
        dt_median_s=float(np.median(dt)),
        dt_min_s=float(min(dt)),
        dt_max_s=float(max(dt)),
        wrap_count=int(sum(repaired)),
        raw_current_max_mA=float(max(a[:, 2])),
        signed_current_min_mA=float(min(cur)),
        raw_goal_rmse_mA=float(np.sqrt(np.mean((a[:, 2] - a[:, 1]) ** 2))),
        corrected_goal_rmse_mA=float(np.sqrt(np.mean((cur - a[:, 1]) ** 2))),
        raw_position_wraps=int(sum(abs(np.diff(a[:, 4])) > math.pi)),
        velocity_difference_rms_rad_s=float(np.sqrt(np.mean((velocity - a[:-1, 5]) ** 2))),
        naive_acceleration_rms=float(np.sqrt(np.mean((np.diff(a[:, 5]) / dt) ** 2))),
    )


def sample_log(a, port):
    """Offline .1s block means; exogenous current replay, not a causal live filter."""
    import numpy as np

    cur, _ = signed_current(a[:, 2])
    selected = {"signed": cur, "raw": a[:, 2], "goal": a[:, 1]}[port]
    t = a[:, 0]
    unwrapped = np.unwrap(a[:, 4])
    k = np.floor(t / DT).astype(int)
    bins = np.unique(k)
    cols = np.column_stack((t, unwrapped, a[:, 5], selected))
    out = np.array([cols[k == i].mean(axis=0) for i in bins[:-1]])
    # exact timestamp jitter retained in metrics, regular block grid for discrete model.
    return out[:, 1:]


def feature(phi, w):
    import numpy as np

    return np.array([1.0, np.sin(phi), np.cos(phi), w, w * np.sin(phi), w * np.cos(phi)])


def base_fit(logs):
    import numpy as np

    x, y = [], []
    for a in logs:
        for k in range(1, len(a) - 1):
            p, w, i = a[k]
            x.append(np.r_[feature(p, w), i])
            y.append((a[k + 1, 1] - a[k - 1, 1]) / (2 * DT))
    return np.linalg.lstsq(x, y, rcond=None)[0]


def derivative(x, i, b, res=None):
    import numpy as np

    p, w = x
    f = feature(p, w)
    accel = f @ b[:-1] + i * b[-1]
    if res is not None:
        accel += f @ res
    return np.array((w, accel))


def rk4(x, i0, i1, b, res=None, substeps=4):
    h = DT / substeps
    for j in range(substeps):
        a = i0 + (i1 - i0) * j / substeps
        z = i0 + (i1 - i0) * (j + 1) / substeps
        mid = (a + z) / 2
        k1 = derivative(x, a, b, res)
        k2 = derivative(x + h * k1 / 2, mid, b, res)
        k3 = derivative(x + h * k2 / 2, mid, b, res)
        k4 = derivative(x + h * k3, z, b, res)
        x = x + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    return x


def residual_fit(logs, b, kind):
    import numpy as np

    xs, ys = [], []
    for a in logs:
        for k in range(1, len(a) - 1):
            p, w, i = a[k]
            if kind == "continuous":
                xs.append(feature(p, w))
                ys.append((a[k + 1, 1] - a[k - 1, 1]) / (2 * DT) - derivative(a[k, :2], i, b)[1])
            else:
                nxt = rk4(a[k, :2], i, a[k + 1, 2], b)
                xs.append(feature(*nxt))
                ys.append(a[k + 1, 1] - nxt[1])
    return np.linalg.lstsq(xs, ys, rcond=None)[0]


def advance(x, i0, i1, b, res=None, kind="base"):
    import numpy as np

    if kind == "continuous":
        return rk4(x, i0, i1, b, res)
    y = rk4(x, i0, i1, b)
    if kind == "discrete":
        w = y[1] + feature(*y) @ res
        return np.array([x[0] + DT * (x[1] + w) / 2, w])
    return y


def replay(a, b, res, kind, horizon):
    import numpy as np

    err = []
    failed = 0
    starts = range(0, len(a) - horizon, horizon)
    for k in starts:
        x = a[k, :2].copy()
        for j in range(k, k + horizon):
            x = advance(x, a[j, 2], a[j + 1, 2], b, res, kind)
            if not np.all(np.isfinite(x)) or abs(x[1]) > 10:
                failed += 1
                break
        else:
            err.append(x - a[k + horizon, :2])
    rms = np.sqrt(np.mean(np.asarray(err) ** 2, axis=0)).tolist() if err else None
    return dict(windows=len(starts), accepted=len(err), out_of_domain=failed, rmse=rms)


def compile_surrogate(b, res):
    """Independent feature recurrence, not recovered author GPR or Neweul model."""
    from copy import deepcopy

    text = (
        "Wohlleben Eq10 and Eq13 use sin(angle), cos(angle), velocity as inputs. "
        "This independently fitted linear feature expansion uses additional velocity "
        "products and measured current, not the source multibody physical model or GPR."
    )
    digest = sha(text.encode())
    anchor = dict(page=1, start=0, end=len(text), sha256=digest)
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=digest,
            extractor="utf8",
            pages=[dict(page=1, text=text, sha256=digest)],
        )
    )
    q = b.copy()
    if res is not None:
        q[:-1] += res
    factors = ("b0", "bs", "bc", "bw", "bws", "bwc", "bi")
    units = ("1/s**2", "1/s**2", "1/s**2", "1/s", "1/s", "1/s", "1/(A*s**2)")
    model = compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="wohlleben-independent-surrogate",
            period_s=DT,
            source_sha256=digest,
            assumptions=["Output acceleration rad/s²; independently fitted data; no source GPR."],
            inputs=dict(s="1", c="1", w="1/s", cur="A"),
            parameters={
                k: dict(unit=u, value=float(v))
                for k, u, v in zip(factors, units, [*q[:-1], 1000 * q[-1]], strict=True)
            },
            equations=[
                dict(
                    name="acc",
                    expr="b0+bs*s+bc*c+bw*w+bws*w*s+bwc*w*c+bi*cur",
                    unit="1/s**2",
                    anchor=deepcopy(anchor),
                )
            ],
            outputs=dict(acc="acc"),
            states={},
            updates={},
        ),
        source,
    )
    return model


def compiler_probe(model, b, res, a):
    maximum = 0.0
    for p, w, i in a:
        v = model.step(dict(s=math.sin(p), c=math.cos(p), w=float(w), cur=float(i / 1000)))
        maximum = max(maximum, abs(v["outputs"]["acc"] - derivative((p, w), i, b, res)[1]))
    return dict(probes=len(a), max_accel_abs=maximum, compiler_sha=document_hash(model.description))


def schedule_check(a, schedule):
    import numpy as np

    if schedule.ndim != 2 or schedule.shape[1] != 2 or np.any(np.diff(schedule[:, 0]) <= 0):
        raise ValueError("invalid author schedule")
    t = a[:, 0]
    idx = np.searchsorted(schedule[:, 0], t, side="right") - 1
    distance = np.min(abs(t[:, None] - schedule[:, 0]), axis=1)
    keep = (idx >= 0) & (distance > 0.012)
    delta = abs(a[keep, 1] - schedule[idx[keep], 1])
    return dict(
        rows_outside_transition=int(sum(keep)),
        max_goal_diff_mA=float(max(delta)),
        beyond_count=int(sum(delta > 2.70)),
    )


def run(root):
    source_identity(root)
    import numpy as np

    raw = {}
    for p in sorted(PINS):
        if p.startswith("output"):
            raw[p] = np.loadtxt(root / p, delimiter=",", comments="%")
    metrics = {n: raw_signature(a) for n, a in raw.items()}
    for n, a in raw.items():
        family = "Stair_0" if "Stair_0" in n else "Sine_0"
        schedule = np.loadtxt(root / f"input-{family}.txt", delimiter=",", comments="%")
        metrics[n]["schedule"] = schedule_check(a, schedule)
    rows = []
    coeff = []
    probes = []
    for port in ("signed", "goal", "raw"):
        logs = {n: sample_log(a, port) for n, a in raw.items()}
        # Empty calibration only: repeats 00/01 across both families, no honey/test repeat 02.
        b = base_fit([v for n, v in logs.items() if "empty" in n and "_02" not in n])
        coeff.append(dict(port=port, base=b.tolist()))
        for train in ("Stair_0", "Sine_0"):
            training = [
                v for n, v in logs.items() if "honey" in n and train in n and "_02" not in n
            ]
            for kind in ("base", "continuous", "discrete"):
                res = None if kind == "base" else residual_fit(training, b, kind)
                if port == "signed" and kind == "continuous":
                    a = np.concatenate(
                        [
                            logs["output_honey-Stair_0_output_02.txt"],
                            logs["output_honey-Sine_0_output_02.txt"],
                        ]
                    )
                    probe = compiler_probe(compile_surrogate(b, res), b, res, a)
                    probes.append(dict(train=train, **probe))
                for test in ("Stair_0", "Sine_0"):
                    a = logs[f"output_honey-{test}_output_02.txt"]
                    for h in (1, 10, 100):
                        rows.append(
                            dict(
                                port=port,
                                train=train,
                                test=test,
                                branch=kind,
                                horizon=h,
                                **replay(a, b, res, kind, h),
                            )
                        )
    return dict(
        doi=DOI,
        dataset=DATASET,
        source=SOURCE,
        manual=MANUAL,
        pdf_sha=PDF_SHA,
        metadata_sha=METADATA_SHA,
        assets={k: v[3] for k, v in PINS.items()},
        source_rows=sum(v["rows"] for v in metrics.values()),
        source_metrics=metrics,
        signed_wraps=sum(v["wrap_count"] for v in metrics.values()),
        coeff=coeff,
        compiler_probes=probes,
        results=rows,
        original_model_recovered=False,
        original_split_recovered=False,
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
