"""BAM ICRA 2025: exact author eRob80:100 logs, independent source-bound rollout."""

import argparse
import hashlib
import json
import math
import re
import tarfile
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1109/ICRA55743.2025.11128640"
SOURCE = "https://arxiv.org/pdf/2410.08650v1"
REPO = "https://github.com/Rhoban/bam"
COMMIT = "64d256bcc513f7883eb467ed7added33d4bfee16"
LICENSE_COMMIT = "1a5cd29e45f775d193af74af607fa363a11a8e5d"
DATASET_URL = "https://drive.google.com/drive/folders/1SwVCcpJko7ZBsmSTuu3G_ZipVQFGZ11N"
DATASET_FILE = "1ECF-4Ip4EBxxmj8K_4q10nsR8sshtY4Q"
PINS = {
    "manuscript.pdf": (
        1336064,
        "2f40bd7cf580d13b9e76b940d0133cd5632dc17287cddc22f47ae1e22b1de0ff",
        None,
    ),
    "README.md": (
        13312,
        "ed32309345606e7bf87ab56767388700b3b2903d6c9ae485dfda03a0a0d262aa",
        "10d46533f04eab346a4760810ec4b678a0d14736",
    ),
    "LICENSE": (
        11357,
        "58d1e17ffe5109a7ae296caafcadfdbe6a7d176f0bc4ab01e12a689b0499d8bd",
        "7a4a3ea2424c09fbe48d455aed1eaa94d9124835",
    ),
    "model.py": (
        7901,
        "67387640dc9df6ee01983cf00448678c58d26ddd0afe1dd378ea5b1af16fb197",
        "8398ebd7af219615da5bc3d0f007110a21b18d47",
    ),
    "erob_actuator.py": (
        2390,
        "c6cd1126459cfbcaa892e417b350b2facce249ff2224e00a83bb14c52b6caf74",
        "40daa700ad52cf0ed26837866dfa07282d97d783",
    ),
    "testbench.py": (
        1221,
        "9956ac40281025d29f3e50db8c38efb8f470abad819525d1d33d79a8fc73259f",
        "9bfa6795f28b304fa7ff9eb28b2a5eca862d3662",
    ),
    "simulate.py": (
        3332,
        "086f72f084daee9555fe2fa539e503a8c97f43e1dca1276ac15ecb7a6815962a",
        "a1f948ae613df465c710dae28896618b4be76e81",
    ),
    "erob_record.py": (
        2409,
        "9edb0a4ab586901aa6f159d44c693f093b7c5cb4d3332d5aac66ce0bb2528068",
        "105cc09fb0d3bf97561bf444309013adc60f8331",
    ),
    "fit.py": (
        6981,
        "c450995600ae9ca76b781404188e2c0cff4a41b052e5c87c51fe52e53c735fa0",
        "cc5481aa70d9d673579d1ab042339c5a5da623a2",
    ),
    "m1.json": (
        173,
        "b4f9fa861523f24ae8d39b188351c5981504067225c65995fa03f3db1c28ebcc",
        "dfacd9e0b3ecf5efe15a620d6d5b89decf3111d5",
    ),
    "m2.json": (
        283,
        "f24e4f08ac152e3dd6d38c066658803f03495a909987ebdcb7ef8415eeb14ea7",
        "3482cbe5de766a903f9cb3b743bf7081efb36c99",
    ),
    "m3.json": (
        215,
        "a0979cc99ea10a6462292b8e614179313eaa3c8b292cc1c533815cc9ba7c7304",
        "7e5bd66e9afec1341e12d4a3c325b96bab7687ab",
    ),
    "m4.json": (
        374,
        "61c60565b0a12374cc6358075abd2046df329fd082c39a36d08e3918de594381",
        "bddc810d0da3652588911249111883d9ee1828ab",
    ),
    "m5.json": (
        487,
        "5b4d74f24eee941e7408837cde0c9478d0e552d67b8ef9113919131aa35ae372",
        "e7b18518d8f26c2b62b279305f119837e621cfc7",
    ),
    "m6.json": (
        594,
        "53e9e2c727e7f1b4979b6359a8254e782217a7d11fadfcb47cbb2261f8b4e240",
        "48be53915dfe59f6aebc20e851fa1ee93ac104fa",
    ),
    "erob80_100.tgz": (
        16038844,
        "c5be5559f16a92a47909b0f00ce36eccb7be50c4ae3bf639a7bfd6e7ebf4264b",
        None,
    ),
}
DT = 0.001
R_DEFAULT = 2.0
TEXT = (
    "Duclusaud et al. ICRA2025 DOI10.1109/ICRA55743.2025.11128640 Algorithm1: "
    "a=(tm+te+tf)/J; v_next=v+a*dt; q_next=q+v*dt+0.5*a*dt^2. "
    "Paper-era simulate.py updates v first then uses v_next for position: "
    "q_code=q+v_next*dt+0.5*a*dt^2 (no velocity clip active in replay)."
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def source_bytes(root):
    root = Path(root)
    if root.resolve() != root.absolute():
        raise ValueError("linked source root")
    out = {}
    for name, (size, digest, git) in PINS.items():
        p = root / name
        if not p.is_file() or p.is_symlink() or p.stat().st_size != size:
            raise ValueError(f"wrong source identity {name}")
        b = p.read_bytes()
        if sha(b) != digest or (
            git and hashlib.sha1(f"blob {size}\0".encode() + b).hexdigest() != git
        ):
            raise ValueError(f"wrong source identity {name}")
        out[name] = b
    return out


def parse_logs(raw):
    import io

    import numpy as np

    rows = []
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as z:
        for m in z:
            if m.isdir() and m.name == "erob80_100":
                continue
            if not m.isfile() or not re.fullmatch(
                r"erob80_100/2024-\d\d-\d\d_\d\dh\d\dm\d\d.json", m.name
            ):
                raise ValueError("wrong source archive member")
            log = json.load(z.extractfile(m))
            if set(log) != {
                "mass",
                "arm_mass",
                "length",
                "kp",
                "motor",
                "trajectory",
                "dt",
                "entries",
            }:
                raise ValueError("wrong log keys")
            if (
                log["motor"] != "erob80_100"
                or log["dt"] != DT
                or log["arm_mass"] != 1.3
                or log["length"] != 0.5
                or log["kp"] not in (10, 25, 50, 100)
                or log["mass"] not in (3.1, 8.2, 12.7, 14.92, 19.6)
            ):
                raise ValueError("wrong log configuration")
            channels = [
                "position",
                "speed",
                "goal_position",
                "control",
                "torque_demand",
                "torque_enable",
                "timestamp",
            ]
            if len(log["entries"]) != 6001 or any(set(x) != set(channels) for x in log["entries"]):
                raise ValueError("wrong source log channel inventory")
            block = np.asarray([[x[k] for k in channels] for x in log["entries"]], float)
            if (
                not np.all(np.isfinite(block))
                or not np.allclose(block[:, 6], np.arange(6001) * DT)
                or not np.all(np.isin(block[:, 5], [0, 1]))
            ):
                raise ValueError("wrong source clock or enable")
            rows.append((m.name, log["mass"], log["kp"], log["trajectory"], block))
    rows.sort(key=lambda r: r[0])
    if len(rows) != 60 or len({x[0] for x in rows}) != 60:
        raise ValueError("wrong archive log inventory")
    return rows


def parameters(raw):
    out = []
    for i in range(1, 7):
        p = json.loads(raw[f"m{i}.json"])
        if p.pop("model") != f"m{i}" or p.pop("actuator") != "erob80_100" or "R" in p:
            raise ValueError("wrong source parameter domain")
        if not all(type(v) in (float, int) and math.isfinite(v) and v >= 0 for v in p.values()):
            raise ValueError("wrong source parameter values")
        out.append(p)
    return out


def friction_budget(p, m, tm, te, v, signed_viscous=False, literal_quadratic=False):
    import numpy as np

    f = p["friction_base"]
    if m in (2, 4, 5, 6):
        s = np.exp(-((np.abs(v) / p["dtheta_stribeck"]) ** p["alpha"]))
        f = f + s * p["friction_stribeck"]
    if m in (3, 4):
        f = f + p["load_friction_base"] * np.abs(tm - te)
        if m == 4:
            f = f + s * p["load_friction_stribeck"] * np.abs(tm - te)
    if m in (5, 6):
        f = f + np.abs(p["load_friction_motor"] * tm - p["load_friction_external"] * te)
        f = f + s * np.abs(
            p["load_friction_motor_stribeck"] * tm - p["load_friction_external_stribeck"] * te
        )
    if m == 6:
        q = p["load_friction_external_quad"] * te**2 * (np.abs(tm) > np.abs(te)) + p[
            "load_friction_motor_quad"
        ] * tm**2 * (np.abs(tm) < np.abs(te))
        if not literal_quadratic:
            q = q * (np.sign(tm) != np.sign(te))
        f = f + s * q
    return f + p["friction_viscous"] * (v if signed_viscous else np.abs(v))


def compile_kinematics():
    d = sha(TEXT.encode())
    a = dict(page=1, start=0, end=len(TEXT), sha256=d)
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=d,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=d)],
        )
    )
    eq = (
        ("acc", "(tm+te+tf)/j", "1/s**2"),
        ("vn", "v+acc*dt", "1/s"),
        ("qp", "q+v*dt+0.5*acc*dt**2", "1"),
        ("qc", "q+vn*dt+0.5*acc*dt**2", "1"),
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="bam-pendulum-alg1-epochs",
            period_s=DT,
            source_sha256=d,
            assumptions=[
                "Angular units rad dimensionless.",
                "A*V*s represents Nm. Friction selected externally by bounded stop formula.",
            ],
            inputs=dict(tm="A*V*s", te="A*V*s", tf="A*V*s", j="A*V*s**3", q="1", v="1/s"),
            parameters=dict(dt=dict(unit="s", value=DT)),
            states={},
            equations=[dict(name=n, expr=e, unit=u, anchor=a) for n, e, u in eq],
            outputs=dict(acc="acc", vn="vn", qp="qp", qc="qc"),
            updates={},
        ),
        source,
    )


