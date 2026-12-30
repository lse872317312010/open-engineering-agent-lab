"""Colgate/Brown source-clock quantized virtual wall with passive surrogate load."""

import argparse
import hashlib
import inspect
import json
import math
import os
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import colgate_features, load
from oeal.multiphysics import rk4

SOURCE_SHA = "7d49a321b762d768ce32530d3a62813fcbbdb9b18e31ae7631dbcf0d050c0ee2"
J, KH, BH, ANCHOR = 0.002, 20.0, 0.04, 0.02
K, B = 200.0, 0.1
DURATION = 2.0
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/classic_paper_components.py":
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa",
    "examples/paper/classic_colgate.json":
        "0ea25c5bf3582f7974b008b51cf25d3ef7288f6d0c4cb73830f7a4e0df3f115e",
    "examples/paper/classic_colgate_slow.json":
        "58c5acbadf2478d21b25d36e7f53fe2fd296609d4f1333d58235826c12fa6b42",
    "examples/paper/classic_colgate.md":
        "ad57bf29b396cafb95052bb9dcfb7016614e9c7425a20d4afd603898b70c8d49",
    "src/oeal/multiphysics.py":
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}


def _check_pins():
    for name, digest in PINS.items():
        path = ROOT / name
        if (not path.is_file() or path.resolve() != path
                or hashlib.sha256(path.read_bytes()).hexdigest() != digest):
            raise ValueError("reviewed Colgate implementation or fixture differs")
    if (Path(inspect.getfile(load)).resolve() != ROOT / "benchmarks/classic_paper_components.py"
            or Path(inspect.getfile(rk4)).resolve() != ROOT / "src/oeal/multiphysics.py"):
        raise ValueError("reviewed Colgate import identity differs")


def _exact_path(value):
    return Path(os.path.abspath(value))


def quantize(x, cpr):
    if cpr is None:
        return x
    q = math.tau / cpr
    return q * math.floor(x / q + 0.5)


def exact_hold(state, torque, period, damping):
    """Independent closed-form damped oscillator about constant-torque equilibrium."""
    x, v = state
    equilibrium = ANCHOR + torque / KH
    d = x - equilibrium
    decay = damping / (2 * J)
    w2 = KH / J - decay**2
    if w2 > 0:
        w = math.sqrt(w2)
        co, si = math.cos(w * period), math.sin(w * period) / w
    elif w2 < 0:
        w = math.sqrt(-w2)
        co, si = math.cosh(w * period), math.sinh(w * period) / w
    else:
        co, si = 1.0, period
    e = math.exp(-decay * period)
    return np.array(
        [
            equilibrium + e * (d * co + (v + decay * d) * si),
            e * (v * co - (KH / J * d + decay * v) * si),
        ]
    )


def energy(x):
    return 0.5 * J * x[1] ** 2 + 0.5 * KH * (x[0] - ANCHOR) ** 2


