"""Synthetic closed-loop stress checks for Liu's existing OEAL controller."""
import hashlib
import math
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from benchmarks.track_e import evidence, liu
from oeal.current_control import CurrentPIState, current_control_step
from oeal.foc import FOCConfig, _advance_hold, average_svpwm, decoupling_voltage, simulate_foc
from oeal.ir import document_hash
from oeal.model_view import _node, _param
from oeal.models import PMSMState
from oeal.studies import stream
from oeal.trajectories import joint_reference
from oeal.transforms import inverse_park

MAIN = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"
PIN = "a8ab701f143d4060c3f969771d70a504c396faf64be44db303461e98c7682299"
TRAJECTORY = "e34e5ba7a094adbc3dd2497baa2d9962e815ef45917f457cfc6ba40134ab857a"
# The step_time_s field identifies the load edge here. The outer law supplies
# the q reference instead of simulate_foc's built-in current step.
FOC = FOCConfig(duration_s=.35, step_time_s=.16, vdc_v=liu.VDC, current_limit_a=4.,
                bandwidth_per_s=liu.BW, tracking_rate_per_s=liu.KI/liu.KP, iq_reference_a=0.)
TS = FOC.control_period_s
DT = FOC.integration_step_s
COUNT = round(FOC.duration_s/TS)
LOAD = round(FOC.step_time_s/TS)
MOVE = round(.02/TS)
AMP = .08
PI = replace(liu.PI, current_limit_a=FOC.current_limit_a)
# Declared synthetic half-cosine move duration and opposing load step.
CASES = {"nominal": (.12, .15), "rapid": (.015, .15), "overload": (.12, 4.5)}
COLS = (
    "time_s load_nm ref_rad ref_rad_s ref_rad_s2 id_a iq_a speed_rad_s angle_rad "
    "previous_angle_rad measured_speed_rad_s rho_rad_s2 position_error_rad speed_error_rad_s "
    "z_rad_s2 speed_hat_rad_s rho_hat_rad_s2 iq_ref_a iq_limited_a current_limited "
    "integral_d_v integral_q_v vd_v vq_v voltage_limited alpha_v beta_v duty_a duty_b duty_c"
).split()


def require(value, message):
    if not value:
        raise ValueError(message)


def provenance():
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    prior = evidence.provenance("liu")
    require(document_hash(prior) == PIN, "unrecognized native or Liu adapter content")
    require(digest(evidence.ROOT / "src/oeal/trajectories.py") == TRAJECTORY,
            "wrong joint reference source")
    return dict(base=MAIN, inherited_base=prior["base"], inherited_provenance_sha256=PIN,
                trajectory_sha256=TRAJECTORY, scripts_sha256={
                    name: digest(Path(__file__).with_name(name))
                    for name in ("liu_loop.py", "run.py")})


def reference(k, duration):
    length = round(duration/TS)
    elapsed = min(max(k-MOVE, 0), length)*TS
    pos = joint_reference(elapsed, 0., dict(position_start_s=0., position_step_rad=AMP,
                                             position_cycle_period_s=2*duration))
    rate = math.pi/duration
    if MOVE <= k < MOVE + length:
        return pos, AMP*rate*math.sin(elapsed*rate)/2, AMP*rate**2*math.cos(elapsed*rate)/2
    return pos, 0., 0.


def drive(state, sensed, pi, request, load):
    """Use the native FOC primitives with a dynamic q-axis reference."""
    fd, fq = decoupling_voltage(liu.NOM, sensed)
    cmd = current_control_step(
        PI, pi, reference_d_a=0., reference_q_a=request, measured_d_a=state.id_a,
        measured_q_a=state.iq_a, period_s=TS, feedforward_d_v=fd, feedforward_q_v=fq,
    )
    angle = liu.NOM.pole_pairs*state.mechanical_angle_rad
    voltage = average_svpwm(*inverse_park(cmd.vd_v, cmd.vq_v, angle), FOC.vdc_v)
    new = _advance_hold(liu.NOM, state, voltage, load, TS, DT)
    return new, cmd, voltage


