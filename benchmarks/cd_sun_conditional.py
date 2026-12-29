"""Conditional source-specific native electrical closed loop; no author VSI compensation.
Reference frame and delay choices are explicit hypotheses, not paper-scientific admission.
"""
import argparse
import hashlib
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

from benchmarks.paper_replay_evidence import archive_stream, publish
from oeal.foc import FOCConfig
from oeal.models import MotorParameters
from oeal.multiphysics import InverterParameters, ThermalParameters, inverter_voltage
from oeal.transforms import inverse_park

T = 0.0001
A = 3500.0
B1 = 10000.0
B2 = 25000000.0
U = 311 / math.sqrt(3)
SOURCE_SHA256 = '9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17'
motor = MotorParameters(0.3, 0.00029, 0.00029, 0.1, 16, 0.02)
control = FOCConfig(control_period_s=T, vdc_v=311.0)
thermal = ThermalParameters(switching_hz=1 / T)
columns = (
    "time_s theta_rad id_a iq_a reference_d_a reference_q_a "
    "applied_d_v applied_q_v observer_d_v observer_q_v next_command_d_v next_command_q_v "
    "raw_command_d_v raw_command_q_v predicted_d_a predicted_q_a scaled_disturbance_d_a "
    "scaled_disturbance_q_a end_d_a end_q_a exact_step_d_a exact_step_q_a voltage_limited"
)
INITIALS = ("zero", "measurement_only", "steady_assumption", "causal_one", "causal_four")


def bound(v):
    norm = np.linalg.norm(v)
    return v.copy() if norm <= U else v * U / norm

def r(k):
    return np.array([0.0, (10.0 if k < 80 else 13.0) / (1.5 * 16 * 0.1)])

def run_case(rpm, mode, history, init, exact=False):
    """Reproduce one scoped electrical fixture including four prior measured intervals."""
    if rpm not in (400, 800, 1000):
        raise ValueError("rpm outside frozen fixture")
    if mode not in ("ideal", "actual", "requested"):
        raise ValueError("unrecognized voltage port")
    if history not in ("steady", "transient"):
        raise ValueError("unrecognized prehistory")
    if init not in INITIALS:
        raise ValueError("unrecognized initialization")
    from benchmarks import cd_dq

    w = 2 * math.pi * rpm * 16 / 60
    inv = (
        InverterParameters(deadtime_s=8e-07, device_drop_v=0.15)
        if mode != "ideal" else InverterParameters()
    )
    x = r(0)
    steady = np.array([
        -w * motor.q_inductance_h * x[1],
        motor.stator_resistance_ohm * x[1] + w * motor.flux_linkage_wb,
    ])
    u = bound(steady + ([0, 1.5] if history == 'transient' else [0, 0]))
    # Known prior voltage/current pairs only; never read a future measurement.
    pre = []
    for k in range(-4, 0):
        t = k * T
        th = w * t
        applied = np.array(
            inverter_voltage(t, [*x, th / 16], *inverse_park(*u, th),
                             motor, control, thermal, inv)[:2]
        )
        seen = u if mode == 'requested' else applied
        end = (
            cd_dq.matrix(motor, w, T) @ np.r_[x, applied, 1.0]
            if exact else cd_dq.advance(motor, w, x, applied, T, 8)
        )
        pre.append((x.copy(), seen.copy(), end.copy()))
        x = end
    if init == 'zero':
        ih = np.zeros(2)
        f = np.zeros(2)
    elif init == 'measurement_only':
        ih = x.copy()
        f = np.zeros(2)
    elif init == 'steady_assumption':
        ih = x.copy()
        f = -A * pre[-1][1]
    elif init == 'causal_one':
        ih = x.copy()
        f = (pre[-1][2] - pre[-1][0]) / T - A * pre[-1][1]
    elif init == 'causal_four':
        ih = x.copy()
        f = (pre[-1][2] - pre[0][0]) / (4 * T) - A * np.mean([p[1] for p in pre], axis=0)
    else:
        raise ValueError(init)
    estim0 = f * T
    rows = []
    stop = 'completed'
    for k in range(320):
        t = k * T
        th = w * t
        m = replace(motor, stator_resistance_ohm=0.45) if k >= 160 else motor
        applied = np.array(
            inverter_voltage(t, [*x, th / 16], *inverse_park(*u, th),
                             m, control, thermal, inv)[:2]
        )
        seen = u.copy() if mode == 'requested' else applied
        # Simultaneous Euler ESO, then a causal command for the next held interval.
        err = ih - x
        ni = ih + T * (f + A * seen - B1 * err)
        nf = f - T * B2 * err
        raw = (r(k) - ni) / (A * T) - nf / A
        nxt = bound(raw)
        independent = cd_dq.matrix(m, w, T) @ np.r_[x, applied, 1.0]
        end = independent if exact else cd_dq.advance(m, w, x, applied, T, 8)
        rows.append([
            t, th, *x, *r(k), *applied, *seen, *nxt, *raw, *ni, *(T * nf),
            *end, *independent, float(np.linalg.norm(raw) > U),
        ])
        if not np.isfinite(end).all():
            raise ValueError('nonfinite')
        x = end
        ih = ni
        f = nf
        u = nxt
        if np.linalg.norm(x) > 40:
            # Software endpoint guard, not a hardware protection rating.
            stop = 'conditional_current_guard_40A'
            break
    return (np.array(rows), stop, estim0, pre)

