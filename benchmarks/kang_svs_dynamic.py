"""Source-specified Kang/Choi dynamic ideal SVS witness; no author code executed."""

import argparse
import functools
import json
import math
import subprocess
from dataclasses import replace
from pathlib import Path

import numpy as np

from benchmarks import frontier_kang_svs as svs
from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.paper_source import ingest_source

M = svs.MODELS[0]
DT = svs.TS
MP = MotorParameters(M.rs, M.ld, M.lq, M.flux, 2, 0.00042, 0.0001)
SCENARIOS = {
    "speed": (0.20, 0.02, 300.0, 500.0, 1.5, 1.5),
    "load": (0.20, 0.02, 500.0, 500.0, 1.5, 4.0),
    "fixed_torque": (0.12, 0.02, 500.0, 500.0, 1.5, 4.0),
    "sag": (0.25, 0.05, 375.0, 375.0, 4.5, 4.5),
}
# Published Table9/10 metric ordering follows metric_names below.
SOURCE = {
    "speed": [
        [63.5, 24.0, 11.8, 0.0, 5.92],
        [62.2, 23.02, 11.3, 3.11, 5.92],
        [62.1, 22.99, 11.3, 2.94, 5.93],
    ],
    "load": [[56.02, 114.9, 159.5, 5.58], [40.53, 70.5, 0.0, 5.64], [40.52, 70.5, 0.0, 5.88]],
    "fixed_torque": [
        [18.82, 41.0, 49.2, 0.385, 5.33],
        [1.60, 2.5, 1.1, 0.162, 5.61],
        [1.59, 2.5, 1.1, 0.162, 5.73],
    ],
    "sag": [
        [10.565, 4.796, 56.0, 5.73],
        ["<0.001", "<0.001", 0.0, 5.69],
        [0.003, "<0.001", 0.0, 5.73],
    ],
}
NAMES = {
    "speed": ["settling_ms", "overshoot_e_rad_s", "saturation_ms", "projection_percent", "peak_A"],
    "load": ["max_dev_e_rad_s", "recovery_ms", "saturation_ms", "peak_A"],
    "fixed_torque": ["rise_ms", "settling_ms", "saturation_ms", "torque_rms_Nm", "peak_A"],
    "sag": ["max_dev_e_rad_s", "rms_e_rad_s", "saturation_ms", "peak_A"],
}
MODELS = ("conventional", "speed", "SVS")


@functools.lru_cache(maxsize=20000)
def envelope(m, ww, vv):
    w, v = ww / 10, vv / 100
    d = np.linspace(-m.im, 0, 601)
    s = svs.sal(m, d)
    a = m.rs**2 + (w * m.lq) ** 2
    b = 2 * m.rs * w * s
    c = m.rs**2 * d * d + w * w * (m.flux + m.ld * d) ** 2 - v * v
    disc = b * b - 4 * a * c
    sq = np.sqrt(np.maximum(0, disc))
    upper = np.minimum(np.sqrt(np.maximum(0, m.im * m.im - d * d)), (-b + sq) / (2 * a))
    good = (disc >= 0) & (upper >= np.maximum(0, (-b - sq) / (2 * a)))
    return float(np.max(svs.KT * s[good] * upper[good])) if np.any(good) else 0.0


def tmax(m, w, v):
    # Positive magnitudes: MATLAB round halves away from zero.
    return envelope(m, math.floor(max(w, 0) * 10 + 0.5), math.floor(v * 100 + 0.5))


def reference(method, t, w, v, m=M):
    maximum = tmax(m, w, v)
    issued = min(max(t, 0), 0.995 * maximum)
    for fallback in (None, 0.99, 0.98, 0.95, 0.90):
        if fallback is not None:
            issued = fallback * maximum
        if method != "conventional":
            d, q, _, _ = svs.candidate(m, issued, w, v, method == "speed", svs.endpoints(m))
            if fallback is None and (
                -m.im - 1e-9 <= d <= 1e-9
                and -1e-9 <= q <= m.im + 1e-9
                and d * d + q * q <= m.im * m.im + 1e-8
                and math.hypot(*svs.voltage(m, d, q, w)) <= v + 1e-6
            ):
                return d, q, issued, False
        ds, qs = svs.feasible_grid(m, issued, w, v, 601)
        if len(ds):
            idx = int(np.argmin(ds * ds + qs * qs if method == "conventional" else abs(ds - d)))
            return float(ds[idx]), float(qs[idx]), issued, method != "conventional"
    raise ValueError("no source feasible reference")


