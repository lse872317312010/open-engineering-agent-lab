"""Unsaturated, unquantized q/mechanical tangent of the Track E joint at rest."""
import math
from functools import lru_cache

import numpy as np

from experiments.track_e_joint import drive as d
from experiments.track_e_joint.drive import JL, JM, KT, STRIDE, TS, H, K, require

from . import wang

LINEAR = ("ip", "ipf", "pi", "dob", "position_pi", "wpi", "w29", "w29_alt", "w_sense",
          "w_sign")
# x[:8] = twist, motor speed, reflected output speed, iq, PI integral voltage,
#         held voltage, previous motor secant, old torque request (SI).
# Next are controller memory and optional motor angle tracking error.
SIZE = {"ip": 1, "ipf": 2, "pi": 1, "dob": 4, "position_pi": 1, "wpi": 1}


@lru_cache
def lift(read=d.READ, *, exact=False, rigid=False):
    """One frame with two command inputs. Hold 0 uses last tick's voltage."""
    require(0 <= read < STRIDE, "invalid read tick")
    c, gains = d.hardware(d.CASES["nominal"])
    m = d.MOTOR
    emf, inductance = m.pole_pairs*m.flux_linkage_wb, m.q_inductance_h
    # State 6 integrates motor angle only within the frame. Fields 7:10
    # hold the old and new torque requests and the opposing reflected load.
    a = np.zeros((10, 10))
    a[0, 1:3] = 1., -1.
    a[1, [0, 3]] = -K/JM, KT/JM
    a[2, [0, 9]] = K/JL, -1/JL
    a[3, [1, 3, 5]] = np.array([-emf, -m.stator_resistance_ohm, 1.])/inductance
    if rigid:
        # Kinematic constraint (no relative motion). Do not substitute a large K.
        a[:3] = 0.
        a[1, [3, 9]] = KT/(JM+JL), -1/(JM+JL)
    a[6, 1] = 1.
    e = np.eye(10)
    if exact:
        from scipy.linalg import expm
        tick = expm(TS*a)
    else:
        tick = e
        for i in (4, 3, 2, 1):
            tick = e+TS*a@tick/i
    mat = e
    for field, count in ((7, read), (8, STRIDE-read)):
        err = e[field]/KT-e[3]
        step = tick.copy()
        step[4] = e[4]+c.control_period_s*gains.ki_q_v_per_as*err
        step[5] = step[4]+gains.kp_q_v_per_a*err+emf*e[1]
        mat = np.linalg.matrix_power(step, count)@mat
    mat[6, 6] = 0.  # start each frame with zero accumulated displacement
    mat[6] /= H
    mat[7] = e[8]
    if rigid:
        mat[0], mat[2] = 0., mat[1]
    return mat[:8]


def request(law, memory, ref, packet, gains=None):
    """Interventions change only reference acceleration or use a traditional PI."""
    if gains is not None and law == "pi":
        kp, ki = gains
        err = ref[1]-packet.speed
        torque = kp*err+memory[0]
        return torque, np.array([memory[0]+H*ki*err])
    if law == "w_sense":
        # Eq.35 PI with the same z2 measurement. Cancel both explicit terms.
        scale = gains[0]/(JM*d.prior.KP) if gains else 1.
        if gains:
            require(abs(gains[1]-JM*d.prior.KI*scale) < 1e-12, "changed ESO PI zero")
        # Scaling the error scales the P and I increments by the same factor.
        ref = (ref[0], memory[2]+scale*(ref[1]-memory[2]), memory[3])
        law = "w29"
    elif law == "w_sign":
        # Modify only the estimated-disturbance sign vs w29, retaining -a*.
        ref = ref[:2]+(-ref[2],)
        law = "w29_alt"
    y = np.zeros(4)
    y[:len(memory)] = memory
    values, nxt = d.control(law, y, ref, packet, d.CASES["nominal"])
    require(values[2] == values[3], "reference clipping outside linear domain")
    return values[2], nxt[:len(memory)]


