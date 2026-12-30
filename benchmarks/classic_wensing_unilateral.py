"""Wensing Eq.13 passive impact and explicitly new unilateral ground scope."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import load, wensing_features
from oeal.multiphysics import rk4

SOURCE_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
MB, R, KI, G, V0 = 32.0, 0.1, 1e6, 9.81, 1.0
DURATION, STEP = 0.25, 20e-6


def effective_mass(ml, inertia):
    # Alternate form from Eq.8, independently compare generalized inverse inertia.
    return ml + MB * inertia / (MB * R**2 + inertia)


def exact_normal(t, m, unilateral):
    """Event-resolved scalar reference for compression-positive coordinates."""
    omega = math.sqrt(KI / m)
    xe = G / omega**2
    contact_s = (math.pi + 2 * math.atan(G / (omega * V0))) / omega
    flight_s = 2 * V0 / G
    phase = t % (contact_s + flight_s) if unilateral else t
    if unilateral and phase >= contact_s:
        flight_t = phase - contact_s
        x = -V0 * flight_t + 0.5 * G * flight_t**2
        v = -V0 + G * flight_t
        return x, v, 0.0
    angle = omega * phase
    x = xe * (1 - math.cos(angle)) + V0 / omega * math.sin(angle)
    v = xe * omega * math.sin(angle) + V0 * math.cos(angle)
    return x, v, KI * (max(0.0, x) if unilateral else x)


def simulate(ml, inertia, unilateral, dt=STEP):
    """Native generalized system with passive actuator and chosen spring contact."""
    mass = np.array([[MB + ml, R * ml], [R * ml, R**2 * ml + inertia]])
    g_vector = np.array([(MB + ml) * G, R * ml * G])
    j = np.array([1.0, R])
    inv = np.linalg.inv(mass)
    m = effective_mass(ml, inertia)
    matrix_mass = 1 / float(j @ inv @ j)
    omega = math.sqrt(KI / m)
    model = load("wensing")
    out = model.step(wensing_features(MB, ml, inertia, R, KI, 70.0), {})["outputs"]
    compiled_omega = math.sqrt(out["rigid_freq_sq"])
    grid = np.linspace(0, DURATION, round(DURATION / dt) + 1)
    state = np.array([0.0, 0.0, V0, 0.0])

    # q is down-positive, theta signed so compression x=J q.
    def force(q):
        x = float(j @ q)
        return KI * (max(x, 0.0) if unilateral else x)

    def rhs(_, x):
        return np.concatenate((x[2:], inv @ (g_vector - j * force(x[:2]))))

    def energy(x):
        q, v = x[:2], x[2:]
        d = float(j @ q)
        return float(
            0.5 * v @ mass @ v - g_vector @ q + 0.5 * KI * (max(d, 0.0) if unilateral else d) ** 2
        )

    initial_energy = energy(state)
    history = []
    max_energy = 0.0
    max_error = np.zeros(3)
    release = []
    recontacts = []
    old_normal = 0.0
    for k, t in enumerate(grid):
        x, v = float(j @ state[:2]), float(j @ state[2:])
        f = force(state[:2])
        normal = np.array([x, v, f])
        expected = np.array(exact_normal(float(t), m, unilateral))
        max_error = np.maximum(max_error, np.abs(normal - expected))
        max_energy = max(max_energy, abs(energy(state) - initial_energy))
        history.append((x, v, f))
        if k and old_normal >= 0 and x < 0:
            release.append(float(t - dt + dt * old_normal / (old_normal - x)))
        elif k and old_normal < 0 and x >= 0:
            recontacts.append(float(t - dt + dt * (-old_normal) / (x - old_normal)))
        old_normal = x
        if k < len(grid) - 1:
            state = rk4(rhs, float(t), state, dt)
    trace = np.array(history)
    contact_s = (math.pi + 2 * math.atan(G / (omega * V0))) / omega
    recontact_s = contact_s + 2 * V0 / G
    peak = m * G + math.sqrt((m * G) ** 2 + KI * m * V0**2)
    first_mask = grid <= contact_s

    # Signed impulse; trapezoid rule on uniform native grid, compared to
    # independent endpoint normal momentum balance, not a measured impact.
    def integrate(values):
        return float(np.sum((values[:-1] + values[1:]) * np.diff(grid)) * 0.5)

    impulse = integrate(trace[:, 2])
    impulse_expected = m * (G * DURATION - (trace[-1, 1] - V0))
    neg_impulse = integrate(np.maximum(-trace[:, 2], 0))
    return dict(
        leg_kg=ml,
        inertia_kg_m2=inertia,
        unilateral=unilateral,
        dt_s=dt,
        effective_mass_kg=m,
        matrix_mass_error_kg=abs(m - matrix_mass),
        compiled_frequency_error_rad_s=abs(compiled_omega - omega),
        source_peak_n=peak,
        first_native_peak_n=float(np.max(trace[first_mask, 2])),
        peak_sample_abs_error_n=abs(float(np.max(trace[first_mask, 2])) - peak),
        max_compression_error_m=float(max_error[0]),
        max_normal_speed_error_m_s=float(max_error[1]),
        max_force_error_n=float(max_error[2]),
        max_total_energy_error_j=max_energy,
        min_reaction_n=float(np.min(trace[:, 2])),
        max_reaction_n=float(np.max(trace[:, 2])),
        first_release_s=release[0] if release else None,
        first_recontact_s=recontacts[0] if recontacts else None,
        source_first_zero_crossing_s=contact_s,
        conditional_ballistic_recontact_s=recontact_s,
        native_recontact_count=len(recontacts),
        negative_reaction_impulse_ns=neg_impulse,
        signed_reaction_impulse_ns=impulse,
        normal_impulse_balance_error_ns=abs(impulse - impulse_expected),
        native_steps=len(grid) - 1,
    )


def run(source_pdf):
    if hashlib.sha256(Path(source_pdf).read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("wrong source PDF")
    # Source ranges plotted in Fig3; center point Fig4. Not author experimental settings.
    cases = [
        simulate(ml, inertia, u)
        for ml in (0.3, 3.0, 10.0)
        for inertia in (0.001, 0.01, 0.1)
        for u in (False, True)
    ]
    cases += [simulate(3.0, 0.01, u, STEP / 2) for u in (False, True)]
    return dict(
        doi="10.1109/TRO.2016.2640183",
        pdf_sha256=SOURCE_SHA,
        source="Fig2, Fig3, Fig4, Eq1-4, Eq8, Eq13",
        source_parameters=dict(body_kg=MB, radius_m=R, contact_n_m=KI, impact_speed_m_s=V0),
        assumed_gravity_m_s2=G,
        scope=(
            "original ideal bilateral initial compression plus "
            "new conditional unilateral elastic contact"
        ),
        cases=cases,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    Path(a.out).write_text(json.dumps(run(a.source_pdf), indent=2, sort_keys=True) + "\n")
