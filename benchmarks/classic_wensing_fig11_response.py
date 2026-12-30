"""Wensing Fig11 exact display rise-time and single-mode holdout audit."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.multiphysics import rk4

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1109/TRO.2016.2640183"
PDF_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
PDF_BYTES = 4871537
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PATHS = {
    "command": ((6, 7), (0.0, 0.0, 0.0)),
    "estimated_motor": ((3, 4), (1.0, 0.0, 0.0)),
    "external_force": ((9, 10), (0.30998703837394714, 0.5059891939163208, 0.7409933805465698)),
}
THRESHOLDS = ((5, 95), (10, 90), (15, 85), (20, 80))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_paths(path):
    import fitz

    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Wensing PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA or not raw.startswith(b"%PDF-"):
        raise ValueError("Wensing original PDF identity differs")
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 14 or tuple(doc[9].rect) != (0.0, 0.0, 612.0, 792.0):
            raise ValueError("source edition differs")
        ds = doc[9].get_drawings()
    if len(ds) != 69:
        raise ValueError("source path inventory differs")
    x0, x100 = ds[31]["rect"].x0, ds[30]["rect"].x0
    y0, y160 = ds[14]["rect"].y0, ds[12]["rect"].y0
    if not (148 < x100 - x0 < 149 and 121 < y0 - y160 < 123):
        raise ValueError("source axis calibration differs")
    traces = {}
    for label, (indices, color) in PATHS.items():
        rows = []
        for i in indices:
            d = ds[i]
            if d["color"] != color or len(d["items"]) != 199:
                raise ValueError("source visible path identity differs")
            for typ, a, b in d["items"]:
                if typ != "l":
                    raise ValueError("source visible segment not linear")
                start = (float(a.x), float(a.y))
                end = (float(b.x), float(b.y))
                if not rows:
                    rows.append(start)
                elif rows[-1] != start:
                    raise ValueError("source path discontinuity")
                rows.append(end)
        a = np.asarray(rows)
        if len(a) != 399 or not np.all(np.diff(a[:, 0]) > 0):
            raise ValueError("source visible path epochs differ")
        traces[label] = a
    return traces, (x0, x100, y0, y160)


def calibrate(points, anchors):
    x0, x100, y0, y160 = anchors
    return np.column_stack(
        ((points[:, 0] - x0) * 100 / (x100 - x0), (y0 - points[:, 1]) * 160 / (y0 - y160))
    )


def crossing(a, level):
    if not math.isfinite(level):
        raise ValueError("nonfinite force threshold")
    ii = np.flatnonzero((a[:-1, 1] < level) & (a[1:, 1] >= level) & (a[:-1, 0] >= 10))
    if not len(ii):
        raise ValueError("source upward crossing missing")
    i = int(ii[0])
    return float(a[i, 0] + (level - a[i, 1]) * (a[i + 1, 0] - a[i, 0]) / (a[i + 1, 1] - a[i, 1]))


def interval(v):
    v = list(v)
    return [float(min(v)), float(max(v))]


def source_metrics(paths, anchors):
    nominal = {k: calibrate(a, anchors) for k, a in paths.items()}
    rows = {}
    x0, x100, y0, y160 = anchors
    for name, points in paths.items():
        a = nominal[name]
        out = {}
        for lo, hi in THRESHOLDS:
            values = []
            # ±0.3 point anchors independently; ±0.3 point equivalent force ink,
            # independent crossing time localization ±0.1 point.
            for xa in (-0.3, 0.3):
                for xb in (-0.3, 0.3):
                    for ya in (-0.3, 0.3):
                        for yb in (-0.3, 0.3):
                            v = calibrate(points, (x0 + xa, x100 + xb, y0 + ya, y160 + yb))
                            for low_offset in (-0.4, 0.4):
                                for high_offset in (-0.4, 0.4):
                                    d = crossing(v, hi + high_offset) - crossing(v, lo + low_offset)
                                    pad = 0.2 * 100 / (x100 + xb - x0 - xa)
                                    values.extend((d - pad, d + pad))
            out[f"{lo}_{hi}"] = dict(
                center_ms=crossing(a, hi) - crossing(a, lo), display_interval_ms=interval(values)
            )
        rows[name] = dict(rise=out, midpoint_ms=crossing(a, 50))
    return rows, nominal


def step_parameters(peak, peak_time, command_time):
    if not 100 < peak < 200 or not peak_time > command_time:
        raise ValueError("not an underdamped first-peak fixture")
    mp = peak / 100 - 1
    log = -math.log(mp)
    zeta = log / math.sqrt(math.pi**2 + log**2)
    wd = math.pi / ((peak_time - command_time) * 0.001)
    wn = wd / math.sqrt(1 - zeta * zeta)
    return zeta, wn, wd, mp


def analytic(t, origin, zeta, wn, wd):
    u = max(0.0, t - origin)
    return 100 * (
        1 - math.exp(-zeta * wn * u) * (math.cos(wd * u) + zeta * wn / wd * math.sin(wd * u))
    )


def response_fit(trace, command_mid):
    def feature(lo, hi, is_max):
        cut = trace[(trace[:, 0] >= lo) & (trace[:, 0] <= hi)]
        i = (np.argmax if is_max else np.argmin)(cut[:, 1])
        return [float(cut[i, 0]), float(cut[i, 1])]

    peak = feature(20, 38, True)
    trough = feature(38, 50, False)
    next_peak = feature(50, 65, True)
    zeta, wn, wd, mp = step_parameters(peak[1], peak[0], command_mid)
    origin = command_mid * 0.001
    pred_trough = [command_mid + 2 * math.pi / wd * 1000, 100 * (1 - mp**2)]
    pred_next = [command_mid + 3 * math.pi / wd * 1000, 100 * (1 + mp**3)]
    # Existing OEAL RK4 under explicit ideal step origin, no author sample clock.
    dt = 0.00005
    state = np.zeros(2)
    err = 0.0

    def rhs(_, x):
        return np.array([x[1], wn * wn * (100 - x[0]) - 2 * zeta * wn * x[1]])

    for n in range(1800):
        t = origin + n * dt
        err = max(err, abs(float(state[0]) - analytic(t, origin, zeta, wn, wd)))
        state = rk4(rhs, t, state, dt)
    # Exact -3dB of the fitted unity-gain 2nd order model, not measured FRF.
    a = 4 * zeta * zeta - 2
    u = (-a + math.sqrt(a * a + 4)) / 2
    cutoff = wn * math.sqrt(u) / (2 * math.pi)

    def crossing_model(level):
        lo, hi = origin, peak[0] * 0.001
        for _ in range(50):
            mid = (lo + hi) / 2
            if analytic(mid, origin, zeta, wn, wd) < level:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    model_rise = 1000 * (crossing_model(90) - crossing_model(10))
    # Sensitivity rather than point-fit claim: independent ±2N first peak,
    # ±1ms peak time, ±.2ms command epoch; no use of later hold-outs.
    variants = []
    for df in (-2.0, 0.0, 2.0):
        for dt_peak in (-1.0, 0.0, 1.0):
            for dt_origin in (-0.2, 0.0, 0.2):
                _, _, wdi, mpi = step_parameters(
                    peak[1] + df, peak[0] + dt_peak, command_mid + dt_origin
                )
                variants.append(
                    (
                        command_mid + dt_origin + 2 * math.pi / wdi * 1000,
                        100 * (1 - mpi**2),
                        command_mid + dt_origin + 3 * math.pi / wdi * 1000,
                        100 * (1 + mpi**3),
                    )
                )
    sensitivity = dict(
        trough_time_ms=interval(v[0] for v in variants),
        trough_force_N=interval(v[1] for v in variants),
        next_peak_time_ms=interval(v[2] for v in variants),
        next_peak_force_N=interval(v[3] for v in variants),
    )

    def mismatch(obs, pred):
        return dict(
            time_error_ms=pred[0] - obs[0],
            force_error_N=pred[1] - obs[1],
            outside_display_1ms_2N=abs(pred[0] - obs[0]) > 1 or abs(pred[1] - obs[1]) > 2,
        )

    return dict(
        fitted_from_first_peak=peak,
        command_midpoint_ms=command_mid,
        zeta=zeta,
        natural_hz=wn / (2 * math.pi),
        damped_hz=wd / (2 * math.pi),
        conditional_3db_hz=cutoff,
        conditional_10_90_rise_ms=model_rise,
        conditional_rise_formula_bw_hz=350 / model_rise,
        fit_sensitivity_27_cases=sensitivity,
        native_rk4_ticks=1800,
        native_step_s=dt,
        independent_analytic_error_N=err,
        observed_later_trough=trough,
        predicted_next_trough=pred_trough,
        trough_comparison=mismatch(trough, pred_trough),
        observed_later_peak=next_peak,
        predicted_second_peak=pred_next,
        second_peak_comparison=mismatch(next_peak, pred_next),
    )


def build(path):
    if sha((ROOT / "src/oeal/multiphysics.py").read_bytes()) != CORE_SHA:
        raise ValueError("reviewed OEAL RK4 identity differs")
    paths, anchors = load_paths(path)
    metrics, nominal = source_metrics(paths, anchors)
    table = {
        "estimated_motor": dict(reported_rise_ms=0.875, reported_bw_hz=400.0),
        "external_force": dict(reported_rise_ms=3.38, reported_bw_hz=103.7),
    }
    for k, item in table.items():
        item["rise_formula_bw_hz"] = 350 / item["reported_rise_ms"]
        item["visible_10_90_formula_bw_hz"] = 350 / metrics[k]["rise"]["10_90"]["center_ms"]
        item["threshold_overlap"] = {
            name: v["display_interval_ms"][0]
            <= item["reported_rise_ms"]
            <= v["display_interval_ms"][1]
            for name, v in metrics[k]["rise"].items()
        }
    fit = response_fit(nominal["external_force"], metrics["command"]["midpoint_ms"])
    return dict(
        schema="oeal.classic-wensing-fig11-response/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        native_code_sha256=CORE_SHA,
        display_metrics=metrics,
        source_table=table,
        conditional_single_mode_fit=fit,
        scope=(
            "source display vector paths, not raw acquired samples; Table I current vs "
            "current-derived force trace not asserted identical; no independent FRF"
        ),
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    data = json.dumps(build(args.source_pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    with args.out.open("x", encoding="utf8") as f:
        f.write(data)


if __name__ == "__main__":
    main()