def rounded(x, vd, vq, load):
    w, q, d = x
    return np.array(
        [
            2757 * q - 0.2381 * w - 600 * d * q - 4762 * load,
            -10.89 * q - 1.911 * w - 0.5842 * w * d + 9.901 * vq,
            -18.64 * d + 1.712 * w * q + 16.95 * vd,
        ]
    )


def native(x, vd, vq, load):
    w, q, d = x
    out = state_derivative(PMSMState(d, q, w / 2, 0), PMSMInput(vd, vq, load), MP)
    return np.array([2 * out.mechanical_speed_rad_s, out.iq_a, out.id_a])


def rk(x, f, vd, vq, load):
    a = f(x, vd, vq, load)
    b = f(x + DT * a / 2, vd, vq, load)
    c = f(x + DT * b / 2, vd, vq, load)
    d = f(x + DT * c, vd, vq, load)
    return x + DT * (a + 2 * b + 2 * c + d) / 6


def hold(signal, target, tol, n):
    for i in range(len(signal) - n + 1):
        if np.all(np.abs(signal[i : i + n] - target) <= tol):
            return i * DT * 1000
    return None


def crossing(signal, level):
    indices = np.where(signal >= level)[0]
    if len(indices) == 0:
        return None
    k = indices[0]
    return (
        0.0
        if k == 0
        else (k - 1 + (level - signal[k - 1]) / (signal[k] - signal[k - 1])) * DT * 1000
    )


def summarize(scenario, rows, k0):
    after = rows[k0:]
    peak = float(np.max(after[:, 4]))
    sat = float(np.sum(after[:, 3]) * DT * 1e3)
    if scenario == "speed":
        return [
            hold(after[:, 0], 500, 4, 200),
            float(max(0, np.max(after[:, 0] - 500))),
            sat,
            float(np.mean(after[:, 5]) * 100),
            peak,
        ]
    if scenario == "load":
        return [float(np.max(abs(after[:, 0] - 500))), hold(after[:, 0], 500, 2, 200), sat, peak]
    if scenario == "fixed_torque":
        initial = float(np.mean(rows[:k0, 1]))
        final = float(np.mean(rows[-201:, 1]))
        t10 = crossing(after[:, 1], initial + 0.1 * (final - initial))
        t90 = crossing(after[:, 1], initial + 0.9 * (final - initial))
        return [
            t90 - t10 if t90 is not None and t10 is not None else None,
            hold(after[:, 1], 4, 0.05, 100),
            sat,
            float(np.sqrt(np.mean(after[:, 2] ** 2))),
            peak,
        ]
    part = rows[k0:1700]
    err = part[:, 0] - 375
    return [
        float(np.max(abs(err))),
        float(np.sqrt(np.mean(err**2))),
        float(np.sum(part[:, 3]) * DT * 1e3),
        float(np.max(part[:, 4])),
    ]


