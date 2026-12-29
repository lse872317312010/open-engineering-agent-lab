"""He. Source-signed FFRLS and independent time/voltage diagnostics, no learned feedback."""

import argparse
import math
from dataclasses import asdict
from pathlib import Path

import numpy as np

from benchmarks import cd3_common as a
from benchmarks import cd3_he as old
from benchmarks import he_three_point as h
from benchmarks.paper_replay_evidence import archive_stream, digest, publish

M, D = old.M, old.D
H, T = h.H, 2 * h.H
SPEEDS = (1150, -1650, 180, 0)
SEED = 73405


def signed_summary(w, lo, hi):
    """Common PM term, sign only under a known nonzero speed."""
    fit = h.common(lo, hi)
    return dict(
        positive=int(np.sum(lo > 0)) if w else 0,
        negative=int(np.sum(hi < 0)) if w else 0,
        count=len(lo),
        intersection=fit,
        status="inconsistent"
        if fit["gap_a"] > 0
        else "positive"
        if w and max(lo) > 0
        else "negative"
        if w and min(hi) < 0
        else "unknown",
    )


def pwm_intervals(adc, theta, dt, bits, w, *, phase_a=0.01, angle_rad=0.001, extra_v=1.0):
    """PWM diagnostic from measured data, no access to true current, L or psi."""
    if not np.isfinite([phase_a, angle_rad, extra_v]).all() or min(phase_a, angle_rad, extra_v) < 0:
        raise ValueError("invalid errors")
    if bits.shape != dt.shape + (3,) or not np.isin(bits, (0, 1)).all():
        raise ValueError("nonbinary legs")
    if theta.shape != (len(adc),):
        raise ValueError("one measured starting angle per period")
    v = 360 * bits @ np.exp(2j * np.pi * np.arange(3) / 3) * np.exp(-1j * theta)[:, None, None]
    return h.three(
        w,
        adc,
        4 * phase_a / 3 + angle_rad * abs(adc),
        dwell_s=dt,
        word_v=v,
        delta_v=angle_rad * abs(v) + extra_v,
    )


def training(root, streams):
    data, _, raw, edges, meta = old.capture(True, periods=240, seed=SEED)
    streams["adc"] = archive_stream(
        root,
        "adc",
        old.HALF,
        raw,
        "Two halves per period. Shared ADC. Available at half end +20us. Eq13 at both starts.",
    )
    streams["gates"] = archive_stream(
        root,
        "gates",
        old.EDGE,
        edges,
        "Four PWM dwells/half. Measured ADC and scheduled leg bits feed the independent bound.",
    )
    m = np.asarray(raw)
    edge = np.asarray(edges).reshape(-1, 2, 4, 12)
    if (
        not np.array_equal(m[1:, 9:11], m[:-1, 13:15])
        or np.max(abs(m[:, 0] - np.arange(len(m)) * H)) > 1e-14
        or np.max(abs(m[:, 1] - m[:, 0] - H - 20e-6)) > 1e-14
    ):
        raise ValueError("sample mismatch")
    y = m[:, 9] + 1j * m[:, 10]
    x, mid, end = h.sampled(np.r_[m[:, 0], m[-1, 0] + H], np.r_[y, m[-1, 13] + 1j * m[-1, 14]]).T
    store = [m[::2, 0]]
    checks = {}
    for key, z in (
        ("actual", mid),
        ("start", x),
        ("end", end),
        ("angle", mid * np.exp(1j * old.W * H)),
    ):
        lo, hi = pwm_intervals(
            np.column_stack((x, z, end)), m[::2, 3], edge[:, :, :, 1], edge[:, :, :, 2:5], old.W
        )
        checks[key] = signed_summary(old.W, lo, hi)
        store.extend([lo, hi])
    streams["timing"] = archive_stream(
        root,
        "timing",
        "time_s correct_low_a correct_high_a start_low_a start_high_a "
        "end_low_a end_high_a angle_low_a angle_high_a",
        np.array(store).T.tolist(),
        "t=kT. D bounds at t+T+20us. Adjacent ADC substituted or midpoint Park angle omitted.",
    )
    src = D.source()
    runs = {
        name: D.fit(root, name, src, data, 2000, rule)
        for name, rule in (
            ("printed", D.Rule()),
            ("pair", D.Rule("pair")),
            ("frozen", D.Rule("frozen")),
            ("independent", D.PHYSICAL),
        )
    }
    return runs, meta, checks


