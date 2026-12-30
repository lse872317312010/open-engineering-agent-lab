"""Sarigiannidis source-scoped weak-field feasibility replay, not full sensorless FOC."""

from __future__ import annotations

import argparse
import cmath
import csv
import hashlib
import io
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

from oeal import current_control, foc, multiphysics, transforms
from oeal.current_control import (
    CurrentPIParameters,
    CurrentPIState,
    current_control_step,
    radial_limit,
)
from oeal.foc import average_svpwm, decoupling_voltage
from oeal.models import pmsm
from oeal.models.pmsm import (
    MotorParameters,
    PMSMInput,
    PMSMState,
    electromagnetic_torque,
    state_derivative,
)
from oeal.multiphysics import rk4
from oeal.paper_source import verify_source
from oeal.transforms import inverse_park, park

DOI = "10.3390/en19245979"
SOURCE_URL = "https://www.mdpi.com/1996-1073/19/24/5979"
SOURCE_TEXT = (
    "Sarigiannidis et al., Energies 19:5979 (2026), DOI 10.3390/en19245979. "
    "Table 1: Ld=Lq=0.215 mH, p=5, Kt=0.14 Nm/Arms, rated speed 3000 rpm, "
    "Rs(mOhm)=0.04 printed, Vdc=48 V, PWM 16 kHz. Figs 18-23 use 48/36 V "
    "and 20/40/60 Arms; Sect 3.4 Eq28 requires nonnegative "
    "Vmax^2-(omega Lq iq)^2, limiting iq when necessary. Eq29 uses "
    "idFF=min(0,(sqrt(Vmax^2-(omega Lq iq)^2)-abs(omega)*psi)/(abs(omega)*Ld)). "
    "A feedback voltage regulator complements resistance-neglected feedforward. "
    "Full author sensorless PLL, speed/load loop, switching model and measurement traces "
    "are not reproduced. Both literal 40 microohm and hypothetical 40 milliohm "
    "are separate; latter not an author correction. Source is verified online "
    "text, not original PDF bytes.\n"
)
SOURCE_SHA256 = "9a32608384343f48fc402fabc703c3ffc5dd0490706d627869928e7b9760aeda"
L = 0.000215
P = 5
KT_RMS = 0.14
PSI = KT_RMS / (1.5 * P * math.sqrt(2))
TS = 1 / 16000
BW = 2 * math.pi * 800  # synthetic baseline, not author tuning
N = 400
SUB = 8
SPEED_RPM = 3000
RESISTANCES = (0.00004, 0.04)
MODES = ("none", "eq29_radial", "full_R")
NATIVE_SHA = {
    pmsm: "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    current_control: "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    foc: "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    transforms: "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    multiphysics: "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
FIELDS = (
    "vdc_V",
    "phase_rms_reference_A",
    "resistance_ohm",
    "direction",
    "allocation",
    "tick",
    "sample_time_s",
    "hold_end_time_s",
    "theta_sample_rad",
    "id_target_A",
    "iq_target_A",
    "id_before_A",
    "iq_before_A",
    "vd_command_V",
    "vq_command_V",
    "alpha_held_V",
    "beta_held_V",
    "duty_a",
    "duty_b",
    "duty_c",
    "id_end_A",
    "iq_end_A",
    "torque_end_Nm",
    "local_exact_error_A",
    "voltage_limited",
    "reference_voltage_feasible",
    "status",
)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def source():
    if _sha(SOURCE_TEXT.encode()) != SOURCE_SHA256:
        raise ValueError("source transcription identity changed")
    return verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": f"Sarigiannidis et al. {DOI}, publisher text Table 1 and Eq28-29",
            "source_kind": "transcription",
            "source_sha256": SOURCE_SHA256,
            "extractor": "utf8",
            "pages": [{"page": 1, "text": SOURCE_TEXT, "sha256": SOURCE_SHA256}],
        }
    )