def model(law, gains=None, *, read=d.READ, exact=False, rigid=False):
    """Closed matrix, [speed, acceleration, angle increment, load], command path."""
    require(law in LINEAR and (gains is None or law in ("pi", "w_sense")), "nonlinear or unknown")
    p = lift(read, exact=exact, rigid=rigid)
    size = SIZE.get(law, 4)
    pos = law == "position_pi"
    eso = law.startswith("w") and law != "wpi"
    n = 8+size+int(pos)

    def column(x):
        r, accel, angle, load = x[n:]
        packet = d.ZERO._replace(speed=x[6], torque=KT*x[3])
        ref = (x[n-1] if pos else 0., r, accel)
        u, y = request(law, x[8:8+size], ref, packet, gains)
        nxt = p@np.r_[x[:8], u, load]
        if eso:
            y[1] -= H*nxt[6]  # z1 is stored relative to the captured motor angle
        z = [x[n-1]+angle-H*nxt[6]] if pos else []
        return np.r_[nxt, y, z, u]

    a = np.stack([column(e) for e in .0001*np.eye(n+4)], axis=1)/.0001
    # Break after the controller/observer and before the plant command hold.
    port = np.r_[p[:, 8], np.zeros(n-8)]
    if eso:
        port[9] = -H*port[6]
    if pos:
        port[-1] = -H*port[6]
    return a[:n, :n], a[:n, n:], port, a[n, :n]


def radius(a):
    return float(max(abs(np.linalg.eigvals(a))))


def delay(a, port, command, frames):
    """Additional integer transport delay only on the requested plant torque."""
    if not frames:
        return a
    n = len(a)
    extra = np.zeros((n+frames, n+frames))
    extra[:n, :n] = a-np.outer(port, command)
    extra[:n, -1] = port
    extra[n, :n] = command
    extra[n+1:, n:-1] = np.eye(frames-1)
    return extra


def response(system, hz, *, derivative=False):
    """Steady sinusoid referenced to capture. Separate derivative feedforward."""
    a, b = system[:2]
    freq = 2j*np.pi*np.atleast_1d(hz)
    z = np.exp(freq*H)
    forcing = b[:, 0]+np.outer(np.expm1(freq*H)/freq, b[:, 2])
    if derivative:
        forcing += np.outer(freq, b[:, 1])
    mat = z[:, None, None]*np.eye(len(a))-a
    return np.linalg.solve(mat, forcing[..., None])[..., 0]


def crossings(system, *, derivative=False, index=1):
    """List every crossing bracketed on the frozen grid (Hz)."""
    from scipy.optimize import brentq

    f = np.geomspace(.01, 499., 3000)

    def test(hz):
        return abs(response(system, hz, derivative=derivative)[:, index])**2-.5

    y = test(f)
    require(y[0] > 0, "low frequency check")
    return [float(brentq(lambda x: test(x)[0], f[i], f[i+1]))
            for i in np.flatnonzero(np.signbit(y[:-1]) != np.signbit(y[1:]))]


def tune(hz, sensor="pi"):
    """Positive PI gain at half power, with each baseline zero fixed."""
    p = lift()
    z = np.exp(2j*math.pi*hz*H)
    x = np.linalg.solve(z*np.eye(8)-p[:, :8], p[:, 8])
    require(sensor in ("pi", "w_sense"), "unknown speed coordinate")
    measured = x[6]
    zero = d.kahsay.F7[1]/d.kahsay.F7[0]
    if sensor == "w_sense":
        # Relative to a unit torque request. Reconstruct absolute sampled angle.
        transition = wang._transition()
        fixed = np.array([H*z*x[6]/(z-1), 0, -1/JM])
        measured = np.linalg.solve(z*np.eye(3)-transition, (np.eye(3)-transition)@fixed)[1]
        zero = d.prior.KI/d.prior.KP
    shape = 1+zero*H/(z-1)
    forward, loop = shape*x[1], shape*measured
    a = 2*abs(forward)**2-abs(loop)**2
    require(a > 0, "no unique positive gain")
    kp = float((loop.real+math.sqrt(loop.real**2+a))/a)
    return kp, zero*kp


