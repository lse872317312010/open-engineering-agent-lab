"""Independent reconstructions from retained numerical rows, in SI."""
import math

import numpy as np

from probe import require

D = 5e-6
HZ = 200_000
CYCLE = 20
# Independent reading of Liu Tables 4–7 in CTA, standard, modified order.
TABLES = [
    [(12.13, 1.66), (11.39, 1.08), (9.81, .78)],
    [(6.85, 1.35), (6.44, .88), (5.71, .65)],
    [(7.03, 1.34), (6.60, .87), (5.83, .65)],
    [(3.96, 1.06), (3.72, .69), (3.38, .53)],
]
LAWS = ("cta", "standard", "modified")


def check_inputs(config):
    case = config["case"]
    law = LAWS.index(config["controller"])
    require(config["published_table"] == case + 3
            and (config["published_peak_deg"], config["published_settling_s"])
            == TABLES[case-1][law], "wrong table reference")
    motor = config["motor"]
    j, flux, visc = (.0045, .2826, .0018) if case in (1, 3) else (.009, .3454, .0054)
    expected = dict(stator_resistance_ohm=1.5, d_inductance_h=.05, q_inductance_h=.05,
                    flux_linkage_wb=flux, pole_pairs=2, inertia_kg_m2=j,
                    viscous_friction_nms=visc)
    require(motor.keys() == expected.keys() and
            all(abs(motor[k]-v) < 1e-15 for k, v in expected.items()), "motor units")
    require(config["load_step_s"] == (8 if case <= 2 else 13), "load epoch")
    return j, flux, visc


