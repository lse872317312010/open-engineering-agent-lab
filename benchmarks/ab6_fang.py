"""Fang. Frozen-speed certificates and a separate voltage-limited counterexample."""

import cmath
import math

import numpy as np

from benchmarks import ab5_control as c
from oeal.foc import average_svpwm

MODES = ("fang", "fang_post", "fang_applied", "fang_scale")
G = c.T / c.L
C = 1 - 1j * c.W * c.T
TURN = cmath.exp(-1j * c.W * c.T)
A = math.exp(-c.R * G) * TURN
B = -math.expm1(-c.R * G) * TURN**2 / (c.R * G)
D = -1j * c.W * c.PSI * (1 - A) / (c.R + 1j * c.W * c.L)
LIMIT = c.Design("fang").limit
TRIP = 15.0
COUNT = 260


def dynamics(mode):
    if mode not in MODES:
        raise ValueError("unknown prior")
    h = TURN if mode == "fang_applied" else 1.0
    gain = c.gains.G / G if mode == "fang_scale" else 1.0
    q = G * c.gains.B2 * gain
    pred = np.array([C - c.gains.B1, c.gains.B1, -1, h])
    bias = np.array([-q, q, 1.0, 0.0])
    return np.array([[A, 0, 0, B], pred, bias, bias - C * pred]), h, q


def schur(h, q):
    """On the image w=F-c*p for perturbations, the fourth root is zero."""
    f = c.gains.B1
    m = np.array([[A, -B * C, B], [C - f, f - h * C, h - 1], [-q, q, 1]])
    t = np.trace(m)
    coeff = np.array([1, -t, (t * t - np.trace(m @ m)) / 2, -np.linalg.det(m)])
    gaps = []
    while len(coeff) > 1:
        coeff = coeff / coeff[0]
        margin = 1 - abs(coeff[-1])
        gaps.append(float(margin))
        if margin <= 0:
            break
        coeff = (coeff - coeff[-1] * coeff[::-1].conj())[:-1]
    return gaps


def certificate():
    """Discrete Lyapunov test in A-equivalent units. Includes the queue state."""
    a, _, _ = dynamics("fang_scale")
    eye = np.eye(4)
    p = np.linalg.solve(np.eye(16) - np.kron(a.conj().T, a.T), eye.ravel()).reshape(4, 4)
    p = np.round((p + p.conj().T) / 2, 8)
    q = p - a.conj().T @ p @ a
    eig = np.linalg.eigvalsh(p)
    floor = float(np.linalg.eigvalsh(q).min())
    residual = float(np.linalg.norm(q - eye, ord=2))
    if min(eig[0], floor) <= 0 or residual > 1e-6:
        raise ArithmeticError("no Lyapunov certificate")
    # A(s) is affine. P-A(s)*PA(s) is matrix concave, so both endpoints
    # give a lower bound for the whole gain interval with this same P.
    low, high = 0.075, 0.1
    decay = []
    for factor in (low, high):
        trial = dynamics("fang")[0]
        trial[2:, :2] += (factor - 1) * trial[2, :2]
        decay.append(float(np.linalg.eigvalsh(p - trial.conj().T @ p @ trial).min()))
    centre = c.gains.G / G
    w0 = -D / B
    kw = (1 - A) / B
    shift = np.array([1.0, 1.0, kw + C - 1, kw])
    proj = np.sqrt(np.diag(np.linalg.inv(p)).real)
    norm = math.sqrt(np.vdot(shift, p @ shift).real)
    rho, ref, ball = 2.30, 0.96, 0.138
    if not (
        min(decay) > 0.28
        and 0.99 < eig[0] <= eig[-1] < 275
        and proj[0] < 0.680
        and proj[3] < 0.677
        and abs(w0) < 1.875
        and abs(kw) < 0.063
        and norm < 2.316
    ):
        raise ArithmeticError("insufficient stability margin")
    current = (1 + 0.680 * 2.316) * ref + G * (LIMIT + c.W * c.PSI)
    voltage = (1.875 + (0.063 + 0.677 * 2.316) * ref) / G
    if not (
        current < TRIP
        and voltage < LIMIT
        and 1.875 + 0.677 * rho < G * LIMIT
        and 0.680 * rho + G * (LIMIT + c.W * c.PSI) < TRIP
        and 275 * ball**2 < rho**2
    ):
        raise ArithmeticError("region could clip")
    return p, dict(
        min_eigenvalue=float(eig[0]),
        max_eigenvalue=float(eig[-1]),
        residual=residual,
        min_decay=floor,
        robust_decay=min(decay),
        endpoint_decay=decay,
        beta2_factor=centre,
        low_factor=low,
        high_factor=high,
        normalised_radius_a=float(rho),
        inner_ball_a=ball,
        step_bound_a=ref,
        step_inter_sample_bound_a=current,
        step_voltage_bound_v=voltage,
        matrix_real=p.real.tolist(),
        matrix_imag=p.imag.tolist(),
    )


def sat(w):
    return w if abs(w) <= G * LIMIT else w * (G * LIMIT / abs(w))