def modes(system):
    """Dominant torsional pair by twist contribution to the 400 ms release."""
    a, b = system[:2]
    poles, vectors = np.linalg.eig(a)
    x = np.linalg.solve(np.eye(len(a))-a, (np.eye(len(a))-np.linalg.matrix_power(
        a, d.OFF-d.ON))@b[:, 3])*d.LOAD
    # Only complex pairs in the mechanical window. Use the spectral projector,
    # not a whole ill-conditioned eigenvector inverse for the fast modes.
    out = []
    left, lv = np.linalg.eig(a.T)
    for i, z in enumerate(poles):
        f = float(np.angle(z)/math.tau/H)
        if not 2.5 <= f < 100:
            continue
        w = lv[:, np.argmin(abs(left-z))]
        v = vectors[:, i]
        contribution = (w@x)/(w@v)*v[0]*z**np.arange(d.FRAMES-d.OFF)
        energy = K*abs(v[0])**2
        total = energy+JM*abs(v[1])**2+JL*abs(v[2])**2
        relative = energy+JM*JL/(JM+JL)*abs(v[1]-v[2])**2
        out.append(dict(hz=f, exponent_per_s=math.log(abs(z))/H,
                        relative_energy_fraction=float(relative/total),
                        pair_rms_rad=float(2*np.sqrt(np.mean(contribution.real**2)))))
    return sorted(out, key=lambda q: -q["pair_rms_rad"])


def describe(law, gains=None):
    sys = model(law, gains)
    a, _, port, ctrl = sys
    rho = radius(a)
    stable = rho < 1
    roots = np.linalg.eigvals(a)
    delay_radii = []
    for n in range(65):
        delay_radii.append(radius(delay(a, port, ctrl, n)))
        if delay_radii[-1] >= 1:
            break
    basis = model(law, gains, exact=True)[0]
    require(abs(radius(basis)-rho) < 1e-9, "analytic hold disagreement")
    return dict(radius=rho, unit_circle_gap=1-rho, stable=stable,
                rigid_radius=radius(model(law, gains, rigid=True)[0]),
                immediate_read_radius=radius(model(law, gains, read=0)[0]),
                exact_hold_radius=radius(basis), delay_radii=delay_radii,
                first_loss_ms=n if delay_radii[-1] >= 1 else None,
                roots=[[float(z.real), float(z.imag)] for z in roots],
                torsional_pairs=modes(sys),
                motor_hz=crossings(sys, derivative=True) if stable else None,
                feedback_only_hz=crossings(sys) if stable else None,
                output_hz=crossings(sys, derivative=True, index=2) if stable else None)


def sign_boundary():
    """Bisection on a bracketed Schur crossing of the signed z3 gain."""
    from scipy.optimize import brentq

    plus, minus = (model(law)[0] for law in ("w29", "w29_alt"))
    center, sign = (plus+minus)/2, (plus-minus)/2
    require(np.allclose(center, model("w_sense")[0], atol=1e-10, rtol=1e-12)
            and np.allclose(minus, model("w_sign")[0], atol=1e-10, rtol=1e-12),
            "observer coordinate or sign")
    grid = np.linspace(-1., 1., 41)
    radii = [radius(center+v*sign) for v in grid]
    gaps = np.flatnonzero(np.diff(np.asarray(radii) >= 1))
    require(len(gaps) == 1, "expected one bracket on this grid")
    j = int(gaps[0])
    root = brentq(lambda v: radius(center+v*sign)-1, grid[j], grid[j+1])
    values = np.linalg.eigvals(center+root*sign)
    return dict(gain=grid.tolist(), radii=radii, bracket=grid[j:j+2].tolist(),
                crossing=float(root), hz=float(abs(np.angle(values[np.argmax(abs(values))]))
                                               /math.tau/H))


def predict(system, frames):
    """Independent sampled linear pulse response from zero incremental state."""
    a, b = system[:2]
    x = np.zeros(len(a))
    rows = []
    for k in range(frames):
        rows.append(x[:3])
        x = a@x+b[:, 3]*(d.LOAD if k < d.OFF-d.ON else 0.)
    return np.asarray(rows)
