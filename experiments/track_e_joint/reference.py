"""Independent trace identities and matrix references. SciPy is research-only."""
import math
from functools import lru_cache

import numpy as np

from . import drive as d
from .drive import JM, KT, READ, STRIDE, TS, H, N, require


def peak(a):
    return float(np.max(np.abs(a)))


def check(a, b, label, tol=2e-10):
    diff = peak(np.asarray(a)-b)
    require(diff <= tol, f"{label} mismatch {diff}")
    return diff


def schedule(t):
    u = np.clip(t-.02, 0., .15)
    p = np.pi*u/.15
    return (5*(u-.15*np.sin(p)/np.pi)+10*np.maximum(0., t-.17),
            10*np.sin(p/2)**2, 5*np.pi/.15*np.sin(p))


def actuator(x, c):
    """Rebuild saturated PI and the issued/held frame change without native PI calls."""
    iq, w = x["iq_a"], x["motor_rad_s"]
    i = x["id_a"] + 1j*iq
    request = x["request_a"]
    target = np.clip(request, -c.amps, c.amps)
    check(x["reference_a"], target, "iq limit")
    check(x["current_limited"], (abs(request) > c.amps).astype(float), "current flag", 0)
    z = x["integral_d_v"] + 1j*x["integral_q_v"]
    trial = z+600*TS*(1j*target-i)
    raw = 1.6*(1j*target-i)+trial+7j*w*(.0008*i+.03)
    vmax = c.bus/math.sqrt(3)
    command = raw*vmax/np.maximum(vmax, abs(raw))
    check(x["voltage_limited"], (abs(raw) > vmax).astype(float), "voltage flag", 0)
    dv = check(x["vd_v"]+1j*x["vq_v"], command, "voltage")
    check(z, np.r_[0j, (trial+(1-np.exp(-TS*2000))*(command-raw))[:-1]], "back-calc")
    sent = command*np.exp(7j*x["motor_rad"])
    hold = x["held_alpha_v"]+1j*x["held_beta_v"]
    check(hold, np.r_[0j, sent[:-1]], "voltage delay")
    check(x["electromagnetic_nm"], .315*iq, "electromagnetic torque")
    check(x["shaft_nm"], (x["motor_rad"]-81*x["output_rad"])*81/.26, "shaft")
    return dict(peak_voltage_defect_v=dv, zero_delay_negative_v=peak(hold-sent))


@lru_cache
def transition():
    # A local conservation check, not another plant. Motor-referred states,
    # polynomial electromagnetic torque and a constant load over one native tick.
    from scipy.linalg import expm

    a = np.zeros((9, 9))
    a[0, 1] = a[2, 3] = TS
    a[1, [0, 2, 4]] = TS*np.array([-1/.26, 1/.26, 1.])/.00203
    a[3, [0, 2, 8]] = TS*np.array([1/.26, -1/.26, -1.])/.00285
    a[4, 5], a[5, 6], a[6, 7] = 1., 2., 3.
    return expm(a)[:4]


def electrical(states, x):
    """Local charge and heat checks at both ends of the same stationary hold."""
    held = x["held_alpha_v"]+1j*x["held_beta_v"]

    def slopes(rows):
        i, q, theta, w, phi, _, tw, tc, tb = rows.T
        current = i+1j*q
        voltage = held*np.exp(-7j*theta)
        rs = .3*(1+.00393*(tw-25))
        power = 1.5*rs*abs(current)**2
        board = .03*abs(current)**2+2.4*abs(current)
        wc, bc = (tw-tc)/.8, (tb-tc)/1.2
        winding = (power-wc)/60
        heat = np.column_stack((winding, (wc+bc-(tc-25)/2)/200, (board-bc-(tb-25)/4)/25))
        flux = .0008*current+.03
        alpha = (.315*q-(theta-81*phi)/.26)/.00203
        first = (voltage-rs*current-7j*w*flux)/.0008
        second = (-7j*(w*voltage+alpha*flux+.0008*w*first)
                  -rs*first-.3*.00393*winding*current)/.0008
        return first, second, heat

    a, da, heat0 = slopes(states[:-1])
    b, db, heat1 = slopes(states[1:])
    dq = np.diff(states[:, 0]+1j*states[:, 1])
    current = check(dq, TS*(a+b)/2+TS**2*(da-db)/12, "current impulse", 2e-6)
    heat = check(np.diff(states[:, 6:], axis=0), TS*(heat0+heat1)/2, "heat", 8e-6)
    return dict(local_current_a=current, local_heat_c=heat)


