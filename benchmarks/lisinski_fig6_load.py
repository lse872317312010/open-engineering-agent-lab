"""Lisiński Fig6 source-conditioned cascade load rejection; no author observer claim."""

import argparse
import json
import math
import subprocess
from pathlib import Path

import numpy as np

from benchmarks import frontier_lisinski_mppc as li
from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.current_control import radial_limit
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.paper_source import ingest_source

RGB_SHA = "2ec6a3e14760dc031e3587e19bb8429e327b7114ba5076ad650b12e5884c4635"
RAW_SHA = "f3a7994e14f52d9cf1f72b663cb0c3f0c28cb7b05c303b54477ad1a95d4ccf08"
N = 10000
BOXES = {
    "hybrid_CCS": (101, 973, 54, 575),
    "full_CCS": (1007, 1878, 54, 575),
    "full_FGM": (101, 973, 658, 1180),
    "hybrid_FGM": (1007, 1878, 658, 1180),
}


def source(root):
    pdf = root / "article.pdf"
    li.source_identity(pdf)
    try:
        ingest_source(pdf, citation=li.DOI)
    except ValueError as e:
        if str(e) != "empty or invalid page text; no OCR or guess fallback":
            raise
    else:
        raise ValueError("strict source rejection changed")
    raw = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", "-", "-"],
        input=pdf.read_bytes(),
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    if len(raw) != 49218 or li.sha(raw) != RAW_SHA:
        raise ValueError("source extraction changed")
    glyphs = [
        (i + 1, k, ord(c))
        for i, p in enumerate(raw.decode().split("\f"))
        for k, c in enumerate(p)
        if ord(c) < 32 and ord(c) not in (9, 10, 13)
    ]
    return dict(
        pdf_sha256=li.PDF_SHA,
        pages=17,
        strict_status="rejected",
        raw_text_sha256=RAW_SHA,
        control_glyphs=glyphs,
        source_rgb_sha256=RGB_SHA,
        display=display(root / "fig6.rgb"),
    )


def display(path):
    with path.open("rb") as f:
        raw = f.read(1888 * 1282 * 3 + 1)
    if len(raw) != 1888 * 1282 * 3 or li.sha(raw) != RGB_SHA:
        raise ValueError("exact Fig6 RGB identity differs")
    im = np.frombuffer(raw, dtype=np.uint8).reshape(1282, 1888, 3)
    out = {}
    for name, (x0, x1, y0, y1) in BOXES.items():
        ar = im[y0 : y1 + 1, x0 : x1 + 1].astype(float)
        red, green, blue = ar.transpose(2, 0, 1)
        branches = []
        for gap in (25, 35, 45):
            mask = (
                ((blue > red + gap) & (green > red + 10))
                | ((red > blue + gap) & (red > green + 15))
                | ((red > blue + gap) & (green > blue + gap))
            )
            vals = []
            for tlo, thi, is_min in ((0.3, 0.46, True), (0.6, 0.72, False)):
                lo, hi = round(tlo * (x1 - x0)), round(thi * (x1 - x0))
                yy, xx = np.where(mask[:, lo:hi])
                i = int(np.argmax(yy) if is_min else np.argmin(yy))
                vals.append(
                    dict(
                        theta_mrad=float(10 - 20 * yy[i] / (y1 - y0)),
                        time_s=float((xx[i] + lo) / (x1 - x0)),
                        pixels=int(len(yy)),
                    )
                )
            branches.append(vals)
        # Conservative aperture (5 px in both axes); aggregate color extrema, not individual Js.
        out[name] = [
            dict(
                theta_mrad_interval=[
                    min(b[k]["theta_mrad"] for b in branches) - 100 / (y1 - y0),
                    max(b[k]["theta_mrad"] for b in branches) + 100 / (y1 - y0),
                ],
                time_s_interval=[
                    min(b[k]["time_s"] for b in branches) - 5 / (x1 - x0),
                    max(b[k]["time_s"] for b in branches) + 5 / (x1 - x0),
                ],
                threshold35=branches[1][k],
            )
            for k in range(2)
        ]
    return out


def limited_pi(e, z, kp, ki, lo, hi, ff=0.0):
    raw = kp * e + z + ff
    clipped = max(lo, min(hi, raw))
    active = lo <= raw <= hi or (raw > hi and e < 0) or (raw < lo and e > 0)
    return clipped, z + li.DT * ki * e if active else z, not active


def derivative(x, v, load, motor):
    return state_derivative(PMSMState(*x), PMSMInput(*v, load), motor).as_array()


