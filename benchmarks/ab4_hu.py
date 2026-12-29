"""Estimate the effective Hu voltage scale and test it out of sample.

The small JSON file contains extracted numbers only. See docs/ab4-replay.md.
"""

import cmath
import math
from pathlib import Path
from statistics import median

import numpy as np

from benchmarks import ab3_hu as h
from oeal.paper_source import read_json

FACTS = read_json(Path(__file__).with_name("ab4_hu_facts.json"))
RATIOS = (1.0, 1.3, 0.7)
VARIANTS = ("nominal", "eta_zero", "alpha_rate", "printed_ar", "printed_beta")
FREQ = (-638, -449, -323, 323, 449, 638)


def flux(voltage):
    """Positive inverse of the exact Fig. 12a equilibrium norm on 0..0.2 Wb."""
    low, high = 0.0, 0.2

    def magnitude(psi):
        return abs(h.equilibrium(h.Setup(12, 1, flux=psi)))

    if not magnitude(low) < voltage < magnitude(high):
        raise ValueError("outside calibrated branch")
    for _ in range(52):
        mid = (low + high) / 2
        if magnitude(mid) < voltage:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def holdout(panel, slots):
    """Relative phase removes the unknown initial electrical angle in each panel."""
    values = []
    for j, (lo, hi) in enumerate([(700, 740), (777, 792), (925, 948)]):
        ab = []
        for x in range(lo, hi):
            time = (x - 696.6) / 252 * 0.01
            word = slots[math.floor(time / 50e-6)]
            v = complex(word["alpha_v"], word["beta_v"])
            ab.append(v * cmath.exp(-1j * math.tau * h.FE * time))
        estimate = median(map(abs, ab))
        obs, phase = FACTS["f12"][panel][j]
        angle = math.degrees(median(map(cmath.phase, ab)))
        if j == 0:
            phase0 = phase - angle
        values.append(
            dict(
                panel=panel,
                window=j,
                observed_v=obs,
                predicted_v=estimate,
                v_error=estimate - obs,
                observed_deg=phase,
                derotated_deg=angle,
                phase_error_deg=math.remainder(angle + phase0 - phase, 360),
                calibrated=int(j == 0 and panel == 0),
            )
        )
    return values


def fit_window(rows, origin):
    """Counterfactual k=0..19 and published k=1..20 have distinct records."""
    if origin not in (0, 1):
        raise ValueError("bad time origin")
    start = h.CLOCKS[14][4] + origin
    window = rows[start : start + 20]
    if [r["k"] for r in window] != list(range(start, start + 20)):
        raise ValueError("wrong Eq. 28 window")
    return tuple(
        1000 * h.CLOCKS[14][0] * math.fsum(abs(r["i" + axis] - r["ref_" + axis]) for r in window)
        for axis in "dq"
    )


def ratios(samples, variant, origin):
    measured = [fit_window(rows, origin) for rows in samples]
    scale = h.TABLE_II[1.0][0][1] / measured[0][1]
    rows = []
    for ratio, (d, q) in zip(RATIOS, measured, strict=True):
        td, tq = h.TABLE_II[ratio][0]
        rounding = 0.05 if ratio == 1.3 else 0.005  # Printed 27.3 has one decimal.
        rows.append(
            dict(
                variant=variant,
                first_k=origin,
                Lhat_over_L=ratio,
                d_ams=d,
                q_ams=q,
                reported_d=td,
                reported_q=tq,
                nominal_q_scale=scale,
                scaled_d_error=scale * d - td,
                scaled_q_error=scale * q - tq,
                relative_q=q / measured[0][1],
                reported_relative_q=tq / h.TABLE_II[1.0][0][1],
                q_scale_low=(tq - rounding) / q,
                q_scale_high=(tq + rounding) / q,
            )
        )
    return rows


def scale_possible(rows):
    """Does any single multiplier reproduce *all* q numerals at printed precision?"""
    return max(r["q_scale_low"] for r in rows) <= min(r["q_scale_high"] for r in rows)


def window_exclusion(currents):
    """Bound effect of a shared fractional endpoint weight and flux uncertainty."""
    sets = dict(zip(RATIOS, currents, strict=True))
    if any(r["clip"] for rows in currents for r in rows):
        raise ValueError("flux translation requires unclipped dual words")
    mag = FACTS["f12"][0][0][0]
    psi = flux(mag)
    plant = h.Setup(14, 1).plant()
    _, v, emf = plant.substep()
    # Every dual word is projected at its own hold angle. At fixed speed a common
    # dq translation cancels the change in back EMF during each entire slot.
    offsets = [1j * plant.w * (flux(mag + dx) - psi) * emf / v for dx in (-5, 5)]
    peak = max(
        abs(complex(r[u + "_d"], r[u + "_q"]) + offset)
        for rows in currents
        for r in rows
        for u in ("raw1", "raw2")
        for offset in offsets
    )
    if peak >= h.LIMIT:
        raise ValueError("flux interval can activate clipping")
    # A ratio of positive weighted sums lies between the two endpoint ratios.
    lower = min(fit_window(sets[0.7], k)[1] / fit_window(sets[1.0], k)[1] for k in (0, 1))
    upper = (h.TABLE_II[0.7][0][1] + 0.005) / (h.TABLE_II[1.0][0][1] - 0.005)
    return dict(
        q07_floor=lower,
        table_q07_ceiling=upper,
        q07_margin=lower - upper,
        flux_interval_peak_v=peak,
    )


