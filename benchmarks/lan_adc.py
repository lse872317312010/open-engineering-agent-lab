"""Lan §2.2: peak sampling, trigger feasibility and conditional exact-RL contrast."""

import argparse
import math
from dataclasses import asdict
from pathlib import Path

import numpy as np

from benchmarks import lan_lq_pulse
from benchmarks import lan_sweep as l
from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    digest,
    equation,
    publish,
    replay,
    reviewed,
)
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.foc import average_svpwm
from oeal.paper_source import read_json

TEXT = PAPER / "lan_adc.md"
SHA = "3e16700f8086d2c841bc181d1448cfba259f52aa38832244ba5808b0bd8e9db2"
T, TB, AD, ACQ = l.T, 75e6, 25e6, 3
LATENCY = (2.5+1+ACQ)/AD
RANGE, LSB = 24., 48/4096
ROUND = .5e-6
REPORTED = {1: .000129, 2: .000324}
R_ESTIMATE = {1: .068, 2: .231}


def source():
    return reviewed(TEXT, f"Lan {l.DOI} §2.2–2.3, TI SPRUI07 and SPRS439Q", SHA)


def specification(src):
    eqs = [equation(src, "Mean", f"i{i}", f"(p{i}a+p{i}b+p{i}c)/3", "A")
           for i in (1, 2)]
    eqs.append(equation(src, "Pulse", "lq", "(u2-u1)*h/(i2-i1)", "V*s/A"))
    eqs.append(equation(src, "Conditional", "pole", "(u2-u1-r*(i2-i1))/(u2-u1-r*d0)", "1"))
    peaks = {f"p{i}{suffix}": "A" for i in (1, 2) for suffix in "abc"}
    return dict(schema="oeal.algorithm-spec/1", source_sha256=SHA, id="lan-three-pair-means",
                period_s=T, inputs=dict(**peaks, u1="V", u2="V", r="V/A", d0="A", h="s"),
                parameters={}, states={}, equations=eqs, updates={},
                outputs=dict(first="i1", second="i2", Lq_est="lq", decay="pole"),
                assumptions=["Each index represents an independent six-pulse summary. "
                             "The period field is a placeholder. Use physical h from each case.",
                             "No author ADC rule or filter given. Pole has a physical "
                             "interpretation only under the matched rising-sample conditions."])


def motor(index):
    p = l.MOTORS[index]
    return p.stator_resistance_ohm, p.q_inductance_h, *l.LEVELS[index][1]


def bounds(index, h):
    r, inductance, u1, u2 = motor(index)
    val = REPORTED[index]
    b = -math.expm1(-r*h/inductance)/r
    peak = (u2-u1)*b
    required = (u2-u1)*h/val
    gd = r/R_ESTIMATE[index]
    return dict(
        ideal_max_gap_A=peak, table_gap_A=required, difference_A=required-peak,
        difference_low_A=(u2-u1)*h/(val+ROUND)-peak, matched_floor_H=h/b,
        required_gain=required/peak, required_voltage_gap_V=required/b,
        implied_positive_duration_s=-math.log1p(-r*h/val)*inductance/r,
        min_negative_weight=max(0., required/peak-1)/(2-math.exp(-2*r*h/inductance)),
        inferred_dc_gain=gd, common_dc_gain_floor_H=h/(b*gd),
        gap_rounding_alone_A=math.sqrt(3)*LSB,
    )


def _intervals(index, h, edges, pad):
    """For each interval of low-level leads, enclose both possible high-level branches."""
    r, inductance, u1, u2 = motor(index)
    k, target = r/inductance, REPORTED[index]
    b = -math.expm1(-k*h)/r
    bottom = T-math.log(math.exp(-k*(h-T))+r*b)/k

    def peak(t):
        return np.maximum(-np.expm1(-k*(h-t))/r, b*np.exp(-k*(T-t)))

    endpoints = peak(edges)
    low = peak(np.clip(bottom, edges[:-1], edges[1:]))
    high = np.maximum(endpoints[:-1], endpoints[1:])
    gmin = np.maximum(peak(bottom), (h*(u2-u1)/(target+ROUND)-pad+u1*low)/u2)
    gmax = np.minimum(b, (h*(u2-u1)/(target-ROUND)+pad+u1*high)/u2)

    def decreasing(value):
        return h+np.log1p(-r*value)/k

    def increasing(value):
        return T+np.log(value/b)/k

    return [(decreasing(gmax), decreasing(gmin)), (increasing(gmin), increasing(gmax))], (
        gmin <= gmax)