def rk(x, f, v, load, h):
    a = f(x, v, load)
    b = f(x + h * a / 2, v, load)
    c = f(x + h * b / 2, v, load)
    d = f(x + h * c, v, load)
    return x + h * (a + 2 * b + 2 * c + d) / 6


def reference_deriv(x, v, load, j):
    d, q, w, theta = x
    vd, vq = v
    we = li.P * w
    return np.array(
        [
            (vd - li.R * d + we * li.L * q) / li.L,
            (vq - li.R * q - we * (li.L * d + li.FLUX)) / li.L,
            (1.5 * li.P * li.FLUX * q - li.B * w - load) / j,
            w,
        ]
    )


def run(j, mode, observer, scale, epoch, steps=N):
    if (
        j not in li.JS
        or mode not in ("full_CCS", "hybrid_CCS")
        or observer not in ("off", "oracle")
        or scale not in (1, 100)
        or epoch not in ("immediate", "held_k1", "held_k2")
        or not 1 <= steps <= N
    ):
        raise ValueError("unsupported conditional branch")
    if mode == "hybrid_CCS" and epoch == "immediate":
        raise ValueError("hybrid compensation requires explicit held epoch")
    motor = MotorParameters(li.R, li.L, li.L, li.FLUX, li.P, j, li.B)
    x = np.zeros(4)
    queue = np.zeros(2)
    zp = zs = 0.0
    zi = np.zeros(2)
    rows = np.zeros((steps, 6))
    max_err = np.zeros(4)
    sat = 0
    pi_frozen = 0
    current_exceed = speed_exceed = 0
    maxcost = 0.0
    bad = False
    kp_position = 150.0 if mode == "full_CCS" else 200.0
    for k in range(steps):
        load = 2.0 if 3000 <= k < 6000 else 0.0
        ff_i = load / li.KT if observer == "oracle" else 0.0
        wr, zp, fr = limited_pi(-x[3], zp, kp_position, 8.3333, -50.0, 50.0)
        qref, zs, fr2 = limited_pi(wr - x[2], zs, 1.18, 8.3333, -5.0, 5.0, ff_i)
        pi_frozen += int(fr) + int(fr2)
        ref = np.array([0.0, qref])
        d, q, w, _ = x
        we = li.P * w
        if mode == "full_CCS":
            e = ref - x[:2]
            ff = np.array([-we * li.L * q, we * (li.L * d + li.FLUX)])
            raw = scale * 0.2386 * e + zi + ff
            issued = np.array(radial_limit(*raw, 100.0))
            clip = np.linalg.norm(raw - issued) > 1e-10
            # Explicit integral freeze only if saturated and error pushes out; not source-disclosed.
            for i in range(2):
                if not clip or e[i] * (raw[i] - issued[i]) <= 0:
                    zi[i] += scale * 82.6772 * li.DT * e[i]
                else:
                    pi_frozen += 1
        else:
            pre = li.euler(x, queue, j, load)
            er = ref - (
                pre[:2] if epoch == "held_k1" else li.euler(pre, queue, j, load, frozen_speed=w)[:2]
            )
            options = li.candidates(er)
            preds = [li.euler(pre, v, j, load, frozen_speed=w)[:2] for v in options]
            costs = [float(np.sum((p - ref) ** 2)) for p in preds]
            idx = int(np.argmin(costs))
            issued = options[idx]
            # Independent same-epoch inverse voltage target; cost scales (Ts/L)^2.
            a, b = pre[:2]
            vt = np.array(
                [
                    li.R * a - we * li.L * b + li.L / li.DT * (ref[0] - a),
                    li.R * b + we * (li.L * a + li.FLUX) + li.L / li.DT * (ref[1] - b),
                ]
            )
            rc = [float(np.sum((v - vt) ** 2) * (li.DT / li.L) ** 2) for v in options]
            maxcost = max(maxcost, max(abs(c - r) for c, r in zip(costs, rc, strict=True)))
            clip = np.linalg.norm(issued) >= 99.999999
        sat += int(clip)
        applied = issued if epoch == "immediate" else queue
        queue = issued
        rows[k] = [x[3], x[2], x[0], x[1], qref, load]
        current_exceed += int(abs(x[1]) > 5)
        speed_exceed += int(abs(x[2]) > 50)
        old = x.copy()
        x = rk(x, lambda n, v, t: derivative(n, v, t, motor), applied, load, li.DT)
        if k % 50 == 0:
            r = old

            def f(n, v, t):
                return reference_deriv(n, v, t, j)

            for _ in range(4):
                r = rk(r, f, applied, load, li.DT / 4)
            max_err = np.maximum(max_err, np.abs(x - r))
        if not np.all(np.isfinite(x)) or math.hypot(*x[:2]) > 15 or abs(x[2]) > 100:
            bad = True
            rows = rows[: k + 1]
            break
    out = dict(
        J=j,
        mode=mode,
        observer=observer,
        current_gain_scale=scale,
        epoch=epoch,
        completed=not bad,
        ticks=len(rows),
        max_independent_local_abs=max_err.tolist(),
        candidate_cost_max_delta_A2=maxcost,
        saturation_ticks=sat,
        pi_frozen_ticks=pi_frozen,
        max_iq_A=float(np.max(abs(rows[:, 3]))),
        reference_current_limit_A=5.0,
        actual_iq_above_reference_limit_ticks=current_exceed,
        actual_speed_above_reference_limit_ticks=speed_exceed,
        max_speed_rad_s=float(np.max(abs(rows[:, 1]))),
    )
    if steps == N and not bad:
        extrema = []
        for lo, hi, is_min in ((3000, 4600, True), (6000, 7200, False)):
            a = rows[lo:hi, 0]
            ix = int(np.argmin(a) if is_min else np.argmax(a))
            extrema.append(dict(theta_mrad=float(a[ix] * 1000), time_s=(lo + ix) * li.DT))
        out.update(
            extrema=extrema,
            rms_theta_mrad=float(np.sqrt(np.mean(rows[:, 0] ** 2)) * 1000),
            sparse_derived=rows[::100, :].tolist(),
        )
    return out


