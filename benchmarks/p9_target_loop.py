"""Run the V/Hz observer and the native encoder PI on the same SPMSM FE plant."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from p4_native_pi import PI_F32_SOURCE, NativePI32, f32
from p7_cycle_plant import CyclePlant
from p7_live_coupling import MotorState, advance
from p9_target_controller import candidate

from oeal.foc import average_svpwm
from oeal.transforms import clarke, inverse_park, park

TABLE_SHA = "12d7ca8b0b27bba017a6e02e4bb0bad0ffe0c7d48253f1d727b2ba8958af43b6"
CASES = (("nominal", 0.0, 0.042, 1), ("holdout", 2.35, 0.061, 1), ("mirror", -2.35, -0.061, -1))
CONTROLLERS = ("native_foc", "observer_vhz", "observer_vhz_target_gain")
TS, END, RAMP, LOAD_TIME = 50e-6, 0.030, 0.015, 0.0075
P, R, LD, LQ, PM, BUS = 4, 0.34716, 0.00135, 0.00135, 0.06548, 10.8
J, B, IREF, TRIP = 0.002, 1e-5, 0.88, 0.95
BW, SPEED_BW = 4500.0, 40.0
MODEL_ZERO = -2.0501567061060593e-06
OBSERVER = (
    "theta_s_elec_rad",
    "psi_est_wb",
    "tau_est_nm",
    "w_s_elec_rad_s",
    "observer_u_alpha_v",
    "observer_u_beta_v",
    "delta_est_rad",
    "psi_ref_wb",
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def speed_command(t, direction):
    return direction * 2 * min(t / RAMP, 1.0)


def rotor_axes(table, theta):
    return table.zero + P * theta


def current_tangent(table, state):
    # P7 flux_tangent uses a 0.2 A perturbation on each stationary axis.
    cols = []
    for axis in np.eye(2):
        d = 0.2 * axis
        linkage = clarke(*table.sample(d, state.theta_rad).flux_abc_wb)[:2]
        cols.append((np.asarray(linkage) - state.flux_ab_wb) / 0.2)
    return np.column_stack(cols)


class NativeFOC:
    """Existing float32 native current controller plus a bounded, encoder-fed speed PI."""

    def __init__(self, core, tuned_ld, tuned_lq):
        self.core = core
        self.inner = f32(
            [BW * tuned_ld, BW * R, BW * tuned_lq, BW * R, BUS / math.sqrt(3), IREF, BW]
        )
        self.current_state = [0.0, 0.0]
        self.speed_integral = 0.0
        self.diagnostics = {}
        self.config = dict(
            inner="oeal_pi_step_f32",
            current_kp_d_v_per_a=self.inner[0],
            current_ki_d_v_per_as=self.inner[1],
            current_kp_q_v_per_a=self.inner[2],
            current_ki_q_v_per_as=self.inner[3],
            speed_kp_nm_s_rad=2 * J * SPEED_BW,
            speed_ki_nm_rad=J * SPEED_BW**2,
            iq_reference_limit_a=IREF,
            speed_integrator="conditional",
            encoder_ideal=True,
        )

    def step(self, state, frame, ref):
        speed_error = ref - state.speed_rad_s
        gain = 1.5 * P * PM
        cap_nm = IREF * gain
        speed_increment = TS * J * SPEED_BW**2 * speed_error
        trial = self.speed_integral + speed_increment
        torque = 2 * J * SPEED_BW * speed_error + trial
        if abs(torque) <= cap_nm or torque * speed_increment <= 0:
            self.speed_integral = trial
        q_ref = max(-cap_nm, min(cap_nm, torque)) / gain
        d, q = park(*state.current_ab_a, frame)
        we = P * state.speed_rad_s
        inputs = f32([0.0, q_ref, d, q, TS, -we * LQ * q, we * (PM + LD * d)])
        status, result = self.core.step(self.inner, self.current_state, inputs)
        if status:
            raise RuntimeError(f"native current PI returned {status}")
        self.current_state = result[-2:]
        self.diagnostics = dict(iq_reference_a=q_ref)
        return average_svpwm(*inverse_park(result[0], result[1], frame), BUS)[2]


class DomainTrial(Exception):
    def __init__(self, d, q):
        self.d, self.q = d, q


class DomainStop(Exception):
    def __init__(self, detail):
        self.detail = detail


def field_step(table, state, t, dt, voltage, load, tangent, *, resistance=R, locked_rotor=False):
    if locked_rotor and state.speed_rad_s != 0:
        raise ValueError("the locked-rotor fixture requires zero shaft speed")

    def bounded(ab, theta):
        d, q = park(*ab, rotor_axes(table, theta))
        if abs(d) > 0.6 + 1e-12 or abs(q) > 1.5 + 1e-12:
            raise DomainTrial(d, q)
        return table.sample(ab, theta)

    try:
        solved = advance(
            state,
            dt,
            voltage,
            resistance,
            load,
            math.inf if locked_rotor else J,
            B,
            tangent,
            bounded,
            flux_tolerance=2e-10,
            speed_tolerance=3e-7,
            pole_pairs=P,
        )
        return solved.state, solved.flux_residual_wb, solved.speed_residual_rad_s
    except DomainTrial as err:
        # A Newton trial outside the map need not imply a physical crossing. Retry from the
        # last valid field state with shorter steps. Never evaluate a field outside its grid.
        if dt <= TS / 128 + 1e-14:
            d0, q0 = park(*state.current_ab_a, rotor_axes(table, state.theta_rad))
            raise DomainStop(
                dict(
                    last_in_domain_ms=t * 1000,
                    attempted_ms=(t + dt) * 1000,
                    last_id_a=d0,
                    last_iq_a=q0,
                    trial_id_a=err.d,
                    trial_iq_a=err.q,
                    trial_type="nonlinear_solver_trial",
                    last_theta_rad=state.theta_rad,
                    last_speed_rad_s=state.speed_rad_s,
                )
            ) from err
    first, f1, w1 = field_step(
        table,
        state,
        t,
        dt / 2,
        voltage,
        load,
        tangent,
        resistance=resistance,
        locked_rotor=locked_rotor,
    )
    second, f2, w2 = field_step(
        table,
        first,
        t + dt / 2,
        dt / 2,
        voltage,
        load,
        tangent,
        resistance=resistance,
        locked_rotor=locked_rotor,
    )
    return second, max(f1, f2), max(w1, w2)


def sample(state, table, tick, direction, load, requested, applied, v_ab, diag, f_res, w_res):
    t = tick * TS
    d, q = park(*state.current_ab_a, rotor_axes(table, state.theta_rad))
    row = dict(
        tick=tick,
        t_s=t,
        speed_ref_rad_s=speed_command(t, direction),
        speed_rad_s=state.speed_rad_s,
        theta_rad=state.theta_rad,
        id_a=d,
        iq_a=q,
        torque_nm=state.field.torque_nm,
        load_nm=load,
        flux_alpha_wb=state.flux_ab_wb[0],
        flux_beta_wb=state.flux_ab_wb[1],
        v_alpha_v=v_ab[0],
        v_beta_v=v_ab[1],
        flux_residual_wb=f_res,
        speed_residual_rad_s=w_res,
    )
    for k, phase in enumerate("abc"):
        row["i_" + phase + "_a"] = state.field.current_abc_a[k]
        row["requested_duty_" + phase] = requested[k]
        row["applied_duty_" + phase] = applied[k]
    for key in (*OBSERVER, "iq_reference_a"):
        row[key] = diag.get(key, "")
    return row


def metrics(rows):
    # Uniformly spaced logged endpoints, excluding the common initialization row.
    endpoints = rows[1:]
    if not endpoints:
        return dict(
            speed_rmse_rad_s=None,
            peak_phase_a=None,
            peak_torque_nm=None,
            end_speed_rad_s=rows[0]["speed_rad_s"],
        )
    errors = [r["speed_rad_s"] - r["speed_ref_rad_s"] for r in endpoints]
    return dict(
        speed_rmse_rad_s=math.sqrt(math.fsum(e * e for e in errors) / len(errors)),
        peak_phase_a=max(abs(r["i_" + p + "_a"]) for r in endpoints for p in "abc"),
        peak_torque_nm=max(abs(r["torque_nm"]) for r in endpoints),
        end_speed_rad_s=endpoints[-1]["speed_rad_s"],
    )


def trial(
    table,
    upstream,
    core,
    tuned,
    key,
    angle,
    load_torque,
    sign,
    controller,
    substeps,
    output,
    *,
    controller_instance=None,
    diagnostic_fields=(),
    advance_interval=None,
    sampled_bus=None,
    interval_observations=None,
    reference_profile=None,
    encoder_feedback=False,
    encoder_adapter=None,
    horizon_s=END,
    initial_speed_rad_s=0.0,
):
    if not math.isfinite(initial_speed_rad_s):
        raise ValueError("finite initial mechanical speed required")
    ab = np.zeros(2)
    theta = math.radians(angle)
    state = MotorState(ab, theta, initial_speed_rad_s, table.sample(ab, theta))
    tangent = current_tangent(table, state)
    if controller_instance is not None:
        ctrl = controller_instance
    elif controller == "native_foc":
        ctrl = NativeFOC(core, *tuned)
    else:
        ctrl = candidate(
            upstream,
            ts_s=TS,
            resistance_ohm=R,
            ld_h=LD,
            lq_h=LQ,
            pm_wb=PM,
            pole_pairs=P,
            current_limit_a=IREF,
            gain_policy="paper" if controller == "observer_vhz" else "target_formula",
        )
    neutral = (0.5, 0.5, 0.5)
    pending = neutral
    rows = [sample(state, table, 0, sign, 0.0, neutral, neutral, (0.0, 0.0), {}, 0.0, 0.0)]
    rows[0].update(dict.fromkeys(diagnostic_fields, ""))
    if reference_profile is not None:
        rows[0]["speed_ref_rad_s"] = reference_profile(0.0)[0]
    if interval_observations is not None:
        rows[0].update(interval_observations())
    if sampled_bus is not None and (controller == "native_foc" or advance_interval is None):
        raise ValueError(
            "dynamic bus sampler requires a sensorless controller and a bridge interval"
        )
    ticks = round(horizon_s / TS)
    if ticks <= 0 or not math.isclose(horizon_s, ticks * TS, rel_tol=0, abs_tol=1e-12):
        raise ValueError(
            "target horizon must contain a positive integer number of controller ticks"
        )
    event, status = None, "completed"
    for tick in range(ticks):
        t = tick * TS
        load = load_torque if tick >= round(LOAD_TIME / TS) else 0.0
        reference = speed_command(t, sign)
        if reference_profile is not None:
            reference, load = reference_profile(t)
        encoder = {}
        if encoder_feedback:
            position, speed = (
                encoder_adapter(state.theta_rad)
                if encoder_adapter is not None
                else (state.theta_rad, state.speed_rad_s)
            )
            encoder = dict(encoder_position_rad=position, encoder_speed_rad_s=speed)
        if controller == "native_foc":
            duty = ctrl.step(state, rotor_axes(table, state.theta_rad), reference)
        else:
            measured_bus = BUS if sampled_bus is None else sampled_bus()
            duty = ctrl.step(
                i_abc_a=tuple(state.field.current_abc_a),
                dc_bus_v=measured_bus,
                speed_ref_rad_s=reference,
                **encoder,
            )
        if len(duty) != 3 or not all(math.isfinite(v) and 0 <= v <= 1 for v in duty):
            raise ValueError("invalid inverter request")
        applied, pending = pending, tuple(duty)
        v_ab = np.asarray(clarke(*(float(x) * BUS for x in applied))[:2])
        f_max = w_max = 0.0
        try:
            if advance_interval is None:
                for i in range(substeps):
                    state, fr, wr = field_step(
                        table, state, t + i * TS / substeps, TS / substeps, v_ab, load, tangent
                    )
                    f_max, w_max = max(f_max, fr), max(w_max, wr)
            else:
                state, f_max, w_max, v_ab = advance_interval(
                    table, state, t, applied, load, tangent, substeps
                )
        except DomainStop as stop:
            event, status = stop.detail, "field_domain_stop"
            event.update(command_tick=tick, requested_duty=list(duty), applied_duty=list(applied))
            if diagnostic_fields:
                event["controller_diagnostics"] = {
                    k: ctrl.diagnostics[k] for k in diagnostic_fields
                }
            break
        rows.append(
            sample(
                state,
                table,
                tick + 1,
                sign,
                load,
                duty,
                applied,
                v_ab,
                ctrl.diagnostics,
                f_max,
                w_max,
            )
        )
        rows[-1].update({k: ctrl.diagnostics[k] for k in diagnostic_fields})
        if reference_profile is not None:
            rows[-1]["speed_ref_rad_s"] = reference_profile((tick + 1) * TS)[0]
        if interval_observations is not None:
            rows[-1].update(interval_observations())
        currents = state.field.current_abc_a
        if max(abs(currents)) >= TRIP:
            status = "sampled_overcurrent"
            event = dict(
                threshold_a=TRIP,
                phase_current_abc_a=currents.tolist(),
                last_safe_ms=t * 1000,
                detected_ms=(t + TS) * 1000,
            )
            break
    path = output / key / (controller + ".tsv")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter="\t")
        w.writeheader()
        w.writerows(rows)
    stop_ms = rows[-1]["t_s"] * 1000
    record = dict(
        status=status,
        stop_ms=stop_ms,
        completed_steps=len(rows) - 1,
        metrics=metrics(rows),
        event=event,
        controller_config=ctrl.config,
        trace_path=path.relative_to(output).as_posix(),
        trace_sha256=sha(path),
    )
    return rows, record


def prepare(table_path, output):
    if sha(table_path) != TABLE_SHA:
        raise ValueError("requires the exact 819-point native SPMSM_001 field table")
    output.mkdir(exist_ok=True, parents=True)
    table = CyclePlant(table_path, MODEL_ZERO)
    state = MotorState(np.zeros(2), 0.0, 0.0, table.sample(np.zeros(2), 0.0))
    rot = np.array([park(*ab, table.zero) for ab in np.eye(2)]).T
    tuned = np.diag(rot @ current_tangent(table, state) @ rot.T)
    core = NativePI32(output / "liboeal_pi_f32.so")
    return table, core, tuned


def run(table_path, upstream, output, substeps=1):
    if substeps not in (1, 2, 4):
        raise ValueError("supported integration subdivisions are 1, 2 or 4")
    table, core, tuned = prepare(table_path, output)
    cases = []
    for key, angle, load, sign in CASES:
        runs = {}
        traces = {}
        for controller in CONTROLLERS:
            traces[controller], runs[controller] = trial(
                table, upstream, core, tuned, key, angle, load, sign, controller, substeps, output
            )
        common = min(r["completed_steps"] for r in runs.values())
        for name, r in runs.items():
            r["common_metrics"] = metrics(traces[name][: common + 1])
        cases.append(
            dict(
                key=key,
                angle_deg=angle,
                load_nm=load,
                direction=sign,
                common_steps=common,
                common_ms=common * TS * 1000,
                controllers=runs,
            )
        )
    report = dict(
        schema="oeal.p9.target-loop.v1",
        cases=cases,
        cycle_table_sha256=TABLE_SHA,
        source_doi="10.1109/ECCE50734.2022.9947858",
        native_current_kernel_sha256=sha(PI_F32_SOURCE),
        thermal_model="Fixed phase resistance at 65 degC; no dynamic thermal integration",
        inverter_model="Averaged three-phase upper-leg duties, ideal stiff DC source",
        field_model="Periodic native FE torque and flux versus mechanical angle, id and iq",
        start_condition="Rest, zero currents, unrestrained rotor, no alignment stage",
        metrics_convention="Equal-weight endpoints excluding t=0; include the triggering sample",
        trace_clock="End state; voltage, load and start-sampled diagnostics of the previous period",
        horizon_ms=END * 1000,
        sample_s=TS,
        integration_substeps=substeps,
        domain_id_a=[-0.6, 0.6],
        domain_iq_a=[-1.5, 1.5],
        phase_trip_a=TRIP,
        current_reference_limit_a=IREF,
        stiff_dc_bus_v=BUS,
        mechanical_inertia_kg_m2=J,
        viscous_nm_s_rad=B,
        pole_pairs=P,
        fixed_resistance_ohm=R,
        controller_ld_h=LD,
        controller_lq_h=LQ,
        controller_pm_wb=PM,
        native_tuning_ld_h=tuned[0],
        native_tuning_lq_h=tuned[1],
        native_current_bw_rad_s=BW,
        speed_governor_bw_rad_s=SPEED_BW,
        assumed_controller_angle_rad=0.0,
        geometry_zero_rad=table.zero,
        load_step_ms=LOAD_TIME * 1000,
        ramp_end_ms=RAMP * 1000,
        speed_target_rad_s=2.0,
        actuation_delay_ticks=1,
        domain_retry_min_us=TS / 128 * 1e6,
    )
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("table", "upstream", "output"):
        cli.add_argument("--" + arg, type=Path, required=True)
    cli.add_argument("--substeps", type=int, default=1, choices=(1, 2, 4))
    args = cli.parse_args()
    run(args.table, args.upstream, args.output, args.substeps)