def case(period, cpr, filtered, engaged, gate="position", virtual_b=B, substeps=16):
    # Source external damper .22 Nm s/rad; disengaged/internal friction is
    # unavailable, so add explicit synthetic baseline .02 to both.
    internal_b = 0.02
    physical_b = internal_b + (0.22 if engaged else 0.0)
    total_b = physical_b + BH
    tau = 1 / (math.tau * 30) if filtered else 0.0
    source_margin_external = (
        (0.22 if engaged else 0.0)
        - K * period / 2
        - max(-virtual_b, virtual_b * period / (2 * tau + period))
    )
    modeled_margin = (
        physical_b - K * period / 2 - max(-virtual_b, virtual_b * period / (2 * tau + period))
    )
    model = load("colgate" if period == 0.001 else "colgate_slow")
    x = np.array([-0.02, 0.0, 0.0])  # angle, speed, integrated mechanical dissipation
    initial_energy = energy(x)
    initial_wall = 0.5 * K * max(x[0], 0) ** 2
    oracle = x[:2].copy()
    same_input = x[:2].copy()
    prev = quantize(float(x[0]), cpr)
    oracle_prev = prev
    vhat = oracle_vhat = 0.0
    own_work = 0.0
    counts = dict(contact=0, positive_torque=0, sample_contact_change=0, encoder_active=0)
    last_contact = False
    max_native_exact = np.zeros(2)
    max_independent_closed_loop = np.zeros(2)
    max_energy_balance = max_compiler_torque = max_virtual_energy_excess = 0.0
    max_torque_diff = max_port_excess = 0.0
    terminated = None
    records = []

    def command(q, last, vlast):
        vnew = (tau * vlast + q - last) / (tau + period)
        torque = -K * q - virtual_b * vnew if q > 0 else 0.0
        if gate == "compressive":
            torque = min(0.0, torque)
        return torque, vnew

    for tick in range(round(DURATION / period)):
        t = tick * period
        q = quantize(float(x[0]), cpr)
        oq = quantize(float(oracle[0]), cpr)
        if abs(q) > 1 or abs(oq) > 1:
            terminated = "native" if abs(q) > 1 else "independent"
            break
        u, new_v = command(q, prev, vhat)
        # Existing compiled Eq2 in-wall unfiltered calculation. Gate/filter
        # outside this component remain explicit and independently audited.
        compiled = model.step(colgate_features(q, K, virtual_b, physical_b), {"prev": prev})
        raw_unfiltered = -K * q - virtual_b * (q - prev) / period
        max_compiler_torque = max(
            max_compiler_torque, abs(compiled["outputs"]["torque_norm"] - raw_unfiltered)
        )
        # Independent filter/torque expression via difference form.
        ov = (tau / (tau + period)) * oracle_vhat + (oq - oracle_prev) / (tau + period)
        ou = -(K * oq + virtual_b * ov) if oq > 0 else 0.0
        if gate == "compressive":
            ou = -max(0.0, -ou)
        oracle = exact_hold(oracle, ou, period, total_b)
        oracle_prev, oracle_vhat = oq, ov
        counts["contact"] += int(q > 0)
        counts["positive_torque"] += int(u > 0)
        counts["sample_contact_change"] += int((q > 0) != last_contact)
        counts["encoder_active"] += int(q != prev)
        last_contact = q > 0
        prev, vhat = q, new_v
        previous_x = float(x[0])

        def rhs(_, s, u=u):
            return np.array(
                [s[1], (u - total_b * s[1] - KH * (s[0] - ANCHOR)) / J, total_b * s[1] ** 2]
            )

        for i in range(substeps):
            x = rk4(rhs, t + i * period / substeps, x, period / substeps)
        same_input = exact_hold(same_input, u, period, total_b)
        own_work += u * (x[0] - previous_x)
        max_native_exact = np.maximum(max_native_exact, np.abs(x[:2] - same_input))
        max_independent_closed_loop = np.maximum(
            max_independent_closed_loop, np.abs(x[:2] - oracle)
        )
        max_torque_diff = max(max_torque_diff, abs(u - ou))
        eb = energy(x) + x[2] - initial_energy - own_work
        max_energy_balance = max(max_energy_balance, abs(eb))
        wall_storage = 0.5 * K * max(x[0], 0) ** 2
        max_virtual_energy_excess = max(
            max_virtual_energy_excess, own_work + wall_storage - initial_wall
        )
        max_port_excess = max(
            max_port_excess, own_work + wall_storage - initial_wall - physical_b / total_b * x[2]
        )
        records.append((t + period, float(x[0]), float(x[1]), u, vhat))
    data = np.array(records)
    tail = data[:, 0] >= 1.5
    return dict(
        period_s=period,
        encoder_quantum_rad=math.tau / cpr if cpr else 0.0,
        source_one_count_velocity_increment_rad_s=math.tau / cpr / (tau + period) if cpr else 0.0,
        filter_tau_s=tau,
        cpr=cpr,
        filtered=filtered,
        engaged=engaged,
        gate=gate,
        K_nm_rad=K,
        B_nm_s_rad=virtual_b,
        physical_b_nm_s_rad=physical_b,
        source_external_only_margin_nm_s_rad=source_margin_external,
        modeled_margin_nm_s_rad=modeled_margin,
        control_ticks=len(data),
        native_steps=len(data) * substeps,
        substeps=substeps,
        peak_abs_torque_nm=float(np.max(np.abs(data[:, 3]))),
        peak_abs_speed_rad_s=float(np.max(np.abs(data[:, 2]))),
        peak_quantized_velocity_rad_s=float(np.max(np.abs(data[:, 4]))),
        executed_time_s=float(data[-1, 0]),
        terminated_scope_exceeded=terminated,
        tail_angle_mean_rad=float(np.mean(data[tail, 1]))
        if np.any(tail) and terminated is None
        else None,
        tail_angle_pp_rad=float(np.ptp(data[tail, 1]))
        if np.any(tail) and terminated is None
        else None,
        tail_speed_rms_rad_s=float(np.sqrt(np.mean(data[tail, 2] ** 2)))
        if np.any(tail) and terminated is None
        else None,
        wall_work_j=float(own_work),
        final_wall_storage_j=0.5 * K * max(float(x[0]), 0) ** 2,
        max_virtual_energy_excess_j=float(max_virtual_energy_excess),
        max_port_energy_excess_after_physical_dissipation_j=float(max_port_excess),
        max_energy_balance_error_j=float(max_energy_balance),
        model_compiled_eq2_max_nm=max_compiler_torque,
        same_input_position_speed_max=max_native_exact.tolist(),
        independent_closed_loop_position_speed_max=max_independent_closed_loop.tolist(),
        independent_torque_max_nm=max_torque_diff,
        **counts,
    )