def reference(x, ticks, case):
    """Check sine independently and verify Eq. 14 against its forced ODE."""
    t = x["time_s"]
    theta, speed, accel = x["ref_rad"], x["ref_rad_s"], x["ref_rad_s2"]
    if case <= 2:
        phase = 2*np.pi*(t/5)
        err = [theta - 2*np.pi*np.sin(phase), speed - 4*np.pi**2/5*np.cos(phase),
               accel + (2*np.pi/5)**2*theta]
    else:
        # Each edge injects +/- 2*pi into the low-pass filter. Check the
        # forced ODE and two scalar modes y'+5y and y'+6y independently.
        u = 2*np.pi*((ticks//(5*HZ)) % 2)
        err = [accel + 11*speed + 30*(theta-u)]
        for rate in (5, 6):
            other = 11-rate
            modes = 0.*theta
            for n in (1, 2, 3):
                elapsed = t-5*n
                impulse = (-1)**(n+1)*2*np.pi*rate
                modes += np.where(elapsed >= 0, impulse*(-np.expm1(-other*elapsed)), 0.)
            err.append(speed+rate*theta-modes)
    require(max(max(abs(value)) for value in err) < 1e-10, "wrong reference or units")


def readout(x, ticks):
    pair = np.flatnonzero(np.diff(ticks) == 1)
    pos, prev = x["angle_rad"], x["previous_angle_rad"]
    sensed = x["measured_speed_rad_s"]
    require(prev[0] == 0 and np.array_equal(prev[pair+1], pos[pair]), "speed memory")
    require(np.array_equal(sensed, (pos-prev)/D), "speed is not the causal secant")
    require(np.any(sensed != x["speed_rad_s"]), "degenerate speed test")
    return pair


def signals(x, ticks, config):
    """Reconstruct commands without the adapter's control or PI functions."""
    j, psi, visc = check_inputs(config)
    p = readout(x, ticks)
    reference(x, ticks, config["case"])
    w = x["speed_rad_s"]
    s = x["measured_speed_rad_s"]
    theta = x["angle_rad"]
    e, v = x["ref_rad"]-theta, x["ref_rad_s"]-s
    require(np.array_equal(e, x["position_error_rad"])
            and np.array_equal(v, x["speed_error_rad_s"]), "feedback error source")
    iq = x["iq_a"]
    qstar = x["iq_ref_a"]
    z, h, r = x["z_rad_s2"], x["speed_hat_rad_s"], x["rho_hat_rad_s2"]
    demand = (25*np.cbrt(160000*e) + 300*np.sign(v)*np.sqrt(abs(v))
              + z + x["ref_rad_s2"] + .3*s - r)
    current = x["id_a"] + 1j*iq
    err = 1j*qstar-current
    pi = x["integral_d_v"] + 1j*x["integral_q_v"]
    next_pi = pi + 1500*np.pi*D*err
    u = next_pi + 50*np.pi*err + 2j*s*(.05*current+.314)
    clipped = u / np.maximum(1., abs(u)*np.sqrt(3)/300.)
    corrected = next_pi - np.expm1(-30*D)*(clipped-u)
    require(np.array_equal(x["voltage_limited"], abs(u) > 300/np.sqrt(3)), "voltage clip")
    stationary = x["alpha_request_v"] + 1j*x["beta_request_v"]
    residuals = {
        "speed_midpoint_rad_s": s[p+1] - (w[p]+w[p+1])/2,
        "physical_disturbance_nm": ((314*iq - .3*w + x["rho_rad_s2"])*j
                                    - 3*psi*iq + visc*w + x["load_nm"]),
        "command_rad_s2": 314*qstar-demand,
        "cta_increment_rad_s2": z[p+1]-z[p]-D*(920*np.sign(e[p])+440*np.sign(v[p])),
        "pi_v": clipped-x["vd_v"]-1j*x["vq_v"],
        "integral_v": corrected[p]-pi[p+1],
        "stationary_v": clipped*np.exp(2j*theta)-stationary,
    }
    if config["controller"] == "cta":
        require(np.all(h == 0) and np.all(r == 0), "observer active")
    else:
        d = s[p]-h[p]
        linear = config["controller"] == "modified"
        rate = 314*iq[p]-.3*s[p]+r[p]+100*np.sign(d)*np.sqrt(abs(d))+30*linear*d
        residuals["speed_hat_increment_rad_s"] = h[p+1]-h[p]-D*rate
        residuals["rho_hat_increment_rad_s2"] = r[p+1]-r[p]-D*(300*np.sign(d)+50*linear*d)
    maxima = {name: float(np.max(abs(value))) for name, value in residuals.items()}
    # The first residual is a short-step trapezoidal comparison, not an identity.
    for name, error in maxima.items():
        require(error < (1e-5 if name == "speed_midpoint_rad_s" else 1e-9), name)
    return maxima


def shock(x, ticks, config):
    """Compare one-sided increments at the load event with Speed.lean."""
    j, psi, visc = check_inputs(config)
    event = int(config["load_step_s"]*HZ)
    n = np.searchsorted(ticks, event)
    require(np.array_equal(ticks[n-1:n+2], [event-1, event, event+1]), "shock samples")
    l0, l1 = x["load_nm"][n-1:n+1]
    require((l0, l1) == ((0., 3.) if config["case"] < 3 else (3., .5)), "load sign")
    w, w1 = x["speed_rad_s"][n:n+2]
    s0, s1 = x["measured_speed_rad_s"][n:n+2]
    t = 3*psi*x["iq_a"][n] - visc*w
    a = 2*j*(s0-w)/D + t-l0
    b = 2*j*(s1-w)/D - (t-l1)
    c = j*(w1-w)/D - (t-l1)
    zm = 2*j*((s1-s0)-(w1-w))/D - (l1-l0)
    ratio = j*((s1-s0)-(w1-w))/(D*(l1-l0))
    bound = (abs(a)+abs(b)+2*abs(c))/(2*abs(l1-l0))
    require(abs(zm-(b-a-2*c)) < 1e-11, "residual identity")
    require(abs(ratio-.5) <= bound+1e-11 and bound < .01, "opposing half impulse")
    return {name: float(value) for name, value in dict(
        load_step_nm=l1-l0, motor_minus_drag_nm=t,
        speed_step_rad_s=w1-w, sensed_step_rad_s=s1-s0,
        scaled_increment_difference=ratio, bound_abs_difference_from_half=bound,
        left_residual_nm=a, right_residual_nm=b, endpoint_residual_nm=c,
        frozen_torque_defect_nm=zm, identity_defect_nm=zm-(b-a-2*c)).items()}


def witnesses(x, ticks, run):
    event, stop = int(run["load_step_s"]*HZ), run["ticks"]
    edge = min(stop, 15*HZ)
    require(run["next_edge_or_stop_s"] == edge/HZ, "next edge")
    e = abs(x["position_error_rad"])
    for cap, label, pt, ps in (
        (stop, "settling_s", "peak_time_s", "post_event_peak_deg"),
        (edge, "settling_before_next_edge_s", "pre_edge_peak_time_s", "pre_edge_peak_deg"),
    ):
        post = (ticks >= event) & (ticks < cap)
        idx = np.flatnonzero(post)[np.argmax(e[post])]
        require(ticks[idx]/HZ == run[pt] and math.degrees(e[idx]) == run[ps], "peak")
        outside = ticks[post & (e > math.radians(.1))]
        first = int(outside[-1])+1 if len(outside) else event
        if first < cap:
            require(first in ticks and run[label] == (first-event)/HZ, "return witness")
        else:
            require(run[label] is None, "unsettled")
    current = np.hypot(x["id_a"], x["iq_a"])
    err = abs(x["measured_speed_rad_s"]-x["speed_rad_s"])
    for t, tag, values in (
        ("peak_current_time_s", "peak_current_a", current),
        ("max_sensor_error_time_s", "max_sensor_error_rad_s", err),
    ):
        k = np.searchsorted(x["time_s"], run[t])
        require(x["time_s"][k] == run[t] and abs(values[k]-run[tag]) < 1e-12
                and abs(np.max(values)-run[tag]) < 1e-12, "extremum")
    require(0 < run["rms_sensor_error_rad_s"] <= np.max(err), "speed rms")


def inspect(run, gates, config):
    """Validate retained carrier widths, replay each dense region, check witnesses."""
    import liu_restart
    import liu_sensed as sim
    from liu_switch import carrier_checks, fields
    require(all(run[k] == v for k, v in config.items()), "run metadata")
    require(run["trace"]["columns"] == sim.COLS and gates["columns"] == sim.GATES, "columns")
    x, g = fields(run["trace"]), fields(gates)
    ticks = np.rint(x["time_s"]*HZ).astype(int)
    event = int(config["load_step_s"]*HZ)
    sine = config["case"] < 3
    stop = (10 if sine else 19)*HZ
    starts = [0, event-CYCLE]
    if not sine:
        starts += [t*HZ-CYCLE for t in (5, 10, 15)]
    require(ticks[0] == 0 and ticks[-1] == stop-1 and run["ticks"] == stop
            and run["start_s"] == 0. and run["stop_exclusive_s"] == stop/HZ
            and run["carrier_cycles"] == stop//CYCLE
            and np.array_equal(x["time_s"], ticks/HZ), "timebase")
    schedule = np.where(ticks >= event, 3. if sine else .5, 0. if sine else 3.)
    require(np.array_equal(x["load_nm"], schedule), "load schedule")
    require(all(x[k][0] == 0 for k in (
        "id_a", "iq_a", "angle_rad", "speed_rad_s", "speed_hat_rad_s",
        "rho_hat_rad_s2", "integral_d_v", "integral_q_v", "z_rad_s2")), "initial state")
    errors = signals(x, ticks, config)
    jump = shock(x, ticks, config)
    witnesses(x, ticks, run)
    windows = [(i, 240) for i in starts] + [(stop-CYCLE, CYCLE)]
    carriers = sorted(set(range(0, stop, 4000))
                      | {t for s, n in windows for t in range(s, s+n, CYCLE)})
    v_err = carrier_checks(x, ticks, g, carriers)
    for start, count in windows:
        k = (ticks >= start) & (ticks < start+count)
        require(np.array_equal(ticks[k], np.arange(start, start+count)), "window")
        seed = {c: v[k].tolist() for c, v in x.items()}
        other, states = liu_restart.run_mode(config, seed, "pulse_secant")
        require(all(np.array_equal(states[c], seed[c]) for c in liu_restart.COLUMNS),
                "restart states")
        first = np.searchsorted(g["time_s"], start/HZ)
        expected = other["gates"]["samples"]
        require(expected == gates["samples"][first:first+len(expected)], "restart gates")
    return dict(retained_residuals=errors, jump=jump, max_mean_voltage_error_v=v_err,
                verified_carriers=len(carriers), exact_window_replays=len(windows),
                exact_ticks=sum(n for _, n in windows))