def clipping_onset():
    """First tick of a half-cosine move from rest, checked on both sides."""
    # The rotor, PI and CTA memories are zero. Initially requested voltage
    # equals (Kp + Ki Ts) times the current-limited q-axis request.
    qv = (300/math.sqrt(3))/(50*math.pi+1500*math.pi*50e-6)
    readings = {}
    for name, threshold in (("current", 4.), ("voltage", qv)):
        span = math.pi*math.sqrt(.04/(314*threshold))
        low = math.floor(span/TS)
        rows = []
        for n in (low, low+1):
            duration = n*TS
            x = PMSMState()
            q, _ = liu.control(x, reference(MOVE, duration), (0., 0., 0.), "modified")
            _, cmd, _ = drive(x, x, CurrentPIState(), q, 0.)
            expected = .04*(math.pi/duration)**2/314
            require(abs(q-expected) < 1e-12 and cmd.current_reference_limited == (expected > 4.)
                    and cmd.voltage_limited == (min(4., expected) > qv),
                    "wrong saturation boundary")
            rows.append(dict(move_ticks=n, move_duration_s=duration, iq_request_a=q,
                             iq_command_a=cmd.reference_q_a, vq_v=cmd.vq_v,
                             current=cmd.current_reference_limited, voltage=cmd.voltage_limited))
        require(rows[0][name] and not rows[1][name], "missing threshold crossing")
        readings[name] = dict(threshold_a=threshold, move_boundary_s=span, witnesses=rows)
    return readings


def preflight():
    """Compare drive binding with OEAL's complete FOC benchmark at a fixed reference."""
    require(TS == 50e-6 and DT == 5e-6 and TS/DT == 10 and FOC.delay_samples == 0,
            "clock or delay changed")
    cfg = replace(FOC, duration_s=20*TS, step_time_s=0., iq_reference_a=5.)
    raw = simulate_foc(liu.NOM, cfg, load_torque_nm=.15).samples
    state, pi = PMSMState(), CurrentPIState()
    clipped = [0, 0]
    for k in range(20):
        state, cmd, u = drive(state, state, pi, 5., .15)
        pi = cmd.next_state
        require(np.array_equal(state.as_array(), raw[k+1, 1:5])
                and np.array_equal(u[2], raw[k, 7:10])
                and raw[k, 11] == cmd.reference_q_a
                and raw[k, 12] == cmd.voltage_limited, "native comparator mismatch")
        clipped[0] += cmd.current_reference_limited
        clipped[1] += cmd.voltage_limited
    require(clipped[0] == 20 and clipped[1] > 0, "inert saturation fixture")
    return dict(native_exact_ticks=20, input_q_a=5., load_nm=.15, current_clipped=clipped[0],
                voltage_clipped=clipped[1], comparator="simulate_foc, direct speed fixture",
                first_tick_boundaries=clipping_onset(), reference=liu._checks())


def simulate(case, law):
    """Forward closed loop. Samples contain the old state and same-tick command."""
    duration, disturbance = CASES[case]
    state, pi = PMSMState(), CurrentPIState()
    prev, mem = 0., (0., 0., 0.)
    raw = np.empty((COUNT, len(COLS)))
    for k in range(COUNT):
        load = disturbance if k >= LOAD else 0.
        theta, speed = state.mechanical_angle_rad, state.mechanical_speed_rad_s
        ref = reference(k, duration)
        sensed = replace(state, mechanical_speed_rad_s=(theta-prev)/TS)
        w = sensed.mechanical_speed_rad_s
        request, rates = liu.control(sensed, ref, mem, law)
        new, cmd, (a, b, duty) = drive(state, sensed, pi, request, load)
        # On the nominal plant the physical Eq. 4 disturbance is just -TL/J.
        raw[k] = (k*TS, load, *ref, state.id_a, state.iq_a, speed, theta, prev, w,
                  -load/liu.NOM.inertia_kg_m2, ref[0]-theta, ref[1]-w, *mem, request,
                  cmd.reference_q_a, cmd.current_reference_limited, pi.integral_d_v,
                  pi.integral_q_v, cmd.vd_v, cmd.vq_v, cmd.voltage_limited, a, b, *duty)
        mem = tuple(v+TS*dv for v, dv in zip(mem, rates, strict=True))
        prev, state, pi = theta, new, cmd.next_state
    final = dict(time_s=FOC.duration_s, id_a=state.id_a, iq_a=state.iq_a,
                 angle_rad=state.mechanical_angle_rad, speed_rad_s=state.mechanical_speed_rad_s,
                 previous_angle_rad=prev, z_rad_s2=mem[0], speed_hat_rad_s=mem[1],
                 rho_hat_rad_s2=mem[2], **asdict(pi))
    audit = check(raw, final, case, law)
    return dict(case=case, controller=law, load_nm=disturbance, move_duration_s=duration,
                ticks=COUNT, endpoint=final, checks=audit, metrics=metrics(raw, final, case),
                trace=stream(COLS, raw, "solver_samples"))


