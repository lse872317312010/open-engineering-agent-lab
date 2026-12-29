"""Independent rational checks for the Kahsay follow-up. No native plant updates here."""

import numpy as np
from benchmarks.track_e import kahsay as k
from numpy.polynomial import Polynomial
from scipy.linalg import block_diag, expm, solve_continuous_lyapunov
from scipy.signal import tf2ss

# Source: 10.3390/en17194786, section 3, Figs. 8 and 9. Last comparator and
# observer damping = 1 from 10.15199/48.2025.06.19, pp. 114-115.
COMPARATORS = ((.7, 30.), (.7, 45.), (.7, 60.), (k.XI, k.W))
OBSERVERS = (None, k.P, 100., 150., 300.)


def direct_gains(t2, zeta, omega):
    """Eqs. 2-5. Retune each load. Preserve the paper's seconds and p.u."""
    j, c = k.T1, k.TC
    kp = 4*zeta*omega**3*j*t2*c
    ki = omega**4*j*t2*c
    k1 = (2+4*zeta**2)*omega**2*j*c - ki*c - j/t2 - 1
    k4 = 4*zeta*omega*j*c - kp*c
    return kp, ki, k1, k4


def _system(den, num, *, step=False):
    # s = W * z reduces the spread in polynomial coefficients. The step 1/z
    # supplies one extra pole. The realization is only an oracle for OEAL.
    den = np.r_[den.coef[::-1], 0.] if step else den.coef[::-1]
    width = max(len(poly.coef) for poly in num)
    num = np.array([np.pad(poly.coef, (0, width-len(poly.coef)))[::-1] for poly in num])
    return tf2ss(num, den)


def _unit_step(den, num, n):
    a, b, c, d = _system(den, num, step=True)
    if np.any(d):
        raise ValueError("unexpected impulsive response")
    transition = expm(a * (k.W*k.DT))
    x = np.empty((n, len(a)))
    x[0] = b[:, 0]
    for i in range(n-1):
        x[i+1] = transition @ x[i]
    return x @ c.T


def separated(t2, gains, p, tau, *, rate_as_derivative=False, printed=False):
    """Exact LTI transfer samples [w1,w2,ms,me] given a one-pole request.

    tau=0 selects the limiting bare step. p=None uses perfect states.
    Nonzero p sets a=1. Printed mode adds numerical c=1 /s at the Fig. 4 input.
    """
    if printed and (p is None or rate_as_derivative):
        raise ValueError("invalid drawn-mode request")
    if tau < 0 or (p is not None and (p <= 0 or k.A != 1)):
        raise ValueError("invalid transfer parameters")
    kp, ki, k1, k4 = gains
    s = Polynomial([0., k.W])
    one = Polynomial([1.])
    pi = kp*s + ki
    g = t2*k.TC*s**2 + 1
    if p is None:
        q, b = one, k1 + k4*s + 1
        gme = q
    else:
        q = (s+p)**3
        torque_hat = 3*p**2*s + p**3
        rate_hat = s*torque_hat if rate_as_derivative else p**3*s
        gme = q
        if printed:
            gme += k1*(s*(s+3*p)-torque_hat) - k4*p**3*(s+1)
        b = gme + k1*torque_hat + k4*rate_hat
    a = k.T1*s**2*gme + pi*q
    den = a*g + t2*s**2*b
    f = (kp*s + ki)*q
    from_speed = (g*f, f, t2*s*f, s*(t2+k.T1*g)*f)
    from_load = (-s*b, -s*(k.TC*a+b), a, a-k.T1*s**2*b)
    request = k.REF*_unit_step(den*(tau*s+1), from_speed, k.LAST+1)
    load = np.zeros_like(request)
    load[k.EVENT:] = k.LOAD*_unit_step(den, from_load, k.LAST+1-k.EVENT)
    return request, load, _system(den, from_speed)


def oracle(*args, **kwargs):
    request, load, _ = separated(*args, **kwargs)
    return request + load


def variation(left, right):
    """Numerically evaluate a TV bound for the difference of two 0.5 step responses.

    On t>0, d/dt of each step response is the strictly proper impulse response.
    A jump at t=0 uses its right limit and needs no derivative term. Scale the
    dimensionless controllability Gramian to the original time coordinate.
    """
    a = block_diag(left[0], right[0])
    b = np.vstack((left[1], right[1]))
    c = np.hstack((left[2], -right[2]))
    gram = solve_continuous_lyapunov(a, -b @ b.T)
    residual = np.max(abs(a @ gram + gram @ a.T + b @ b.T))
    abscissa = np.max(np.linalg.eigvals(a).real)
    energy = k.REF**2 * k.W * np.diag(c @ gram @ c.T)
    if not (residual < 1e-8 and abscissa < 0 and np.all(energy > 0)):
        raise ValueError("unstable or poorly resolved integral")
    return np.sqrt(k.LAST*k.DT*energy), residual, k.W*abscissa