def run(scenario, method, plant, vm_scale=1.0, limit=None, lq_scale=1.0):
    if scenario not in SCENARIOS or method not in MODELS or plant not in ("rounded", "native"):
        raise ValueError("unsupported source case")
    if vm_scale <= 0 or lq_scale <= 0:
        raise ValueError("invalid controller estimate")
    estimate = replace(M, lq=M.lq * lq_scale)
    duration, step, w0, w1, tl0, tl1 = SCENARIOS[scenario]
    k0 = round(step / DT)
    count = round(duration / DT) + 1
    if limit:
        count = min(count, limit)
    f = rounded if plant == "rounded" else native
    kp = (240 - 0.2381) / 4762
    ki = 10000 / 4762
    kaw = ki / kp
    init = tl0 + 0.2381 * w0 / 4762
    d, q, _, _ = reference(method, init, w0, M.vm * vm_scale, estimate)
    x = np.array([w0, q, d])
    zi = init
    zd = zq = 0.0
    rows = np.zeros((count, 6))
    maxerr = np.zeros(3)
    max_u = 0.0
    ref_violation = 0
    peak_ref = 0.0
    for k in range(count):
        wr, load = (w0, tl0) if k < k0 else (w1, tl1)
        vm = M.vm * 0.88 if scenario == "sag" and 500 <= k < 1700 else M.vm
        ve = vm * vm_scale
        w, q, d = x
        if scenario == "fixed_torque":
            tc = load
            x[0] = w = wr
        else:
            e = wr - w
            raw = kp * e + zi
            tc = min(max(raw, 0), 0.98 * tmax(estimate, w, ve))
            zi += DT * (ki * e + kaw * (tc - raw))
        dr, qr, issued, project = reference(method, tc, w, ve, estimate)
        max_u = max(max_u, math.hypot(*svs.voltage(M, dr, qr, w)) / vm)
        peak_ref = max(peak_ref, math.hypot(dr, qr))
        ref_violation += math.hypot(*svs.voltage(M, dr, qr, w)) > vm + 1e-6
        ed, eq = dr - d, qr - q
        ff = svs.voltage(estimate, d, q, w)
        ud = ff[0] + M.ld * 1500 * ed + zd
        uq = ff[1] + M.lq * 1500 * eq + zq
        scale = min(1.0, vm / max(math.hypot(ud, uq), 1e-12))
        vd, vq = ud * scale, uq * scale
        zd += DT * (M.rs * 1500 * ed + 20 * (vd - ud))
        zq += DT * (M.rs * 1500 * eq + 20 * (vq - uq))
        old = x.copy()
        x = rk(x, f, vd, vq, load)
        # Independent alternate derivative at exactly same issued voltage and old state.
        alt = rk(old, native if plant == "rounded" else rounded, vd, vq, load)
        maxerr = np.maximum(maxerr, np.abs(x - alt))
        if scenario == "fixed_torque":
            x[0] = wr
        torque = svs.KT * svs.sal(M, x[2]) * x[1]
        rows[k] = [x[0], torque, issued - torque, scale < 0.999999, math.hypot(x[1], x[2]), project]
    out = dict(
        scenario=scenario,
        method=method,
        plant=plant,
        voltage_estimate_scale=vm_scale,
        lq_estimate_scale=lq_scale,
        source_labelled_updates=count,
        local_rounded_native_max_abs=maxerr.tolist(),
        max_ref_true_voltage_ratio=max_u,
        reference_voltage_violation_ticks=ref_violation,
        peak_ref_A=peak_ref,
    )
    if limit is None:
        out.update(
            metrics=summarize(scenario, rows, k0),
            source_metrics=SOURCE[scenario][MODELS.index(method)]
            if vm_scale == 1 and lq_scale == 1
            else None,
            metric_names=NAMES[scenario],
            sparse_derived=rows[::50].tolist(),
        )
    return out


def source_intake(root):
    path = root / "source.pdf"
    try:
        ingest_source(path, citation=svs.DOI)
    except ValueError as e:
        if str(e) != "empty or invalid page text; no OCR or guess fallback":
            raise
    else:
        raise ValueError("strict rejection no longer matches reviewed source")
    raw = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", "-", "-"],
        input=path.read_bytes(),
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    if svs.sha(raw) != "d02deb437c89f6809d0febdf3e8ae4e67b9b46ee8f99bc06e011efd798378841":
        raise ValueError("source extraction differs")
    pages = raw.decode().split("\f")
    glyphs = [
        (i + 1, k, ord(c))
        for i, p in enumerate(pages)
        for k, c in enumerate(p)
        if ord(c) < 32 and ord(c) not in (9, 10, 13)
    ]
    return dict(
        status="rejected",
        raw_sha256=svs.sha(raw),
        raw_bytes=len(raw),
        control_glyphs=glyphs,
        reason="empty or invalid page text; no OCR or guess fallback",
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    output_paths(a.output)
    scripts = svs.source(a.source_root)
    intake = source_intake(a.source_root)
    branches = [run(s, m, p) for s in SCENARIOS for m in MODELS for p in ("rounded", "native")] + [
        run("sag", "SVS", "native", 1.05),
        run("sag", "SVS", "native", lq_scale=0.9),
    ]
    r = dict(
        doi=svs.DOI,
        pdf=svs.PDF,
        archive=svs.ZIP,
        scripts=scripts,
        source_pages=29,
        strict_source_intake=intake,
        scope=(
            "Ideal source conditions, rounded Eq48 source script versus physical native; "
            "no author code executed; noise CSV absent"
        ),
        clock_s=DT,
        source_epoch=(
            "Post-RK4 state labelled with pre-step time; source inclusive endpoint update retained"
        ),
        branches=branches,
        full_acceptance=False,
    )
    raw = (json.dumps(r, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    receipt = (
        json.dumps(
            dict(
                doi=svs.DOI,
                entry_sha256=svs.sha(Path(__file__).read_bytes()),
                prior_sha256=svs.sha(Path(svs.__file__).read_bytes()),
                result_sha256=svs.sha(raw),
                source_pdf=svs.PDF,
                source_zip=svs.ZIP,
            ),
            sort_keys=True,
        )
        + "\n"
    ).encode()
    publish(a.output, raw, receipt)


if __name__ == "__main__":
    main()
