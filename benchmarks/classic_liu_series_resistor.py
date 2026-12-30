"""Liu 2011 Fig9/Table I: series resistance is not winding resistance."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import _advance_stationary, average_svpwm, decoupling_voltage
from oeal.models.pmsm import MotorParameters, PMSMState, electromagnetic_torque
from oeal.transforms import inverse_park, park

SHA = "e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5"
DT = 1 / 12000
R, RP, L, PSI = 0.373, 0.414, 0.00324, 0.0776
P, J, IQ, BUS = 5, 8e-6, 3.34, 36.0
W = 300 * math.tau / 60
KT = 1.5 * P * PSI


def run_case(winding, series):
    """Two steady source-pulse windows; declared PI, ideal torque balance and midpoint hold."""
    total = winding + series
    m = MotorParameters(total, L, L, PSI, P, J)
    bw = math.tau * 500
    pi = CurrentPIParameters(L * bw, R * bw, L * bw, R * bw, BUS / math.sqrt(3), 4.0, bw)
    state = PMSMState(0.0, IQ, W, 0.0)
    integ = CurrentPIState(0.0, total * IQ)
    raw, motor = [], []
    oracle = state.as_array().copy()
    from scipy.integrate import solve_ivp

    from benchmarks.classic_liu_pulse import fits

    clips = 0
    max_error = np.zeros(4)
    for k in range(1824):
        ref = -2.0 if k >= 1200 else 0.0
        fd, fq = decoupling_voltage(m, state)
        output = current_control_step(
            pi,
            integ,
            reference_d_a=ref,
            reference_q_a=IQ,
            measured_d_a=state.id_a,
            measured_q_a=state.iq_a,
            period_s=DT,
            feedforward_d_v=fd,
            feedforward_q_v=fq,
        )
        theta = P * state.mechanical_angle_rad
        ab = average_svpwm(
            *inverse_park(
                output.vd_v, output.vq_v, theta + P * state.mechanical_speed_rad_s * DT / 2
            ),
            BUS,
        )[:2]
        vd, vq = park(*ab, theta)
        d, q = state.id_a, state.iq_a
        we = P * state.mechanical_speed_rad_s
        raw.append([d, q, vd, vq, we])
        motor.append([d, q, vd - series * d, vq - series * q, we])
        # Ideal external load balances instantaneous electromagnetic torque;
        # this is a synthetic sampled load balance, not actual source mechanical load.
        load = electromagnetic_torque(state, m)

        def rhs(_, x, ab=ab, load=load):
            d, q, w, angle = x
            a = P * angle
            u = ab[0] * math.cos(a) + ab[1] * math.sin(a)
            v = -ab[0] * math.sin(a) + ab[1] * math.cos(a)
            return [
                (u - total * d + P * w * L * q) / L,
                (v - total * q - P * w * (L * d + PSI)) / L,
                (KT * q - load) / J,
                w,
            ]

        sol = solve_ivp(rhs, (0, DT), oracle, rtol=1e-11, atol=1e-12, method="DOP853")
        if not sol.success:
            raise ValueError(sol.message)
        oracle = sol.y[:, -1]
        for _ in range(4):
            state = _advance_stationary(m, state, *ab, load, DT / 4)
        max_error = np.maximum(max_error, abs(state.as_array() - oracle))
        integ = output.next_state
        clips += int(output.voltage_limited)
    a, b = np.asarray(raw), np.asarray(motor)

    def f(z):
        return fits(z[600:1200], z[1224:1824])

    cur = a[1224:1824, :2]
    i2 = float(np.mean(np.sum(cur**2, axis=1)))
    return dict(
        winding_R=winding,
        external_R=series,
        total_R=total,
        terminal_fit=f(a),
        motor_fit=f(b),
        winding_heat_W=1.5 * winding * i2,
        external_heat_W=1.5 * series * i2,
        clips=clips,
        max_independent_state_error=max_error.tolist(),
        native_ticks=len(a),
    ), a


def run(pdf):
    if hashlib.sha256(Path(pdf).read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong source")
    rows = []
    traces = []
    for w, s in [(R, 0.0), (R, RP), (R + RP, 0.0)]:
        r, t = run_case(w, s)
        rows.append(r)
        traces.append(t)
    from benchmarks.classic_liu_pulse import fits

    we = P * W
    equilibrium = []
    for total in (R, R + RP):

        def row(d, total=total):
            return [d, IQ, total * d - we * L * IQ, total * IQ + we * (L * d + PSI), we]

        equilibrium.append(fits(np.tile(row(0), (600, 1)), np.tile(row(-2), (600, 1))))
    return dict(
        equilibrium_reference=equilibrium,
        source_sha256=SHA,
        doi="10.1109/TIE.2010.2054055",
        source="Fig9/Table I",
        source_table=dict(
            R=[0.373, 0.370],
            R_plus_Rp=[0.787, 0.792],
            flux_mWb=[77.6, 78.6, 77.6, 78.0],
            Ld_mH=[3.24, 3.68, 3.24, 3.65],
        ),
        series_vs_winding_terminal_max=float(np.max(abs(traces[1] - traces[2]))),
        rows=rows,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    Path(a.out).write_text(
        json.dumps(run(a.source_pdf), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