def rollout(rows, p, m, mode, compiler=None):
    import numpy as np

    d = np.stack([r[4] for r in rows])
    mass = np.asarray([r[1] for r in rows])
    kp = np.asarray([r[2] for r in rows])
    q = d[:, 0, 0].copy()
    v = d[:, 0, 1].copy()
    J = (mass + 1.3 / 3) * 0.5**2 + p["armature"]
    g = -(mass + 1.3 / 2) * 9.80665 * 0.5
    aerr = np.zeros(len(rows))
    sum_v = np.zeros(len(rows))
    saturated = 0
    neg_budget = 0
    q_gate_diff = 0.0
    positive_work = 0
    passivity = 0.0
    maxv = 0.0
    compiler_max = 0.0
    epoch_diff = 0.0
    for k in range(6001):
        aerr += np.abs(q - d[:, k, 0])
        sum_v += np.abs(v - d[:, k, 1])
        if k == 6000:
            break
        if mode == "measured_current":
            u = d[:, k, 3]
        elif mode == "demand_not_current":
            u = d[:, k, 4]
        else:
            u = np.clip(kp * (d[:, k, 2] - q) - 2 * np.sqrt(kp) * v, -12, 12)
        kt = p["kt"]
        tm = kt * u * d[:, k, 5]
        lo = -kt * 48 / R_DEFAULT - kt**2 * v / R_DEFAULT
        hi = kt * 48 / R_DEFAULT - kt**2 * v / R_DEFAULT
        saturated += int(np.count_nonzero((tm < lo) | (tm > hi)))
        tm = np.clip(tm, lo, hi)
        te = g * np.sin(q)
        f = friction_budget(p, m, tm, te, v)
        literal = friction_budget(p, m, tm, te, v, signed_viscous=True)
        neg_budget += int(np.count_nonzero(literal < 0))
        if m == 6:
            q_gate_diff = max(
                q_gate_diff,
                float(np.max(np.abs(f - friction_budget(p, m, tm, te, v, literal_quadratic=True)))),
            )
        stop = J * v / DT + tm + te
        tf = -np.sign(stop) * np.minimum(abs(stop), f)
        accel = (tm + te + tf) / J
        free = v + (tm + te) * DT / J
        nv = v + accel * DT
        passivity = max(passivity, float(np.max(np.abs(nv) - np.abs(free))))
        positive_work += int(np.count_nonzero(tf * v > 0))
        maxv = max(maxv, float(np.max(np.abs(nv))))
        qp = q + v * DT + 0.5 * accel * DT**2
        qc = q + nv * DT + 0.5 * accel * DT**2
        if compiler is not None and k % 6 == 0:
            j = k // 6 % len(rows)
            out = compiler.step(
                {
                    n: float(a[j])
                    for n, a in (("tm", tm), ("te", te), ("tf", tf), ("j", J), ("q", q), ("v", v))
                },
                compiler.initial_state,
            )["outputs"]
            compiler_max = max(
                compiler_max,
                abs(out["acc"] - accel[j]),
                abs(out["vn"] - nv[j]),
                abs(out["qp"] - qp[j]),
                abs(out["qc"] - qc[j]),
            )
            epoch_diff = max(epoch_diff, abs(qp[j] - qc[j]))
        q = qp if mode == "paper_old_velocity" else qc
        v = nv
    if maxv >= 100:
        raise ValueError("source velocity clip unexpectedly active")
    by_kp = {str(j): float(np.mean(aerr[kp == j]) / 6001) for j in (10, 25, 50, 100)}
    return dict(
        mode=mode,
        model=f"m{m}",
        conditions=len(rows),
        ticks=6000 * len(rows),
        mae_rad=float(np.mean(aerr) / 6001),
        speed_mae_rad_s=float(np.mean(sum_v) / 6001),
        by_kp_mae_rad=by_kp,
        voltage_limit_ticks=saturated,
        signed_viscous_negative_budget_ticks=neg_budget,
        quadratic_gate_max_Nm=q_gate_diff,
        instantaneous_positive_friction_power_ticks=positive_work,
        discrete_free_speed_excess_rad_s=passivity,
        max_speed_rad_s=maxv,
        compiler_max_abs=compiler_max,
        epoch_position_max_rad=epoch_diff,
        compiler_probes=1000 if compiler is not None else 0,
        trace_mae_rad=(aerr / 6001).tolist(),
    )