def _native_identity():
    pins = {m.__name__: _sha(Path(m.__file__).read_bytes()) for m in NATIVE_SHA}
    if pins != {m.__name__: digest for m, digest in NATIVE_SHA.items()}:
        raise ValueError("native module differs from independently reviewed source")
    return pins


def _demand(x, resistance, omega):
    d, q = x
    return math.hypot(resistance * d - omega * L * q, resistance * q + omega * (L * d + PSI))


def allocate(mode, resistance, omega, vmax, imax):
    """Guarded source feedforward and distinctly named full-R comparator.

    This fixed-speed motoring reference allocation is not general FW control.
    The radial current projection is an added fixture choice, not Fig8 feedback.
    """
    if (
        mode not in MODES
        or resistance not in RESISTANCES
        or not all(math.isfinite(x) for x in (omega, vmax, imax))
        or omega == 0
        or min(vmax, imax) <= 0
    ):
        raise ValueError("unsupported reference allocation domain")
    sign = math.copysign(1, omega)
    w = abs(omega)
    if mode == "none":
        return 0.0, sign * imax
    if mode == "eq29_radial":
        # Eq28 q guard before sqrt. Do not hide the finite-R infeasible result.
        q = min(imax, vmax / (w * L))
        radicand = vmax * vmax - (w * L * q) ** 2
        if radicand < -1e-10:
            raise ValueError("unexpected Eq28 negative radicand after guard")
        d = min(0.0, (math.sqrt(max(0.0, radicand)) - w * PSI) / (w * L))
        d, q = radial_limit(d, q, imax)
        return d, sign * q
    # Exact full-R circles for motoring sign only. Reserve 1.5% headroom.
    v, i = 0.985 * vmax, 0.985 * imax
    a = resistance * resistance + (w * L) ** 2
    cd = -w * w * L * PSI / a
    cq = -resistance * w * PSI / a
    rv = v / math.sqrt(a)

    def interval(q):
        ci, cv = i * i - q * q, rv * rv - (q - cq) ** 2
        if min(ci, cv) < -1e-12:
            return None
        low = max(-math.sqrt(max(0, ci)), cd - math.sqrt(max(0, cv)))
        high = min(0.0, cd + math.sqrt(max(0, cv)))
        return (low, high) if high >= low - 1e-12 else None

    lo, hi = 0.0, i
    if interval(lo) is None:
        raise ValueError("full-R comparator q=0 is infeasible")
    for _ in range(55):
        mid = (lo + hi) / 2
        if interval(mid) is not None:
            lo = mid
        else:
            hi = mid
    d = interval(lo)[1]
    ref = d, sign * lo
    if _demand(ref, resistance, omega) > v + 1e-10 or math.hypot(*ref) > i + 1e-10:
        raise RuntimeError("independent full-R circle feasibility failed")
    return ref


def exact_stationary(x, alpha, beta, theta, omega, resistance, dt):
    """Independent exact one-step stationary RL with rotating PM back EMF."""
    a = resistance / L
    e = math.exp(-a * dt)
    rot = cmath.exp(1j * omega * dt)
    z = complex(*x) * cmath.exp(1j * theta)
    z1 = (
        e * z
        + complex(alpha, beta) * (-math.expm1(-a * dt)) / (a * L)
        - 1j * omega * PSI / L * cmath.exp(1j * theta) * (rot - e) / (a + 1j * omega)
    )
    z1 *= cmath.exp(-1j * (theta + omega * dt))
    return z1.real, z1.imag


def native_at(x, alpha, beta, theta, omega, dt, motor):
    """Existing OEAL electrical derivative and RK4 primitive, prescribed speed."""

    def f(t, z):
        v = park(alpha, beta, theta + omega * t)
        d = state_derivative(
            PMSMState(z[0], z[1], omega / P, (theta + omega * t) / P),
            PMSMInput(*v),
            motor,
        )
        return np.asarray((d.id_a, d.iq_a))

    h = dt / SUB
    result = np.asarray(x, dtype=float)
    for j in range(SUB):
        result = rk4(f, j * h, result, h)
    return tuple(map(float, result))