def metrics(raw, final, case):
    duration, load = CASES[case]
    x = dict(zip(COLS, raw.T, strict=True))
    e = math.degrees(1.)*np.r_[x["position_error_rad"], AMP-final["angle_rad"]]
    post = abs(e[LOAD:])
    def recovery(errors):
        outside = np.flatnonzero(abs(errors) > .1)
        recovered = int(outside[-1])+1 if len(outside) else 0
        return recovered*TS if recovered < len(errors) else None

    peak_time = np.r_[x["time_s"], final["time_s"]][LOAD+np.argmax(post)]
    moving_end = MOVE+round(duration/TS)
    tail = float(max(abs(e[-round(.02/TS)-1:])))
    cap = 3*liu.NOM.flux_linkage_wb*FOC.current_limit_a
    return dict(
        peak_abs_tracking_deg=float(max(abs(e))), post_load_peak_deg=float(max(post)),
        post_load_peak_time_s=float(peak_time), post_load_settling_s=recovery(post),
        post_move_settling_s=recovery(e[moving_end:LOAD]),
        final_error_deg=float(e[-1]), tail_max_abs_error_deg=tail, tail_within_band=tail <= .1,
        rms_error_deg=float(np.sqrt(np.mean(e**2))), final_speed_rad_s=final["speed_rad_s"],
        peak_iq_request_a=float(max(abs(x["iq_ref_a"]))),
        peak_iq_command_a=float(max(abs(x["iq_limited_a"]))),
        peak_current_a=float(max(max(np.hypot(x["id_a"], x["iq_a"])),
                                 math.hypot(final["id_a"], final["iq_a"]))),
        peak_voltage_v=float(max(np.hypot(x["vd_v"], x["vq_v"]))),
        current_limited_ticks=int(x["current_limited"].sum()),
        voltage_limited_ticks=int(x["voltage_limited"].sum()),
        steady_command_torque_cap_nm=cap, load_exceeds_command_cap=load > cap,
        required_rest_iq_a=load/(3*liu.NOM.flux_linkage_wb),
    )