def common_leads(h, pad=1e-9, bins=16384):
    if h not in (T, 2*T) or pad < 0 or bins <= 0:
        raise ValueError("invalid interval grid")
    x = np.linspace(0., T, bins+1)
    a, valid = _intervals(1, h, x, pad)
    b, possible = _intervals(2, h, x, pad)
    gaps = np.array([np.where(valid & possible, np.maximum(i, k)-np.minimum(j, p), np.inf)
                     for i, j in a for k, p in b])
    k, j = np.unravel_index(np.argmin(gaps), gaps.shape)
    return dict(bins=bins, h_s=h, current_padding_A=pad, branch_pair=int(k),
                low_interval_s=x[j:j+2].tolist(), min_branch_separation_s=float(gaps[k, j]),
                possible_boxes=int(np.count_nonzero(gaps <= 0)),
                interpretation="excluded" if gaps.min() > 0 else "inconclusive")


def events():
    widths = []
    for ud, uq in l.LEVELS.values():
        for d, q in zip(ud, uq, strict=True):
            for v in (q, 0., -q):
                duties = average_svpwm(d, v, l.VDC)[2]
                widths.append(T*(1-max(duties))/2)
    window = min(widths)
    # The trigger, aperture open and close are all on the same side of the period edge.
    tick = np.arange(-math.floor((window-LATENCY)*TB), math.floor(window*TB)+1)
    tick = tick[(tick <= 0) | (tick >= math.ceil(LATENCY*TB))]
    phase = (LATENCY-tick/TB) % T
    order = np.argsort(phase)
    return window, tick[order], phase[order]


def read_abc(d, q):
    """Matched simultaneous low-side channels A and B, amplitude-invariant Clarke at θ=0."""
    a, b = d, .5*(math.sqrt(3)*q-d)
    ca, cb = np.rint(a/LSB), np.rint(b/LSB)
    if np.min([ca.min(), cb.min()]) < -2048 or np.max([ca.max(), cb.max()]) > 2047:
        raise ValueError("ADC clipping")
    return ca, cb, (ca+2*cb)*LSB/math.sqrt(3)


def event_grid(index, width, starts, raw, phases):
    """Analytic interpolation from the independent RL columns, with actual initial residual."""
    r, inductance, _, _ = motor(index)
    decay = np.exp(-r*phases/inductance)
    peaks, rounded = [], []
    for start in starts:
        ticks = np.arange(start, start+3*width)
        initial = raw[ticks-1, 7:9]
        final = raw[ticks, 1:3]/r
        dq = final[:, :, None]+(initial-final)[:, :, None]*decay
        _, _, digital = read_abc(dq[:, 0], dq[:, 1])
        peaks.append(np.max(dq[:, 1], axis=0))
        rounded.append(np.max(digital, axis=0))
    return np.column_stack([np.mean(rows[i:i+3], axis=0)
                            for rows in (peaks, rounded) for i in (0, 3)])