def spectrum(s, samples):
    """Eq. 18 position form and Eq. 8 plant, independent of incremental native step."""
    if s.figure != 15 or any(r["clip"] for r in samples):
        raise ValueError("spectrum requires an unclipped voltage injection")
    g, p, u, (a, b, y, d), gain, ra, feedback, *_ = h.design(s)
    plant = s.plant()
    G, P, U = plant.matrices()
    _, _, _, _, t0, _ = h.CLOCKS[15]
    signal = np.array([complex(r["id"], r["iq"]) for r in samples[t0:]])
    impulse = np.diff(signal) / 20j
    rows = []
    for hz, observed in zip(FREQ, FACTS["f15"][s.m - 1], strict=True):
        z = cmath.exp(1j * math.tau * hz * plant.ts)
        law = gain * ((1 - g / z) + feedback * (p + u / z) / z) / (1 - 1 / z)
        ports = P + U / z
        act = P * (a + b / z) + (U / z) * (y + d / z)
        theory = ports / (h.L * (z - G) + ports * ra + act * law)
        native = sum(v * z ** (-j) for j, v in enumerate(impulse, 1))
        expected_db = 20 * math.log10(abs(theory))
        rows.append(
            dict(
                m=s.m,
                variant=s.variant,
                hz=hz,
                chart_db=observed,
                theory_db=expected_db,
                native_db=20 * math.log10(abs(native)),
                finite_dft_gap_a_v=abs(native - theory),
                chart_gap_db=expected_db - observed,
                tail_l1_a_v=sum(abs(impulse[-10:])),
            )
        )
    return rows


def chart_iae():
    rows = []
    for j, readings in enumerate(FACTS["f14"]):
        ratio = RATIOS[j % 3]
        table = h.TABLE_II[ratio][j // 3]
        for off, (d, q) in zip((-1, -0.5, 0, 0.5, 1), readings, strict=True):
            rows.append(
                dict(
                    column="proposed" if j < 3 else "ref25",
                    ratio=ratio,
                    px_offset=off,
                    d_ams=d,
                    q_ams=q,
                    reported_d=table[0],
                    reported_q=table[1],
                )
            )
    return rows


def run():
    mag = FACTS["f12"][0][0][0]
    psi = flux(mag)
    metrics = dict(psi_wb=psi, range_wb=[flux(mag - 5), flux(mag + 5)], variants={}, cases={})
    traces = dict(fig12_voltage=[], fig14_windows=[], fig14_chart=chart_iae(), fig15_signed=[])

    def trial(s):
        key = f"f{s.figure}_m{s.m}_{s.mode}_L{int(s.ratio * 10)}_{s.variant}"
        m, samples, slots = h.simulate(s, 32 if s.figure == 14 else 16)
        metrics["cases"][key] = m
        traces[key], traces[key + "_slots"] = samples, slots
        return samples, slots

    metrics["inset"] = []
    for j, (m, mode) in enumerate(((1, "dual"), (1, "ab"), (2, "dual"))):
        _, slots = trial(h.Setup(12, m, mode, flux=psi))
        traces["fig12_voltage"].extend(holdout(j, slots))
        first = next(r for r in slots if r["issued_k"] == 80)
        lag_us = (first["epoch"] - 2 * 80) * 50
        observed = FACTS["inset_us"][j]
        metrics["inset"].append(
            dict(
                panel=j,
                lag_us=lag_us,
                chart_us=observed,
                error_us=lag_us - observed,
                readout_span_us=2 * 500 / 68.5,
            )
        )
    for ratio in RATIOS:
        trial(h.Setup(14, 1, "PI", ratio, psi, "matched"))
    for variant in VARIANTS:
        if variant in ("nominal", "printed_beta"):
            for m in range(1, 5):
                trial(h.Setup(13, m, flux=psi, variant=variant))
        currents = [trial(h.Setup(14, 1, ratio=r, flux=psi, variant=variant))[0] for r in RATIOS]
        report = metrics["variants"][variant] = window_exclusion(currents)
        for origin in (1, 0):
            window = ratios(currents, variant, origin)
            traces["fig14_windows"].extend(window)
            report[f"k{origin}"] = dict(
                common_q_scale=scale_possible(window),
                nominal_scale=window[0]["nominal_q_scale"],
                max_relative_gap=max(
                    abs(r["relative_q"] - r["reported_relative_q"]) for r in window
                ),
                max_scaled_d_gap=max(abs(r["scaled_d_error"]) for r in window),
            )
        freq = []
        for m in range(1, 5):
            s = h.Setup(15, m, flux=psi, variant=variant)
            samples, _ = trial(s)
            freq.extend(spectrum(s, samples))
        traces["fig15_signed"].extend(freq)
        report.update(
            chart_rms_db=math.sqrt(math.fsum(x["chart_gap_db"] ** 2 for x in freq) / len(freq)),
            max_finite_dft_gap_a_v=max(x["finite_dft_gap_a_v"] for x in freq),
        )
    return metrics, traces
