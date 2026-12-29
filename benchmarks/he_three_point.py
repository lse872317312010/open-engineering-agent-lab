"""Independent SPMSM sign diagnostics, He Eqs 1–3. See docs/paper-cd4-boundaries.md."""

import math

import numpy as np

H = 125e-6
R0, R1, L0, L1 = 0.5, 0.9, 0.004, 0.0075  # ohms, henries
PAD = 1e-8  # A, numerical margin; no directed-rounding guarantee


def _range(x, a, b):
    return np.minimum(x * a, x * b), np.maximum(x * a, x * b)


def _check(w, span, *positive):
    if (
        not math.isfinite(w)
        or abs(w * span) >= math.pi / 2
        or any(not np.isfinite(x).all() or np.any(np.asarray(x) < 0) for x in positive)
    ):
        raise ValueError("outside fixed-speed or measurement bounds")


def sampled(time_s, local_a):
    """(2N+1) contiguous 125 us sample instants and complex local dq A to N triples.

    Times identify ADC epochs, not software availability. Distinct values with
    lying timestamps need an independent consistency check. No interpolation.
    """
    t, y = np.asarray(time_s, float), np.asarray(local_a, complex)
    if (
        t.ndim != 1
        or len(t) < 3
        or not len(t) % 2
        or t.shape != y.shape
        or not np.isfinite([t, y]).all()
        or np.max(abs(t - t[0] - H * np.arange(len(t)))) > 1e-13
    ):
        raise ValueError("need successive ADC instants including both endpoints")
    return np.column_stack((y[:-1:2], y[1::2], y[2::2]))


def common(lo, hi):
    """Necessary common value for a constant physical parameter vector at fixed speed."""
    lo, hi = np.asarray(lo), np.asarray(hi)
    if (
        lo.ndim != 1
        or not lo.size
        or hi.shape != lo.shape
        or not np.isfinite([lo, hi]).all()
        or np.any(lo > hi)
    ):
        raise ValueError("invalid enclosure")
    i, j = int(lo.argmax()), int(hi.argmin())
    return dict(
        max_lower_a=float(lo[i]),
        min_upper_a=float(hi[j]),
        gap_a=float(lo[i] - hi[j]),
        witness=[i, j],
    )


def ends(w, first, last, terminal, axis_a, delta_v):
    """Stationary 250 us word in the starting basis. Local dq endpoints and known rad/s.

    Bounds are per ADC component (A) and terminal vector norm (V). For 0<|w*2H|<π/2,
    PM sign is −sign(w) times the q residual sign. No information at rest.
    """
    t = 2 * H
    _check(w, t, axis_a, delta_v)
    x, y, u = np.asarray([first, last, terminal], complex)
    if x.ndim != 1 or not x.size or not np.isfinite([x, y, u]).all():
        raise ValueError("need aligned arrays")
    axis_a = np.broadcast_to(axis_a, x.shape)
    delta_v = np.broadcast_to(delta_v, x.shape)
    e = np.exp(-1j * w * t)
    a = math.exp(-R0 * t / L1)
    g = -math.expm1(-R0 * t / L0) / R0
    i, j = _range((e * x).imag, math.exp(-R1 * t / L0), a)
    p, q = _range((e * u).imag, -math.expm1(-R1 * t / L1) / R1, g)
    margin = axis_a * (1 + a * (abs(e.real) + abs(e.imag))) + delta_v * g + PAD
    bounds = y.imag - j - q - margin, y.imag - i - p + margin
    if not np.isfinite(bounds).all():
        raise ValueError("nonfinite endpoint enclosure")
    return bounds


