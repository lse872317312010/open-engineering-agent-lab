"""Independent held-input extrema on the symmetric undamped stand, in per unit.

Follow the recorded inputs without resetting the analytic trajectory to RK4 samples.
Only completed 5 ms holds are covered. No extrapolation to a new feedback trajectory.
"""

from cmath import exp, phase
from math import acos, isfinite, pi, sqrt, tau

T, TC, H = .203, .0026, .005
F = sqrt(2/(T*TC))
Z = 1j*F*H/10
RK = (1+Z+Z**2/2+Z**3/6+Z**4/24)**10
NAMES = ("w1", "w2", "shaft")
# Keep floating-point grazing contacts separate from resolved excursions.
GRAZE = 1e-12


def _hold(x, drive, load):
    # The mean velocity is affine. The complex mode rotates about the held equilibrium.
    center = (drive+load)/2
    mode = complex(x[2]-center, (x[1]-x[0])/(TC*F))

    def at(t, rotation=None):
        z = mode*(exp(1j*F*t) if rotation is None else rotation)
        mean = (x[0]+x[1]+(drive-load)*t/T)/2
        offset = TC*F*z.imag/2
        return mean-offset, mean+offset, center+z.real

    # Shaft stationary at real mode. Motor/load speed stationary at shaft = drive/load.
    # F*H < 2π, so each residue contributes at most one interior extremum.
    angles = [0., pi]
    for level in (drive, load):
        if mode and abs(level-center) <= abs(mode):
            angle = acos((level-center)/abs(mode))
            angles.extend((angle, -angle))
    times = {(a-phase(mode)) % tau / F for a in angles}
    return at, [0., *sorted(t for t in times if 0 < t < H), H]


def _margin(x):
    return min(.8-abs(x[0]), .8-abs(x[1]), .6-abs(x[2]))


def _first(at, times):
    # Each coordinate is monotone on consecutive pieces, hence the safe set of that
    # piece is an interval. Locate its exit (infimum of strict violations).
    lo = 0.
    for hi in times:
        if _margin(at(hi)) < -GRAZE:
            for _ in range(48):
                mid = (lo+hi)/2
                if _margin(at(mid)) < 0:
                    hi = mid
                else:
                    lo = mid
            return hi
        lo = hi
    return -1.


def audit(rows):
    if not rows:
        raise ValueError("no completed shaft holds")
    native = exact = (0., 0., 0.)
    peak, local, accumulated = [0.]*3, [0.]*3, [0.]*3
    hidden = violated = grazing = 0
    first, residual = -1., 0.
    for k, r in enumerate(rows):
        u, load = float(r["applied_pu"]), float(r["load_pu"])
        y = tuple(float(r[n+"_pu"]) for n in NAMES)
        if ((r["tick"], r["time_s"], r["next_time_s"]) != (k, k*H, (k+1)*H)
                or u not in (-1., -.5, 0., .5, 1.) or not all(map(isfinite, (*y, load)))):
            raise ValueError("shaft hold clock, input or state")
        adjacent, _ = _hold(native, u, load)
        at, times = _hold(exact, u, load)
        values = [at(t) for t in times]
        worst = min(map(_margin, values))
        grazing += int(abs(worst) <= GRAZE)
        if worst < -GRAZE:
            violated += 1
            hidden += int(min(_margin(exact), _margin(values[-1])) > GRAZE)
            if first < 0:
                first = k*H + _first(at, times)
        exact, native = values[-1], y
        step, rk = adjacent(H), adjacent(H, RK)
        for i in range(3):
            peak[i] = max(peak[i], *(abs(x[i]) for x in values))
            local[i] = max(local[i], abs(step[i]-y[i]))
            accumulated[i] = max(accumulated[i], abs(exact[i]-y[i]))
            residual = max(residual, abs(rk[i]-y[i]))
    if residual > 1e-10:
        raise ValueError("native endpoint differs from ten held RK4 substeps")
    return {
        **{f"{k}_{n}_pu": a[i] for i, n in enumerate(NAMES)
           for k, a in (("peak", peak), ("max_local", local), ("max_accumulated", accumulated))},
        "min_speed_margin_pu": .8-max(peak[:2]), "min_shaft_margin_pu": .6-peak[2],
        "first_violation_s": first, "hidden_intervals": hidden, "violated_intervals": violated,
        "grazing_intervals": grazing, "grazing_tolerance_pu": GRAZE,
        "max_rk4_residual_pu": residual,
    }