def run(root):
    raw = source_bytes(root)
    rows = parse_logs(raw["erob80_100.tgz"])
    ps = parameters(raw)
    model = compile_kinematics()
    out = []
    for n, p in enumerate(ps, 1):
        out.append(rollout(rows, p, n, "code_closed_goal", model if n == 6 else None))
    for mode in ("paper_old_velocity", "measured_current", "demand_not_current"):
        out.append(rollout(rows, ps[5], 6, mode))
    import numpy as np

    d = np.stack([r[4] for r in rows])
    base = np.asarray(out[0]["trace_mae_rad"])
    best = np.asarray(out[5]["trace_mae_rad"])
    return dict(
        doi=DOI,
        source=SOURCE,
        repository=REPO,
        commit=COMMIT,
        license_commit=LICENSE_COMMIT,
        data_folder=DATASET_URL,
        data_file=DATASET_FILE,
        asset_sha256={n: v[1] for n, v in PINS.items()},
        git_blobs={n: v[2] for n, v in PINS.items() if v[2]},
        actual_logs=len(rows),
        samples=len(rows) * 6001,
        period_s=DT,
        mass_counts={str(x): sum(r[1] == x for r in rows) for x in sorted({r[1] for r in rows})},
        kp_counts={str(x): sum(r[2] == x for r in rows) for x in (10, 25, 50, 100)},
        disabled_samples=int(np.sum(d[:, :, 5] == 0)),
        measured_current_max_A=float(np.max(abs(d[:, :, 3]))),
        current_vs_demand_max_difference=float(np.max(abs(d[:, :, 3] - d[:, :, 4]))),
        fitted_R_absent=True,
        code_default_R_ohm=R_DEFAULT,
        original_split_recovered=False,
        compiler_sha=document_hash(model.description),
        results=out,
        m6_vs_m1=dict(
            mean_mae_ratio=float(out[0]["mae_rad"] / out[5]["mae_rad"]),
            improves=int(np.count_nonzero(best < base)),
            worsens=int(np.count_nonzero(best > base)),
            unchanged=int(np.count_nonzero(best == base)),
            m5_better_than_m6=int(np.count_nonzero(np.asarray(out[4]["trace_mae_rad"]) < best)),
        ),
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_root", type=Path)
    a = p.parse_args()
    print(json.dumps(run(a.source_root.resolve()), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