def three(w, adc, error_a, *, dwell_s=None, word_v=None, delta_v=0.0):
    """Enclose the common PM term using N x 3 local dq ADC values (complex A).

    w is known electrical rad/s. error_a bounds complex norm per observation.
    Omit the program only for a single stationary voltage hold. Otherwise supply
    (N,2,M) aligned durations and complex stationary words in the same kT basis.
    delta_v bounds each dwell's voltage error magnitude including angle uncertainty.
    """
    _check(w, 1.5 * H, error_a, delta_v)
    y = np.asarray(adc, complex)
    if y.ndim != 2 or y.shape[1] != 3 or not len(y) or not np.isfinite(y).all():
        raise ValueError("expected chronological triples")
    x, mid, end = y.T
    eps = np.broadcast_to(error_a, y.shape).T
    e = np.exp(-1j * w * H)
    left = (end - e * mid).real
    right = (e * (mid - e * x)).real
    if dwell_s is None:
        if word_v is not None or np.any(delta_v):
            raise ValueError("edge times required for voltage differences")
    else:
        dt = np.asarray(dwell_s, float)
        v = np.asarray(word_v, complex)
        if (
            dt.ndim != 3
            or dt.shape[:2] != (len(x), 2)
            or v.shape != dt.shape
            or not np.isfinite([dt, v]).all()
            or np.any(dt <= 0)
            or np.any(abs(dt.sum(axis=2) - H) > 1e-15)
        ):
            raise ValueError("invalid half-period partition")
        dist = np.maximum(0.0, H - dt.cumsum(axis=2))
        signed = (e**2 * v).real * np.array([-1.0, 1.0])[None, :, None]
        radius = (dt * np.broadcast_to(delta_v, dt.shape)).sum(axis=(1, 2))
    lo = np.full(len(x), np.inf)
    hi = -lo
    rates = np.linspace(R0 / L1, R1 / L0, 65)
    for p, q in zip(rates[:-1], rates[1:], strict=True):
        lmin, lmax = max(L0, R0 / q), min(L1, R1 / p)
        a = math.exp(-p * H)
        i, j = _range(right, math.exp(-q * H), a)
        margin = eps[2] + (1 + a) * eps[1] + a * eps[0] + PAD
        umin = umax = 0.0
        if dwell_s is not None:
            g = np.exp(-p * dist) * (-np.expm1(-p * dt)) / p
            f = np.exp(-q * dist) * (-np.expm1(-q * dt)) / q
            low, high = _range(signed, f, g)
            umin = _range(low.sum(axis=(1, 2)) - radius, 1 / lmax, 1 / lmin)[0]
            umax = _range(high.sum(axis=(1, 2)) + radius, 1 / lmax, 1 / lmin)[1]
        lo = np.minimum(lo, left - j - umax - margin)
        hi = np.maximum(hi, left - i - umin + margin)
    if not np.isfinite([lo, hi]).all():
        raise ValueError("nonfinite enclosure")
    return lo, hi


def required_axis_a(w, adc, resistance_ohm, inductance_h, flux_wb):
    """Exact single-triple minimum component error for a *fixed* SPMSM hypothesis.

    One unconstrained stationary word, local dq samples, both endpoint errors free.
    Independent triples do not enforce a common ADC error at shared instants.
    Negative PM hypotheses here are algebraic only. No OEAL plant is initialized.
    """
    _check(w, 1.5 * H)
    y = np.asarray(adc, complex)
    if (
        y.ndim != 2
        or y.shape[1] != 3
        or not len(y)
        or not np.isfinite(y).all()
        or not R0 <= resistance_ohm <= R1
        or not L0 <= inductance_h <= L1
        or not math.isfinite(flux_wb)
    ):
        raise ValueError("outside fixed hypothesis family")
    s = -resistance_ohm / inductance_h
    a, e = math.exp(s * H), np.exp(-1j * w * H)
    b = -1j * w * flux_wb / inductance_h * np.expm1((s - 1j * w) * H) / (s - 1j * w)
    g = np.array([a * e**2, -(1 + a) * e, 1.0])
    d = y @ g - (1 - e) * b
    # Normals to the six generator directions of three rotated component boxes.
    rot = g.conj() / abs(g)
    axes = rot[:, None] * g
    width = (abs(axes.real) + abs(axes.imag)).sum(axis=1)
    proj = d[:, None] * rot
    lower = np.max(np.maximum(abs(proj.real), abs(proj.imag)) / width, axis=1)
    if not np.isfinite(lower).all():
        raise ValueError("nonfinite error bound")
    return lower