def scan(grids, h, digits, offset):
    """All ordered pairs of global event settings at the two pulse amplitudes."""
    total = matched = 0
    best = math.inf
    picked = None
    independent = {1: 0, 2: 0}
    witness = {}
    fixed = {1: 0, 2: 0}
    for j in range(len(digits)):
        errors = []
        for i in (1, 2):
            _, _, u1, u2 = motor(i)
            gap = grids[i][:, offset+1]-grids[i][j, offset]
            score = np.abs(h*(u2-u1)/np.maximum(gap, l.DELTA_MIN)-REPORTED[i])
            hit = np.flatnonzero(score <= ROUND)
            if len(hit) and str(i) not in witness:
                witness[str(i)] = [int(digits[j]), int(digits[hit[0]])]
            independent[i] += len(hit)
            fixed[i] += int(score[j] <= ROUND)
            errors.append(score)
        both = np.maximum(*errors)
        total += int(np.count_nonzero(both <= ROUND))
        matched += int(both[j] <= ROUND)
        b = int(np.argmin(both))
        if both[b] < best:
            best, picked = float(both[b]), [int(digits[j]), int(digits[b])]
    return dict(count=len(digits)**2, common_pairs=total, common_fixed=matched,
                independent=[independent[i] for i in (1, 2)], fixed=[fixed[i] for i in (1, 2)],
                independent_example=witness, min_max_abs_H=best, closest_common=picked)


def invert(sample, initial, r, rising_time):
    """Known common observation before removing +U. Never apply to an unknown peak."""
    l.q_guard(sample)
    if not (r > 0 and 0 < rising_time <= sample["h"]):
        raise ValueError("outside common rising window")
    voltage, measured = sample["u2"]-sample["u1"], sample["i2"]-sample["i1"]
    if voltage <= r*initial or not initial < measured < voltage/r:
        raise ValueError("not a decaying RL factor")
    pole = (voltage-r*measured)/(voltage-r*initial)
    return pole, -r*rising_time/math.log(pole)


