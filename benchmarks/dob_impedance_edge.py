"""Synthetic compatibility witness: keep contact impedance while rejecting disturbance."""

import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.models import MotorParameters
from oeal.multiphysics import JointParameters, joint_rhs, joint_terms, rk4

ROOT = Path(__file__).resolve().parents[1]
DT = 1e-4
J, B, K = 0.02, 1.2, 20.0
TAU, GAIN = 0.02, 0.8
LATE = 0.002
FREQUENCIES = (1, 5, 10, 20, 40)
MODES = ("baseline", "blind", "matched", "raw_subtraction", "matched_late")
EXT_TOL = 0.05
INT_MAX = 0.25
PORT_TOL = 1e-3


def require(value, message):
    if not value:
        raise ValueError(message)


def toy(excited_port, hz=0):
    """State per mode is [q, qdot, filtered total, filtered contact]."""
    require(excited_port in ("internal", "external"), "unknown disturbance port")
    steps = round((2 if hz else 1) / DT)
    ticks = np.arange(steps + 1) * DT

    def signal(t):
        return math.sin(2 * math.pi * hz * t) if hz else float(t >= 0)

    def rhs(t, state):
        u = signal(t)
        ext = u if excited_port == "external" else 0
        ext_late = signal(t - LATE) if excited_port == "external" else 0
        q, v, ft, fe = state.T
        comp = GAIN * np.array((0, ft[1], ft[2] - fe[2], ft[3] - ext, ft[4] - fe[4]))
        fe_input = np.array((ext, ext, ext, ext, ext_late))
        return np.column_stack((v, (u - comp - B * v - K * q) / J,
                                (u - ft) / TAU, (fe_input - fe) / TAU))

    state = np.zeros((len(MODES), 4))
    pos = [state[:, 0]]
    for t in ticks[:-1]:
        state = rk4(rhs, t, state, DT)
        pos.append(state[:, 0])
    return ticks, np.asarray(pos)


def exact_ratios(hz):
    s = 2j * math.pi * hz
    q = 1 / (1 + TAU * s)
    return np.array((1, 1 - GAIN * q, 1, 1 + GAIN * (1 - q),
                     1 - GAIN * q * (1 - cmath.exp(-s * LATE))))


def translate(t, pos, hz):
    # One common time window; ratio components are gain and phase, not just amplitude.
    n = round(1 / DT)
    basis = np.exp(-2j * np.pi * hz * t[n:2*n])
    coef = basis @ pos[n:2*n]
    return coef / coef[0]


def p6_port(excited_port, dt):
    require(excited_port in ("motor", "link"), "unknown native port")
    parameters = json.loads((ROOT / "examples/p6-joint.json").read_text(encoding="utf-8"))
    motor = MotorParameters(**parameters["motor"])
    joint = JointParameters(**parameters["joint"])
    n = round(0.4 / dt)
    ticks = np.arange(n + 1) * dt

    def physical_inputs(t):
        sine = math.sin(2 * math.pi * 20 * t)
        return (0.15 * sine, 0) if excited_port == "motor" else (0, 0.6 * sine)

    def rhs(t, state):
        return joint_rhs(state, motor, joint, *physical_inputs(t))

    state = np.zeros(4)
    # Native position/velocity states and transmitted torque are the only
    # measurements used in the reconstruction.
    shaft = [joint_terms(state, joint)[-1]]
    vel = [state[3]]
    for t in ticks[:-1]:
        state = rk4(rhs, t, state, dt)
        shaft.append(joint_terms(state, joint)[-1])
        vel.append(state[3])
    sig = np.asarray(shaft[1:-1])
    v = np.asarray(vel)
    centered = (v[2:] - v[:-2]) / (2 * dt)
    link_friction = joint.load_viscous_nms * v[1:-1] + joint.load_coulomb_nm * np.tanh(
        v[1:-1] / joint.friction_smoothing_rad_s
    )
    estimate = sig - joint.load_inertia_kg_m2 * centered - link_friction
    wrong_j = sig - 1.1 * joint.load_inertia_kg_m2 * centered - link_friction
    # Applied load is sampled only for evaluator comparison, never fed to estimate.
    truth = np.array([physical_inputs(t)[1] for t in ticks[1:-1]])
    return (np.column_stack((ticks[1:-1], truth, sig, v[1:-1], estimate, wrong_j)), {
        "max_reconstructed_error_nm": float(np.max(np.abs(estimate - truth))),
        "max_shaft_as_contact_error_nm": float(np.max(np.abs(sig - truth))),
        "max_10pct_j_error_nm": float(np.max(np.abs(wrong_j - truth))),
    })