def check(raw, final, case, law):
    """Reconstruct both limiters, the observer, PI, and physical balances independently."""
    require(raw.shape == (COUNT, len(COLS)) and np.all(np.isfinite(raw))
            and all(math.isfinite(v) for v in final.values()), "shape or finite values")
    x = dict(zip(COLS, raw.T, strict=True))
    t = x["time_s"]
    duration, load = CASES[case]
    require(np.array_equal(t, np.arange(COUNT)*50e-6) and final["time_s"] == .35
            and np.array_equal(x["load_nm"], np.where(t >= .16, load, 0.)), "time or load")
    require(all(x[k][0] == 0. for k in ("previous_angle_rad", "angle_rad", "speed_rad_s",
            "id_a", "iq_a", "speed_hat_rad_s", "rho_hat_rad_s2", "z_rad_s2",
            "integral_d_v", "integral_q_v")), "initial state")
    theta, w, s = x["angle_rad"], x["speed_rad_s"], x["measured_speed_rad_s"]
    require(np.array_equal(x["previous_angle_rad"][1:], theta[:-1])
            and np.array_equal(s, np.diff(theta, prepend=0.)/50e-6)
            and final["previous_angle_rad"] == theta[-1], "speed epoch")
    fraction = np.clip((t-.02)/duration, 0., 1.)
    moving = (np.arange(COUNT) >= MOVE) & (np.arange(COUNT) < MOVE+round(duration/TS))
    phi = np.pi*fraction
    omega = np.pi/duration
    require(np.max(abs(x["ref_rad"]-.08*np.sin(phi/2)**2)) < 1e-12
            and np.max(abs(x["ref_rad_s"]-.04*omega*np.sin(phi)*moving)) < 1e-12
            and np.max(abs(x["ref_rad_s2"]-.04*omega**2*np.cos(phi)*moving)) < 1e-9,
            "motion profile")
    e, v = x["ref_rad"]-theta, x["ref_rad_s"]-s
    require(np.array_equal(e, x["position_error_rad"])
            and np.array_equal(v, x["speed_error_rad_s"]), "feedback")
    q = x["iq_ref_a"]
    qlim = np.clip(q, -4., 4.)
    require(np.array_equal(qlim, x["iq_limited_a"])
            and np.array_equal(abs(q) > 4., x["current_limited"]), "current clipping")
    i = x["id_a"] + 1j*x["iq_a"]
    error = 1j*qlim-i
    trial = x["integral_d_v"]+1j*x["integral_q_v"] + 1500*np.pi*TS*error
    demand = trial + 50*np.pi*error + 2j*s*(.05*i+.314)
    sat = demand/np.maximum(1., abs(demand)*np.sqrt(3)/300.)
    require(np.array_equal(abs(demand) > 300/np.sqrt(3), x["voltage_limited"]),
            "voltage clipping")
    z, h, r = x["z_rad_s2"], x["speed_hat_rad_s"], x["rho_hat_rad_s2"]
    ab = x["alpha_v"]+1j*x["beta_v"]
    duty = np.array([x["duty_"+k] for k in "abc"])
    require(np.all((duty >= -1e-14) & (duty <= 1+1e-14)), "duty range")
    phasor = np.exp(2j*np.pi*np.arange(3)/3)

    def following(k):
        return np.r_[x[k][1:], final[k]]

    exact = {
        "iq_request_a": q-(x["ref_rad_s2"]+.3*s-r+z+25*np.cbrt(160000*e)
                           +300*np.sign(v)*np.sqrt(abs(v)))/314,
        "z_rad_s2": following("z_rad_s2")-z-TS*(920*np.sign(e)+440*np.sign(v)),
        "controller_v": sat-x["vd_v"]-1j*x["vq_v"],
        "antiwindup_v": following("integral_d_v")+1j*following("integral_q_v")
        - trial + np.expm1(-30*TS)*(sat-demand),
        "hold_v": ab-np.exp(2j*theta)*sat,
        "duty_v": ab-200*(phasor@duty),
        "rho_nm": .003*x["rho_rad_s2"]+x["load_nm"],
    }
    if law == "cta":
        require(np.all(h == 0) and np.all(r == 0) and final["speed_hat_rad_s"] == 0
                and final["rho_hat_rad_s2"] == 0, "observer bypass")
    else:
        d = s-h
        linear = law == "modified"
        dh = 314*i.imag-.3*s+r+100*np.sign(d)*np.sqrt(abs(d))+linear*30*d
        exact["observer_speed_rad_s"] = following("speed_hat_rad_s")-h-TS*dh
        exact["observer_rho_rad_s2"] = following("rho_hat_rad_s2")-r-TS*(
            300*np.sign(d)+linear*50*d)
    out = {k: float(np.max(abs(v))) for k, v in exact.items()}
    require(max(out.values()) < 1e-9, "algebraic or controller recurrence defect")
    i1 = following("id_a")+1j*following("iq_a")
    w1, p1 = following("speed_rad_s"), following("angle_rad")
    a, b = np.exp(2j*theta), np.exp(2j*p1)
    flux = ((.05*i1+.314)*b-(.05*i+.314)*a)/TS + .75*(i*a+i1*b)-ab
    torque = .003*(w1-w)/TS + .00045*(w+w1) + x["load_nm"] - .471*(i.imag+i1.imag)
    physical = dict(flux_v=float(max(abs(flux))), torque_nm=float(max(abs(torque))),
                    speed_rad_s=float(max(abs((p1-theta)/TS-(w1+w)/2))))
    require(max(physical.values()) < .002, "trapezoidal plant defect")
    return dict(recurrence=out, trapezoidal=physical)


def graph():
    nodes = [
        _node("schedule", None, "Synthetic move and load", "oeal.trajectories.joint_reference",
              "half cosine, then hold", [_param("amplitude", AMP, "rad"),
              _param("start", MOVE*TS, "s"), _param("load_step", LOAD*TS, "s")], []),
        _node("motor", None, "Rigid surface PMSM", "oeal.foc._advance_hold",
              "native stationary voltage RK4", [_param("step", DT, "s"),
              _param("J", .003, "kg*m^2"), _param("pole pairs", 2, "1")], []),
        _node("readout", None, "Mechanical speed", "Liu §2.1, Fig. 1",
              "backward angle difference", [_param("Ts", TS, "s")], []),
        _node("cta", None, "CTA position law", "benchmarks.track_e.liu.control",
              "Eqs. 5, 11 and 12", [_param("L", liu.L, "rad/s^3")], []),
        _node("observer", None, "STA where active", "benchmarks.track_e.liu.control",
              "Eq. 8 with measured iq", [], []),
        _node("limit", None, "Current reference limiter", "oeal.current_control.radial_limit",
              "clip dq reference", [_param("Imax", PI.current_limit_a, "A")], []),
        _node("pi", None, "Decoupled current PI", "oeal.current_control.current_control_step",
              "radial voltage limit and back-calculation",
              [_param("voltage radius", PI.voltage_limit_v, "V")], []),
        _node("hold", None, "Average SVPWM", "oeal.foc.average_svpwm",
              "same-tick stationary hold", [_param("Vdc", FOC.vdc_v, "V")], []),
    ]
    owners = dict(liu.OWNERS, measured_speed_rad_s="readout", previous_angle_rad="readout",
                  iq_limited_a="limit", current_limited="limit",
                  duty_a="hold", duty_b="hold", duty_c="hold")
    require(set(owners) == set(COLS), "signal ownership")
    return nodes, owners


