"""Fixed24 Sun Fig9 displayed speed and independent conditional load impulse."""

# ruff: noqa: E501
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4

DOI = "10.1109/TIE.2025.3552258"
PDF = "9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17"
PAGES = {
    6: "1a754c4dfbbfcee94ab2ffcaa4201569d02afeff52597a579df0a5ae5212f19f",
    7: "9c153795787ee0f382fd0241e53b3a6ed25c859bf991e8200a031623f2c62ab3",
}
R, L, PSI, P, J, BUS, T = 0.3, 0.00029, 0.1, 16, 0.02, 311.0, 0.0001
KT = 1.5 * P * PSI
MOTOR = MotorParameters(R, L, L, PSI, P, J)
CORE = {
    "benchmarks/zhu_deadbeat_prediction.py": "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
# Image pixels, not raw samples. Main Fig9 axis x0≈286, y400≈299.
BOXES = {
    "baseline": (370, 510, 292, 306),
    "event": (520, 570, 293, 316),
    "after_015s_relative_to_event_display": (540, 546, 293, 316),
    "after_04s_relative_to_event_display": (560, 566, 293, 316),
    "late": (600, 758, 292, 306),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_pages(pdf, root=None):
    if pdf.is_symlink() or not pdf.is_file():
        raise ValueError("exact operator-local Sun PDF required")
    with pdf.open("rb") as f:
        data = f.read(6566356)
    if len(data) != 6566355 or sha(data) != PDF:
        raise ValueError("exact operator-local Sun PDF differs")
    out = {}
    if root is None:
        import fitz

        with fitz.open(stream=data, filetype="pdf") as d:
            for k in PAGES:
                p = d[k - 1].get_pixmap(matrix=fitz.Matrix(3, 3), alpha=False)
                if (p.width, p.height, p.n) != (1782, 2376, 3):
                    raise ValueError("Sun page aperture differs")
                out[k] = p.samples
    else:
        for k in PAGES:
            p = root / f"page-{k}.rgb"
            if p.is_symlink() or not p.is_file():
                raise ValueError("exact local Sun page required")
            with p.open("rb") as f:
                out[k] = f.read(1782 * 2376 * 3 + 1)
    for k, b in out.items():
        if len(b) != 1782 * 2376 * 3 or sha(b) != PAGES[k]:
            raise ValueError("Sun page pixel identity differs")
    return np.frombuffer(out[7], dtype=np.uint8).reshape(2376, 1782, 3)


def x_bounds(x0, x1):
    return [(x0 - 1.5 - 287.5) / 810, (x1 + 1.5 - 284.5) / 805]


def y_bounds(lo, hi):
    vals = [
        400 + (zero - y) / scale
        for zero in (297.5, 300.5)
        for y in (lo - 1.5, hi + 1.5)
        for scale in (1.6, 1.65)
    ]
    return [min(vals), max(vals)]


def speed_display(a):
    if a.shape != (2376, 1782, 3) or sha(a.tobytes()) != PAGES[7]:
        raise ValueError("exact Sun Fig9 required")
    rows = {}
    for name, (x0, x1, y0, y1) in BOXES.items():
        v = a[y0:y1, x0:x1].astype(np.int16)
        m = (np.max(v, axis=2) - np.min(v, axis=2) > 35) & (np.min(v, axis=2) < 210)
        yy, xx = np.nonzero(m)
        if len(yy) < 5 or yy.min() == 0 or yy.max() == y1 - y0 - 1:
            raise ValueError("source Fig9 aperture truncated")
        lo, hi = int(yy.min() + y0), int(yy.max() + y0)
        peak_x = xx[yy == yy.max()] + x0
        rows[name] = dict(
            ink_count=len(yy),
            pixel_rows=[lo, hi],
            x_window_s=x_bounds(x0, x1 - 1),
            speed_bounds_rpm=y_bounds(lo, hi),
            max_downward_ink_time_s=x_bounds(int(peak_x.min()), int(peak_x.max())),
        )
    pre = rows["baseline"]["pixel_rows"]
    trough = rows["event"]["pixel_rows"][1]
    # Common zero offset cancels; independent stroke endpoint ±1.5px.
    sag = [max(0, (trough - pre[1] - 3) / 1.65), (trough - pre[0] + 3) / 1.6]
    return dict(
        visible_axis_time_s=[0, 0.6],
        visible_axis_speed_rpm=[340, 460],
        source_text_second_reference_step_s=[3.0, 3.05],
        fig7_reference_step_s=[0.3, 0.305],
        same_condition_current_speed_window_established=False,
        individual_method_separation_established=False,
        rows=rows,
        relative_sag_display_rpm=sag,
        source_plot_has_visible_800rpm_step=False,
    )


def reference_requirements():
    rows = []
    for start, end, d in ((0, 400, 0.05), (400, 800, 0.005)):
        acceleration = (end - start) * math.tau / 60 / d
        torque = 10 + J * acceleration
        iq = torque / KT
        omega = P * end * math.tau / 60
        steady_v = math.hypot(-omega * L * iq, R * iq + omega * PSI)
        rows.append(
            dict(
                start_rpm=start,
                end_rpm=end,
                reference_duration_s=d,
                acceleration_rad_s2=acceleration,
                torque_Nm_if_exact_tracking=torque,
                mean_iq_A_if_exact_tracking=iq,
                conditional_steady_terminal_voltage_V_at_end=steady_v,
                linear_circle_V=BUS / math.sqrt(3),
            )
        )
    return rows


def equivalent_impulse(sag):
    # If Fig9 were a constant 3Nm increase, which is not documented for
    # Fig9 itself, measured sag implies only integrated torque deficit.
    delta = [J * z * math.tau / 60 for z in sag]
    bare = [x / 3 for x in delta]
    # Ideal first-order current reference step has additional L/R lag area.
    adjusted = [max(0, x - L / R) for x in bare]
    return dict(
        conditional_deficit_impulse_Nms=delta,
        equivalent_no_response_s=bare,
        ideal_RL_step_area_equivalent_s=L / R,
        conditional_delay_bounds_s=adjusted,
        conditional_delay_ticks=[math.floor(adjusted[0] / T), math.ceil(adjusted[1] / T)],
    )


def oracle_voltage(state, target):
    # Continuous ideal decoupling, sample-held q *target* only. No actual
    # held inverter terminal voltage or author's digital controller asserted.
    id_, iq, wm, _ = state
    we = P * wm
    return -we * L * iq, R * target + we * (L * id_ + PSI)


def step_native(x, target, load):
    maxv = 0.0

    def rhs(t, s):
        nonlocal maxv
        vd, vq = oracle_voltage(s, target)
        maxv = max(maxv, math.hypot(vd, vq))
        if maxv > BUS / math.sqrt(3):
            raise ValueError("conditional oracle voltage infeasible")
        return state_derivative(PMSMState.from_array(s), PMSMInput(vd, vq, load), MOTOR).as_array()

    out = np.array(x)
    for k in range(4):
        out = rk4(rhs, k * T / 4, out, T / 4)
    return out, maxv


def exact_step(x, target, load):
    # Analytical oracle dynamics id=0, iq first-order RL, mechanical
    # speed/angle integrate electromagnetic torque. No same solver.
    id_, iq, wm, theta = x
    a = R / L
    e = math.exp(-a * T)
    area = (1 - e) / a
    base = (KT * target - load) / J
    transient = KT * (iq - target) / J
    return np.array(
        [
            id_ * e,
            target + (iq - target) * e,
            wm + base * T + transient * area,
            theta + wm * T + base * T * T / 2 + transient / a * (T - area),
        ]
    )


def simulate(delay_ticks):
    if type(delay_ticks) is not int or not 0 <= delay_ticks <= 600:
        raise ValueError("conditional delay domain")
    start = 400 * math.tau / 60
    x = np.array([0.0, 10 / KT, start, 0.0])
    analytic = x.copy()
    err = np.zeros(4)
    maxv = 0.0
    stop = None
    minrpm = 400.0
    peak_i = 0.0
    records = []
    for k in range(600):
        target = (10 if k < delay_ticks else 13) / KT
        try:
            x, v = step_native(x, target, 13.0)
        except ValueError as e:
            stop = dict(tick=k, reason=str(e))
            break
        analytic = exact_step(analytic, target, 13.0)
        err = np.maximum(err, abs(x - analytic))
        maxv = max(maxv, v)
        rpm = float(x[2] * 60 / math.tau)
        minrpm = min(minrpm, rpm)
        peak_i = max(peak_i, abs(float(x[1])))
        if k in (0, delay_ticks - 1, delay_ticks, 9, 49, 99, 199, 399, 599):
            records.append(dict(tick=k + 1, time_s=(k + 1) * T, iq_a=float(x[1]), speed_rpm=rpm))
    return dict(
        delay_ticks=delay_ticks,
        complete_ticks=k + 1 if stop is None else k,
        stop=stop,
        max_oracle_voltage_V=maxv,
        minimum_speed_rpm=minrpm,
        sag_rpm=400 - minrpm,
        final_speed_rpm=float(x[2] * 60 / math.tau),
        peak_iq_A=peak_i,
        reference_max_error=dict(
            id_A=float(err[0]),
            iq_A=float(err[1]),
            speed_rad_s=float(err[2]),
            angle_rad=float(err[3]),
        ),
        retained_points=records,
    )


def run(pdf, root=None):
    repo = Path(__file__).resolve().parents[1]
    if any(sha((repo / p).read_bytes()) != h for p, h in CORE.items()):
        raise ValueError("native core pin differs")
    d = speed_display(source_pages(pdf, root))
    eq = equivalent_impulse(d["relative_sag_display_rpm"])
    delays = sorted({0, 1, *eq["conditional_delay_ticks"], 600})
    cases = [simulate(k) for k in delays]
    return dict(
        doi=DOI,
        pdf_sha256=PDF,
        page_rgb_sha256=PAGES,
        scope="Fig9 aggregate displayed speed only; no source current-speed window alignment; separate Fig8 conditional physical load impulse, no author controller",
        source_parameters=dict(
            R_ohm=R,
            L_H=L,
            flux_Wb=PSI,
            pole_pairs=P,
            J_kgm2=J,
            Vdc_V=BUS,
            period_s=T,
            rated_power_W=4000,
            rated_speed_rpm=1000,
        ),
        source=d,
        source_reference_requirements=reference_requirements(),
        conditional_impulse=eq,
        conditional_load_cases=cases,
        total_native_ticks=sum(a["complete_ticks"] for a in cases),
        native_rk4_substeps=4 * sum(a["complete_ticks"] for a in cases),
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
    rec = (
        json.dumps(
            dict(
                doi=DOI,
                source_sha256=PDF,
                entry_sha256=sha(Path(__file__).read_bytes()),
                result_sha256=sha(raw),
                core_sha256=CORE,
            ),
            sort_keys=True,
            indent=2,
        )
        + "\n"
    ).encode()
    publish(a.output, raw, rec)


if __name__ == "__main__":
    main()