def _domain(vdc, amps, resistance, sign, mode):
    # This capability intentionally admits only the archived fixture grid.
    if (
        type(sign) is not int
        or sign not in (-1, 1)
        or vdc not in (36.0, 48.0)
        or amps not in (20.0, 40.0, 60.0)
        or resistance not in RESISTANCES
        or mode not in MODES
    ):
        raise ValueError("outside reviewed fixed-speed fixture")


def run_case(vdc, amps, resistance, sign, mode, *, writer=None):
    _domain(vdc, amps, resistance, sign, mode)
    imax, vmax = amps * math.sqrt(2), vdc / math.sqrt(3)
    omega = sign * SPEED_RPM * 2 * math.pi / 60 * P
    motor = MotorParameters(resistance, L, L, PSI, P, 1.0)
    parameters = CurrentPIParameters(
        L * BW, resistance * BW, L * BW, resistance * BW, vmax, imax, BW
    )
    state, x, theta = CurrentPIState(), (0.0, 0.0), 0.0
    ref = allocate(mode, resistance, omega, vmax, imax)
    if math.hypot(*ref) > imax + 1e-10 or ref[0] > 0:
        raise RuntimeError("reference current domain invalid")
    steady_v = _demand(ref, resistance, omega)
    feasible = steady_v <= vmax + 1e-10
    residual = peak = voltage_peak = 0.0
    limited = 0
    tail = []
    stop = None
    for k in range(N):
        # Conditional exact-R PI, ideal measured angle, R*target and model
        # decoupling. No author speed regulator / sensorless observer.
        st = PMSMState(*x, omega / P, theta / P)
        fd, fq = decoupling_voltage(motor, st)
        u = current_control_step(
            parameters,
            state,
            reference_d_a=ref[0],
            reference_q_a=ref[1],
            measured_d_a=x[0],
            measured_q_a=x[1],
            period_s=TS,
            feedforward_d_v=fd + resistance * ref[0],
            feedforward_q_v=fq + resistance * ref[1],
        )
        state = u.next_state
        limited += u.voltage_limited
        # One stationary held vector, inverse Park at interval midpoint.
        va, vb, duties = average_svpwm(*inverse_park(u.vd_v, u.vq_v, theta + omega * TS / 2), vdc)
        if min(duties) < -1e-12 or max(duties) > 1 + 1e-12:
            raise RuntimeError("native SVPWM duty outside admissible range")
        voltage_peak = max(voltage_peak, math.hypot(va, vb))
        exact = exact_stationary(x, va, vb, theta, omega, resistance, TS)
        xn = native_at(x, va, vb, theta, omega, TS, motor)
        err = math.hypot(xn[0] - exact[0], xn[1] - exact[1])
        residual = max(residual, err)
        if err > 2e-6:
            raise RuntimeError("native step differs from independent exact circuit")
        peak = max(peak, math.hypot(*xn))
        torque = electromagnetic_torque(PMSMState(*xn, omega / P, (theta + omega * TS) / P), motor)
        status = "guard_stop" if peak > 1.5 * imax else "complete_hold"
        if writer is not None:
            writer.writerow(
                [
                    vdc,
                    amps,
                    resistance,
                    sign,
                    mode,
                    k,
                    k * TS,
                    (k + 1) * TS,
                    theta,
                    *ref,
                    *x,
                    u.vd_v,
                    u.vq_v,
                    va,
                    vb,
                    *duties,
                    *xn,
                    torque,
                    err,
                    u.voltage_limited,
                    feasible,
                    status,
                ]
            )
        x, theta = xn, theta + omega * TS
        if status == "guard_stop":
            stop = k
            break
        if k >= N - 100:
            tail.append([*x, torque])

    def mean(index):
        return sum(row[index] for row in tail) / len(tail) if tail else None

    return dict(
        vdc=vdc,
        arms=amps,
        R=resistance,
        sgn=sign,
        mode=mode,
        ref=ref,
        steady_v=steady_v,
        Vmax=vmax,
        Imax=imax,
        reference_voltage_feasible=feasible,
        mean_id=mean(0),
        mean_iq=mean(1),
        mean_torque=mean(2),
        current_peak=peak,
        voltage_peak=voltage_peak,
        voltage_limited_ticks=limited,
        stop=stop,
        max_native_exact_err_a=residual,
        ticks=(stop + 1 if stop is not None else N),
        tail_samples=len(tail),
    )