def run(root, source):
    """Verify the exact privately supplied article before creating any output."""
    digest = hashlib.sha256()
    with Path(source).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(block)
    if digest.hexdigest() != SOURCE_SHA256:
        raise ValueError('Sun source byte identity mismatch')
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    cases = {}
    streams = {}
    for rpm in (400, 800, 1000):
        for mode in ('ideal', 'actual', 'requested'):
            for hist in ('steady', 'transient'):
                for initial in INITIALS:
                    name = f'rpm{rpm}_{mode}_{hist}_{initial}'
                    a, stop, f0, pre = run_case(rpm, mode, hist, initial)
                    b, b_stop, _fb, preb = run_case(rpm, mode, hist, initial, True)
                    n = min(len(a), len(b))
                    c = dict(
                        rpm=rpm, mode=mode, history=hist, initialization=initial,
                        rows=len(a), stop=stop, exact_stop=b_stop,
                        initial_current_a=a[0, 2:4].tolist(),
                        initial_scaled_disturbance_a=f0.tolist(),
                        peak_current_a=float(np.max(np.linalg.norm(a[:, 18:20], axis=1))),
                        peak_first_20_a=float(np.max(np.linalg.norm(a[:20, 18:20], axis=1))),
                        tail_ref_rms_a=float(np.sqrt(np.mean(
                            (a[-32:, 2:4] - a[-32:, 4:6]) ** 2
                        ))),
                        clips=int(a[:, -1].sum()),
                        local_error_a=float(np.max(abs(a[:, 18:20] - a[:, 20:22]))),
                        full_error_a=float(np.max(abs(a[:n, 2:4] - b[:n, 2:4]))),
                    )
                    cases[name] = c
                    streams[name] = archive_stream(
                        root, name, columns, a,
                        "Conditional fixed-speed native plant; interval start and endpoint k+1, "
                        "causal initial history, no author VSI compensation.",
                    )
                    streams[name + "_exact"] = archive_stream(
                        root, name + "_exact", columns, b,
                        "Independent exact held-voltage replay including "
                        "separate causal prehistory.",
                    )
                    for prefix, seq in ((name, pre), (name + "_exact", preb)):
                        p = np.array([
                            [k * T, *x, *seen, *end]
                            for k, (x, seen, end) in enumerate(seq, -4)
                        ])
                        streams[prefix + "_prehistory"] = archive_stream(
                            root, prefix + "_prehistory",
                            "time_s id_a iq_a observed_d_v observed_q_v end_d_a end_q_a", p,
                            "Four prior samples, observable current endpoints and selected "
                            "voltage port, no future sample.",
                        )
    checks = {
        "local_endpoint": all(c["local_error_a"] < 1e-5 for c in cases.values()),
        "full_exact_replay": all(c["full_error_a"] < 0.001 for c in cases.values()),
        "stop_agreement": all(c["stop"] == c["exact_stop"] for c in cases.values()),
    }
    summary = {}
    for ini in INITIALS:
        q = [c for c in cases.values() if c["initialization"] == ini]
        summary[ini] = {
            "completed": sum(c["stop"] == "completed" for c in q),
            "count": len(q),
            "peak_max_a": max(c["peak_current_a"] for c in q),
            "first20_max_a": max(c["peak_first_20_a"] for c in q),
            "max_error_complete_rms_a": max(
                [c["tail_ref_rms_a"] for c in q if c["stop"] == "completed"], default=None,
            ),
        }
    settings = dict(
        scope="Conditional source-specific ESO handoff benchmark, not author startup/compensation.",
        period_s=T, verified_base_sha="b4c789657e29c28cb4d8bd7cd15c97fff1e15bb4",
        source_sha256=SOURCE_SHA256, guard_a=40, prior_transient_q_v=1.5,
        summary=summary, cases=cases,
    )
    code = publish(
        root, __file__, "10.1109/TIE.2025.3552258", {}, streams, settings,
        [
            "Author startup procedure, compensation filter/guard and voltage port unconfirmed.",
            "Noise-free synthetic prior samples; derivative sensitivity not tested. "
            "No true speed loop or hardware.",
        ],
        checks,
    )
    (root / "result.json").write_text(json.dumps(
        dict(checks=checks, summary=summary, cases=cases), indent=2,
    ))
    print(json.dumps(dict(
        checks=checks, summary=summary,
        total_ticks=sum(c["rows"] for c in cases.values()),
        max_full_error=max(c["full_error_a"] for c in cases.values()),
    ), indent=2))
    return code


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument(
        "--source", required=True, type=Path, help="Exact private PDF; never copied",
    )
    args = parser.parse_args()
    raise SystemExit(run(args.output, args.source))