def predict(w, x, u, triple, printed):
    """Two frozen half maps. A signed negative parameter never enters the OEAL motor."""
    s, b, c = triple
    e = np.exp(-1j * w * H)
    f = np.expm1((s - 1j * w) * H) / (s - 1j * w)
    coeff = np.expm1((s - 2j * w) * H) / (s - 2j * w) if printed else e * np.expm1(s * H) / s
    p = (1 + s * H if printed else np.exp(s * H)) * e
    mag = (1 if printed else -1) * 1j * w * f * c
    return p * (p * x + b * coeff * u + mag) + b * coeff * e * u + mag


def hold(root, streams, rpm, runs):
    name = f"hold_{rpm}"
    w = math.tau * rpm * M.P / 60
    r, ell, pm = M.PRIOR
    case = a.frozen(
        root,
        streams,
        name,
        old.B,
        "stress",
        M.MOTOR,
        w,
        (4.62, 560.0, 4.62, 560.0, 700.0),
        [r, ell, ell, pm],
        delay=True,
    )
    if case["status"] != "complete":
        raise ValueError("stopped prior PI")
    m = np.loadtxt(root / streams[name]["csv"], delimiter=",", skiprows=1)
    x = m[:, 6] + 1j * m[:, 7]
    y = m[:, 8] + 1j * m[:, 9]
    u = m[:, 19] + 1j * m[:, 20]
    end = m[:, 21] + 1j * m[:, 22]
    plant = M.Case(M.R, M.L, w / math.tau, T, 2, 0)
    half = []
    for row, v in zip(m, u, strict=True):
        v *= np.exp(1j * w * row[0])
        z = M.advance_electrical(plant, M.MOTOR, row[6:8], row[0], v.real, v.imag, 8)
        half.append(complex(*z))
    middle = np.asarray(half)
    noise = np.random.Generator(np.random.PCG64(SEED + 1)).uniform(-0.008, 0.008, (a.N, 2))
    measured = middle + noise[:, 0] + 1j * noise[:, 1]
    times = np.column_stack((m[:, 0], m[:, 0] + H)).ravel()[:-1]
    adc = h.sampled(times, np.column_stack((y, measured)).ravel()[:-1])
    lo, hi = h.three(w, adc, math.sqrt(2) * 0.008)
    signed = runs["printed"]["estimate"]
    hypotheses = {
        "motor": [M.R, M.L, M.PSI],
        "opposite": [M.R, M.L, -M.PSI],
        "other_RL": [r, ell, -M.PSI],
        "raw_printed": [signed[p] for p in ("R_ohm", "L_H", "psi_Wb")],
    }
    tests = {k: h.required_axis_a(w, adc, *triple) for k, triple in hypotheses.items()}
    streams[name + "_fixed"] = archive_stream(
        root,
        name + "_fixed",
        "time_s motor_a opposite_a other_rl_a raw_printed_a",
        np.column_stack([m[:-1, 0], *tests.values()]).tolist(),
        "Single-triple minimum ADC component error. Unknown held voltage. "
        "No shared errors or prior current imposed. Algebraic hypotheses only.",
    )
    q0, q1 = h.ends(w, y[:-1], y[1:], u[:-1], 0.008, 1.0)
    left, right = h.ends(w, y[:-1], y[1:], u[:-1] * 0, 0.008, old.B.bus_v / math.sqrt(3))
    streams[name + "_D"] = archive_stream(
        root,
        name + "_D",
        "time_s lower_a upper_a q_lo_a q_hi_a blind_lo_a blind_hi_a",
        np.column_stack((m[:-1, 0], lo, hi, q0, q1, left, right)).tolist(),
        "Start kT. Available at next ADC. D uses three samples. q residual uses two and "
        "terminal within 1 V. Blind uses bus only. No final ADC invented.",
    )
    # Opposite-sign analytic counterexample and independent native midpoint comparison.
    s = -M.R / M.L
    z = s - 1j * w

    def coeff(t):
        return np.exp(-1j * w * t) * np.expm1(s * t) / s, np.expm1(z * t) / z

    g, f = coeff(T)
    b, c = coeff(H)
    alt = u - 2j * w * M.PSI * f / g
    opposite = np.exp(z * T) * x + (g * alt + 1j * w * M.PSI * f) / M.L
    alt_mid = np.exp(z * H) * x + (b * alt + 1j * w * M.PSI * c) / M.L
    ref_mid = np.exp(z * H) * x + (b * u - 1j * w * M.PSI * c) / M.L
    gaps = [
        abs(predict(w, y, u, runs[key]["raw_x"], p) - end)
        for key, p in (("printed", True), ("printed", False), ("independent", False))
    ]
    streams[name + "_mid"] = archive_stream(
        root,
        name + "_mid",
        "time_s mid_d_a mid_q_a adc_d_a adc_q_a other_d_v other_q_v "
        "alt_mid_a alt_end_a ref_mid_a original_a signed_a independent_a",
        np.column_stack(
            (
                m[:, 0] + H,
                middle.real,
                middle.imag,
                measured.real,
                measured.imag,
                alt.real,
                alt.imag,
                abs(middle - alt_mid),
                abs(opposite - end),
                abs(ref_mid - middle),
                *gaps,
            )
        ).tolist(),
        "Midpoint time. Alternate u in kT basis. Last four columns are exact midpoint "
        "reference gap then endpoint errors of journal, physical signed and independent maps.",
    )
    return dict(
        prior=case,
        fixed={
            k: dict(R_L_psi=hypotheses[k], maximum_a=float(max(d)), index=int(d.argmax()))
            for k, d in tests.items()
        },
        three=signed_summary(w, lo, hi),
        ends=signed_summary(w, *((-q1, -q0) if w > 0 else (q0, q1))),
        bus_only_undecided=int(sum((left <= 0) & (right >= 0))),
        max_mid_error_a=float(max(abs(ref_mid - middle))),
        max_alt_end_error_a=float(max(abs(opposite - end))),
        min_alt_headroom_v=float(min(m[:, 16] - abs(alt))),
        min_alt_mid_gap_a=float(min(abs(middle - alt_mid))),
        endpoint_rms_a=dict(
            zip(
                ("printed", "negative_physical", "independent"),
                [float(np.sqrt(np.mean(v**2))) for v in gaps],
                strict=True,
            )
        ),
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    streams = {}
    runs, meta, timing = training(root, streams)
    held = {str(r): hold(root, streams, r, runs) for r in SPEEDS}
    checks = dict(
        retained=all(
            runs[k]["status"] == "rejected_flux_sign" and runs[k]["raw_psi_Wb"] < 0
            for k in ("printed", "pair", "frozen")
        ),
        physical=runs["independent"]["raw_psi_Wb"] > 0,
        rank=all(
            r["rank"] == 3 and r["batch_scaled_error"] < 1e-6 and not r["state_changes_on_skip"]
            for r in runs.values()
        ),
        clocks=timing["actual"]["status"] == "positive"
        and all(timing[k]["status"] == "inconsistent" for k in ("start", "end", "angle")),
        witness=all(
            v["max_mid_error_a"] < 2e-8
            and v["max_alt_end_error_a"] < 2e-8
            and v["min_alt_headroom_v"] > 0
            and v["bus_only_undecided"] == a.N - 1
            for v in held.values()
        ),
        moving=all(
            held[k]["three"]["status"] == held[k]["ends"]["status"] == "positive"
            for k in ("1150", "-1650")
        ),
        weak=held["180"]["three"]["status"] == "unknown"
        and held["180"]["ends"]["positive"] == a.N - 1,
        fixed=all(v["fixed"]["motor"]["maximum_a"] <= 0.008 + h.PAD for v in held.values())
        and held["180"]["fixed"]["other_RL"]["maximum_a"] < 0.008
        and all(
            held["180"]["fixed"][p]["maximum_a"] > 0.008 + h.PAD
            for p in ("opposite", "raw_printed")
        ),
        locked=held["0"]["three"]["status"] == held["0"]["ends"]["status"] == "unknown",
    )
    return publish(
        root,
        __file__,
        M.DOI,
        runs,
        streams,
        dict(
            base="49dafac73faeb7696aafa45c1ff489c4a3182b41",
            layers=[
                "signed FFRLS and independent intervals",
                "limited native electrical simulation only",
                "paper metrics unverified",
                "hardware unverified",
            ],
            source="Sensors 26 (2026) 1072 v2 pp4–6 Eqs1–9,13. See paper-cd4-boundaries.md.",
            bounds_sha256=digest(h.__file__),
            motor=asdict(M.MOTOR),
            period_s=T,
            half_s=H,
            rpm=2000,
            train=meta,
            bench=asdict(old.B),
            train_pi=asdict(old.h.PI),
            error=dict(phase_a=0.01, angle_rad=0.001, dwell_v=1.0, hold_axis_a=0.008, hold_v=1.0),
            bounds=dict(R_ohm=[h.R0, h.R1], L_h=[h.L0, h.L1], pad_a=h.PAD),
            timing="Dual ADC, +20 us. D at pair completion. Prior PI uses kT only. "
            "Hold stress per cd3_common, PCG64(72903), no final ADC.",
            clock=timing,
            held=held,
            prior=M.PRIOR,
            mid_seed=SEED + 1,
            units="SI. kT control. D from three ADCs. Diagnostic only. No parameter feedback.",
        ),
        [
            "Independent derivation only. True switching, angle, sign and DSP epochs unknown.",
            "Requires constant speed and electrical parameters in the declared ranges.",
        ],
        checks,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    raise SystemExit(run(p.parse_args().output))