def mechanics(states, x):
    """Exact mechanical response to a cubic Hermite reconstruction of actual Te.

    Each interval uses both ends and the same stationary hold to obtain one-sided
    current slopes. Restarts at each row, so residuals are local, not global error.
    """
    held = x["held_alpha_v"]+1j*x["held_beta_v"]

    def slope(rows):
        i, q, theta, w, _, _, temp, _, _ = rows.T
        vq = (held*np.exp(-7j*theta)).imag
        rs = .3*(1+.00393*(temp-25))
        return TS*.315*(vq-rs*q-7*w*(.0008*i+.03))/.0008

    torque = .315*states[:, 1]
    a, b = slope(states[:-1]), slope(states[1:])
    change = np.diff(torque)
    q = states[:, 2:6]*np.array([1., 1., 81., 81.])
    given = np.column_stack([q[:-1], torque[:-1], a, 3*change-2*a-b,
                             a+b-2*change, x["load_nm"]/81])
    error = q[1:]-given@transition().T
    dx, dw = peak(error[:, ::2]), peak(error[:, 1::2])
    require(dx < 1e-9 and dw < 5e-7, "joint Hermite defect")
    rev = peak(error[:, 3]+2*given[:, -1]*transition()[3, 8])
    if given[:, -1].any():
        require(rev > .005, "opposing load sign not resolved")
    return dict(local_angle_rad=dx, local_speed_rad_s=dw, reverse_load_negative_rad_s=rev)


def observer(a, states, forcing):
    """Check the affine RK4 polynomial on the trace and report local ZOH defects."""
    from scipy.linalg import expm

    aug = np.block([[a, np.eye(3)], [np.zeros((3, 6))]])*H
    sub = aug/2
    identity = np.eye(6)
    poly = identity
    for j in (4, 3, 2, 1):
        poly = identity+sub@poly/j
    given = np.column_stack((states, forcing))[:-1]
    check(states[0], 0., "observer rest")
    err = check(states[1:], given@(poly@poly)[:3].T, "observer", 1e-8)
    exact = given@expm(aug)[:3].T
    return dict(discrete_observer_defect=err,
                local_expm_defect=np.max(abs(states[1:]-exact), axis=0).tolist())


def regulator(law, c, y):
    """Independent old-state controller recurrence, including signed observer feeds."""
    pos, w, accel = (y[n] for n in ("ref_rad", "ref_rad_s", "ref_rad_s2"))
    speed, angle, te = y["measured_rad_s"], y["motor_code_rad"], y["measured_nm"]
    z, accepted = y["integral_nm"], y["accepted_nm"]
    v, e = w-speed, pos-angle
    feedback = speed
    result = {}
    if law in ("ip", "ipf"):
        # Recover design coefficients from pole products, independently of host IP code.
        r, wa = .285/.203, 1/math.sqrt(.285*.0026)
        if law == "ip":
            kp = JM*wa*(1.9+r/1.9)
            ki = JM*wa**2
            u = z-kp*speed
        else:
            radius = wa*(1+r)**.25
            b = (1+math.sqrt(1+r))/(2-(math.sqrt(1+r)-1)/.95)-1
            pole = np.poly(np.roots([1, 1.9*radius, radius**2]).tolist()
                           +np.roots([1, 2*b*radius, radius**2]).tolist()+[-radius]).real
            td, kp, ki = 1/pole[1], JM*pole[-2]/(pole[1]*wa**2), JM*pole[-1]/(pole[1]*wa**2)
            u = y["filtered_nm"]
            raw = z-kp*speed
            check(u, np.r_[0., (raw+(u-raw)*np.exp(-H/td))[:-1]], "IPF hold")
        delta = H*ki*v
    elif law in ("cta", "modified", "standard", "reference_iq"):
        rho = y.get("rho_hat_rad_s2", 0.)
        u = z+JM*(25*np.cbrt(160000*e)+300*np.sign(v)*np.sqrt(abs(v))+accel-rho)
        delta = JM*H*(920*np.sign(e)+440*np.sign(v))
        if law != "cta":
            h = y["speed_hat_rad_s"]
            innovation = speed-h
            a2, a4 = (0., 0.) if law == "standard" else (30., 50.)
            source = u if law == "reference_iq" else te
            dh = (source/JM+rho+100*np.sign(innovation)*np.sqrt(abs(innovation))+a2*innovation)
            dr = 300*np.sign(innovation)+a4*innovation
            check(h, np.r_[0., (h+H*dh)[:-1]], "Liu observer speed")
            check(rho, np.r_[0., (rho+H*dr)[:-1]], "Liu observer disturbance")
    elif law in ("pi", "position_pi", "dob", "drawn"):
        err = v+20*e if law == "position_pi" else v
        u, delta = .219292*err+z, H*1.2184*err
        if law in ("dob", "drawn"):
            motor, shaft, rate = y["speed_hat_rad_s"]/100, y["shaft_hat_nm"], y["rate_term_nm"]
            u += .0481*shaft-rate
            states = np.column_stack([motor, shaft, -1000*rate])
            a = np.array([[-270., -1/.203, 0.], [.203*24300, 0., 1.],
                          [.203*729000, 0., 0.]])
            known = -np.outer(speed/100, a[:, 0])
            drawn = law == "drawn"
            known[:, int(drawn)] += te if drawn else te/.203
            result = observer(a, states, known)
    elif law == "wpi":
        u, delta = JM*20*v+z, H*JM*100*v
    else:
        feedback = y["z2_rad_s"]
        disturbance = y["z3_rad_s2"]
        f = .1*y["twist_rad_s2"]+2*y["twist_rad_s"]
        check(y["f_rad_s2"], f, "Wang conditional vibration")
        split = law in ("wfig6", "w28", "w29_split")
        term = disturbance-accel+(f if split else 0.)
        u = z+JM*(20*(w-feedback)+(-term if law == "w29_alt" else term))
        delta = H*JM*100*(w-feedback)
        beta = np.array([180., 10800., 216000.])*(-1 if law == "wfig6" else 1)
        a = np.diag([1., 2. if law == "w28" else 1.], k=1)
        a[:, 0] = -beta
        known = np.outer(angle, beta)
        known[:, 1] += accepted/JM+(f if law == "wfig6" else 0.)
        result = observer(a, np.column_stack([y["z1_rad"], feedback, disturbance]), known)
    check(y["feedback_rad_s"], feedback, "sensor source")
    check(y["request_nm"], u, "requested torque", 1e-8)
    check(accepted, np.clip(u, -KT*c.amps, KT*c.amps), "torque limit", 1e-8)
    enable = ~(c.antiwindup & ((y["request_nm"]-accepted)*delta > 0))
    check(y["enabled"], enable.astype(float), "outer freeze", 0)
    check(z, np.r_[0., (z+enable*delta)[:-1]], "integral")
    return result