def oracle(z, mode, h, q, r):
    i, p, f, w = map(complex, z)
    applied = sat(w)
    memory = h * (applied if mode in ("fang_post", "fang_applied") else w)
    pred = C * i + memory - f - c.gains.B1 * (i - p)
    bias = f - q * (i - p)
    return np.array([A * i + B * applied + D, pred, bias, r - C * pred + bias])


def trial(mode, offset, ref, p):
    """One new perturbation, no imposed q step except the certified step witness."""
    a, h, q = dynamics(mode)
    center = np.linalg.solve(np.eye(4) - a, np.array([D, 0.0, 0.0, ref]))
    setup = c.Design(mode)
    case = setup.clock()
    issue = c.controller(setup)
    held = setup.preload()
    x = np.array([offset, 0.0])
    w0 = -D / B
    z = np.array([offset, 0.0, w0, w0])
    rows = []
    for k in range(COUNT):
        theta = c.W * k * c.T
        i = complex(*x)
        (raw,), gap = issue(i, ref, held * cmath.exp(-1j * theta))
        voltage = raw * cmath.exp(1j * theta)
        u = complex(*average_svpwm(voltage.real, voltage.imag, setup.bus)[:2])
        z0 = z
        z = oracle(z, mode, h, q, ref)
        x = c.hu.advance_electrical(case, c.M, x, k * c.T, held.real, held.imag, 32)
        endpoint = complex(*x)
        decay = float(np.vdot(z0 - center, p @ (z0 - center)).real)
        rows.append(
            dict(
                k=k,
                time_s=k * c.T,
                d_a=i.real,
                q_a=i.imag,
                ref_q_a=ref.imag,
                raw_d_v=raw.real,
                raw_q_v=raw.imag,
                prior_d_v=issue.probe["prior_d_v"],
                prior_q_v=issue.probe["prior_q_v"],
                held_alpha_v=held.real,
                held_beta_v=held.imag,
                staged_alpha_v=u.real,
                staged_beta_v=u.imag,
                clipped=int(abs(raw) > LIMIT),
                next_d_a=endpoint.real,
                next_q_a=endpoint.imag,
                oracle_d_a=z[0].real,
                oracle_q_a=z[0].imag,
                error_a=abs(z[0] - endpoint),
                error_v=max(gap, abs(raw - z[-1] / G)),
                current_a=abs(endpoint),
                energy_a2=decay,
            )
        )
        held = u
        if abs(endpoint) > TRIP:
            break
    margins = schur(h, q)
    radius = float(max(abs(np.linalg.eigvals(a))))
    if (min(margins) > 0) != (radius < 1) or abs(c.linear_fang(mode, c.M) - radius) > 1e-10:
        raise ArithmeticError("disagreeing linear tests")
    clips = [row["k"] for row in rows if row["clipped"]]
    if max(x["error_a"] for x in rows) > 1e-6 or max(x["error_v"] for x in rows) > 1e-5:
        raise ArithmeticError("independent saturated recurrence disagrees")
    if any(math.hypot(r["held_alpha_v"], r["held_beta_v"]) > LIMIT + 1e-12 for r in rows):
        raise ArithmeticError("outside voltage disk")
    measured = rows[-1]["current_a"]
    if (measured > TRIP) != (abs(z[0]) > TRIP):
        raise ArithmeticError("independent current trip disagrees")
    if mode == "fang_scale":
        if (
            clips
            or measured > TRIP
            or any(
                b["energy_a2"] > a["energy_a2"] + 1e-12
                for a, b in zip(rows[:-1], rows[1:], strict=True)
            )
        ):
            raise ArithmeticError("left certified region")
    elif measured <= TRIP or not clips or clips[0] >= rows[-1]["k"]:
        raise ArithmeticError("no saturated counterexample")
    return dict(
        ticks=len(rows),
        mode=mode,
        offset_a=offset,
        step_q_a=ref.imag,
        schur=margins,
        radius=radius,
        equilibrium_a=float(abs(center[0])),
        first_clip=clips[0] if clips else None,
        clips=len(clips),
        peak_raw_v=max(abs(complex(r["raw_d_v"], r["raw_q_v"])) for r in rows),
        peak_applied_v=max(math.hypot(r["held_alpha_v"], r["held_beta_v"]) for r in rows),
        max_error_a=max(r["error_a"] for r in rows),
        max_error_v=max(r["error_v"] for r in rows),
        initial_energy_a2=rows[0]["energy_a2"],
        terminal_a=measured,
        status="current_trip" if measured > TRIP else "inside",
    ), rows


def run():
    p, proof = certificate()
    metrics, traces = {}, {}
    delta = min(0.01, 0.95 * proof["inner_ball_a"])
    for mode in MODES:
        metrics[mode], traces[mode] = trial(mode, delta, 0j, p)
    metrics["step"], traces["step"] = trial("fang_scale", 0.0, 1j * proof["step_bound_a"], p)
    return dict(certificate=proof, cases=metrics), traces
