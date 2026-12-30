"""Sun active damping AAM: exact source and conditional delay controller."""

import argparse
import cmath
import hashlib
import json
import math
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.models.pmsm import MotorParameters
from oeal.paper_source import ingest_source

DOI = "10.1109/TTE.2026.3722504"
PDF = "70bf8f24467f83695baa55321ea4359e5658a0d7bcad6e2c6c095ad827ca4c86"
RAW = "acc340fe652c348262d45d0fd8c9c3445959be7765de36ec2f5faec212977587"
R, L, PSI, P, T = 0.6, 0.0018, 0.15, 2, 0.0001
W = 300 * math.tau * P / 60


def sha(s):
    return hashlib.sha256(s).hexdigest()


def source(path):
    with path.open("rb") as f:
        raw = f.read(19104792)
    if len(raw) != 19104791 or sha(raw) != PDF:
        raise ValueError("exact institutional AAM differs")
    try:
        ingest_source(path, citation=DOI)
    except ValueError as e:
        if str(e) != "empty or invalid page text; no OCR or guess fallback":
            raise
    else:
        raise ValueError("reviewed strict extraction refusal changed")
    txt = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", "-", "-"],
        input=raw,
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    if len(txt) != 68390 or sha(txt) != RAW:
        raise ValueError("exact AAM extraction differs")
    glyphs = [
        (p + 1, k, ord(c))
        for p, pg in enumerate(txt.decode().split("\f"))
        for k, c in enumerate(pg)
        if ord(c) < 32 and ord(c) not in (9, 10, 13)
    ]
    return dict(
        doi=DOI,
        edition="accepted-author-manuscript-not-VOR",
        license="CC BY 4.0 per institutional Pure record",
        published_citation="IEEE TTE 12(6), 9882–9894, Dec 2026",
        pdf_sha256=PDF,
        pdf_bytes=len(raw),
        pages=13,
        strict_intake="rejected",
        raw_sha256=RAW,
        control_glyphs=glyphs,
    )


def theory(z, m, mode):
    return m / (z * z - z + m) if mode == "DPI" else m / (z * (z - 1 + m))


def bandwidth(m, mode):
    if mode == "PIL" and m == 1:
        return None
    low, high = 0.0, 1 / (2 * T)
    if abs(theory(-1, m, mode)) > 2**-0.5:
        return None
    for _ in range(60):
        mid = (low + high) / 2
        if abs(theory(cmath.exp(2j * math.pi * mid * T), m, mode)) > 2**-0.5:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def theoretical():
    rows = []
    for mode, labels in [("DPI", (500, 800)), ("PIL", (783, 1070))]:
        for label in labels:
            for convention, scale in [("s^-1", 1.0), ("2pi_Hz", math.tau)]:
                m = label * scale * T
                z = cmath.exp(2j * math.pi * 500 * T)
                poles = np.roots([1, -1, m] if mode == "DPI" else [1, m - 1, 0])
                rows.append(
                    dict(
                        mode=mode,
                        label=label,
                        convention=convention,
                        m=m,
                        cutoff_Hz=bandwidth(m, mode),
                        ratio_500Hz=abs(theory(z, m, mode)),
                        pole_magnitude=float(max(abs(poles))),
                    )
                )
    return rows


def exact_coeff(r, inductance, w):
    c = complex(-r / inductance, -w)
    e = cmath.exp(c * T)
    f = -math.expm1(-r / inductance * T) / r * cmath.exp(-2j * w * T)
    b = (-1j * w * PSI / inductance) * (e - 1) / c
    return e, f, b


def physical_audit():
    rows = []
    for rpm in (0, 300, 1500, 3000):
        w = rpm * math.tau * P / 60
        e, f, b = exact_coeff(R, L, w)
        rr = complex(R / L, w)
        fp = (cmath.exp(rr * T) - 1) / rr / L * cmath.exp(-2j * w * T)
        f1 = T / L * cmath.exp(-2j * w * T)
        m = MotorParameters(R, L, L, PSI, P, 1.0)
        errors = []
        for v in (1 + 0j, 1j):
            n = advance_electrical(
                SimpleNamespace(w=w, h=T), m, np.array([0.2, 1.0]), T, v.real, v.imag, 4
            )
            errors.append(abs(complex(*n) - (e * (0.2 + 1j) + f * v + b)))
        rows.append(
            dict(
                rpm=rpm,
                printed_eq4_F_error_A_per_V=abs(fp - f),
                eq6_F_error_A_per_V=abs(f1 - f),
                native_independent_max_A=max(errors),
            )
        )
    return rows


def partial_gains(alpha, w, physical=True, inductance=L, r=R):
    m = alpha * T
    h = alpha * inductance
    ki = m / (1 + m) * (h + r + 1j * w * (inductance if physical else T))
    kl = (
        alpha
        * alpha
        * T
        / (1 + m)
        * (T * (h + r + 1j * w * inductance) - inductance - alpha * inductance * T)
    )
    return ki, kl


