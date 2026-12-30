"""Li/Song source-defined free-shaft load sequence; conditional PI implementation."""

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

import numpy as np

from benchmarks import frontier_li_fcs_mpc as li
from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.paper_source import ingest_source
from oeal.transforms import park

DOI = "10.3390/en19235672"
PDF = "0ee9c88bd9ef2b4b2662b7fd297698ebc4d03279e378cf4079e6873d7a8478f8"
TEXT = "be361c04432c238723907d61c8c3aa79bf61e508d384ecd4efcdf73c7563f716"
Kp, Ki, H, N = 0.17756, 8.8782, 5e-6, 60000
TABLE4 = {
    ("combinedhigh", "conventional"): [0.886, 1.305, 1.577, 7.715, 12.210],
    ("combinedhigh", "CSMDO"): [0.552, 0.556, 0.783, 2.893, 11.995],
    ("combinedhigh", "ACSMDO"): [0.544, 0.544, 0.770, 2.844, 11.983],
    ("Llow", "conventional"): [3.910, 3.391, 5.175, 4.099, 10.223],
    ("Llow", "ACSMDO"): [2.129, 2.217, 3.074, 8.885, 10.845],
}
TABLE5 = {
    "conventional": [-0.041, -1.144, 4.755, 3.464, 31.37],
    "CSMDO": [0.072, 0.003, 3.283, 3.191, 29.43],
    "ACSMDO": [-0.038, -0.020, 3.125, 3.199, 30.0],
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def source(path):
    with path.open("rb") as f:
        raw = f.read(3149912)
    if len(raw) != 3149911 or sha(raw) != PDF:
        raise ValueError("wrong source PDF identity")
    txt = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", "-", "-"],
        input=raw,
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    if len(txt) != 63536 or sha(txt) != TEXT:
        raise ValueError("source extraction edition differs")
    manifest = ingest_source(path, citation=DOI)
    if manifest["source_sha256"] != PDF or len(manifest["pages"]) != 21:
        raise ValueError("strict source identity mismatch")
    return {
        "strict_ingest": manifest["extractor"],
        "pdf_sha256": PDF,
        "pdf_bytes": len(raw),
        "extraction_sha256": TEXT,
        "extraction_bytes": len(txt),
        "pages": 21,
        "license": "CC BY",
        "doi": DOI,
    }


def pi(e, z):
    raw = Kp * e + z
    q = max(-30.0, min(30.0, raw))
    active = abs(raw) <= 30 or (raw > 30 and e < 0) or (raw < -30 and e > 0)
    return q, z + Ki * li.Ts * e if active else z, active


def advance(x, v, load, motor, steps):
    def f(s):
        return state_derivative(s, PMSMInput(*park(*v, li.p * s.mechanical_angle_rad), load), motor)

    def shift(s, d, h):
        return PMSMState(
            s.id_a + h * d.id_a,
            s.iq_a + h * d.iq_a,
            s.mechanical_speed_rad_s + h * d.mechanical_speed_rad_s,
            s.mechanical_angle_rad + h * d.mechanical_angle_rad,
        )

    for _ in range(steps):
        x = shift(x, f(shift(x, f(x), H / 2)), H)
    return x


def independent(x, v, load, m, steps):
    r, inductance, flux, j, b = m
    th = x.mechanical_angle_rad
    cur = complex(x.id_a, x.iq_a) * complex(math.cos(li.p * th), math.sin(li.p * th))
    st = np.array([cur.real, cur.imag, x.mechanical_speed_rad_s, th])

    def f(y):
        c = complex(y[0], y[1])
        em = complex(math.cos(li.p * y[3]), math.sin(li.p * y[3]))
        dc = (complex(*v) - r * c - 1j * li.p * y[2] * flux * em) / inductance
        torque = 1.5 * li.p * flux * (c * em.conjugate()).imag
        return np.array([dc.real, dc.imag, (torque - b * y[2] - load) / j, y[2]])

    h = H / 4
    for _ in range(steps * 4):
        a = f(st)
        b1 = f(st + h * a / 2)
        c = f(st + h * b1 / 2)
        d = f(st + h * c)
        st += h * (a + 2 * b1 + 2 * c + d) / 6
    dq = complex(st[0], st[1]) * complex(math.cos(li.p * st[3]), -math.sin(li.p * st[3]))
    return PMSMState(dq.real, dq.imag, st[2], st[3])


def metrics(rows, stride, transitions):
    s = rows[::stride]
    dt = 10e-6 * stride
    z = s[round(0.2 / dt) :]
    steady = s[round(1.02 / dt) :]
    phase = s[round(1.0 / dt) :]
    err = z[:, 1:3] - np.column_stack((np.zeros(len(z)), z[:, 3]))
    rmse = np.sqrt(np.mean(err * err, axis=0))
    es = steady[:, 1:3] - np.column_stack((np.zeros(len(steady)), steady[:, 3]))
    speed = s[round(0.4 / dt) : round(0.6 / dt), 4]
    outside = np.where(np.abs(speed - 1500) > 15)[0]
    first = int(outside[-1] + 1) if len(outside) else 0
    settle = first * dt * 1000 if len(speed) - first >= round(0.02 / dt) else None
    theta = phase[:, 5]
    ia = phase[:, 1] * np.cos(theta) - phase[:, 2] * np.sin(theta)
    start = math.ceil(theta[0] / (2 * math.pi))
    end = math.floor(theta[-1] / (2 * math.pi))
    cycles = end - start
    thd = None
    if cycles >= 1 and np.all(np.diff(theta) > 0):
        current = np.interp((start + np.arange(cycles * 512) / 512) * 2 * math.pi, theta, ia)
        spec = np.abs(np.fft.rfft(current))
        thd = float(np.linalg.norm(spec[np.arange(2, 51) * cycles]) / spec[cycles] * 100)
    return dict(
        rmse_A=[*rmse, float(np.linalg.norm(rmse))],
        mean_A=es.mean(axis=0).tolist(),
        ripple_A=np.ptp(steady[:, 1:3], axis=0).tolist(),
        settling_ms=settle,
        thd_2_to_50_percent=thd,
        complete_revolutions=cycles,
        switching_kHz=transitions / (6 * 0.2 * 1000),
    )


def run_case(name, mode, delay, steps=N):
    if mode not in ("conventional", "CSMDO", "ACSMDO") or delay not in (20, 30):
        raise ValueError("unsupported mode or delay epoch")
    if not 1 <= steps <= N or name not in {v[0] for v in li.mp}:
        raise ValueError("unsupported case or tick count")
    mult = next(v[1:] for v in li.mp if v[0] == name)
    m = tuple(a * b for a, b in zip((li.R, li.L, li.psi, li.J, li.B), mult, strict=True))
    motor = MotorParameters(m[0], m[1], m[1], m[2], li.p, m[3], m[4])
    x = PMSMState()
    z = 0.0
    ihat = np.zeros(2)
    wh = 0.0
    fh = np.zeros(3)
    prev = older = 0
    rows = np.zeros((steps * 2, 6))
    max_ref = np.zeros(4)
    max_cost = 0.0
    max_current = 0.0
    frozen = 0
    changes = 0
    active_idx = 0
    predictions = []
    prediction_err = []
    for k in range(steps):
        load = 5 if k < 20000 else 15 if k < 40000 else 10
        w = li.p * x.mechanical_speed_rad_s
        th = li.p * x.mechanical_angle_rad
        current = np.array([x.id_a, x.iq_a])
        speed = x.mechanical_speed_rad_s * 60 / (2 * math.pi)
        q, z, active = pi(1500 - speed, z)
        frozen += not active
        first, second = (prev, prev) if delay == 20 else (older, prev)
        vdq = park(*li.vectors[first], th)
        if mode == "conventional":
            i1 = current + li.Ts * li.f_nom(current, w, vdq)
            w1 = w
            f1 = np.zeros(3)
        else:
            gs, gw, ad = (li.acg, li.awg, True) if mode == "ACSMDO" else (li.fg, li.fwg, False)
            s = ihat - current
            sw = wh - w
            vs = np.array(
                [li.a * ss + li.injection(ss, gs, ad) for ss in s] + [li.injection(sw, gw, ad)]
            )
            i1 = ihat + li.Ts * (li.f_nom(current, w, vdq) - li.a * s + fh[:2] + vs[:2])
            w1 = wh + li.Ts * (li.K * current[1] + fh[2] + vs[2])
            f1 = fh + li.Ts * np.array([gs[0], gs[0], gw[0]]) * vs
        t2 = th + li.Ts * w
        vv = np.array([park(*v, t2) for v in li.vectors])
        preds = i1 + li.Ts * (np.array([li.f_nom(i1, w1, v) for v in vv]) + f1[:2])
        costs = np.sum(np.abs(preds - [0.0, q]), axis=1)
        sel = int(np.argmin(costs))
        ct, st = math.cos(t2), math.sin(t2)
        rc = []
        for va, vb in li.ref_vectors:
            vd, vq = ct * va + st * vb, -st * va + ct * vb
            d = (
                (1 - li.R * li.Ts / li.L) * i1[0]
                + li.Ts / li.L * vd
                + li.Ts * w1 * i1[1]
                + li.Ts * f1[0]
            )
            qq = (
                (1 - li.R * li.Ts / li.L) * i1[1]
                + li.Ts / li.L * vq
                - li.Ts * w1 * i1[0]
                - li.Ts * w1 * li.psi / li.L
                + li.Ts * f1[1]
            )
            rc.append(abs(d) + abs(qq - q))
        max_cost = max(max_cost, float(np.max(np.abs(costs - rc))))
        if costs[sel] > min(rc) + 1e-9:
            raise ValueError("independent candidate cost mismatch")
        if k >= 10000:
            prediction_err.append(np.square(current - predictions[k - 2]))
        predictions.append(preds[sel].copy())
        ihat, wh, fh = i1, w1, f1
        for j, idx in enumerate((first, second)):
            rows[2 * k + j] = [
                (2 * k + j) * 10e-6,
                x.id_a,
                x.iq_a,
                q,
                x.mechanical_speed_rad_s * 60 / (2 * math.pi),
                li.p * x.mechanical_angle_rad,
            ]
            if k >= 50000:
                changes += sum(
                    a != b for a, b in zip(li.gates[idx], li.gates[active_idx], strict=True)
                )
            active_idx = idx
            old = x
            x = advance(x, li.vectors[idx], load, motor, 2)
            if k % 200 == 0:
                ref = independent(old, li.ref_vectors[idx], load, m, 2)
                max_ref = np.maximum(max_ref, np.abs(x.as_array() - ref.as_array()))
            max_current = max(max_current, math.hypot(x.id_a, x.iq_a))
        older, prev = prev, sel
        if not np.all(np.isfinite(x.as_array())):
            raise ValueError("nonfinite trajectory")
    out = dict(
        case=name,
        mode=mode,
        implemented_delay_us=delay,
        ticks=steps,
        plant_midpoints=steps * 4,
        pi_frozen_ticks=frozen,
        max_current_A=max_current,
        local_independent_max_abs=max_ref.tolist(),
        max_cost_delta_A=max_cost,
    )
    if steps == N:
        out.update(
            record_10us=metrics(rows, 1, changes),
            control_20us=metrics(rows, 2, changes),
            prediction_rmse_A=np.sqrt(np.mean(prediction_err, axis=0)).tolist(),
            source_table4=TABLE4.get((name, mode)) if delay == 20 else None,
            source_table5=TABLE5.get(mode) if name == "combinedhigh" and delay == 20 else None,
            source_fig8_joint_A=1.757
            if name == "combinedhigh" and mode == "ACSMDO" and delay == 30
            else None,
        )
        out["sparse_trace"] = rows[::1000].tolist()
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    output_paths(args.output)
    identity = source(args.pdf)
    specs = [
        ("combinedhigh", "conventional", 20),
        ("combinedhigh", "CSMDO", 20),
        ("combinedhigh", "ACSMDO", 20),
        ("combinedhigh", "ACSMDO", 30),
        ("Llow", "conventional", 20),
        ("Llow", "ACSMDO", 20),
        ("nominal", "ACSMDO", 20),
    ]
    result = {
        "source": identity,
        "scope": (
            "Source free-shaft 1.2s ideal simulation conditions; explicit old-integrator PI, "
            "first-index ties; no hardware or author trajectory acceptance"
        ),
        "source_clock_us": {"plant": 5, "control": 20, "record": 10},
        "pi": {"Kp_A_per_rpm": Kp, "Ki_A_per_rpm_s": Ki, "limit_A": 30},
        "metrics_scope": (
            "Half-open windows; held PI reference; sampled settling with final 20ms "
            "in-band; complete electrical revolutions, angle interpolation 512/rev; 2–50 THD"
        ),
        "result_branches": [run_case(*s) for s in specs],
        "full_acceptance": False,
    }
    raw = (
        json.dumps(result, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode()
    receipt = (
        json.dumps(
            {
                "doi": DOI,
                "source_sha256": PDF,
                "entry_sha256": sha(Path(__file__).read_bytes()),
                "result_sha256": sha(raw),
                "prior_observer_sha256": sha(Path(li.__file__).read_bytes()),
            },
            sort_keys=True,
        )
        + "\n"
    ).encode()
    publish(args.output, raw, receipt)


if __name__ == "__main__":
    main()