def links(law):
    targets = liu._targets(law, False)
    targets["angle_rad"].append("readout")
    targets["measured_speed_rad_s"] = targets.pop("speed_rad_s")
    targets["iq_ref_a"] = ["limit"]
    targets["iq_limited_a"] = ["pi"]
    return targets


def record(runs=None):
    """Build the OEAL source, ledger and view inputs. Re-audit any supplied rows."""
    pin = provenance()
    native = preflight()
    doc = evidence.execute("liu")
    settings = dict(
        synthetic=True, motor=asdict(liu.NOM), control_period_s=TS, integration_step_s=DT,
        substeps_per_tick=10, delay_ticks=FOC.delay_samples, duration_s=FOC.duration_s,
        pi=asdict(PI), vdc_v=FOC.vdc_v, current_bandwidth_hz=500.,
        cta_L=liu.L, cta_b=list(liu.B), observer_a=doc["settings"]["observer_a"],
        cases={k: dict(move_duration_s=dt, opposing_load_nm=load)
               for k, (dt, load) in CASES.items()},
        step_time_s=LOAD*TS, move_start_s=MOVE*TS, move_amplitude_rad=AMP,
        state0=asdict(PMSMState()), pi0=asdict(CurrentPIState()),
        controller0=dict(z_rad_s2=0., speed_hat_rad_s=0., rho_hat_rad_s2=0.,
                         previous_angle_rad=0.),
        epoch="Rows are sampled at k Ts. Use pre-update controller states and the backward "
              "difference of unwrapped mechanical angle. Apply each stationary voltage and "
              "load for the same tick. The endpoint is separate, without a new command.",
        controller_source="benchmarks.track_e.liu.control, measured iq in Eq. 8",
        plant_source="oeal.foc._advance_hold and oeal.models.pmsm.state_derivative",
        limiter_source="oeal.current_control.current_control_step and oeal.foc.average_svpwm",
        criterion="After the move, measure first persistent return to ±0.1° until load onset. "
                  "After the load, use the same band through the endpoint. Tail is the last "
                  "20 ms including the endpoint. Null indicates no permanent return.",
    )
    grouped = {}
    for case in CASES:
        for law in liu.OBS:
            key = case+"_"+law
            if runs is None:
                run = simulate(case, law)
            else:
                run = dict(runs[key])
                raw = np.array(run["trace"]["samples"])
                require(run["case"] == case and run["controller"] == law
                        and run["ticks"] == COUNT and run["trace"]["columns"] == COLS
                        and (run["move_duration_s"], run["load_nm"]) == CASES[case],
                        "scenario mismatch")
                end = run["endpoint"]
                require(check(raw, end, case, law) == run["checks"]
                        and metrics(raw, end, case) == run["metrics"], "row audit")
            grouped[key] = run | dict(targets=links(law))
    nodes, owners = graph()
    doc.update(
        nodes=nodes, owners=owners, targets={}, runs=grouped, settings=settings, source_pin=pin,
        settings_sha256=document_hash(settings), checks=native,
        raw_sha256=document_hash({k: v["trace"] for k, v in grouped.items()}),
        scope="Synthetic closed-loop CTA with native sampled FOC. Nominal move, rapid move "
              "and infeasible steady load. Three controllers per input. No author data.",
        limitations=[
            "Synthetic command, load, 4 A reference radius and native FOC sample clock. "
            "The paper does not prescribe this scenario or that current limiter.",
            "Average inverter, perfect currents, one-step angle difference, nominal machine. "
            "No encoder quantization, switch ripple, thermal or hardware protection model.",
            "Current reference clipping does not bound measured current. The cap is a "
            "command capability. The overload and final band checks are finite-horizon tests.",
            "No convergence theorem, ranking, safety limit or scientific admission follows.",
        ],
    )
    require(pin == provenance(), "source drift")
    return doc