def run(pdf):
    pdf = _exact_path(pdf)
    if not pdf.is_file() or pdf.resolve() != pdf:
        raise ValueError("wrong source PDF")
    raw = pdf.read_bytes()
    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("wrong source PDF")
    _check_pins()
    cases = [
        case(t, cpr, f, e)
        for t in (0.001, 0.01)
        for cpr in (8000, 900000)
        for f in (False, True)
        for e in (False, True)
    ]
    # Compare unilateral operator interpretations, unquantized reference and finer
    # integration in one exact source-configuration-centered case.
    cases += [
        case(0.001, 900000, False, True, "compressive"),
        case(0.001, None, False, True),
        case(0.001, 8000, False, True, virtual_b=-0.1),
        case(0.001, 8000, False, True, substeps=32),
        case(0.01, 8000, False, True, substeps=32),
    ]
    return dict(
        doi="10.1109/ROBOT.1994.351077",
        source_sha256=SOURCE_SHA,
        source="Eq2/4/5/6 Fig3/4 source setup and 16 configurations",
        assumed_surrogate=dict(
            inertia_kg_m2=J,
            human_k_nm_rad=KH,
            human_b_nm_s_rad=BH,
            anchor_rad=ANCHOR,
            internal_b_nm_s_rad=0.02,
            initial_angle_rad=-0.02,
            duration_s=DURATION,
        ),
        cases=cases,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def publish(pdf, output, *, verify_only=False):
    out = _exact_path(output)
    if out.parent.resolve() != out.parent or not out.parent.is_dir() or out.is_symlink():
        raise ValueError("linked or invalid output location")
    if verify_only:
        if not out.is_file() or out.resolve() != out:
            raise ValueError("existing regular result required")
    elif out.exists():
        raise ValueError("fresh result file required")
    raw = (json.dumps(run(pdf), indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if verify_only:
        if out.resolve() != out or out.read_bytes() != raw:
            raise ValueError("fresh Colgate calculation differs from recorded result")
    else:
        with out.open("xb") as stream:
            stream.write(raw)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.source_pdf, a.out, verify_only=a.verify_only)
