"""Wang Eqs. 29 and 35 under the reviewed synthetic w29 / w29_alt assignments."""
import math

import numpy as np

H, J, JL, N = .001, .00203, .00285, 81
SOURCES = ("encoder", "link", "angle_hold", "shaft", "drive")


def _transition():
    # (F+60I)^3 = 0. Taylor-expand the 0.5 ms RK4 polynomial at its triple pole.
    eye = np.eye(3)
    nil = np.array([[-120., 1., 0.], [-10800., 60., 1.], [-216000., 0., 60.]])
    x = -.03
    p2 = 1+x+x*x/2
    p3 = p2+x**3/6
    step = (p3+x**4/24)*eye + H/2*p3*nil + H**2/8*p2*(nil@nil)
    return step@step


def harmonics():
    """Balanced externally prescribed input, theta=0 and b0*u=-d. No closed loop."""
    a, eye = _transition(), np.eye(3)

    def gain(nu):
        return np.linalg.solve(np.exp(1j*nu*H)*eye-a, (eye-a)[:, 2])[2]

    def row(nu):
        g = gain(nu)
        return dict(nu_rad_s=nu, hz=nu/math.tau, gain=float(abs(g)),
                    phase_deg=math.degrees(np.angle(g)), plus=float(abs(1+g)),
                    minus=float(abs(1-g)), continuous_real=((1+1j*nu/60)**-3).real)

    # Bracket a sign change. Do not extrapolate to the entire Nyquist interval.
    lo, hi = 10., math.sqrt((1/J+1/JL)/.26)
    low, free = row(lo), row(hi)
    if not (gain(lo).real > 0 > gain(hi).real):
        raise ValueError("Eq.29 sign bracket")
    for _ in range(42):
        mid = (lo+hi)/2
        if gain(mid).real > 0:
            lo = mid
        else:
            hi = mid
    return dict(low=low, free=free, sampled_crossing_hz=[lo/math.tau, hi/math.tau],
                continuous_crossing_hz=60/math.sqrt(3)/math.tau)


