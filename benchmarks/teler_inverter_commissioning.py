"""Teler Fig.2 source display and conditional voltage-input timing witness."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.models.pmsm import MotorParameters

DOI = "10.2478/pead-2026-0002"
PDF = "2d029e926165cd1c5027bc3a6c961e13f84023beb3df9ca0cc838bbfefa56078"
RGB = "7506447e170afc93ebcaa7f9c26334eb65e80a1e5dcaea2fa84747be81cbf9e9"
R_IC, R_VCS, L, PSI, TD, COUT = 1.32, 1.38, 0.0397, 0.3484, 3.91e-6, 1.47e-9
RATED = 6.6
POINTS = (0.5, 1.0, 2.0, 3.0, 4.0, 5.0)
CORE = {
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "benchmarks/zhu_deadbeat_prediction.py": (
        "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected regular exact PDF")
    with path.open("rb") as f:
        data = f.read(13743814)
    if len(data) != 13743813 or sha(data) != PDF:
        raise ValueError("exact PDF differs")
    return data


def figure(path, rgb_path=None):
    data = pin(path)
    if rgb_path is not None:
        if rgb_path.is_symlink() or not rgb_path.is_file():
            raise ValueError("expected local exact RGB")
        with rgb_path.open("rb") as f:
            rgb = f.read(987 * 488 * 3 + 1)
        if len(rgb) != 987 * 488 * 3 or sha(rgb) != RGB:
            raise ValueError("source figure pixels differ")
        return display(np.frombuffer(rgb, dtype=np.uint8).reshape(488, 987, 3))
    import fitz

    with fitz.open(stream=data, filetype="pdf") as doc:
        if len(doc) != 18 or 117 not in {x[0] for x in doc[6].get_images()}:
            raise ValueError("source page aperture changed")
        pix = fitz.Pixmap(fitz.csRGB, fitz.Pixmap(doc, 117))
        if (pix.width, pix.height, pix.n) != (987, 488, 3) or sha(pix.samples) != RGB:
            raise ValueError("source figure pixels differ")
        return display(np.frombuffer(pix.samples, dtype=np.uint8).reshape(488, 987, 3))


def display(a):
    if a.shape != (488, 987, 3) or sha(a.tobytes()) != RGB:
        raise ValueError("source figure pixels differ")
    rows = []
    # Manual axes: x=136.5+157.1I; y=362±2 at zero, 20 V at 140±2.
    # Marginal x aperture ±4 px; y stroke extrema ±2 px. Legend interior
    # is excluded by disconnected monotone trace windows, not a fit.
    for i in POINTS:
        x = round(136.5 + 157.1 * i)
        pre_region = (35, 140) if i >= 2 else (140, 365)
        post_region = (245, 374)
        intervals = {}
        yrows = {}
        for name, c, (lo, hi) in (
            ("pre", (10, 114, 185), pre_region),
            ("post", (217, 86, 39), post_region),
        ):
            ys = np.nonzero(np.any(np.all(a[lo:hi, x - 4 : x + 5] == c, axis=2), axis=1))[0] + lo
            if len(ys) == 0 or int(ys[-1] - ys[0]) > 35:
                raise ValueError("ambiguous source trace")
            yrows[name] = [int(ys[0]), int(ys[-1])]
            # conservative independent endpoint and slope bounds, no clipping
            candidates = [
                (zero - y) / scale
                for zero in (360.0, 364.0)
                for y in (float(ys[0]) - 2, float(ys[-1]) + 2)
                for scale in (10.9, 11.3)
            ]
            intervals[name] = [min(candidates), max(candidates)]
        before, after = intervals["pre"], intervals["post"]
        delta = [before[0] - after[1], before[1] - after[0]]
        rows.append(
            dict(
                current_a=i,
                yrows=yrows,
                voltage_v=intervals,
                difference_v=delta,
                post_minus_ric_i_v=[v - R_IC * i for v in after],
                post_apparent_resistance_ohm=[v / i for v in after],
                conditional_vdc_per_s=[0.75 * v / TD for v in delta],
            )
        )
    return rows


def midpoint(a):
    return sum(a) / 2


def reference(i0, u, r, t):
    return i0 + (u / r - i0) * (-math.expm1(-r * t / L))


def native_one(i0, u, r, ts, *, one_hold=False):
    if not 0 <= i0 <= RATED or not 0 < ts <= 0.0005 or not math.isfinite(u):
        raise ValueError("engineering input guard")
    # Pole/inertia placeholders inert in locked electrical projection.
    motor = MotorParameters(r, L, L, PSI, 4, 0.001)
    h = SimpleNamespace(w=0.0, h=ts)
    y = np.array([i0, 0.0])
    euler = i0
    max_ref = 0.0
    hold_count = 0
    rejected = None
    for k in range(1 if one_hold else round(0.01 / ts)):
        y = advance_electrical(h, motor, y, k * ts, u, 0.0, 4)
        euler += ts / L * (u - r * euler)
        hold_count += 1
        ex = reference(i0, u, r, hold_count * ts)
        max_ref = max(max_ref, abs(float(y[0]) - ex))
        if abs(float(y[0])) > RATED:
            rejected = dict(first_violating_hold=hold_count, time_s=hold_count * ts)
            break
    return dict(
        initial_a=i0,
        voltage_v=u,
        resistance_ohm=r,
        period_s=ts,
        holds=hold_count,
        final_a=float(y[0]),
        final_q_a=float(y[1]),
        analytic_a=reference(i0, u, r, hold_count * ts),
        max_reference_error_a=max_ref,
        euler_a=euler,
        euler_minus_native_a=euler - float(y[0]),
        guard_stop=rejected,
    )


def native(rows):
    runs = []
    for row in rows:
        i = row["current_a"]
        pre, post = (midpoint(row["voltage_v"][k]) for k in ("pre", "post"))
        for ts in (0.0001, 0.0005):
            for mode, u, r in (
                ("physical_ic_equilibrium", R_IC * i, R_IC),
                ("vcs_ideal_terminal_voltage", R_IC * i, R_VCS),
                ("vcs_post_reference_lower", row["voltage_v"]["post"][0], R_VCS),
                ("vcs_post_reference_upper", row["voltage_v"]["post"][1], R_VCS),
                ("vcs_pre_wrong_port", pre, R_VCS),
                ("vcs_pre_lower", row["voltage_v"]["pre"][0], R_VCS),
                ("vcs_pre_upper", row["voltage_v"]["pre"][1], R_VCS),
                ("vcs_reversed_correction", 2 * pre - post, R_VCS),
            ):
                runs.append(dict(mode=mode, **native_one(i, u, r, ts)))
    return runs


def epoch_witness(rows):
    # Stipulated command-reference change from two static source display points;
    # no claim source applied a 1A→4A transient or used these epochs.
    u_old = midpoint(rows[1]["voltage_v"]["post"])
    u_new = midpoint(rows[4]["voltage_v"]["post"])
    out = []
    for ts in (0.0001, 0.0005):
        same = native_one(1.0, u_new, R_VCS, ts, one_hold=True)
        stale = native_one(1.0, u_old, R_VCS, ts, one_hold=True)
        delta = same["final_a"] - stale["final_a"]
        independent = (u_new - u_old) / R_VCS * (-math.expm1(-R_VCS * ts / L))
        out.append(
            dict(
                period_s=ts,
                aligned_a=same["final_a"],
                stale_a=stale["final_a"],
                difference_a=delta,
                analytic_difference_a=independent,
                reference_error_a=abs(delta - independent),
            )
        )
    return out


def inverse_timing(rows):
    # Fixed-sign *ideal conditional* phase-neutral voltage loss:
    # [+, -, -] leg errors with common-mode removed => 4/3*Vdc*Td/T.
    # No actual bus, topology epoch, pulse overlap, or Bedetti equations.
    ratios = [r["conditional_vdc_per_s"] for r in rows]
    high = [max(r[0] for r in ratios[3:]), min(r[1] for r in ratios[3:])]
    all_band = [max(r[0] for r in ratios), min(r[1] for r in ratios)]
    # Equivalent capacitor constant-current traversal is an illustrative
    # charge balance only, not original nonlinear Coss law/model.
    ts_cases = []
    for t in (50e-6, 100e-6, 500e-6):
        dv = [high[0] * t, high[1] * t]
        ts_cases.append(
            dict(
                period_s=t,
                bus_v_bounds=dv,
                conditional_charge_threshold_a=[COUT * v / TD for v in dv],
            )
        )
    return dict(
        high_current_intersection_v_per_s=high,
        high_current_intersection_nonempty=high[0] <= high[1],
        all_current_intersection_v_per_s=all_band,
        all_current_intersection_nonempty=all_band[0] <= all_band[1],
        equivalent_pairs=ts_cases,
        sign_reversed_inferred_positive_bus_possible=any(r[0] <= 0 for r in ratios),
    )


def result(path, rgb_path=None):
    root = Path(__file__).resolve().parents[1]
    for p, d in CORE.items():
        if sha((root / p).read_bytes()) != d:
            raise ValueError("core pin differs")
    rows = figure(path, rgb_path)
    runs = native(rows)
    epoch = epoch_witness(rows)
    return dict(
        doi=DOI,
        pdf_sha256=PDF,
        figure_rgb_sha256=RGB,
        figure_page=7,
        source_edition="publisher VOR CC BY 4.0",
        source_conditions=dict(
            R_IC_ohm=R_IC,
            R_VCS_ohm=R_VCS,
            L_H=L,
            flux_Wb=PSI,
            deadtime_s=TD,
            Cout_F=COUT,
            source_post_4A_voltage_V=5.4,
            rated_current_A=RATED,
        ),
        scope=(
            "positive-current display only; conditional locked voltage-input witness, "
            "not author inverter, timing, observer, or hardware"
        ),
        source_display=rows,
        inverse_timing=inverse_timing(rows),
        native=runs,
        epoch_witness=epoch,
        epoch_witness_native_holds=2 * len(epoch),
        native_case_count=len(runs),
        native_hold_count=sum(r["holds"] for r in runs),
        native_guard_stops=sum(r["guard_stop"] is not None for r in runs),
        native_reference_max_error_a=max(r["max_reference_error_a"] for r in runs),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--rgb", type=Path, help="operator-local exact decoded RGB, optional")
    a = p.parse_args()
    output_paths(a.output)
    payload = result(a.pdf, a.rgb)
    raw = (json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    receipt = (
        json.dumps(
            dict(
                doi=DOI,
                source_sha256=PDF,
                result_sha256=sha(raw),
                entry_sha256=sha(Path(__file__).read_bytes()),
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
