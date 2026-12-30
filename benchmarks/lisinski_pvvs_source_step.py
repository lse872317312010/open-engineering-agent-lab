"""Lisiński PVVS: source 4 A current rise with free native mechanical state."""

import argparse
import cmath
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

import numpy as np

from benchmarks import frontier_lisinski_pvvs as pv
from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4
from oeal.paper_source import ingest_source
from oeal.transforms import inverse_park, park

DOI = pv.DOI
PDF = pv.PDF_SHA
PAGES = {
    "08": "cd57fb410b18568921901efba6c9ec66dbae2ccc19c36eabf48786498d80ce18",
    "10": "b7bef394f2aa4cd99e7e76c2bffa909755c92d2a2f16f250dca925a8d7231f5f",
    "11": "ab71fb79cc46ca67e9419a6afd76b6b3e2f9642a2ddd8dae81986d13b8e97593",
}
R, L, PSI, P, KPP, TS = pv.R, pv.L, pv.PSI, pv.P, pv.KPP, pv.TS
J, B = 0.0177, 0.014
KP, KI, LIMIT = 1.48, 87.77, 4.0
BUS = 200.0
MOTOR = MotorParameters(R, L, L, PSI, P, J, B)
N = 50


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(pdf, pages):
    tables = pv.source(pdf)
    for key, digest in PAGES.items():
        path = pages / f"page-{key}.png"
        if not path.is_file() or path.is_symlink() or path.stat().st_size > 10_000_000:
            raise ValueError("invalid source aperture")
        if sha(path.read_bytes()) != digest:
            raise ValueError("source aperture identity mismatch")
    try:
        ingest_source(pdf, citation=DOI)
    except ValueError as e:
        if str(e) != "empty or oversized input":
            raise
        intake = dict(status="rejected", reason=str(e), pdf_bytes=pv.PDF_BYTES)
    else:
        raise ValueError("expected strict source size refusal")
    text = (
        subprocess.run(
            ["pdftotext", "-layout", "-", "-"],
            input=pdf.read_bytes(),
            capture_output=True,
            check=True,
            timeout=25,
        )
        .stdout.decode()
        .split("\f")
    )
    checks = (
        r"Moment of inertia[^\n]*17\.7\s*×\s*10−3",
        r"Viscous friction[^\n]*1\.4\s*×\s*10−2",
        r"Static friction[^\n]*30\.4\s*×\s*10−2",
        r"Torque constant[^\n]*1\.14",
        r"proportional gain[^\n]*1\.48",
        r"integral gain[^\n]*87\.77",
        r"current limit[^\n]*4\.00\s*A",
        r"observer gain 1[^\n]*3160\.80",
        r"observer gain 2[^\n]*−1000\.00",
    )
    if not all(re.search(pattern, text[7]) for pattern in checks):
        raise ValueError("source parameter identity mismatch")
    if "200 Vdc" not in text[7] or "Tl = 2 Nm" not in text[9] or "(0.6, 0.9)" not in text[9]:
        raise ValueError("source voltage/load context mismatch")
    if "step" not in text[8] or "change of the reference current value to 4 A" not in text[8]:
        raise ValueError("source current limit context mismatch")
    return dict(
        table3_nominal=tables["table3_nominal"],
        table4_inductance_plus50=tables["table4_inductance_plus50"],
        intake=intake,
        pwm_hz=10000,
        current_sample_hz=10000,
        bus_v=BUS,
        kpp_radius_v=KPP,
        r_ohm=R,
        l_h=L,
        psi_wb=PSI,
        p=P,
        j_reported_numeric=J,
        j_printed_unit="kg/m²",
        viscous_nms=B,
        fc_reported_numeric=0.304,
        fc_printed_unit="Nms/rad",
        kt_reported_nm_a=1.14,
        kp=KP,
        ki=KI,
        current_limit_a=LIMIT,
        load_observer_gains=[3160.80, -1000.0],
        source_speed_step_rad_s=20.0,
        source_external_load_step_nm=2.0,
        source_external_load_interval_s=[0.6, 0.9],
        source_q_step_a=4.0,
    )


def native_rhs(x, held, frame):
    if frame == "stationary":
        vd, vq = park(held.real, held.imag, P * x[3])
    else:
        vd, vq = held.real, held.imag
    d = state_derivative(PMSMState.from_array(x), PMSMInput(vd, vq, 0.0), MOTOR)
    return d.as_array()


def native_hold(state, held, frame):
    x = state.copy()
    for k in range(8):
        x = rk4(lambda _, v: native_rhs(v, held, frame), k * TS / 8, x, TS / 8)
    return x


def independent_hold(state, held, frame):
    # Independent stationary-current coordinates and free mechanical state.
    angle = P * state[3]
    stat = complex(state[0], state[1]) * cmath.exp(1j * angle)
    x = np.array([stat.real, stat.imag, state[2], state[3]], dtype=float)

    def f(s):
        ia = complex(s[0], s[1])
        rot = cmath.exp(1j * P * s[3])
        applied = held if frame == "stationary" else held * rot
        e = 1j * P * s[2] * PSI * rot
        di = (applied - R * ia - e) / L
        iq = (ia / rot).imag
        dw = (1.5 * P * PSI * iq - B * s[2]) / J
        return np.array([di.real, di.imag, dw, s[2]])

    dt = TS / 64
    for _ in range(64):
        a = f(x)
        b = f(x + dt * a / 2)
        c = f(x + dt * b / 2)
        d = f(x + dt * c)
        x = x + dt * (a + 2 * b + 2 * c + d) / 6
    dq = complex(*x[:2]) * cmath.exp(-1j * P * x[3])
    return np.array([dq.real, dq.imag, x[2], x[3]])