def feedback_identity():
    out = []
    for rpm in (0, 300, 1500):
        w = rpm * math.tau * P / 60
        e = 1 - T * (R / L + 1j * w)
        f = T / L * cmath.exp(-2j * w * T)
        h = 783 * math.tau * L
        consistent = literal = 0.0
        for hz in (0, 100, 500, 1000, 2000, 4000):
            z = cmath.exp(2j * math.pi * hz * T)
            gp = f / (z * (z - e))
            actual = gp / (1 + gp * h)
            good = f / (z * (z - e) + f * h)
            printed = f / (z * (z - e) + h)
            consistent = max(consistent, abs(actual - good))
            literal = max(literal, abs(actual - printed))
        out.append(
            dict(
                rpm=rpm,
                physical_feedback_identity_max_A_per_V=consistent,
                printed_without_FH_difference_A_per_V=literal,
            )
        )
    return out


def controller_algebra():
    out = []
    for rpm in (0, 300, 1500):
        w = rpm * math.tau * P / 60
        for alpha in (500 * math.tau, 783 * math.tau, 1070 * math.tau):
            m = alpha * T
            e = 1 - T * (R / L + 1j * w)
            h = alpha * L
            gh = T / L * h
            ki, kl = partial_gains(alpha, w)
            kli, kll = partial_gains(alpha, w, False)
            ca0 = ca1 = zint = zlp = zint_l = zlp_l = ep = 0j
            max_ref = max_lit = 0.0
            for k in range(200):
                er = complex(math.sin(0.17 * k), math.cos(0.13 * k))
                direct = alpha * L * (er + (-e + gh) * ep) - (m - 1) * ca0 + m * ca1
                zint += ki * ep
                zlp = kl * ep - m * zlp
                corr = alpha * L * er + zint + zlp
                zint_l += kli * er
                zlp_l = kll * er - m * zlp_l
                literal = alpha * L * er + zint_l + zlp_l
                max_ref = max(max_ref, abs(direct - corr))
                max_lit = max(max_lit, abs(direct - literal))
                ca1, ca0, ep = ca0, direct, er
            out.append(
                dict(
                    rpm=rpm,
                    alpha=alpha,
                    direct_vs_consistent_partial_V=max_ref,
                    direct_vs_printed_current_epoch_V=max_lit,
                    literal_active_pole_abs=abs(e - h),
                    dimensionless_active_pole_abs=abs(e - gh),
                )
            )
    return out