def audit(case, law, inner, outer, terminal, status, frames=d.FRAMES):
    """No simulated trajectory or previous results are used as a reference."""
    c = d.CASES[case]
    n, m = len(inner), len(outer)
    require(m >= 2 and np.isfinite(inner).all() and np.isfinite(outer).all()
            and np.isfinite(terminal).all() and terminal.shape == (9,), "invalid trace")
    x, y = dict(zip(d.INNER, inner.T, strict=True)), dict(zip(d.columns(law), outer.T, strict=True))
    read = np.arange(m)*STRIDE+READ
    guard = np.flatnonzero(abs(y.get("z2_rad_s", x["motor_rad_s"][read])
                              - x["motor_rad_s"][read]) > d.GUARD)
    expected = "observer_guard" if len(guard) else "completed"
    require(status == expected and ((len(guard) == 1 and guard[0] == m-1 and n == read[-1]+1
                                    and m <= frames) or (not len(guard) and m == frames
                                                         and n == frames*STRIDE)), "stop")
    check(inner[0, 1:10], [0.]*6+[25.]*3, "initial", 0)
    check(x["time_s"], np.arange(n)*TS, "inner clock", 0)
    check(y["time_s"], x["time_s"][read], "packet availability", 0)
    check(y["capture_s"], np.arange(m)*H, "packet capture", 0)
    check(outer[:, 2:5], np.column_stack(schedule(y["capture_s"])), "trajectory")
    check(x["load_nm"], N*c.load*((np.arange(n) >= 10000) & (np.arange(n) < 16000)),
          "load clock", 0)
    ticks = read-READ
    enc = np.rint(inner[ticks, 3:6:2]/d.wang.PITCH)*d.wang.PITCH
    check(outer[:, 5:7], enc, "paired encoder", 0)
    check(y["measured_nm"], .315*x["iq_a"][ticks], "torque epoch")
    check(y["measured_rad_s"], np.diff(enc[:, 0], prepend=0.)/H, "backward speed")
    twist = enc[:, 0]-N*enc[:, 1]
    rate = np.diff(twist, prepend=0.)/H
    check(outer[:, 8:11], np.column_stack([twist, rate, np.diff(rate, prepend=0.)/H]),
          "encoder residual")
    demand = np.r_[np.zeros(READ), np.repeat(y["request_nm"]/KT, STRIDE)][:n]
    check(x["request_a"], demand, "command hold")
    check(x["reference_a"][read]*KT, y["accepted_nm"], "applied reference")
    states = np.vstack([inner[:, 1:10], terminal])
    return actuator(x, c) | regulator(law, c, y) | mechanics(states, x) | electrical(states, x)
