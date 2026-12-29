"""Liu Eq. 8, old-state Euler with zero measured speed, current and disturbance.

For k=a4>0 any nontrivial two-cycle is antipodal. Use v=T/sqrt(|h|).
D=2-30T+k T²/2 and 150v²-100v+D=0. Both points share the same
Jacobian J=[[1-s,T],[-k T,1]], s=30T+50v. The full return is J².
See the accompanying derivation for the two strict Schur intervals.
"""
from decimal import Decimal as D
from decimal import localcontext
from fractions import Fraction

from benchmarks.track_e import liu
from oeal.models import PMSMState


def schur(k, t):
    """Exact strict test for the larger frozen cycle. Use positive rational t in s."""
    if t <= 0 or k not in (50, 127700):
        raise ValueError("unsupported Liu domain")
    delta = k*t*t
    # delta < 4 is necessary. Under this condition the sign of s-delta
    # equals the sign of P since 100 + 180t - 6delta > 0.
    p = 100+1500*t+2700*t*t-(75+180*t)*delta+3*delta**2
    return delta < 4 and 0 < 4-60*t+delta and p > 0


def limit(k):
    """Enclose the first boundary by adjacent femtoseconds, with exact signs."""
    lo, hi = 0, 10**14
    while hi-lo > 1:
        mid = (lo+hi)//2
        if schur(k, Fraction(mid, 10**15)):
            lo = mid
        else:
            hi = mid
    return [lo, hi]


def step(k, t, h, r):
    """Use actual Table 3 rates. Only the synthetic branch adds the a4 correction."""
    h, r = float(h), float(r)  # Native sign() expects scalar Python comparisons.
    _, (_, dh, dr) = liu.control(PMSMState(), (0., 0., 0.), (0., h, r), "modified")
    return h+t*dh, r+t*(dr-(k-50)*h)


def orbit(k, hz, large):
    t = D(1)/hz
    delta = k*t*t
    d = 2-30*t+delta/2
    disc = (10000-600*d).sqrt()
    v = 2*d/(100+disc) if large else (100+disc)/300
    h = (t/v)**2
    r = t*(300+k*h)/2
    s = 30*t+50*v
    jury = (delta, 4-2*s+delta, s-delta)
    stable = min(jury) > 0
    if stable != (large and schur(k, Fraction(1, hz))):
        raise ValueError("Liu Jury mismatch")
    # J eigenvalues are 1-s/2 ± sqrt(s²-4delta)/2.
    gap = s*s-4*delta
    rho = (abs(1-s/2)+gap.sqrt()/2)**2 if gap >= 0 else 1-s+delta
    defects = []
    for sign in (-1, 1):
        x, y = sign*float(h), sign*float(r)
        a, b = step(k, float(t), x, y)
        defects.extend([abs((a+x)/x), abs((b+y)/y)])
    if max(defects) > 1e-12 or stable != (rho < 1):
        raise ValueError("Liu cycle mismatch")
    return dict(a4=k, synthetic=k != 50, step_s=float(t), large=large,
                abs_h_rad_s=float(h), abs_r_rad_s2=float(r), return_radius=float(rho),
                jury=list(map(float, jury)), attracting=stable,
                local_efold_s=float(-2*t/rho.ln()) if stable else None,
                relative_step_defect=max(defects))


def result():
    if liu.OBS["modified"] != (100, 30, 300, 50) or liu.HZ != 200000:
        raise ValueError("Liu source changed")
    with localcontext() as ctx:
        ctx.prec = 48
        gains = (50, 127700)
        return dict(doi=liu.DOI, scope="isolated zero-input explicit Euler only",
                    origin="fixed but Lyapunov unstable for any positive T",
                    upper_open_fs={str(k): limit(k) for k in gains},
                    cycles=[orbit(k, hz, large) for k in gains for hz in (1000, liu.HZ)
                            for large in (True, False)])
