"""Internal roots of the registered 1-DOF dual-word loop. No plant stepping code."""

from dataclasses import dataclass

import numpy as np
from scipy.linalg import det, eigvals


def classification(radius, tolerance=1e-8):
    if not np.isfinite(radius):
        raise ValueError("spectrum must be finite")
    if abs(radius - 1) <= tolerance:
        return "boundary"
    return "inside" if radius < 1 else "outside"


def determinant(z, p, q, k, alpha, beta):
    return z * (z * (z - p) * (z - 1) + k * (z - q) * (alpha * z + beta))


def real_determinant(z, *coefficients):
    # Conjugate coefficients, not the Fourier variable.
    return determinant(z, *coefficients) * determinant(z.conjugate(), *coefficients).conjugate()


def jury(gain, a):
    b = 1 - a
    return (gain, 2 - gain * (a - b), 1 - gain * b)


def upper_gain(a):
    if not np.isfinite(a) or a < 0:
        raise ValueError("invalid normalized coefficient")
    b = 1 - a
    return min(n / d for n, d in ((2, a - b), (1, b)) if d > 0)


def pair(z):
    return [float(z.real), float(z.imag)]


@dataclass(frozen=True)
class Coefficients:
    electrical: complex
    controller: complex
    alpha: complex
    beta: complex
    k_per_gain: float
    a: float

    @classmethod
    def from_holds(cls, loop):
        # Use the stationary hold of #103, separately from #117's augmented exponential.
        n = loop.nominal
        gn, h, _ = n.substep()
        g, actual, _ = loop.actual.substep()
        j = gn * h
        total = loop.hu.paper_normalizer(h, j)
        a = 2 * abs(h) ** 2 / total
        current = actual / loop.actual.inductance
        alpha = current * 2 * h.conjugate() / n.ts
        beta = current * ((j - h).conjugate() + g * (h + j).conjugate()) / n.ts
        return cls(g**2, gn**2, alpha, beta, n.ts * n.inductance / total, a)

    def parameters(self, gain):
        return self.electrical, self.controller, self.k_per_gain * gain, self.alpha, self.beta

    def matched_error(self):
        return max(
            abs(self.electrical - self.controller),
            abs(self.k_per_gain * self.alpha - self.a),
            abs(self.k_per_gain * self.beta - (1 - self.a)),
        )

    def complex_roots(self, gain):
        p, q, k, alpha, beta = self.parameters(gain)
        cubic = [1, -(1 + p) + k * alpha, p + k * (beta - q * alpha), -k * q * beta]
        return [0j, *np.roots(cubic)]


def compare(matrices, coefs, gain, probes, matched):
    """Numerical comparison with the *full* physical 8×8 implementation and reference."""
    measured, reference = matrices
    if measured.shape != (8, 8) or reference.shape != (8, 8):
        raise ValueError("expected the two four-complex-state maps")
    roots = coefs.complex_roots(gain)
    rho = float(max(abs(z) for z in roots))
    direct = eigvals(measured)
    independent = eigvals(reference)
    radius_error = max(abs(rho - max(abs(x))) for x in (direct, independent))
    errors = []
    for z in probes:
        expected = real_determinant(z, *coefs.parameters(gain))
        for a in matrices:
            errors.append(abs(det(z * np.eye(8) - a) - expected) / max(1.0, abs(expected)))
    margins = None
    if matched:
        margins = list(jury(gain, coefs.a))
        # Use the two uncancelled *named* modes, followed by the real quadratic.
        roots = [0j, coefs.electrical, *np.roots([1, gain * coefs.a - 1, gain * (1 - coefs.a)])]
        radius_error = max(radius_error, abs(rho - max(abs(z) for z in roots)))
    return dict(
        rho=rho,
        rho_centered=float(max(abs(direct))),
        rho_expm=float(max(abs(independent))),
        poles=[pair(z) for z in roots],
        margins=margins,
        matrix_error=float(np.max(abs(measured - reference))),
        radius_error=float(radius_error),
        det_error=float(max(errors)),
    )
