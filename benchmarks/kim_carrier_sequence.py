"""Kim/Han actual Fig19/20/23 display and conditional multi-carrier sampling."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks import kim_single_shunt_hfi as prior
from benchmarks.reproduce_hu_fscd import advance_electrical
from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.transforms import clarke, inverse_clarke, inverse_park

DOI = prior.DOI
PDF = prior.PDF_SHA
PAGES = {
    17: "d8625b6a1ed09fb4eb52d38c645cfb3586325d6bd4ed1aecfaf791d109b9a9b8",
    19: "93855bf7d6a65b4175bae4afef3ed5ddaea736113928eb6f621ec4c851e097fb",
}
R, Ld, Lq, psi, W, TS = prior.R, prior.LD, prior.LQ, prior.FLUX, prior.W, prior.TS
BUS, MIN = prior.BUS, prior.TMIN
# ruff: noqa: E501
CORE = {
    "benchmarks/kim_single_shunt_hfi.py": "15c347e05127409b09df4dd42d950e895b26b13299d574f30ef0ef9cc3a3db0d",
    "benchmarks/reproduce_hu_fscd.py": "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "benchmarks/zhu_deadbeat_prediction.py": "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
CONFIG = {
    "pvi4": dict(
        page=17,
        fig=19,
        load=0.5,
        periods=4,
        center=(234, 264, 294, 325, 355, 386, 416, 447, 477, 507),
        plateau_y=(1218, 1260),
        blue=(540, 1090, 829, 1134),
        zero=1116,
        amp_px=(12, 16),
        time_px=(28, 33),
    ),
    "pvi2": dict(
        page=17,
        fig=20,
        load=1.0,
        periods=2,
        center=(237, 267, 297, 327, 357, 388, 418, 448, 478, 508),
        plateau_y=(2070, 2105),
        blue=(540, 1940, 829, 1976),
        zero=1960,
        amp_px=(12, 16),
        time_px=(28, 33),
    ),
    "rvi3": dict(
        page=19,
        fig=23,
        load=1.0,
        periods=3,
        center=(960, 1027, 1092, 1158, 1223, 1288, 1354, 1419, 1485, 1550),
        plateau_y=(810, 838),
        blue=(1040, 779, 1448, 798),
        zero=787,
        amp_px=(12, 17),
        time_px=(61, 69),
    ),
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pin(pdf):
    if pdf.is_symlink() or not pdf.is_file():
        raise ValueError("exact source PDF required")
    with pdf.open("rb") as f:
        data = f.read(9045337)
    if len(data) != 9045336 or sha(data) != PDF:
        raise ValueError("exact source PDF required")
    return data


def pages(pdf, local=None):
    data = pin(pdf)
    out = {}
    if local is None:
        import fitz

        with fitz.open(stream=data, filetype="pdf") as d:
            for k in PAGES:
                p = d[k - 1].get_pixmap(matrix=fitz.Matrix(3, 3), alpha=False)
                if (p.width, p.height, p.n) != (1786, 2526, 3):
                    raise ValueError("page aperture differs")
                out[k] = p.samples
    else:
        for k in PAGES:
            p = local / f"page-{k}.rgb"
            if p.is_symlink() or not p.is_file():
                raise ValueError("exact local page required")
            with p.open("rb") as f:
                out[k] = f.read(1786 * 2526 * 3 + 1)
    for k, v in out.items():
        if len(v) != 1786 * 2526 * 3 or sha(v) != PAGES[k]:
            raise ValueError("page pixel identity differs")
    return {k: np.frombuffer(v, dtype=np.uint8).reshape(2526, 1786, 3) for k, v in out.items()}


def colored_rows(a, x, y0, y1, color, dx=0):
    v = a[y0:y1, x - dx : x + dx + 1].astype(np.int16)
    r, g, b = (v[:, :, k] for k in range(3))
    if color == "pink":
        m = (r > g + 15) & (b > g + 5) & (r > b + 5)
    elif color == "yellow":
        m = (r > b + 12) & (g > b + 5) & (g > r - 65)
    else:
        raise ValueError("unsupported color")
    return np.nonzero(np.any(m, axis=1))[0] + y0


def source_display(p):
    out = {}
    for name, c in CONFIG.items():
        a = p[c["page"]]
        y0, y1 = c["plateau_y"]
        med = []
        plato = []
        for x in c["center"]:
            pink = colored_rows(a, x, y0, y1, "pink", 3)
            yel = colored_rows(a, x, y0, y1, "yellow", 3)
            if len(pink) == 0:
                raise ValueError("missing plateau")
            center = float(np.median(pink))
            med.append(center)
            plato.append(
                dict(
                    x=x,
                    pink_rows=[int(pink[0]), int(pink[-1])],
                    yellow_rows=[int(yel[0]), int(yel[-1])] if len(yel) else None,
                    visible_difference_pixels=float(np.median(yel) - center) if len(yel) else None,
                )
            )
        # Find transition by midpoint level in each pair of visible plateaus.
        edges = []
        for x0, x1, y_a, y_b in zip(
            c["center"][:-1], c["center"][1:], med[:-1], med[1:], strict=True
        ):
            if abs(y_b - y_a) < 4:
                edges.append(None)
                continue
            mid = (y_a + y_b) / 2
            first = None
            for x in range(x0 + 4, x1 - 3):
                pix = colored_rows(a, x, y0, y1, "pink")
                if len(pix) and (float(np.median(pix)) - mid) * (y_b - y_a) >= 0:
                    first = x
                    break
            edges.append(first)
        spacing = []
        for x0, x1 in zip(edges[:-1], edges[1:], strict=True):
            if x0 is None or x1 is None:
                spacing.append(None)
                continue
            spacing.append(
                [(x1 - x0 - 4) * 200 / c["time_px"][1], (x1 - x0 + 4) * 200 / c["time_px"][0]]
            )
        n = c["periods"]
        # repeated pattern at matching transition type, not raw timestamps
        cycle = []
        for k in range(len(edges) - n):
            if edges[k + n] is None or edges[k] is None:
                cycle.append(None)
                continue
            dx = edges[k + n] - edges[k]
            cycle.append([(dx - 4) * 200 / c["time_px"][1], (dx + 4) * 200 / c["time_px"][0]])
        x0, y0, x1, y1 = c["blue"]
        v = a[y0:y1, x0:x1].astype(np.int16)
        r, g, b = (v[:, :, k] for k in range(3))
        m = (b > r + 25) & (b > g + 25) & (r < 140) & (g < 140)
        yy, xx = np.nonzero(m)
        if len(yy) == 0 or yy.min() == 0 or yy.max() == y1 - y0 - 1:
            raise ValueError("blue aperture truncated")
        lo, hi = int(yy.min() + y0), int(yy.max() + y0)
        peak = max(abs(lo - c["zero"]), abs(hi - c["zero"]))
        out[name] = dict(
            figure=c["fig"],
            load_fraction=c["load"],
            source_injection_periods=n,
            plateau=plato,
            detected_edges_x=edges,
            spacing_us_bounds=spacing,
            repeat_cycle_us_bounds=cycle,
            blue_rows=[lo, hi],
            blue_ink_count=len(yy),
            displayed_error_peak_a_bounds=[
                max(0, peak - 3) * 0.8 / c["amp_px"][1],
                (peak + 3) * 0.8 / c["amp_px"][0],
            ],
        )
    return out


def v_mvi(v, proposed):
    # Explicit geometric candidate: nearest adjacent sector with two active
    # dwells >= Tmin; source proprietary selector not available.
    angle = math.atan2(v[1], v[0]) % math.tau
    s = int(angle / (math.pi / 3)) % 6
    unit = (
        np.array(
            [
                [math.cos(s * math.pi / 3), math.cos((s + 1) * math.pi / 3)],
                [math.sin(s * math.pi / 3), math.sin((s + 1) * math.pi / 3)],
            ]
        )
        * 2
        * BUS
        / 3
    )
    frac = np.linalg.solve(unit, v)
    minimum = MIN / (TS / 2)
    frac = np.array([minimum, minimum]) if proposed else np.maximum(frac, minimum)
    if frac.sum() > 1 + 1e-12:
        raise ValueError("candidate MVI infeasible")
    return unit @ frac


def command(mode, k, theta, iq):
    fundamental = np.array(inverse_park(-W * Lq * iq, R * iq + W * psi, theta))
    if mode == "rvi3":
        h, _, _ = prior.rvi_geometry(50.0, 50.0, (60, 180, 300)[k % 3])
        return 2 * fundamental, 2 * h, fundamental + h
    n = CONFIG[mode]["periods"]
    sign = 1 if k % n < n // 2 else -1
    h = 50 * sign * np.array([math.cos(theta), math.sin(theta)])
    desired = fundamental + h
    meas = v_mvi(fundamental if mode == "pvi2" else desired, mode == "pvi2")
    return 2 * desired - meas, meas, desired


def independent(i, t, u, h):
    # Augmented rotating forcing [id, iq, cos(theta), sin(theta), 1].
    va, vb = u
    m = np.array(
        [
            [-R / Ld, W * Lq / Ld, va / Ld, vb / Ld, 0.0],
            [-W * Ld / Lq, -R / Lq, vb / Lq, -va / Lq, -W * psi / Lq],
            [0.0, 0.0, 0.0, -W, 0.0],
            [0.0, 0.0, W, 0.0, 0.0],
            [0.0, 0.0, 0.0, 0.0, 0.0],
        ]
    )
    x = np.array([*i, math.cos(W * t), math.sin(W * t), 1.0])
    term = x.copy()
    y = x.copy()
    for k in range(1, 25):
        term = (m @ term) * (h / k)
        y += term
    if np.max(abs(term)) > 1e-14:
        raise ValueError("independent series not converged")
    return y[:2]


def carrier(mode, k, iq, i, t, offset, polarity, adc):
    if not 0 < adc < MIN - prior.DEAD:
        raise ValueError("conditional ADC aperture rejected")
    comp, meas, desired = command(mode, k, W * t, iq)
    first = prior.half_schedule(comp, polarity=polarity)
    second = prior.half_schedule(meas, measure=True, offset=offset, polarity=polarity)
    active = [(s, d) for s, d in second if sum(s) in (1, 2)]
    if len(active) != 2 or min(d for _, d in active) < MIN - 1e-12:
        raise ValueError("sampling window reject")
    start = t
    samples = []
    native = np.array(i)
    parity = 0.0
    volt = np.zeros(2)
    holds = 0
    for measurement, seq in ((False, first), (True, second)):
        for s, d in seq:
            u = np.array(clarke(*s)[:2]) * BUS
            volt += u * d
            apert = measurement and sum(s) in (1, 2)
            parts = [d - adc, adc] if apert else [d]
            for j, h in enumerate(parts):
                ref = independent(native, t, u, h)
                native = advance_electrical(
                    SimpleNamespace(w=W, h=h), prior.MOTOR, native, t, *u, 4
                )
                parity = max(parity, float(np.max(abs(native - ref))))
                t += h
                holds += 1
                if apert and j == 0:
                    abc = np.array(inverse_clarke(*inverse_park(*native, W * t)))
                    samples.append((s, float(np.dot(s, abc)), t - start, abc))
        if not measurement:
            midpoint = np.array(inverse_clarke(*inverse_park(*native, W * t)))
    A = np.array([samples[0][0], samples[1][0], [1, 1, 1]])
    rec = np.linalg.solve(A, [samples[0][1], samples[1][1], 0.0])
    second_true = samples[1][3]
    return (
        native,
        t,
        rec,
        midpoint,
        second_true,
        dict(
            parity=parity,
            holds=holds,
            volt_s_error=float(np.max(abs(volt - TS * desired))),
            spacing_us=(samples[1][2] - samples[0][2]) * 1e6,
            sample1_us=samples[0][2] * 1e6,
            sample2_us=samples[1][2] * 1e6,
        ),
    )


def sequence(mode, load, iq_policy, offset, polarity, adc, count=834):
    if mode not in CONFIG or not 0 <= load <= 1 or type(count) is not int or not 1 <= count <= 834:
        raise ValueError("conditional sequence domain rejected")
    if iq_policy == "torque":
        iq = load * 2.3 / (1.5 * prior.P * psi)
    elif iq_policy == "rated_current":
        iq = load * math.sqrt(2) * 2.97
    else:
        raise ValueError("unknown conditional current policy")
    i = np.array([0.0, iq])
    t = 0.0
    prev_rec = prev_mid = None
    ea = []
    eb = []
    stale = []
    increment = []
    spacings = []
    starts = []
    ends = []
    parity = volt = 0.0
    holds = 0
    rejected = None
    exceeded = 0
    for k in range(count):
        try:
            i, t, rec, mid, late, m = carrier(mode, k, iq, i, t, offset, polarity, adc)
        except ValueError as e:
            rejected = dict(tick=k, reason=str(e))
            break
        holds += m["holds"]
        parity = max(parity, m["parity"])
        volt = max(volt, m["volt_s_error"])
        ea.append(float(rec[0] - mid[0]))
        eb.append(float(rec[0] - late[0]))
        spacings.append(m["spacing_us"])
        starts.append(m["sample1_us"])
        ends.append(m["sample2_us"])
        if prev_rec is not None:
            stale.append(float(prev_rec[0] - mid[0]))
            increment.append(float((rec[0] - prev_rec[0]) - (mid[0] - prev_mid[0])))
        prev_rec, prev_mid = rec, mid
        exceeded += int(np.linalg.norm(i) > math.sqrt(2) * 2.97)
        if np.linalg.norm(i) > 2 * math.sqrt(2) * 2.97:
            rejected = dict(tick=k, reason="conditional doubled-rated vector guard")
            break

    def metrics(a):
        return (
            dict(peak=float(np.max(abs(np.array(a)))), rms=float(np.sqrt(np.mean(np.square(a)))))
            if a
            else None
        )

    return dict(
        mode=mode,
        load_fraction=load,
        iq_policy=iq_policy,
        offset=offset,
        polarity=polarity,
        adc_us=adc * 1e6,
        initial_iq_a=iq,
        completed_periods=len(ea),
        native_holds=holds,
        rejected=rejected,
        max_local_reference_a=parity,
        max_volt_s_error=volt,
        above_rated_vector_periods=exceeded,
        midpoint_a=metrics(ea),
        late_a=metrics(eb),
        stale_a=metrics(stale),
        increment_a=metrics(increment),
        spacing_us=[min(spacings), max(spacings)] if spacings else None,
        sample1_us=[min(starts), max(starts)] if starts else None,
        sample2_us=[min(ends), max(ends)] if ends else None,
    )


def run(pdf, local=None):
    root = Path(__file__).resolve().parents[1]
    if any(sha((root / p).read_bytes()) != h for p, h in CORE.items()):
        raise ValueError("core pin differs")
    source = source_display(pages(pdf, local))
    rows = []
    for mode in CONFIG:
        for offset, polarity, adc in (
            (mode != "pvi4", "below", 1e-6),
            (mode != "pvi4", "above_inverted_threshold", 1e-6),
            (False, "below", 3e-6),
        ):
            # Source torque-based assumption; separate rated-current alternative
            # and crossed-load condition at source offset and below comparator.
            rows.append(sequence(mode, CONFIG[mode]["load"], "torque", offset, polarity, adc))
        rows.append(
            sequence(mode, CONFIG[mode]["load"], "rated_current", mode != "pvi4", "below", 1e-6)
        )
        rows.append(
            sequence(mode, 1.5 - CONFIG[mode]["load"], "torque", mode != "pvi4", "below", 1e-6)
        )
    for row in rows:
        bounds = source[row["mode"]]["displayed_error_peak_a_bounds"]
        eligible = row["load_fraction"] == CONFIG[row["mode"]]["load"] and row["rejected"] is None
        row["source_display_peak_numeric_overlap"] = {
            k: (
                bounds[0] <= row[k]["peak"] <= bounds[1]
                if eligible and row[k] is not None
                else None
            )
            for k in ("midpoint_a", "late_a", "stale_a")
        }
    return dict(
        doi=DOI,
        pdf_sha256=PDF,
        page_rgb_sha256=PAGES,
        scope=(
            "source display vs conditional open-loop native sequence; "
            "actual author current/ADC/PWM epochs and PLL not inferred"
        ),
        display=source,
        source_conditions=dict(
            switch_period_s=TS,
            Vdc_V=BUS,
            deadtime_s=prior.DEAD,
            Tmin_s=MIN,
            R_ohm=R,
            Ld_H=Ld,
            Lq_H=Lq,
            flux_Wb=psi,
            pole_pairs=prior.P,
            mechanical_rpm=90,
            nominal_injection_V=50,
            rated_current_rms_A=2.97,
            rated_load_label_Nm=2.3,
        ),
        conditional_sequence_period_count=834,
        native=rows,
        native_cases=len(rows),
        native_periods=sum(a["completed_periods"] for a in rows),
        native_holds=sum(a["native_holds"] for a in rows),
        native_guard_stops=sum(a["rejected"] is not None for a in rows),
        independent_max_a=max(a["max_local_reference_a"] for a in rows),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--pages", type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    output_paths(a.output)
    r = run(a.pdf, a.pages)
    raw = (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    receipt = (
        json.dumps(
            dict(
                doi=DOI,
                source_sha256=PDF,
                result_sha256=sha(raw),
                entry_sha256=sha(Path(__file__).read_bytes()),
                prior_sha256=sha(Path(prior.__file__).read_bytes()),
                core_sha256=CORE,
            ),
            sort_keys=True,
            indent=2,
        )
        + "\n"
    ).encode()
    publish(a.output, raw, receipt)


if __name__ == "__main__":
    main()