def replay():
    source()
    pins = _native_identity()
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(FIELDS)
    results = [
        run_case(*case, writer=writer)
        for case in itertools.product((36.0, 48.0), (20.0, 40.0, 60.0), RESISTANCES, (-1, 1), MODES)
    ]
    trace = buf.getvalue()
    receipt = {
        "schema": "oeal.frontier-sarigiannidis-fw/1",
        "doi": DOI,
        "source_url": SOURCE_URL,
        "source_kind": "transcription",
        "source_sha256": SOURCE_SHA256,
        "source_pdf_binary_sha256": None,
        "native_source_sha256": pins,
        "scope": "conditional prescribed-speed native electrical current-loop fixture; "
        "reference allocation only from source Eq28-29",
        "resistance_caveat": "40 microohm is literal Table1; 40 milliohm is an independent "
        "unit hypothesis, not an author correction",
        "allocation_caveat": "eq29_radial adds fixture q guard and radial current limit, "
        "without required source voltage regulator; full_R is exact "
        "parameter oracle on 1.5% reduced circles",
        "current_convention": "phase RMS to dq peak via sqrt(2); flux derived from Kt RMS",
        "speed_rpm_abs": SPEED_RPM,
        "period_s": TS,
        "substeps": SUB,
        "reference_bandwidth_rad_s": BW,
        "tail_caveat": "last 100 completed holds nominal 18.75-25ms; not settled guarantee",
        "independent_reference": "local exact stationary one-step from each same native "
        "initial current; not independent full-loop trajectory",
        "scientific_acceptance": "not_evaluated",
        "original_paper_reproduction": "not_evaluated",
        "hardware_acceptance": "not_evaluated",
        "formal_closed_loop_admission": "not_evaluated",
        "cases": len(results),
        "holds": sum(r["ticks"] for r in results),
        "native_rk4_substeps": SUB * sum(r["ticks"] for r in results),
        "guard_stops": sum(r["stop"] is not None for r in results),
        "infeasible_reference_counts": {
            mode: sum(not r["reference_voltage_feasible"] for r in results if r["mode"] == mode)
            for mode in MODES
        },
        "trace_sha256": _sha(trace.encode()),
        "trace_bytes": len(trace.encode()),
        "results": results,
    }
    return receipt, trace


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--trace-only", action="store_true", help="emit full CSV to stdout")
    options.add_argument("--verify", metavar="RECEIPT", help="verify receipt; - reads stdin")
    parser.add_argument("--verify-trace", metavar="CSV", help="also check saved trace bytes")
    args = parser.parse_args(argv)
    if args.verify_trace and not args.verify:
        parser.error("--verify-trace requires --verify")
    receipt, trace = replay()
    if args.verify:
        try:
            existing = (
                json.load(sys.stdin)
                if args.verify == "-"
                else json.loads(Path(args.verify).read_text(encoding="utf-8"))
            )
            if _json(existing) != _json(receipt):
                raise ValueError("receipt differs from recomputed result")
            if (
                args.verify_trace
                and _sha(Path(args.verify_trace).read_bytes()) != receipt["trace_sha256"]
            ):
                raise ValueError("trace hash mismatch")
        except (OSError, TypeError, ValueError) as exc:
            parser.exit(1, f"verification failed: {exc}\n")
        print(
            _json(
                {
                    "verified": True,
                    "receipt_sha256": _sha(_json(receipt).encode()),
                    "trace_sha256": receipt["trace_sha256"],
                    "saved_trace_verified": bool(args.verify_trace),
                }
            )
        )
    elif args.trace_only:
        sys.stdout.write(trace)
    else:
        print(_json(receipt))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
