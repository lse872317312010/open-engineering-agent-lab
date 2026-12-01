"""Run the open PMSM's live XFEMM, switch-level inverter and stator thermal loop."""

import argparse
import csv
import hashlib
import json
import math
import platform
import subprocess
import time
from dataclasses import asdict, replace
from importlib.metadata import version
from itertools import groupby
from pathlib import Path

import numpy as np
from p4_native_pi import PI_F32_ABS, PI_F32_HEADER, PI_F32_REL, PI_F32_SOURCE, NativePI32, f32
from p7_bridge import gated_intervals, pole_voltages, sensed_ab, validate
from p7_live_coupling import MotorState, advance
from p7_live_slotted import DEPTH_M as SLOTTED_DEPTH_M
from p7_live_slotted import POLE_PAIRS, SlottedXFEMM, cross_check
from p7_live_thermal import StatorThermalFE
from p7_live_xfemm import LiveXFEMM
from p7_slotted_torque_reference import ReverseTorqueReference
from p7_takeover_pwm import TakeoverPWM

from oeal.current_control import (
    CurrentPIOutput,
    CurrentPIParameters,
    CurrentPIState,
    current_control_step,
)
from oeal.foc import average_svpwm
from oeal.transforms import clarke, inverse_clarke, inverse_park, park


def record(path, row):
    exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def switching_intervals(carrier, sample_period, duties, bus):
    durations, gates = carrier(sample_period, np.asarray(duties))
    if (not np.isfinite(durations).all() or np.any(durations < 0)
            or abs(sum(durations) - sample_period) > 1e-14):
        raise RuntimeError("carrier dwells do not close over the control period")
    pairs = ((float(h), tuple(int(g) for g in gate[0]))
             for h, gate in zip(durations, gates, strict=True) if h > 0)
    for upper, group in groupby(pairs, key=lambda pair: pair[1]):
        h = sum(duration for duration, _ in group)
        yield h, upper, np.asarray(clarke(*(bus * np.asarray(upper)))[:2])


def flux_tangent(sample, initial):
    delta = .2
    columns = []
    for direction in np.eye(2):
        state = MotorState(delta * direction, initial.theta_rad, initial.speed_rad_s,
                           sample(delta * direction, initial.theta_rad))
        columns.append((state.flux_ab_wb - initial.flux_ab_wb) / delta)
    tangent = np.column_stack(columns)
    symmetric = (tangent + tangent.T) / 2
    if (np.min(np.linalg.eigvalsh(symmetric)) <= 0
            or np.linalg.norm(tangent - tangent.T) / np.linalg.norm(tangent) > .01):
        raise RuntimeError("initial field flux tangent is not positive and reciprocal")
    return tangent


def switch_no_voltage_replay(state, replay, zero_voltage, voltage, dt, duration_end):
    return {
        "time_end_s": duration_end, "dwell_s": dt, "voltage_ab_v": voltage.tolist(),
        "initial_current_ab_a": state.current_ab_a.tolist(),
        "pwm_current_ab_a": replay.current_ab_a.tolist(),
        "zero_voltage_current_ab_a": zero_voltage.current_ab_a.tolist(),
        "pwm_flux_ab_wb": replay.flux_ab_wb.tolist(),
        "zero_voltage_flux_ab_wb": zero_voltage.flux_ab_wb.tolist(),
        "current_difference_a": float(np.linalg.norm(replay.current_ab_a
                                                     - zero_voltage.current_ab_a)),
        "flux_difference_wb": float(np.linalg.norm(replay.flux_ab_wb - zero_voltage.flux_ab_wb)),
    }


def python_pi(parameters, state, inputs):
    rd, rq, id_a, iq_a, ts, fd, fq = inputs
    return current_control_step(
        parameters, state, reference_d_a=rd, reference_q_a=rq, measured_d_a=id_a,
        measured_q_a=iq_a, period_s=ts, feedforward_d_v=fd, feedforward_q_v=fq,
    )


def native_pi(native, parameters, state, inputs):
    parameters, previous, inputs = (
        f32(asdict(parameters).values()), f32(asdict(state).values()), f32(inputs))
    status, result = native.step(parameters, previous, inputs)
    if status:
        raise RuntimeError(f"native PI rejected a controller sample (status {status})")
    reference = python_pi(CurrentPIParameters(*parameters), CurrentPIState(*previous), inputs)
    expected = (reference.vd_v, reference.vq_v, reference.reference_d_a, reference.reference_q_a,
                reference.voltage_limited, reference.current_reference_limited,
                reference.next_state.integral_d_v, reference.next_state.integral_q_v)
    if not all(
        value == target if index in (4, 5) else math.isclose(
            value, target, abs_tol=PI_F32_ABS, rel_tol=PI_F32_REL)
        for index, (value, target) in enumerate(zip(result, expected, strict=True))
    ):
        raise RuntimeError("native PI differs from its same-input Python reference")
    error = max(abs(value - target) for value, target in zip(result, expected, strict=True))
    vd, vq, rd, rq, limited_v, limited_i, zd, zq = result
    return CurrentPIOutput(vd, vq, rd, rq, bool(limited_v), bool(limited_i),
                           CurrentPIState(zd, zq)), error