def run(mode, label, scale=math.tau, scenario="step", lratio=1.0, rratio=1.0, cap=None):
    if (
        mode
        not in (
            "DPI",
            "DPIA",
            "PIL_consistent",
            "PIL_oracle",
            "PIL_no_predictor",
            "PIL_literal_update",
            "PIL_literal_H",
        )
        or scenario not in ("step", "sine")
        or label * scale <= 0
        or lratio <= 0
        or rratio <= 0
        or (cap is not None and cap <= 0)
    ):
        raise ValueError("unsupported conditional branch")
    alpha = label * scale
    m = alpha * T
    ln = L * lratio
    rn = R * rratio
    e = 1 - T * (rn / ln + 1j * W)
    g = T / ln
    h = alpha * ln
    gh = g * h
    actual = MotorParameters(R, L, L, PSI, P, 1.0)
    ex, fx, bx = exact_coeff(R, L, W)
    src = SimpleNamespace(w=W, h=T)
    x = ep = ep2 = c0 = c1 = zi = zl = pred = aux = vprev = 0j
    rows = []
    max_ref = 0.0
    max_v = 0.0
    max_i = 0.0
    sat = 0
    failed = False
    for k in range(500):
        t = k * T
        ref = 1j * (
            1
            if k < 100
            else (3 if scenario == "step" else 2 + math.sin(math.tau * 500 * (k - 100) * T))
        )
        er = ref - x
        emf = 1j * W * PSI
        if mode == "DPI":
            c = c0 + alpha * ln * (er - e * ep)
            u_pre = c + emf
        elif mode == "DPIA":
            c = c0 + alpha * ln * (er - e * ep + gh * ep2)
            u_pre = c - h * x + emf
        else:
            ucp = vprev - emf + h * pred
            if mode == "PIL_literal_H":
                auxn = (e - h) * aux + g * cmath.exp(-2j * W * T) * ucp
            else:
                auxn = (e - gh) * aux + g * ucp
            predn = x + auxn - aux
            aux, pred = auxn, predn
            feed = x if mode == "PIL_no_predictor" else pred
            if mode == "PIL_oracle":
                feed = ex * x + fx * (vprev * cmath.exp(2j * W * T)) + bx
            if mode in ("PIL_literal_update", "PIL_literal_H"):
                ki, kl = partial_gains(alpha, W, False, ln, rn)
                zi += ki * er
                zl = kl * er - m * zl
                c = alpha * ln * er + zi + zl
            else:
                c = alpha * ln * (er + (-e + gh) * ep) - (m - 1) * c0 + m * c1
            u_pre = c - h * feed + emf
        u = u_pre * cmath.exp(2j * W * T)
        if cap is not None and abs(u) > cap:
            u *= cap / abs(u)
            sat += 1
        max_v = max(max_v, abs(u))
        rows.append([x.real, x.imag, ref.imag])
        prev_issued = vprev * cmath.exp(2j * W * T)
        vab = prev_issued * cmath.exp(1j * W * (t - T))
        nx = advance_electrical(src, actual, np.array([x.real, x.imag]), t, vab.real, vab.imag, 4)
        xn = complex(*nx)
        independent = ex * x + fx * prev_issued + bx
        max_ref = max(max_ref, abs(xn - independent))
        vprev = u * cmath.exp(-2j * W * T)
        x = xn
        max_i = max(max_i, abs(x))
        c1, c0, ep2, ep = c0, c, ep, er
        if not math.isfinite(abs(x)) or abs(x) > 15 or abs(c) > 1e6:
            failed = True
            break
    arr = np.array(rows)
    out = dict(
        mode=mode,
        alpha_label=label,
        alpha_scale=scale,
        l_model_ratio=lratio,
        r_model_ratio=rratio,
        scenario=scenario,
        voltage_cap_V=cap,
        ticks=len(rows),
        completed=not failed,
        max_voltage_V=max_v,
        max_current_A=max_i,
        saturation_ticks=sat,
        local_native_reference_max_A=max_ref,
    )
    if not failed:
        tail = arr[100:]
        q = tail[:, 1]
        out["peak_abs_d_A"] = float(max(abs(tail[:, 0])))
        out["peak_q_A"] = float(max(q))
        out["q_rmse_A"] = float(np.sqrt(np.mean((q - tail[:, 2]) ** 2)))
        if scenario == "step":
            outside = np.where(abs(q - 3) > 0.04)[0]
            first = int(outside[-1] + 1) if len(outside) else 0
            out["settling_2pct_step_ms"] = first * T * 1000 if first < len(q) else None
            out["overshoot_step_percent"] = float(max(0, (max(q) - 3) / 2 * 100))
        else:
            q = q[-200:]
            ref = tail[-200:, 2]
            ph = np.exp(-2j * math.pi * 500 * np.arange(200) * T)
            out["ratio_500Hz"] = float(abs(np.dot(q, ph)) / abs(np.dot(ref, ph)))
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    output_paths(a.output)
    s = source(a.pdf)
    specs = []
    for mode, label in [
        ("DPI", 500),
        ("DPIA", 500),
        ("PIL_consistent", 783),
        ("PIL_oracle", 783),
        ("PIL_literal_update", 783),
        ("PIL_literal_H", 783),
        ("PIL_no_predictor", 783),
        ("DPI", 800),
        ("DPIA", 800),
        ("PIL_consistent", 1070),
    ]:
        specs.append((mode, label, math.tau, "step"))
    for mode, label in [
        ("DPI", 500),
        ("DPIA", 500),
        ("PIL_consistent", 783),
        ("PIL_literal_update", 783),
    ]:
        specs.append((mode, label, math.tau, "sine"))
        specs.append((mode, label, 1.0, "sine"))
    specs += [
        (mode, label, math.tau, "step", ratio)
        for mode, label in [("DPIA", 500), ("PIL_consistent", 783)]
        for ratio in (0.5, 2.0)
    ]
    specs.append(("PIL_consistent", 783, math.tau, "step", 1.0, 1.0, 8.0))
    specs.append(("PIL_consistent", 10000, 1.0, "step"))
    specs.extend(
        (mode, label, math.tau, "step", 1.0, ratio)
        for mode, label in [("DPIA", 500), ("PIL_consistent", 783)]
        for ratio in (0.5, 2.0)
    )
    result = dict(
        source=s,
        scope=(
            "AAM formula alternative and conditional stationary-hold SPMSM at 300rpm; "
            "source 300rpm sine/disturbance; 1→3A step speed conditional; "
            "no author bus, PWM deadtime/antiwindup, raw or hardware"
        ),
        source_fig8_reported=dict(
            low_settling_ms=[1.1, 0.9, 0.7],
            high_settling_ms=[1.65, 1.75, 0.7],
            high_overshoot_percent=[9, 13, 0],
            DPCC_PIL_settling_ms=0.55,
        ),
        source_fig9_approx_ratio=0.707,
        table1=dict(R=R, L=L, flux=PSI, p=P, Ts=T, deadtime_us=2.5),
        theory=theoretical(),
        physical_coeff=physical_audit(),
        feedback_identity=feedback_identity(),
        controller_algebra=controller_algebra(),
        branches=[run(*spec) for spec in specs],
        full_acceptance=False,
    )
    raw = (
        json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()
    receipt = (
        json.dumps(
            dict(
                doi=DOI,
                source_sha256=PDF,
                entry_sha256=sha(Path(__file__).read_bytes()),
                result_sha256=sha(raw),
            ),
            sort_keys=True,
        )
        + "\n"
    ).encode()
    publish(a.output, raw, receipt)


if __name__ == "__main__":
    main()