def native_samples(index, width, starts, raw, leads, radius=2):
    """Native partial holds, ideal two-shunt sensing and independent sample values."""
    r, inductance, _, _ = motor(index)
    records, results, initial = [], [], []
    max_err = 0.
    for m, k in enumerate(starts):
        phase = (LATENCY-leads[m//3]/TB) % T
        case = Case(r, inductance, 0., phase, 1, 0)
        initial.append(float(raw[k, 4]))
        q, digitized = [], []
        for n in range(k-radius, k+3*width+radius):
            u = raw[n, 1:3]
            point = advance_electrical(case, l.MOTORS[index], raw[n, 3:5], n*T, *u, 4)
            exact = u/r+(raw[n-1, 7:9]-u/r)*math.exp(-r*phase/inductance)
            max_err = max(max_err, float(np.max(abs(point-exact))))
            ca, cb, value = read_abc(*point)
            records.append([n*T+phase, n*T+phase-LATENCY, *u, *point, *exact,
                            ca*LSB, cb*LSB, value, int(k <= n < k+3*width)])
            q.append(point[1])
            digitized.append(value)
        q = q[radius-2:len(q)-radius+2]
        digitized = digitized[radius-2:len(digitized)-radius+2]
        smooth = np.convolve(q, [-3/35, 12/35, 17/35, 12/35, -3/35], mode="valid")
        selected = np.array(q[2:-2])
        results.append([max(selected), max(digitized[2:-2]), max(smooth),
                        int(np.argmax(selected)), phase])
    return (records, np.array(results),
            float(np.mean(initial[3:])-np.mean(initial[:3])), max_err)


def signed_scan(root, width, starts, waves, ticks, phase):
    """Matched event throughout. Varying polynomial filters are inverse witnesses only."""
    signals = {}
    for index, raw in waves.items():
        r, inductance, _, _ = motor(index)
        windows = np.array([np.arange(k-6, k+3*width+6) for k in starts[index]])
        a = np.exp(-r*phase/inductance)
        dq = raw[windows-1, 7:9, None]*a+raw[windows, 1:3, None]*(1-a)/r
        adc = read_abc(dq[:, :, 0], dq[:, :, 1])[2]
        signals[index] = np.stack([dq[:, :, 1], adc])
    path = root/f"signed_sg_h{width*100}.csv"
    summaries = []
    with path.open("x") as out:
        out.write("order,length,tick,phase_s,ideal1_H,ideal2_H,adc1_H,adc2_H\n")
        for degree in (2, 4, 6):
            for size in (5, 7, 9, 11, 13):
                if size < degree+2:
                    continue
                basis = np.vander(np.linspace(-1., 1., size), degree+1, increasing=True)
                weights = basis@np.linalg.solve(basis.T@basis, np.eye(degree+1)[0])
                predictions = []
                for index, signal in signals.items():
                    _, _, u1, u2 = motor(index)
                    first = 6-size//2
                    filtered = sum(c*signal[:, :, first+j:first+j+3*width]
                                   for j, c in enumerate(weights))
                    peak = filtered.max(axis=2)
                    gap = peak[:, 3:].mean(axis=1)-peak[:, :3].mean(axis=1)
                    if np.min(gap) < l.DELTA_MIN:
                        raise ValueError("unresolved peak contrast")
                    predictions.append(width*T*(u2-u1)/gap)
                table = np.array(predictions)
                target = np.array(list(REPORTED.values()))[:, None, None]
                worst = np.max(abs(table-target), axis=0)
                np.savetxt(out, np.column_stack((np.full(len(ticks), degree),
                           np.full(len(ticks), size), ticks, phase, *table[:, 0], *table[:, 1])),
                           delimiter=",")
                for p, method in enumerate(("ideal", "adc")):
                    n = int(np.argmin(worst[p]))
                    summaries.append(dict(
                        degree=degree, length=size, method=method, best_tick=int(ticks[n]),
                        phase_s=float(phase[n]), min_max_abs_H=float(worst[p, n]),
                        hits=int(np.count_nonzero(worst[p] <= ROUND)),
                        estimates_H=table[:, p, n].tolist(), weight_sum=float(sum(weights)),
                        negative_weight=float(-sum(v for v in weights if v < 0)),
                    ))
    return dict(file=path.name, sha256=digest(path), candidates=summaries)


def local_peaks(rows, width, size, degree, method):
    """Independent QR/SVD fit at every center, consuming native sub-tick readings."""
    radius = size//2
    column = {"adc": 10, "ideal": 5}[method]
    x = np.array(rows)[:, column].reshape(6, -1)
    design = np.vander(np.arange(-radius, radius+1), degree+1, increasing=True)
    fit = [np.linalg.lstsq(design, x[:, j:j+size].T, rcond=None)[0][0]
           for j in range(3*width)]
    return np.max(fit, axis=0), np.max(x[:, radius:-radius], axis=1)


def _summary(values, index, width, initial):
    r, _, u1, u2 = motor(index)
    plain = dict(u1=u1, u2=u2, h=width*T, i1=float(np.mean(values[:3])),
                 i2=float(np.mean(values[3:])))
    l.q_guard(plain)
    names = ["p"+str(g)+c for g in (1, 2) for c in "abc"]
    row = dict(zip(names, map(float, values), strict=True))
    row.update(u1=u1, u2=u2, h=width*T, d0=initial, r=r)
    return plain, row


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    streams, runs, stats = {}, {}, {}
    window, ticks, phase = events()
    where = {int(t): j for j, t in enumerate(ticks)}
    entries, model_data, legacy = [], [], []
    for width in (1, 2):
        h, group = width*T, f"h{width*100}"
        grids, starts, waves, info = {}, {}, {}, {}
        for i in l.MOTORS:
            tag = f"{group}_motor{i}"
            rows, _, meta = l.pulse_train(i, width)
            streams[tag] = archive_stream(
                root, tag, "time_s vd_v vq_v id_a iq_a next_d_a next_q_a exact_d_a exact_q_a",
                rows, "Prior native pulse_train, locked 100 us holds. Last columns exact RL.",
            )
            waves[i] = np.asarray(rows)
            starts[i] = [round(t/T) for t in meta["starts_s"]]
            grids[i] = event_grid(i, width, starts[i], waves[i], phase)
            path = root/(tag+"_grid.csv")
            np.savetxt(path, np.column_stack((ticks, phase, grids[i])), delimiter=",",
                       comments="", header="signed_ticks,phase_s,lo_A,hi_A,lo_adc_A,hi_adc_A")
            info[tag] = dict(bounds=bounds(i, h), starts_s=meta["starts_s"],
                             max_i_A=meta["max_current_a"], rated_A=meta["rated_current_a"],
                             native_max_error_A=meta["native_max_error_a"],
                             grid=path.name, grid_sha256=digest(path))
        continuous = [common_leads(h, pad) for pad in (1e-9, math.sqrt(3)*LSB)]
        analog, digital = [scan(grids, h, ticks, c) for c in (0, 2)]
        sg = signed_scan(root, width, starts, waves, ticks, phase)
        stats[group] = dict(motors=info, analog=analog, rounded=digital, continuous=continuous,
                            signed_grid=sg)
        for c in sg["candidates"]:
            if not c["hits"]:
                continue
            size, degree, method = c["length"], c["degree"], c["method"]
            pair = [c["best_tick"]]*2
            for i in l.MOTORS:
                tag = f"{group}_m{i}_sg{size}_{degree}_{method}"
                readings, _, initial, error = native_samples(
                    i, width, starts[i], waves[i], pair, size//2)
                streams[tag] = archive_stream(
                    root, tag, "time_s trigger_s vd_v vq_v id_a iq_a exact_d_a exact_q_a "
                    "adc_a_a adc_b_a reconstructed_q_a enabled", readings,
                    "Matched event inverse witness. Enabled window surrounded by half the "
                    "SG length on each side (floor). Centered offline after data capture.",
                )
                peaks, regular = local_peaks(readings, width, size, degree, method)
                s, row = _summary(peaks, i, width, initial)
                ref = c["estimates_H"][i-1]
                expected = (s["u2"]-s["u1"])*h/ref
                entries.append(dict(
                    tick=len(legacy), motor=i, width=width, stream=tag, role="inverse_filter",
                    observer=f"SG{size}_degree{degree}_{method}", ticks=pair, values=s,
                    max_sample_error_A=error, corrected=None, unfiltered_peaks_A=regular.tolist(),
                    filtered_peaks_A=peaks.tolist(),
                    analytical_grid_error_A=abs(s["i2"]-s["i1"]-expected),
                ))
                legacy.append(s)
                model_data.append(row)
        for i in l.MOTORS:
            plans = dict(matched=[100, 100], nearest=digital["closest_common"],
                         individual=digital["independent_example"][str(i)],
                         analog=analog["independent_example"][str(i)])
            r, true_l, _, _ = motor(i)
            for label, pair in plans.items():
                tag = f"{group}_motor{i}_{label}"
                raw, peaks, initial, error = native_samples(i, width, starts[i], waves[i], pair)
                streams[tag] = archive_stream(
                    root, tag, "time_s trigger_s vd_v vq_v id_a iq_a exact_d_a exact_q_a "
                    "adc_a_a adc_b_a reconstructed_q_a enabled", raw,
                    "Six local windows, t at close. Original and exact current, rounded shunts, "
                    "reconstructed q. Peak window enabled. Two samples of context each side.",
                )
                for j, observer in enumerate(("unfiltered", "rounded", "signed_sg5")):
                    values = peaks[:, j]
                    s, row = _summary(values, i, width, initial)
                    low, high = s["i1"], s["i2"]
                    ix = len(legacy)
                    legacy.append(s)
                    model_data.append(row)
                    check = corrected = None
                    if j < 2:
                        expected = [grids[i][where[t], 2*j+b] for b, t in enumerate(pair)]
                        check = float(max(abs(np.array([low, high])-expected)))
                    qualified = (j == 0 and pair[0] == pair[1] and
                                 np.all(peaks[:, 3] == width-1))
                    if qualified:
                        dt = float((width-1)*T+peaks[0, 4])
                        pole, induct = invert(s, initial, r, dt)
                        corrected = dict(time_s=dt, initial_gap_A=initial, pole=pole, L_H=induct,
                                         error_H=abs(induct-true_l))
                    entries.append(dict(tick=ix, motor=i, width=width, stream=tag,
                                        role=label, observer=observer, ticks=pair, values=s,
                                        max_sample_error_A=error, analytical_grid_error_A=check,
                                        corrected=corrected))
    legacy_spec = read_json(PAPER/"lan_lq_pulse.json")
    legacy_src = l.q_source()
    lan_lq_pulse.verify(legacy_spec, legacy_src)
    receipt, cols, rows = replay(root/"q_pulse", l.QTEXT, legacy_src, legacy_spec, legacy)
    runs["q_pulse"] = dict(receipt=receipt, scope="Legacy Lq arithmetic only")
    src = source()
    ticket, fields, computed = replay(root/"adc", TEXT, src, specification(src), model_data)
    errors, reference = [], []
    for item, old, new in zip(entries, rows, computed, strict=True):
        val = old[cols.index("output.Lq_est")]
        errors.append(abs(new[fields.index("output.Lq_est")]-val))
        if item["corrected"]:
            errors.append(abs(new[fields.index("output.decay")]-item["corrected"]["pole"]))
        item.update(Lq_H=val, match=bool(abs(val-REPORTED[item["motor"]]) <= ROUND))
        reference.append([item["tick"], val, new[fields.index("output.Lq_est")],
                          new[fields.index("output.decay")]])
    np.savetxt(root/"adc/independent.csv", reference, delimiter=",", comments="",
               header="tick,legacy_Lq_H,six_peak_Lq_H,conditional_pole")
    runs["adc"] = dict(receipt=ticket, max_legacy_or_pole_error=max(errors), entries=entries)
    checks = dict(
        native=all(c["max_sample_error_A"] < l.NATIVE_TOL for c in entries) and
               all(item["native_max_error_A"] < l.NATIVE_TOL for group in stats.values()
                   for item in group["motors"].values()),
        grid=all((c["analytical_grid_error_A"] or 0) < l.NATIVE_TOL for c in entries),
        original_kernel=max(errors) < 1e-11,
        conditional_inverse=all(c["corrected"] and c["corrected"]["error_H"] < 1e-10
                                for c in entries if c["role"] == "matched"
                                and c["observer"] == "unfiltered"),
        ambiguous_signed_filter=(
            sum(c["role"] == "inverse_filter" and c["match"] for c in entries) >= 4 and
            all(c["match"] for c in entries if c["role"] == "inverse_filter")),
        shared_event_excluded=all(t[mode]["common_pairs"] == 0 for t in stats.values()
                                  for mode in ("analog", "rounded")),
        common_ideal_excluded=all(t["continuous"][0]["possible_boxes"] == 0 for t in
                                  stats.values()),
        separate_choices=all(c["match"] for c in entries if (c["role"], c["observer"])
                             in {("individual", "rounded"), ("analog", "unfiltered")}),
    )
    settings = dict(
        motors={str(k): asdict(v) for k, v in l.MOTORS.items()}, bus_V=l.VDC,
        voltage_dq_V={str(k): v for k, v in l.LEVELS.items()}, T_s=T, h_s=[T, 2*T],
        acquisition=dict(adc_Hz=AD, tbclk_Hz=TB, acq_ps=ACQ, trigger_to_close_s=LATENCY,
                         phases=len(ticks), quiet_half_width_s=window, bits=12, range_A=RANGE,
                         step_A=LSB, shunts="a,b, simultaneous, ideal, no blanking"),
        negative_filter="Diagnostic signed Savitzky-Golay filters placed before peak search. "
                        "Centered, degree 2,4,6, odd sizes 5 to 13 with length >= degree+2. "
                        "Grid chosen to explore non-uniqueness. No inference of author filter.",
        test_interpretation="Continuous reset bound with conservative gap padding, plus "
                            "finite shared timer grid with native carry and rounded ADC. "
                            "Individual event examples are inverse fits to Table 2.",
        rated="Some ideal amplitudes exceed Table 1. Simulation only.",
        rounding_H=ROUND, substeps=4, old_pulse_digest=digest(l.QTEXT), results=stats,
    )
    return publish(root, __file__, l.DOI, runs, streams, settings, [
        "PWM zero vector, ADC trigger, shunt mapping, scale, peak window and filter absent.",
        "Matched-L correction assumes common rising time, known R and differential start current.",
        "No timing or calibration is assigned to the author. Synthetic test is not hardware data.",
    ], checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