def record_thermal_step(directory, thermal, energy, time_s):
    heat = thermal.step(energy)
    temperatures = heat.pop("winding_temp_c")
    record(directory / "thermal.csv", {
        "time_s": time_s, "energy_a_j": energy[0], "energy_b_j": energy[1],
        "energy_c_j": energy[2], "temp_a_c": temperatures[0],
        "temp_b_c": temperatures[1], "temp_c_c": temperatures[2], **heat,
    })
    energy.fill(0)
    return heat["balance_j"]


def sensor_bias_degrees(case):
    key = "sensor_mechanical_bias_samples_deg"
    ticks = case["control_ticks"]
    if key in case:
        values = case[key]
        if "sensor_mechanical_bias_deg" in case:
            raise ValueError("use one sensor bias specification")
        if not isinstance(values, list) or len(values) != ticks:
            raise ValueError("sensor bias samples must have one value per control tick")
    else:
        values = [case.get("sensor_mechanical_bias_deg", 0.)] * ticks
    if any(type(value) not in (int, float) or not math.isfinite(value) for value in values):
        raise ValueError("sensor bias must be finite mechanical degrees")
    return values


def simulate(args, case, directory, *, startup_bus=None):
    started = time.monotonic()
    ts = case["sample_period_s"]
    if not np.isfinite(ts) or ts <= 0:
        raise ValueError("the control period must be finite and positive")
    ticks, thermal_ticks = case["control_ticks"], case["thermal_ticks"]
    if (type(ticks) is not int or type(thermal_ticks) is not int or thermal_ticks <= 0
            or ticks <= 0 or ticks % thermal_ticks):
        raise ValueError("positive complete thermal windows are required")
    slotted = args.slotted_bundle is not None
    if not slotted and not 0 < case["refined_field_mesh_mm"] < case["field_mesh_mm"] <= 1:
        raise ValueError("meshes must satisfy 0 < refined mesh < nominal mesh ≤ 1 mm")
    log_sensor_angle = any(key in case for key in (
        "sensor_mechanical_bias_deg", "sensor_mechanical_bias_samples_deg"))
    if log_sensor_angle and not slotted:
        raise ValueError("sensor bias requires the slotted field model")
    sensor_biases = [math.radians(value) for value in sensor_bias_degrees(case)]
    envelope_path = getattr(args, "cycle_envelope", None)
    torque_map = None
    target_nm = None
    if "reverse_torque_map" in case:
        if not slotted:
            raise ValueError("a slotted torque reference requires the slotted field model")
        target_nm = case["reverse_torque_map"]["target_torque_nm"]
        if not math.isfinite(target_nm) or target_nm >= 0:
            raise ValueError("reverse torque request must be finite and negative")
        if envelope_path is None:
            torque_map = ReverseTorqueReference(case["reverse_torque_map"],
                                                case["reference_current_limit_a"])
    bridge = case.get("bridge")
    if bridge is not None:
        validate(bridge, ts / case.get("pwm_cycles_per_sample", 1))
        offset = np.asarray(bridge["offset_abc_a"]) - bridge.get("zero_abc_a", 0.)
    bus = case["dc_bus_v"]
    inertia, damping = case["rotor_inertia_kg_m2"], case["viscous_damping_nm_per_rad_s"]
    if not np.isfinite([inertia, damping]).all() or inertia <= 0 or damping < 0:
        raise ValueError("rotor inertia must be positive and damping nonnegative")
    delay = case["duty_delay_samples"]
    if type(delay) is not int or delay < 0:
        raise ValueError("delay must be a nonnegative number of control samples")
    commissioned = case.get("commissioned_flux")
    if commissioned is not None:
        coefficients = [commissioned[key] for key in ("pm_wb", "ld_h", "lq_h")]
        if not np.isfinite(coefficients).all() or min(coefficients) <= 0:
            raise ValueError("commissioned flux and incremental inductances must be positive")
    if args.startup == "back-emf" and (delay != 1 or commissioned is None):
        raise ValueError("back-EMF startup requires one PWM sample of delay and commissioned flux")
    native = None
    if args.controller == "c-f32":
        library = directory / "liboeal_pi_f32.so"
        native = NativePI32(library)
        write_json(directory / "controller-build.json", {
            **native.build, "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
        })
    def make_field(folder, refined=False):
        if slotted:
            grid = "grid1-open" if refined else "grid0-open"
            return SlottedXFEMM(args.xfemm, directory / folder, args.slotted_bundle, grid)
        key = "refined_field_mesh_mm" if refined else "field_mesh_mm"
        return LiveXFEMM(args.xfemm, directory / folder, case[key])

    field = make_field("solver")

    def sample(current_ab, theta):
        return field.solve(inverse_clarke(*current_ab), theta)

    initial_theta = case["initial_theta_mechanical_rad"]
    if not math.isfinite(initial_theta):
        raise ValueError("initial mechanical angle must be finite")
    start_speed = case["initial_speed_rad_s"]
    calibration_theta = 0. if slotted else initial_theta
    calibration_field = (field.solve([0., 0., 0.], calibration_theta) if slotted
                         else field.solve([0., 0., 0.], calibration_theta, mesh=True))
    calibration = MotorState(np.zeros(2), calibration_theta, start_speed, calibration_field)
    reference_comparison = cross_check(args.slotted_bundle, calibration_field) if slotted else None
    state = calibration
    if initial_theta != calibration_theta:
        field.save_field(directory / "field-reference")
        initial_field = field.solve([0., 0., 0.], initial_theta)
        state = MotorState(np.zeros(2), initial_theta, start_speed, initial_field)
    pairs = POLE_PAIRS if slotted else 1
    angle0 = (math.atan2(calibration.flux_ab_wb[1], calibration.flux_ab_wb[0])
              if slotted else initial_theta)

    table = None
    transient_sample = sample
    table_path = getattr(args, "field_table", None)
    if table_path is not None:
        from p7_local_field_table import LocalFieldTable

        if not slotted:
            raise ValueError("a field table requires the slotted native bundle")
        if getattr(args, "periodic_field", False):
            from p7_cycle_plant import CyclePlant

            table = CyclePlant(table_path, angle0)
        else:
            table = LocalFieldTable(table_path, angle0)
        same_binary = table.solver_sha256 == hashlib.sha256(args.xfemm.read_bytes()).hexdigest()
        transient_sample = table.sample

    envelope = None
    if envelope_path is not None:
        from p7_cycle_envelope import CycleEnvelope
        from p7_live_slotted import MODELS

        envelope = CycleEnvelope(json.loads(envelope_path.read_text()))
        if (not slotted or target_nm is None or envelope.mesh != MODELS
                or abs(envelope.zero - angle0) > 1e-6):
            raise ValueError("cycle reference needs the matching calibrated SPMSM model")

    def electrical_angle(theta):
        return angle0 + pairs * theta if slotted else theta

    field.save_field(directory / "field-start")
    initial_nodes, initial_elements = state.field.nodes, state.field.elements
    thermal = StatorThermalFE(field.folder, ts * thermal_ticks, case["initial_stator_temp_c"],
                             case["ambient_c"],
                             layout=field.stator_mesh() if slotted else None)
    if table is not None and not same_binary:
        # Check a loaded point for portability across builds of the pinned XFEMM source.
        current = np.asarray(inverse_park(0., -.6, angle0 + pairs * initial_theta))
        native_point = sample(current, initial_theta)
        mapped_point = table.sample(current, initial_theta)
        if (np.max(np.abs(native_point.flux_abc_wb - mapped_point.flux_abc_wb)) > .00015
                or abs(native_point.torque_nm - mapped_point.torque_nm) > .008):
            raise ValueError("local XFEMM transfer check failed; rebuild the field table")
    initial_resistance = thermal.resistance_ohm()
    temp_snapshots = [thermal.relative_temp_k + thermal.ambient_c]
    tangent = flux_tangent(sample, state)
    # Tune slotted PI gains at the calibrated zero, and precondition at the actual start.
    tuning_tangent = tangent if state is calibration else flux_tangent(sample, calibration)
    rotation = np.asarray([park(*axis, electrical_angle(calibration_theta))
                           for axis in np.eye(2)]).T
    ld, lq = np.diag(rotation @ tuning_tangent @ rotation.T)
    bw = case["controller_bandwidth_rad_s"]
    tuning_resistance = case.get("controller_tuning_resistance_ohm", initial_resistance)
    if not math.isfinite(tuning_resistance) or tuning_resistance <= 0:
        raise ValueError("PI tuning resistance must be finite and positive")
    pi = CurrentPIParameters(bw * ld, bw * tuning_resistance, bw * lq,
                             bw * tuning_resistance, bus / np.sqrt(3),
                             case["reference_current_limit_a"], bw)
    controller = CurrentPIState()
    preload = None
    if args.startup == "back-emf":
        initial_vq = pairs * state.speed_rad_s * commissioned["pm_wb"]
        start_electrical = electrical_angle(initial_theta + sensor_biases[0])
        voltage_ab = inverse_park(0., initial_vq, start_electrical)
        _, _, preload = average_svpwm(*voltage_ab, bus)
    carrier_cycles = case.get("pwm_cycles_per_sample", 1)
    carrier = TakeoverPWM(delay, preload, cycles_per_sample=carrier_cycles)
    physical_carrier = None
    if bridge:
        physical_carrier = TakeoverPWM(delay, preload, cycles_per_sample=carrier_cycles,
                                       deadtime_s=bridge["deadtime_ns"] * 1e-9)
    max_pi_error = 0.
    reference_schedule = dict(case["iq_schedule"])
    load_schedule = dict(case["load_schedule"])
    reference = load = previous_current_reference = 0.
    mode = case.get("cycle_allocator", "static")
    if mode not in ("static", "preview", "preview-slew", "period-mean") or (
        mode != "static" and envelope is None
    ):
        raise ValueError("invalid cycle allocator mode")
    mean_brake = None
    if mode == "period-mean":
        from p7_mean_brake import PeriodMeanBrake

        mean_brake = PeriodMeanBrake(
            envelope, target_nm, case["reference_current_limit_a"], case["mean_feedback_gain"],
            case.get("ripple_amplitude_a", 0.0),
            case.get("brake_ramp_ms", 0.0) / 1000,
            case.get("mean_bias", {}).get("bias_nm"),
        )
    impulse = None
    if case.get("impulse_gain_a_per_nms", 0):
        from p7_impulse_feedback import ImpulseFeedback

        if mean_brake is None:
            raise ValueError("impulse trim requires the period-mean controller")
        impulse = ImpulseFeedback(case)
    now = 0.
    energy = np.zeros(3)
    max_flux_error = max_speed_error = max_heat_error = max_phase_current = 0.
    max_ripple = 0.
    dwell_count = field_steps = active_dwells = 0
    replay = None
    measured_q = []
    torque_values = [state.field.torque_nm]

    def advance_with_voltage(previous, duration, voltage, resistance, load, feedback=None):
        return advance(
            previous, duration, voltage, resistance, load, inertia, damping, tangent,
            transient_sample,
            flux_tolerance=case["flux_residual_tolerance_wb"],
            speed_tolerance=case["speed_residual_tolerance_rad_s"], pole_pairs=pairs,
            voltage_from_current=feedback,
        )

    run_ticks = min(ticks, startup_bus.limit_ticks) if startup_bus is not None else ticks
    for tick in range(run_ticks):
        if args.field_substeps > 1:
            # Anchor subdivided intervals to the sampled clock to avoid cumulative roundoff.
            now = tick * ts
        # Both sampled signals are latched for the control interval.
        resistance = thermal.resistance_ohm()
        reference = reference_schedule.get(tick, reference)
        load = load_schedule.get(tick, load)
        sensor_bias = sensor_biases[tick]
        sensed_theta = state.theta_rad + sensor_bias
        theta_e = electrical_angle(sensed_theta)
        sensed = state.current_ab_a
        if bridge:
            sensed = sensed_ab(sensed, offset)
        if startup_bus is not None:
            if startup_bus.detect(tick, sensed):
                return startup_bus.finish(directory, case, table, state, tick, True, resistance,
                                          thermal=thermal, energy=energy)
            bus = startup_bus.sampled_voltage()
            pi = replace(pi, voltage_limit_v=bus / np.sqrt(3))
        measured_d, measured_q_start = park(*sensed, theta_e)
        current_reference = reference
        if target_nm is not None and reference < 0:
            angle_deg = math.degrees(sensed_theta)
            if mean_brake is not None:
                current_reference, observed, events = mean_brake.command(
                    tick * ts, angle_deg, measured_q_start
                )
                if impulse is not None:
                    current_reference, impulse_sample = impulse.sample(
                        tick, sensed_theta, load, target_nm, current_reference
                    )
                    if impulse_sample is not None:
                        record(directory / "impulse-control.csv", impulse_sample)
                estimate = float(np.interp(current_reference, [-1, 0, 1], mean_brake.nodes))
                status = "period_mean"
                record(directory / "mean-command.csv", {
                    "tick": tick, "angle_deg": angle_deg, "estimated_nm": observed,
                    "iq_reference_a": current_reference,
                    "clipped_sample": int(abs(measured_q_start) > 1),
                    **({"iq_base_a": mean_brake.q, "injection_a": mean_brake.injection}
                       if mean_brake.ripple_amplitude else {}),
                })
                for boundary, crossing, average, next_q in events:
                    record(directory / "mean-update.csv", {
                        "tick": tick, "end_deg": boundary, "crossing_s": crossing,
                        "estimated_mean_nm": average, "iq_reference_a": next_q,
                    })
            elif envelope is None:
                selected = torque_map.select(angle_deg)
                current_reference, estimate, status = selected or (reference, None, "outside_angle")
            else:
                command = envelope.command(angle_deg, target_nm, state.speed_rad_s,
                                           bus, case["reference_current_limit_a"], resistance)
                forecast = {}
                if mode != "static":
                    horizon = delay * ts + 1 / bw + ts / 2
                    preview_deg = angle_deg + math.degrees(state.speed_rad_s * horizon)
                    error_q = measured_q_start - previous_current_reference
                    anchor = previous_current_reference + error_q * math.exp(-bw * delay * ts)
                    anchor = max(-1., min(1., anchor))
                    forecast = {"present_nm": command["applied_nm"], "preview_deg": preview_deg,
                                "horizon_s": horizon, "anchor_q_a": anchor}
                    if command["iq_a"] is None:
                        raise ValueError(f"no sustainable id=0 current at control tick {tick}")
                    transition = (anchor, 1 / bw) if mode == "preview-slew" else None
                    command = envelope.command(preview_deg, target_nm, state.speed_rad_s, bus,
                                               case["reference_current_limit_a"], resistance,
                                               transition=transition)
                status = command["status"]
                record(directory / "envelope-command.csv", {
                    "tick": tick, "read_deg": angle_deg, "speed_rad_s": state.speed_rad_s,
                    "resistance_ohm": resistance, "min_nm": command["min_nm"],
                    "max_nm": command["max_nm"], "required_v": command["required_v"],
                    "iq_a": command["iq_a"], "applied_nm": command["applied_nm"],
                    "status": status, **forecast,
                })
                if command["iq_a"] is None:
                    raise ValueError(f"no sustainable id=0 current at control tick {tick}")
                current_reference = command["iq_a"]
                estimate = command["applied_nm"]
            record(directory / "torque-reference.csv", {
                "tick": tick, "time_s": tick * ts, "angle_deg": angle_deg,
                "scheduled_iq_a": reference, "iq_reference_a": current_reference,
                "target_torque_nm": target_nm, "mapped_torque_nm": estimate,
                "status": status,
            })
        elif mean_brake is not None:
            mean_brake.reset()
            if impulse is not None:
                impulse.sample(tick, sensed_theta, load, None, current_reference)
        previous_current_reference = current_reference
        we = pairs * state.speed_rad_s
        if log_sensor_angle or mean_brake is not None:
            record(directory / "sensor-angle.csv", {
                "tick": tick, "time_s": tick * ts,
                "true_mechanical_deg": math.degrees(state.theta_rad),
                "read_mechanical_deg": math.degrees(sensed_theta), "read_electrical_rad": theta_e,
                "id_read_a": measured_d, "iq_read_a": measured_q_start,
            })
        if commissioned is None:
            flux_d, flux_q = park(*state.flux_ab_wb, theta_e)
        else:
            flux_d = commissioned["pm_wb"] + commissioned["ld_h"] * measured_d
            flux_q = commissioned["lq_h"] * measured_q_start
        fd, fq = -we * flux_q, we * flux_d
        inputs = (0., current_reference, measured_d, measured_q_start, ts, fd, fq)
        error = 0.
        if native is None:
            output = python_pi(pi, controller, inputs)
        else:
            output, error = native_pi(native, pi, controller, inputs)
        max_pi_error = max(max_pi_error, error)
        controller = output.next_state
        _, _, duties = average_svpwm(
            *inverse_park(output.vd_v, output.vq_v, theta_e), bus)
        true_q_start = (park(*state.current_ab_a, electrical_angle(state.theta_rad))[1]
                        if sensor_bias or bridge else measured_q_start)
        iq_within_period = [true_q_start]

        intervals = switching_intervals(carrier, ts, duties, bus)
        physical = physical_carrier(ts, duties) if physical_carrier is not None else None
        for h, gates, ideal_voltage, blank in gated_intervals(intervals, physical):
            dwell_count += 1
            energized = np.any(ideal_voltage)
            active_dwells += int(energized)
            duration = h / args.field_substeps
            parts = (startup_bus.field_parts(now, duration, args.field_substeps)
                     if startup_bus is not None else (duration for _ in range(args.field_substeps)))
            for piece, dt in enumerate(parts):
                before = state
                voltage = ideal_voltage
                bridge_row = {}
                if startup_bus is not None:
                    step, voltage, poles, bridge_row = startup_bus.switched(
                        before, dt, gates, blank, bridge, advance_with_voltage, resistance, load)
                elif bridge:
                    poles = pole_voltages(gates, blank, before.field.current_abc_a, bus, bridge)
                    voltage = np.asarray(clarke(*poles)[:2])
                if bridge:
                    bridge_row.update({f"blank_{p}": int(b)
                                       for p, b in zip("abc", blank, strict=True)})
                    bridge_row.update({f"pole_{p}_v": v for p, v in zip("abc", poles, strict=True)})
                if startup_bus is None:
                    step = advance_with_voltage(before, dt, voltage, resistance, load)
                state = step.state
                max_flux_error = max(max_flux_error, step.flux_residual_wb)
                max_speed_error = max(max_speed_error, step.speed_residual_rad_s)
                if replay is None and np.any(voltage) and energized:
                    zero = advance_with_voltage(
                        before, dt, np.zeros(2), resistance, load).state
                    replay = switch_no_voltage_replay(before, state, zero, voltage, dt, now + dt)
                    write_json(directory / "voltage-replay.json", replay)
                old_abc = before.field.current_abc_a
                new_abc = state.field.current_abc_a
                # Integrate the square of the linear within-step current interpolation.
                energy += dt * resistance * (old_abc**2 + old_abc * new_abc + new_abc**2) / 3
                ia, ib, ic = map(float, new_abc)
                max_phase_current = max(max_phase_current, abs(ia), abs(ib), abs(ic))
                flux_a, flux_b = state.flux_ab_wb
                flux_abc = state.field.flux_abc_wb
                id_end, iq_end = park(*state.current_ab_a, electrical_angle(state.theta_rad))
                iq_within_period.append(iq_end)
                torque_values.append(state.field.torque_nm)
                record(directory / "switching.csv", {
                    "tick": tick, "dwell": dwell_count, "substep": piece, "start_s": now,
                    "end_s": now + dt, "dwell_s": dt, "gate_a": gates[0], "gate_b": gates[1],
                    "gate_c": gates[2], "v_alpha_v": voltage[0], "v_beta_v": voltage[1],
                    "i_a_a": ia, "i_b_a": ib, "i_c_a": ic, "id_a": id_end, "iq_a": iq_end,
                    "flux_alpha_wb": flux_a, "flux_beta_wb": flux_b,
                    "flux_a_wb": flux_abc[0], "flux_b_wb": flux_abc[1], "flux_c_wb": flux_abc[2],
                    "gap_bx_t": state.field.gap_b_t[0], "gap_by_t": state.field.gap_b_t[1],
                    "torque_nm": state.field.torque_nm, "theta_rad": state.theta_rad,
                    "speed_rad_s": state.speed_rad_s, "resistance_ohm": resistance,
                    "load_nm": load, "flux_residual_wb": step.flux_residual_wb,
                    "speed_residual_rad_s": step.speed_residual_rad_s, **bridge_row,
                })
                field_steps += 1
                now += dt

        if abs(now - (tick + 1) * ts) > 1e-14:
            raise RuntimeError("global field clock diverged from the controller clock")
        measured_q.append(float(iq_within_period[-1]))
        ripple = float(max(iq_within_period) - min(iq_within_period))
        max_ripple = max(max_ripple, ripple)
        record(directory / "control.csv", {
            "tick": tick, "start_s": tick * ts, "end_s": now, "iq_reference_a": current_reference,
            "id_start_a": measured_d, "iq_start_a": measured_q_start, "iq_end_a": measured_q[-1],
            "iq_peak_to_peak_a": ripple, "vd_command_v": output.vd_v,
            "vq_command_v": output.vq_v, "feedforward_d_v": fd, "feedforward_q_v": fq,
            "integral_d_v": controller.integral_d_v, "integral_q_v": controller.integral_q_v,
            **({"bus_read_v": bus} if startup_bus is not None else {}),
            "same_input_pi_error": error, "duty_a": duties[0], "duty_b": duties[1],
            "duty_c": duties[2], "voltage_limited": int(output.voltage_limited),
            "resistance_ohm": resistance,
        })
        if (tick + 1) % thermal_ticks == 0:
            balance = record_thermal_step(directory, thermal, energy, now)
            max_heat_error = max(max_heat_error, abs(balance))
            temp_snapshots.append(thermal.relative_temp_k + thermal.ambient_c)
        print(f"{tick + 1}/{ticks} samples, t={1e3 * now:.3f} ms, "
              f"iq={measured_q[-1]:+.4f} A, {field.attempts} field solves", flush=True)

    if startup_bus is not None:
        tripped = startup_bus.hit is not None and startup_bus.hit + 1 == run_ticks
        return startup_bus.finish(directory, case, table, state, run_ticks, tripped,
                                  thermal.resistance_ohm())

    np.savez_compressed(directory / "thermal-fields.npz", xy_m=thermal.mesh.p.T,
                        triangles=thermal.mesh.t.T, copper=thermal.copper_elements,
                        time_s=np.arange(len(temp_snapshots)) * thermal_ticks * ts,
                        temperature_c=np.asarray(temp_snapshots))
    nominal = sample(state.current_ab_a, state.theta_rad)
    field.save_field(directory / "field-final")
    refined_driver = make_field("solver-refined", refined=True)
    refined = refined_driver.solve(inverse_clarke(*state.current_ab_a), state.theta_rad)
    refined_driver.save_field(directory / "field-final-refined")
    flux_difference = float(np.linalg.norm(nominal.flux_abc_wb - refined.flux_abc_wb)
                            / np.linalg.norm(refined.flux_abc_wb))
    torque_difference = abs(nominal.torque_nm - refined.torque_nm)
    if replay is None:
        raise RuntimeError("no active voltage vector was produced")
    checks = {
        "live_voltage_changes_current": replay["current_difference_a"]
        >= case["voltage_replay_min_current_difference_a"],
        "live_voltage_changes_fe_flux": replay["flux_difference_wb"]
        >= case["voltage_replay_min_flux_difference_wb"],
        "thermal_resistance_used_by_circuit": initial_resistance != resistance,
        "refined_flux": flux_difference <= case["final_mesh_flux_relative_tolerance"],
        "refined_torque": torque_difference <= case["final_mesh_torque_absolute_tolerance_nm"],
    }
    if slotted and "reversal_min_sampled_iq_a" not in case:
        checks["positive_current_response"] = measured_q[-1] >= case["min_final_iq_a"]
        checks["positive_torque_response"] = nominal.torque_nm >= case["min_final_torque_nm"]
    else:
        threshold_i = case["reversal_min_sampled_iq_a"]
        threshold_torque = case["reversal_min_torque_nm"]
        checks["q_current_reverses"] = (max(measured_q) > threshold_i
                                       and measured_q[-1] < -threshold_i)
        checks["torque_reverses"] = (max(torque_values) > threshold_torque
                                    and nominal.torque_nm < -threshold_torque)
    checks = {name: bool(value) for name, value in checks.items()}
    summary = {
        "case": case["case"], "passed": all(checks.values()), "checks": checks,
        "controller_backend": args.controller, "startup": args.startup,
        "feedforward": "field" if commissioned is None else "commissioned",
        "initial_pwm_duties": preload, "max_same_input_pi_error": max_pi_error,
        "pyleecan_femm_cross_check": reference_comparison, "pole_pairs": pairs,
        "native_integral_scale": SLOTTED_DEPTH_M if slotted else 1.,
        "duration_s": now, "control_ticks": ticks, "gate_dwells": dwell_count,
        "pwm_carrier_hz": carrier_cycles / ts,
        "active_gate_dwells": active_dwells, "field_substeps_per_dwell": args.field_substeps,
        "coupled_field_steps": field_steps, "xfemm_solves_nominal": field.attempts,
        "xfemm_solves_refined": refined_driver.attempts, "thermal_steps": ticks // thermal_ticks,
        "nominal_mesh": {"nodes": initial_nodes, "elements": initial_elements},
        "refined_mesh": {"nodes": refined.nodes, "elements": refined.elements},
        "flux_tangent_ab_h": tangent.tolist(), "controller": asdict(pi),
        "max_flux_residual_wb": max_flux_error, "max_speed_residual_rad_s": max_speed_error,
        "max_thermal_balance_j": max_heat_error, "max_phase_current_a": max_phase_current,
        "max_intraperiod_iq_span_a": max_ripple, "min_sampled_iq_a": min(measured_q),
        "max_sampled_iq_a": max(measured_q), "final_iq_a": measured_q[-1],
        "max_torque_nm": max(torque_values), "min_torque_nm": min(torque_values),
        "final_torque_nm": nominal.torque_nm, "final_theta_rad": state.theta_rad,
        "final_speed_rad_s": float(state.speed_rad_s),
        "initial_resistance_ohm": initial_resistance, "last_resistance_used_ohm": resistance,
        "controller_tuning_resistance_ohm": tuning_resistance,
        "final_resistance_ohm": thermal.resistance_ohm(),
        "final_winding_temp_c": thermal.winding_temperatures().tolist(),
        "final_mesh_flux_relative_difference": flux_difference,
        "final_mesh_torque_absolute_difference_nm": torque_difference,
        "voltage_replay": replay, "wall_time_s": time.monotonic() - started,
    }
    if envelope is not None:
        summary["cycle_envelope_sha256"] = hashlib.sha256(envelope_path.read_bytes()).hexdigest()
    if table is not None:
        summary["transient_field"] = ("cycle-field-table" if getattr(args, "periodic_field", False)
                                      else "local-field-table")
        summary["same_table_solver_binary"] = same_binary
        summary["table_queries"] = table.calls
        summary["table_sha256"] = hashlib.sha256(table_path.read_bytes()).hexdigest()
        checks["voltage_changes_table_flux"] = checks.pop("live_voltage_changes_fe_flux")
        summary["final_table_torque_nm"] = state.field.torque_nm
    write_json(directory / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xfemm", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="new audit directory")
    parser.add_argument("--protocol", type=Path,
                        default=Path(__file__).with_name("p7-live-field-loop.json"))
    parser.add_argument("--slotted-bundle", type=Path, help="extracted PYLEECAN native evidence")
    parser.add_argument("--controller", choices=("python", "c-f32"), default="python")
    parser.add_argument("--startup", choices=("zero", "back-emf"), default="zero")
    parser.add_argument("--carrier-cycles", type=int, choices=(1, 2, 3, 4))
    parser.add_argument("--field-substeps", type=int, choices=(1, 2, 4), default=1)
    parser.add_argument("--field-table", type=Path,
                        help="replace only the transient field response with a bounded table")
    parser.add_argument("--cycle-envelope", type=Path,
                        help="allocate the reverse torque request using the full-cycle field map")
    parser.add_argument("--periodic-field", action="store_true",
                        help="use the full-cycle dq table supplied via --field-table")
    args = parser.parse_args()
    if args.periodic_field and not args.field_table:
        parser.error("--periodic-field requires --field-table")
    case = json.loads(args.protocol.read_text(encoding="utf-8"))
    if args.carrier_cycles is not None:
        case["pwm_cycles_per_sample"] = args.carrier_cycles
    args.output.mkdir(parents=True)
    write_json(args.output / "input.json", case)
    sources = [Path(__file__).with_name(name) for name in (
        "p7_live_field_loop.py", "p7_live_coupling.py", "p7_live_xfemm.py", "p7_live_thermal.py",
        "p7_slotless_model.py", "p7_femm_reference.py", "p7_takeover_pwm.py", "p4_native_pi.py",
        "p7_live_slotted.py", "p7_slotted_torque_reference.py",
    )]
    repo = Path(__file__).resolve().parents[1]
    sources += [repo / "src/oeal" / name for name in (
        "current_control.py", "foc.py", "transforms.py",
    )]
    if "bridge" in case:
        sources.append(Path(__file__).with_name("p7_bridge.py"))
    if args.field_table is not None:
        sources.append(Path(__file__).with_name("p7_local_field_table.py"))
    if args.periodic_field:
        sources.append(Path(__file__).with_name("p7_cycle_plant.py"))
    if case.get("cycle_allocator") == "period-mean":
        sources.append(Path(__file__).with_name("p7_mean_brake.py"))
    if args.cycle_envelope:
        sources.append(Path(__file__).with_name("p7_cycle_envelope.py"))
    if args.controller == "c-f32":
        sources += [PI_F32_SOURCE, PI_F32_HEADER]
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                         capture_output=True, text=True, check=False)
    dependencies = ("numpy", "scipy", "motulator", "scikit-fem")
    write_json(args.output / "provenance.json", {
        "oeal_head": git.stdout.strip() or None,
        **({"transient_field": "cycle-field-table" if args.periodic_field else "local-field-table",
            "table_sha256": hashlib.sha256(
            args.field_table.read_bytes()).hexdigest()} if args.field_table else {}),
        **({"cycle_envelope_sha256": hashlib.sha256(args.cycle_envelope.read_bytes()).hexdigest()}
           if args.cycle_envelope else {}),
        "source_sha256": {str(path.resolve().relative_to(repo)): hashlib.sha256(
            path.read_bytes()).hexdigest() for path in sources},
        "xfemm_binary_sha256": hashlib.sha256(args.xfemm.read_bytes()).hexdigest(),
        "xfemm_source_commit_expected": case["xfemm_source_commit"],
        "python": platform.python_version(), "platform": platform.platform(),
        "dependencies": {name: version(name) for name in dependencies},
        "field_substeps": args.field_substeps,
        "controller": args.controller, "startup": args.startup,
        "command_arguments": {
            "xfemm": str(args.xfemm.resolve()), "protocol": str(args.protocol.resolve()),
            "output": str(args.output.resolve()),
            "slotted_bundle": str(args.slotted_bundle.resolve()) if args.slotted_bundle else None,
        },
    })
    try:
        summary = simulate(args, case, args.output)
    except Exception as exc:
        write_json(args.output / "failure.json", {"passed": False, "error": str(exc)})
        raise
    print(f"{'PASS' if summary['passed'] else 'FAIL'} {args.output / 'summary.json'}")
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