def evaluate(inner, outer):
    """Recover the sign and split observed errors on complete dispatch intervals."""
    x, y = inner, outer
    if not (x.shape == (24000, 23) and y.shape == (1200, 21) and np.isfinite(x).all()
            and np.isfinite(y).all() and not x[:, 21:].any() and (y[:, 16] == 1).all()):
        raise ValueError("nominal unclipped Wang traces required")
    checks = {}

    def bound(key, diff, tol=1e-9):
        checks[key] = float(np.max(np.abs(diff)))
        if checks[key] > tol:
            raise ValueError(key)

    k = np.arange(0, len(x), 20)
    d = k+1
    pos, speed = x[d, 3], x[d, 4]
    tick, pitch = H/20, math.tau/2**20
    bound("time_s", x[:, 0]-np.arange(len(x))*tick, 1e-14)
    bound("capture_s", y[:, 1]-x[k, 0], 1e-14)
    bound("dispatch_s", y[:, 0]-x[d, 0], 1e-14)
    bound("angle_rad", y[:, 5]-np.rint(x[k, 3]/pitch)*pitch)
    bound("secant_rad_s", y[:, 7]-np.diff(y[:, 5], prepend=0.)/H)
    bound("feedback_rad_s", y[:, 12]-y[:, 18])
    bound("accepted_nm", y[:, 15]-y[:, 14])
    bound("torque_nm", y[:, 15]-.315*x[d, 14])
    bound("hold_nm", .315*x[1:, 14]-np.repeat(y[:, 15], 20)[:-1])
    bound("opposing_nm", x[:, 11]/N-.15*((x[:, 0] >= .5) & (x[:, 0] < .8)))
    mismatch = y[:, 3]-y[:, 18]
    bound("integral_nm", np.diff(y[:, 13])-H*J*100*mismatch[:-1])
    pi = 20*mismatch+y[:, 13]/J
    command = y[:, 15]/J
    correction = y[:, 19]-y[:, 4]
    resid = command-pi
    sign = 1 if resid@correction > 0 else -1
    bound("command_rad_s2", resid-sign*correction)
    checks["opposite_sign_rad_s2"] = float(np.max(abs(resid+sign*correction)))
    if checks["opposite_sign_rad_s2"] <= 1e-9:
        raise ValueError("unresolved Wang sign")

    # Remove the initial velocity term. The two columns are angle and speed impulses.
    def moments(j):
        return np.column_stack((np.diff(x[d, j])-H*x[d[:-1], j+1], np.diff(x[d, j+1])))

    load = x[d[0]:d[-1], 11].reshape(-1, 20)/N
    weight = tick*np.column_stack((H-(np.arange(20)+.5)*tick, np.ones(20)))
    shaft = -(JL*N*moments(5)+load@weight)/J
    u = command[:-1]
    drive = moments(3)-np.outer(u, [H*H/2, H])-shaft
    s, e = shaft[:, 1]/H, drive[:, 1]/H
    # Independent trapezoids on the 50 us raw torque channels.
    torque = x[d[0]:d[-1]+1, [10, 12]]*np.array([-1/N/J, 1/J])
    trap = ((torque[:-1]+torque[1:])/2).reshape(-1, 20, 2).mean(axis=1)
    bound("shaft_trap_rad_s2", trap[:, 0]-s, .0001)
    bound("drive_trap_rad_s2", trap[:, 1]-u-e, .002)

    # Fixed point for held inputs is [coded angle, 0, -u].
    # Subtract [theta, speed, 0] at dispatch to split the linear error exactly.
    a = _transition()
    h = (np.eye(3)-a)[:, 0]
    parts = np.zeros((len(y), len(SOURCES), 3))
    parts[1:, 0] = np.outer(y[:-1, 5]-x[k[:-1], 3], h)
    parts[1:, 1] = np.outer(x[k[:-1], 3]-pos[:-1], h)
    parts[1:, 2] = (np.outer(speed[:-1], a[:, 1]-[H, 1, 0])
                    +np.outer(u, a[:, 2]-[H*H/2, H, 1]))
    parts[1:, 3, :2], parts[1:, 4, :2] = -shaft, -drive
    for i in range(1, len(parts)):
        parts[i] += parts[i-1]@a.T
    truth = np.column_stack((pos, speed, np.zeros_like(pos)))
    delta = parts.sum(axis=1)+truth-y[:, 17:20]
    for j, unit in enumerate(("rad", "rad_s", "rad_s2")):
        bound("recompose_"+unit, delta[:, j])
    parts[:-1, 3, 2] -= s
    parts[:-1, 4, 2] -= e
    model = s+e-y[:-1, 4]
    plus, minus = model+correction[:-1], model-correction[:-1]
    observed = np.diff(speed)/H-pi[:-1]-y[:-1, 4]
    bound("closure_rad_s2", observed-(plus if sign == 1 else minus))

    def window(sl):
        def rms(z):
            return float(np.sqrt(np.mean(z[sl]**2)))

        def split(col):
            return {name: rms(parts[:-1, i, col]) for i, name in enumerate(SOURCES)}

        return dict(intervals=len(s[sl]), plus_rad_s2=rms(plus), minus_rad_s2=rms(minus),
                    z3_error_rad_s2=rms(y[:-1, 19]-s-e), shaft_rad_s2=rms(s),
                    drive_rad_s2=rms(e), z3_components_rad_s2=split(2),
                    z2_error_rad_s=rms(y[:-1, 18]-speed[:-1]), z2_components_rad_s=split(1),
                    z2_capture_error_rad_s=rms(y[:-1, 18]-x[k[:-1], 4]),
                    secant_error_rad_s=rms(y[:-1, 7]-speed[:-1]))

    return dict(sign=sign, all=window(slice(None)), loaded=window(slice(500, 799)),
                release=window(slice(800, 1199)), checks=checks)