def write(path, name, data, header):
    file = path / name
    np.savetxt(file, data, delimiter=",", header=header, comments="")
    return hashlib.sha256(file.read_bytes()).hexdigest()


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    t, external = toy("external")
    _, internal = toy("internal")
    require(np.array_equal(external[:, 1], internal[:, 1]), "same additive port ambiguity lost")
    ratio_ext = external[-1] / external[-1, 0]
    ratio_int = internal[-1] / internal[-1, 0]
    band = {}
    hashes = {}
    for name, angles in (("external", external), ("internal", internal)):
        hashes[f"{name}-step.csv"] = write(out, f"{name}-step.csv", np.column_stack((t, angles)),
                                           "time_s," + ",".join(MODES))
    for hz in FREQUENCIES:
        ticks, pos = toy("external", hz)
        measured = translate(ticks, pos, hz)
        expected = exact_ratios(hz)
        diff = float(max(abs(measured - expected)))
        require(diff < 1e-6, f"numeric versus analytic mismatch at {hz} Hz")
        band[str(hz)] = {"analytic_error": diff,
                         "complex_ratio": np.column_stack((measured.real, measured.imag)).tolist(),
                         "magnitude": abs(measured).tolist()}
        if hz == 20:
            hashes["external-20hz.csv"] = write(
                out, "external-20hz.csv", np.column_stack((ticks, pos)),
                "time_s," + ",".join(MODES),
            )
    deviations = []
    for x in band.values():
        pair = np.asarray(x["complex_ratio"])
        deviations.append(np.hypot(pair[:, 0] - 1, pair[:, 1]))
    dev = np.max(deviations, axis=0)
    each = {}
    for i, mode in enumerate(MODES):
        ext_ok = bool(abs(ratio_ext[i] - 1) <= EXT_TOL)
        int_ok = bool(ratio_int[i] <= INT_MAX)
        band_ok = bool(dev[i] <= EXT_TOL)
        each[mode] = {"external_final_q_rad": float(external[-1, i]),
                      "external_dc_ratio": float(ratio_ext[i]),
                      "internal_dc_ratio": float(ratio_int[i]),
                      "worst_complex_band_deviation": float(dev[i]),
                      "external_dc_ok": ext_ok, "internal_dc_ok": int_ok, "band_ok": band_ok,
                      "toy_compatibility_gates_passed": ext_ok and int_ok and band_ok}
    require([k for k, v in each.items() if v["toy_compatibility_gates_passed"]] == ["matched"],
            "conditional gate changed")
    native = {}
    for role in ("motor", "link"):
        for dt in (DT, DT / 2):
            dat, report = p6_port(role, dt)
            require(report["max_reconstructed_error_nm"] < PORT_TOL, "native link balance error")
            require(report["max_shaft_as_contact_error_nm"] > 20 * PORT_TOL,
                    "shaft-as-contact negative control no longer separates")
            fname = f"native-{role}-{dt*1e6:.0f}us.csv"
            native[fname] = report
            hashes[fname] = write(
                out, fname, dat,
                "time_s,link_load_truth_nm,shaft_nm,link_velocity_rad_s,load_est_nm,wrong_j_est_nm",
            )
    summary = {"evidence": "synthetic conditional compatibility only",
               "mode_order": MODES, "modes": each, "external_band": band,
               "native_port_reconstruction": native, "same_port_blind_ambiguous": True,
               "parameters": {"inertia": J, "viscous": B, "stiffness": K, "gain": GAIN,
                              "filter_s": TAU, "step_s": DT, "contact_delay_s": LATE,
                              "external_ratio_error_limit": EXT_TOL,
                              "internal_dc_ratio_limit": INT_MAX, "port_error_nm": PORT_TOL},
               "sha256": hashes}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n",
                                     encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True, type=Path)
    run(p.parse_args().output)


if __name__ == "__main__":
    main()