def group_results(branches, src):
    groups = []
    keys = sorted(
        {(x["mode"], x["observer"], x["current_gain_scale"], x["epoch"]) for x in branches}
    )
    for key in keys:
        group = [
            x
            for x in branches
            if (x["mode"], x["observer"], x["current_gain_scale"], x["epoch"]) == key
        ]
        if any(not x["completed"] for x in group):
            groups.append(dict(key=key, completed=False))
            continue
        selected = [
            min(group, key=lambda x: x["extrema"][0]["theta_mrad"])["extrema"][0],
            max(group, key=lambda x: x["extrema"][1]["theta_mrad"])["extrema"][1],
        ]
        source_bounds = src["display"][key[0]]
        compatible = [
            dict(
                theta=srcb["theta_mrad_interval"][0]
                <= a["theta_mrad"]
                <= srcb["theta_mrad_interval"][1],
                time=srcb["time_s_interval"][0] <= a["time_s"] <= srcb["time_s_interval"][1],
            )
            for a, srcb in zip(selected, source_bounds, strict=True)
        ]
        groups.append(
            dict(
                key=key,
                completed=True,
                aggregate_extrema=selected,
                source_display_compatible=compatible,
            )
        )
    return groups


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    output_paths(a.output)
    src = source(a.source_root)
    specs = [
        (j, "full_CCS", o, s, e)
        for j in li.JS
        for o, s, e in [
            ("off", 100, "immediate"),
            ("oracle", 100, "immediate"),
            ("off", 1, "immediate"),
            ("off", 100, "held_k1"),
        ]
    ] + [
        (j, "hybrid_CCS", o, 100, e)
        for j in li.JS
        for o, e in [("off", "held_k1"), ("oracle", "held_k1"), ("off", "held_k2")]
    ]
    branches = [run(*s) for s in specs]
    r = dict(
        doi=li.DOI,
        source=src,
        scope=(
            "Conditional static zero position, exact Fig6 caption load and three inertias; "
            "unknown actual observer, units, epochs, noise, load rise and mechanics; "
            "FGM not reproduced"
        ),
        clock_s=li.DT,
        source_load_Nm=2.0,
        source_load_window_s=[0.3, 0.6],
        branches=branches,
        aggregate_groups=group_results(branches, src),
        full_acceptance=False,
    )
    raw = (json.dumps(r, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    receipt = (
        json.dumps(
            dict(
                doi=li.DOI,
                entry_sha256=li.sha(Path(__file__).read_bytes()),
                prior_sha256=li.sha(Path(li.__file__).read_bytes()),
                result_sha256=li.sha(raw),
                source_sha256=li.PDF_SHA,
                source_rgb_sha256=RGB_SHA,
            ),
            sort_keys=True,
        )
        + "\n"
    ).encode()
    publish(a.output, raw, receipt)


if __name__ == "__main__":
    main()
