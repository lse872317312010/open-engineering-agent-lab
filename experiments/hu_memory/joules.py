"""Signed three-phase energy accounting over two actual stationary voltage holds."""

import math
from functools import lru_cache

import numpy as np
from frozen import CFG, COST, b, require
from reference import field
from scipy.special import roots_legendre

H = CFG["period_s"] / 2
R = CFG["resistance_ohm"]
PSI = CFG["flux_wb"]
WEIGHT = COST["coefficient"]


@lru_cache(maxsize=128)
def nodes(hz, scale, order):
    """Reuse the independent exponential map at SciPy Gauss points, not the solver trace."""
    xi, weight = roots_legendre(order)
    elapsed = H * (xi + 1) / 2
    v = b.independent()
    maps = np.asarray([v.plant(dict(CFG, period_s=2 * float(t)), hz, scale) for t in elapsed])
    rotation = np.exp(-1j * math.tau * hz * elapsed)
    return maps[:, 0, None], maps[:, 1, None], maps[:, 2, None], rotation[:, None], H * weight / 2


def integrate(hz, scale, start, voltage, order):
    g, coef, d, u, w = nodes(hz, scale, order)
    i = g * start + coef * voltage + d
    values = np.stack(
        ((u * voltage * i.conjugate()).real, R * abs(i) ** 2, math.tau * hz * PSI * i.imag)
    )
    return WEIGHT * np.einsum("j,cjk->ck", w, values)


def ledger(hz, scale, start, end, voltage):
    require(
        start.ndim == 1 and len(start) > 0 and start.shape == end.shape == voltage.shape,
        "half-step arrays",
    )
    require(all(np.all(np.isfinite(x)) for x in (start, end, voltage)), "nonfinite hold")
    lo, hi = (integrate(hz, scale, start, voltage, j) for j in COST["orders"])
    change = WEIGHT / 2 * CFG["nominal_inductance_h"] * scale * (abs(end) ** 2 - abs(start) ** 2)
    balance = hi[0] - hi[1] - hi[2] - change
    require(np.max(abs(balance)) <= COST["half_balance_j"], "hold energy imbalance")
    return lo, hi, change, balance


def segments(t, z):
    i, mid, end, v0, v1 = (field(z, k) for k in ("i", "mid", "end", "v0", "v1"))

    def halves(a, b):
        return np.column_stack((a, b))[CFG["pre_ticks"] :].ravel()

    return halves(i, mid), halves(mid, end), halves(v0, v1)


def measure(t, z):
    start, end, v = segments(t, z)
    require(len(end) == 2 * (t.pulse_ticks + t.recovery_ticks), "loss window length")
    lo, hi, change, balance = ledger(t.hz, t.scale, start, end, v)
    windows = {}
    for name, lft, right in (
        ("pulse", 0, 2 * t.pulse_ticks),
        ("return", 2 * t.pulse_ticks, len(end)),
        ("total", 0, len(end)),
    ):
        ix = slice(lft, right)
        input_energy, copper, shaft = hi[:, ix].sum(axis=1)
        magnetic = (
            WEIGHT
            / 2
            * CFG["nominal_inductance_h"]
            * t.scale
            * (abs(end[right - 1]) ** 2 - abs(start[lft]) ** 2)
        )
        err = input_energy - copper - shaft - magnetic
        quadrature = float(np.max(np.sum(abs(hi[:, ix] - lo[:, ix]), axis=1)))
        require(quadrature <= COST["quadrature_j"], "quadrature mismatch")
        require(
            abs(err) <= COST["window_balance_j"]
            and abs(magnetic - change[ix].sum()) <= COST["window_balance_j"],
            "window energy mismatch",
        )
        amp = np.abs(np.r_[start[lft], end[ix]])
        j = int(np.argmax(amp))
        windows[name] = dict(
            input_j=float(input_energy),
            copper_j=float(copper),
            mechanical_j=float(shaft),
            magnetic_j=float(magnetic),
            peak_a=float(amp[j]),
            peak_half=int(lft + j - 2 * t.pulse_ticks),
            balance_j=float(err),
            quad_j=quadrature,
        )
    return dict(**windows, max_half_error_j=float(np.max(abs(balance))))
