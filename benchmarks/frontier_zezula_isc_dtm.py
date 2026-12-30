"""Zezula 2025 distinct ISC DTM: original Fig.5 steady-state source log checks."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1109/TIE.2025.3591680"
DATASET = "10.5281/zenodo.15233529"
SOURCE = "https://arxiv.org/pdf/2504.12193v1"
VOR = "https://dspace.vut.cz/bitstreams/dad73c1b-ee93-4356-b262-fa5fb2f45def/download"
PINS = {
    "manuscript.pdf": (4640883, "aee15df57bd89194a9f059779935f9590cd31694be9d6ba99fbbae35e29e3ee3"),
    "README.txt": (3381, "7a756ebe8965a0a3d4d45fa57630f93c456948108143efdceccaa10b50c9e3d9"),
    "steady_state.mat": (
        24477558,
        "24a0ba16f6adfc6990e3a4ba60a47ebe12cb079c51cd928ec83f338f43be7a38",
    ),
}
ARCHIVE = dict(
    size=144624617,
    md5="a6bda045a0f5183017c0585a564d9798",
    member_range=[80998651, 102023679],
    crc32="ff0dc946",
    readme_crc32="72430a4f",
)
TS, RS, RC, LD, LQ, L0 = 1e-4, 0.727, 0.362, 0.00329, 0.00312, 0.00274
NS, NP, PP, PM, PM3, LWIRE = 6, 1, 21, 0.0184, 0.0002, 3.81e-6
SIGMA, RSC = 0.4, 0.01614
G = 2 * SIGMA / (3 * NS)
LF1 = SIGMA / NS * NP * (NS - 1) * (LD + LQ + L0) / 3 + SIGMA / (3 * NS) * L0 + NS / SIGMA * LWIRE
LF2 = SIGMA / NS * NP * (NS - 1) * (LD - LQ) / 3
RF = NP * (1 - SIGMA / NS) * RS + SIGMA / (3 * NS) * RS + NS / SIGMA * RSC + G * RC
TEXT = (
    "Zezula 2025 arXiv v1 Eq14/15 phase a, sigma=10/25. "
    "id,h=id-g*c*if; iq,h=iq+g*s*if; "
    "Te=(3/2)*PP*(PM*iq,h+(Ld-Lq)*id,h*iq,h)"
    "-PP*sigma/ns*Lf2*if^2*sin(2theta)+PP*sigma/ns*if*3*PM3*sin(3theta). "
    "Third harmonic is zero sequence only, c=cos(theta), s=sin(theta)."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_inputs(root):
    root = Path(root)
    if root.resolve() != root.absolute():
        raise ValueError("linked source root")
    for name, (size, digest) in PINS.items():
        p = root / name
        if not p.is_file() or p.is_symlink() or p.stat().st_size != size:
            raise ValueError(f"wrong source identity: {name}")
        if sha(p.read_bytes()) != digest:
            raise ValueError(f"wrong source identity: {name}")


def decode(root):
    verify_inputs(root)
    import importlib.metadata

    import matio
    import numpy as np

    if importlib.metadata.version("mat-io") != "1.0.1":
        raise ValueError("reviewed MCOS decoder version required")
    raw = matio.load_from_mat(str(Path(root) / "steady_state.mat"), raw_data=True)
    names = {"Rsc", "SinCos", "sgm", "udq", "we"}
    names |= {f"{n}_{a}" for n in ("idq", "if", "Te") for a in ("new", "eul", "meas")}
    if set(raw) != names:
        raise ValueError("wrong named source inventory")
    out = {}
    common_time = None
    for k, obj in raw.items():
        p = obj.properties
        ti = p["TimeInfo"].properties
        t = np.asarray(ti["Time_"], float).reshape(-1)
        x = np.asarray(p["Data_"], float)
        cols = 2 if k in ("SinCos", "udq") or k.startswith("idq_") else 1
        if (
            obj.classname != "timeseries"
            or not p["IsTimeFirst_"].item()
            or ti["Units"].item() != "seconds"
            or t.shape != (250001,)
            or x.shape != (250001, cols)
            or not np.all(np.isfinite(x))
            or not np.allclose(np.diff(t), TS, atol=1e-10, rtol=0)
        ):
            raise ValueError(f"wrong source clock/domain: {k}")
        if common_time is not None and not np.array_equal(t, common_time):
            raise ValueError("source clocks differ")
        common_time = t
        out[k] = x
    if not (
        np.allclose(out["Rsc"], RSC)
        and np.allclose(out["sgm"][:165720], 0)
        and np.allclose(out["sgm"][165720:], SIGMA)
    ):
        raise ValueError("wrong source fault schedule")
    return common_time, out


def rmse(x):
    import numpy as np

    return np.sqrt(np.mean(x * x, axis=0)).tolist()


def measured_metrics(t, data):
    import numpy as np

    j = int(np.flatnonzero(data["sgm"][:, 0] > 0)[0])
    windows = dict(pre_20ms=(j - 200, j), post_20ms=(j, j + 200), settled_1s=(j + 1000, j + 11000))
    results = {}
    for label, (lo, hi) in windows.items():
        result = dict(
            count=hi - lo,
            interval_s=[float(t[lo]), float(t[hi])],
            mean_electrical_rad_s=float(data["we"][lo:hi].mean()),
        )
        for n in ("idq", "if", "Te"):
            m = data[f"{n}_meas"][lo:hi]
            for a in ("new", "eul"):
                z = data[f"{n}_{a}"][lo:hi] - m
                result[f"{n}_{a}"] = dict(rmse=rmse(z), bias=np.mean(z, axis=0).tolist())
        results[label] = result
    w = slice(j + 1000, j + 11000)
    sc = data["SinCos"][w]
    theta = np.unwrap(np.arctan2(sc[:, 0], sc[:, 1]))
    order_speed = float(np.mean(np.diff(theta)) / TS)
    return dict(
        fault_index=j,
        fault_s=float(t[j]),
        windows=results,
        sin_cos_speed_rad_s=order_speed,
        swapped_cos_sin_speed_rad_s=-order_speed,
    )


def torque_and_healthy(idq, f, th):
    import numpy as np

    c, s = np.cos(th), np.sin(th)
    ih = idq - G * f * np.column_stack((c, -s))
    torque = (
        1.5 * PP * (PM * ih[:, 1] + (LD - LQ) * ih[:, 0] * ih[:, 1])
        - PP * SIGMA / NS * LF2 * f[:, 0] ** 2 * np.sin(2 * th)
        + PP * SIGMA / NS * f[:, 0] * 3 * PM3 * np.sin(3 * th)
    )
    return ih, torque


def derivative(y, theta, u, omega, wire=True):
    import numpy as np

    c, s = np.cos(theta), np.sin(theta)
    a = LF1 if wire else LF1 - NS / SIGMA * LWIRE
    lf = a + LF2 * np.cos(2 * theta)
    # Eq28 in current and flux coordinates, including dLf/dt term.
    h, q, f = y.T
    dp = (u[:, 0] - (RS + RC) * h + omega * LQ * q - G * RC * f * c) / LD
    qp = (u[:, 1] - (RS + RC) * q - omega * (LD * h + PM) + G * RC * f * s) / LQ
    fp = (
        -RF * f
        + u[:, 0] * c
        - u[:, 1] * s
        - RC * (h * c - q * s)
        - omega * 3 * PM3 * np.sin(3 * theta)
        + 2 * omega * LF2 * np.sin(2 * theta) * f
    ) / lf
    return np.column_stack((dp, qp, fp))


def step_rk4(y, th, u, w, substeps=8, rotate=True, wire=True):
    import numpy as np

    dt = TS / substeps

    def f(st, t):
        shift = w * t
        c, s = np.cos(shift), np.sin(shift)
        v = (
            np.column_stack((u[:, 0] * c + u[:, 1] * s, -u[:, 0] * s + u[:, 1] * c))
            if rotate
            else u
        )
        return derivative(st, th + shift, v, w, wire)

    for k in range(substeps):
        t = k * dt
        k1 = f(y, t)
        k2 = f(y + dt * k1 / 2, t + dt / 2)
        k3 = f(y + dt * k2 / 2, t + dt / 2)
        k4 = f(y + dt * k3, t + dt)
        y = y + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    return y


def independent_steps(data):
    import numpy as np

    # Actual one-second holdout; start each prediction with recorded model or measured state.
    i = np.arange(166720, 176720)
    th = np.arctan2(data["SinCos"][:, 0], data["SinCos"][:, 1])
    w = data["we"][i, 0]
    u = data["udq"]
    out = {}
    for mode in ("new", "eul", "meas"):
        ih, torque = torque_and_healthy(data["idq_" + mode], data["if_" + mode], th)
        y = np.column_stack((ih, data["if_" + mode]))
        out[mode] = dict(torque_rmse_Nm=rmse(torque[i] - data["Te_" + mode][i, 0]))
        for name, ix, rotate, wire in (
            ("issued_k_stationary", i, True, True),
            ("issued_kminus1_stationary", i - 1, True, True),
            ("wrong_constant_dq", i, False, True),
            ("without_wire_inductance", i, True, False),
        ):
            z = step_rk4(y[i], th[i], u[ix], w, rotate=rotate, wire=wire)
            out[mode][name] = rmse(z - y[i + 1])
        z2 = step_rk4(y[i], th[i], u[i], w, substeps=16)
        z1 = step_rk4(y[i], th[i], u[i], w)
        out[mode]["rk4_8_vs_16_max_A"] = float(np.max(np.abs(z1 - z2)))
        out[mode]["euler_k_rmse_A"] = rmse(y[i] + TS * derivative(y[i], th[i], u[i], w) - y[i + 1])
    return out


def compiled_model():
    digest = sha(TEXT.encode())
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=digest,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=digest)],
        )
    )
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=digest)
    eqs = (
        ("idh", "id-g*c*f", "A"),
        ("iqh", "iq+g*s*f", "A"),
        ("te", "kt*iqh+ks*idh*iqh-kl*f*f*s2+kp*f*s3", "A*V*s"),
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="zezula-dtm-2025-eq14-15",
            period_s=TS,
            source_sha256=digest,
            assumptions=[
                "Phase a; source Table I; stationary output only, no independent hardware."
            ],
            inputs=dict(id="A", iq="A", f="A", c="1", s="1", s2="1", s3="1"),
            parameters=dict(
                g=dict(unit="1", value=G),
                kt=dict(unit="V*s", value=1.5 * PP * PM),
                ks=dict(unit="V*s/A", value=1.5 * PP * (LD - LQ)),
                kl=dict(unit="V*s/A", value=PP * SIGMA / NS * LF2),
                kp=dict(unit="V*s", value=PP * SIGMA / NS * 3 * PM3),
            ),
            states={},
            equations=[dict(name=n, expr=e, unit=u, anchor=anchor) for n, e, u in eqs],
            outputs=dict(idh="idh", iqh="iqh", te="te"),
            updates={},
        ),
        source,
    )


def compiled_probe(data):
    import numpy as np

    model = compiled_model()
    i = np.arange(166720, 176720, 10)
    th = np.arctan2(data["SinCos"][i, 0], data["SinCos"][i, 1])
    totals = data["idq_new"][i]
    fault = data["if_new"][i]
    h, torque = torque_and_healthy(totals, fault, th)
    maxh = maxt = 0.0
    for n, t in enumerate(th):
        inp = dict(
            id=totals[n, 0],
            iq=totals[n, 1],
            f=fault[n, 0],
            c=math.cos(t),
            s=math.sin(t),
            s2=math.sin(2 * t),
            s3=math.sin(3 * t),
        )
        a = model.step({k: float(v) for k, v in inp.items()}, model.initial_state)["outputs"]
        maxh = max(maxh, abs(a["idh"] - h[n, 0]), abs(a["iqh"] - h[n, 1]))
        maxt = max(maxt, abs(a["te"] - torque[n]))
    return dict(
        points=len(i),
        healthy_max_A=maxh,
        torque_max_Nm=maxt,
        model_sha=document_hash(model.description),
    )


def run(root):
    t, data = decode(root)
    return dict(
        doi=DOI,
        dataset=DATASET,
        source=SOURCE,
        vor_index=VOR,
        vor_bytes_sha=None,
        asset_sha256={n: v[1] for n, v in PINS.items()},
        archive=ARCHIVE,
        named_timeseries=len(data),
        samples=len(t),
        period_s=TS,
        source_metrics=measured_metrics(t, data),
        one_step=independent_steps(data),
        compiler=compiled_probe(data),
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
        scope=(
            "Author measured and model-generated Fig5 steady-state log; "
            "Eq28 RK4 recurrence and Eq14/15 compiler, not full original DTM implementation."
        ),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_root", type=Path)
    a = p.parse_args()
    print(json.dumps(run(a.source_root.resolve()), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