def crossing(samples, level):
    for k in range(1, len(samples)):
        if samples[k - 1] < level <= samples[k]:
            dt = TS * (level - samples[k - 1]) / (samples[k] - samples[k - 1])
            return dict(
                bracket_s=[(k - 1) * TS, k * TS], linear_display_estimate_s=(k - 1) * TS + dt
            )
    return None


def case(model, ratio, scale_ratio, epoch, frame, delay):
    if frame not in ("stationary", "rotor_dq") or delay not in (0, 1):
        raise ValueError("unknown hold or delay")
    if ratio not in (1.0, 1.5) or scale_ratio not in (1.0, 1.5):
        raise ValueError("outside reviewed mismatch conditions")
    x = np.zeros(4)
    queue = 0j
    source_ref = 4.0
    speed_pi_min = math.inf
    max_i_error = max_w_error = max_angle_error = 0.0
    max_math = max_current = max_speed = max_v = 0.0
    id_values = [0.0]
    iq_values = [0.0]
    trace = []
    for k in range(N):
        z = complex(*x[:2])
        # The source explicitly identifies the initial saturated 4 A step.
        # A positive 20rad/s error maintains P contribution >4A.
        speed_pi_min = min(speed_pi_min, KP * (20 - x[2]))
        if speed_pi_min <= LIMIT:
            raise ValueError("source initial saturated-step scope exceeded")
        qdq = complex(*park(queue.real, queue.imag, P * x[3])) if frame == "stationary" else queue
        cmd, err = pv.choose(
            model, z, qdq, float(x[2]), source_ref, L * ratio, epoch, L * scale_ratio
        )
        max_math = max(max_math, err)
        if frame == "stationary":
            issued = complex(*inverse_park(cmd.real, cmd.imag, P * x[3]))
        else:
            issued = cmd
        held = queue if delay else issued
        queue = issued
        actual = native_hold(x, held, frame)
        oracle = independent_hold(x, held, frame)
        max_i_error = max(max_i_error, float(np.linalg.norm(actual[:2] - oracle[:2])))
        max_w_error = max(max_w_error, abs(float(actual[2] - oracle[2])))
        max_angle_error = max(max_angle_error, abs(float(actual[3] - oracle[3])))
        x = actual
        max_current = max(max_current, math.hypot(x[0], x[1]))
        max_speed = max(max_speed, abs(x[2]))
        max_v = max(max_v, abs(held))
        id_values.append(float(x[0]))
        iq_values.append(float(x[1]))
        if k < 15 or k % 5 == 0 or k == N - 1:
            trace.append([k + 1, *map(float, x), abs(held)])
    lo, hi = crossing(iq_values, 0.4), crossing(iq_values, 3.6)
    rise = (
        None
        if lo is None or hi is None
        else dict(
            bracket_s=[
                max(0.0, hi["bracket_s"][0] - lo["bracket_s"][1]),
                hi["bracket_s"][1] - lo["bracket_s"][0],
            ],
            linear_display_estimate_s=hi["linear_display_estimate_s"]
            - lo["linear_display_estimate_s"],
        )
    )
    return dict(
        controller_l_ratio=ratio,
        scale_l_ratio=scale_ratio,
        candidate_epoch=epoch,
        held_frame=frame,
        command_delay_samples=delay,
        native_holds=N,
        speed_pi_p_contribution_min_a=speed_pi_min,
        max_local_current_error_a=max_i_error,
        max_local_speed_error_rad_s=max_w_error,
        max_local_angle_error_rad=max_angle_error,
        compiler_reference_max=max_math,
        rise_10_90=rise,
        first_90_crossing=hi,
        peak_q_a=max(iq_values),
        overshoot_above_4_a=max(0.0, max(iq_values) - source_ref),
        terminal_q_a=iq_values[-1],
        max_abs_d_a=max(map(abs, id_values)),
        peak_current_vector_a=max_current,
        peak_speed_rad_s=max_speed,
        peak_applied_voltage_v=max_v,
        trace=trace,
    )


def run(pdf, pages):
    s = source(pdf, pages)
    model = pv.model()
    rows = [
        case(model, r, g, e, "stationary", 1)
        for r, g in ((1.0, 1.0), (1.5, 1.5), (1.5, 1.0))
        for e in ("measured_k", "predicted_k1")
    ]
    rows.extend(
        [
            case(model, 1.0, 1.0, "predicted_k1", "rotor_dq", 1),
            case(model, 1.0, 1.0, "predicted_k1", "stationary", 0),
        ]
    )
    return dict(
        doi=DOI,
        pdf_sha256=PDF,
        page_png_sha256=PAGES,
        source=s,
        scope=(
            "Source 4 A initial reference step, conditional 5ms zero-initial free shaft "
            "using reported motor inertia as effective inertia; no author full speed loop, "
            "load observer, switching ripple or independent hardware."
        ),
        scientific_acceptance=False,
        rows=rows,
        native_holds=sum(x["native_holds"] for x in rows),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--pages", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    output_paths(a.output)
    result = run(a.pdf, a.pages)
    raw = (
        json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()
    receipt = dict(
        doi=DOI,
        pdf_sha256=PDF,
        entry_sha256=sha(Path(__file__).read_bytes()),
        result_sha256=sha(raw),
    )
    publish(
        a.output, raw, (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode()
    )


if __name__ == "__main__":
    main()
