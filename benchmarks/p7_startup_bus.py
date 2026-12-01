"""Source, capacitor and receptive path coupled from the first switching dwell."""

import argparse
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from p7_braking_chopper import BrakingChopper
from p7_bridge import pole_voltages
from p7_dc_link import returned_current
from p7_gate_trip import diode_step
from p7_live_field_loop import record, record_thermal_step, simulate
from p7_local_field_table import sha
from p7_protection_frontend import ProtectionFrontend

from oeal.transforms import clarke, inverse_clarke


class StartupBus:
    def __init__(
        self,
        nominal,
        threshold,
        source_r,
        sink,
        sense,
        limit_ticks,
        tail_us,
        chopper=None,
        capacitance_uf=100,
        frontend=None,
        end_s=None,
        commanded_off_tick=None,
    ):
        if (
            min(nominal, threshold, tail_us) <= 0
            or not np.isfinite([nominal, threshold, tail_us]).all()
        ):
            raise ValueError("positive finite voltage, threshold and interval required")
        if source_r is not None and not (math.isfinite(source_r) and source_r > 0):
            raise ValueError("source resistance must be positive")
        if sink and nominal > 12:
            raise ValueError("initial voltage must not exceed the sink reference")
        self.substeps = round(2000 / tail_us)
        if not self.substeps or abs(self.substeps * tail_us - 2000) > 1e-8:
            raise ValueError("post-trip interval must divide 2000 microseconds")
        self.nominal = self.v = nominal
        self.threshold, self.source_r, self.sink, self.sense = threshold, source_r, sink, sense
        self.limit_ticks, self.tail_us = limit_ticks, tail_us
        if chopper is not None and (sink or source_r is None):
            raise ValueError("use a finite source and disable the 12 V absorber for chopper runs")
        if frontend is not None and chopper is None:
            raise ValueError("a protection frontend requires an active chopper configuration")
        if end_s is not None and (not math.isfinite(end_s) or end_s <= 0 or frontend is None):
            raise ValueError(
                "fixed end time requires a finite positive duration and protection frontend"
            )
        if commanded_off_tick is not None and (
            type(commanded_off_tick) is not int
            or not 0 < commanded_off_tick < limit_ticks
            or end_s is None
        ):
            raise ValueError("a commanded gate-off needs a control tick before the fixed end")
        self.commanded_off_tick = commanded_off_tick
        self.end_s = end_s
        self.frontend = frontend
        self.chopper = chopper
        if not math.isfinite(capacitance_uf) or capacitance_uf <= 0:
            raise ValueError("capacitance must be positive and finite")
        self.capacitance_uf = capacitance_uf
        self.cap = capacitance_uf / 1e6
        self.hit = None
        self.j_source = self.j_source_r = self.j_inv = self.j_sink = self.j_sink_r = 0.0

    def field_parts(self, start, duration, count):
        for i in range(count):
            if self.frontend is None:
                yield duration
            else:
                yield from self.frontend.pieces(start + i * duration, duration, self.chopper)

    def tail_parts(self, off):
        dt = self.tail_us * 1e-6
        steps = self.substeps if self.end_s is None else round((self.end_s - off) / dt)
        if steps < 0 or (self.end_s is not None and abs(off + steps * dt - self.end_s) > 1e-12):
            raise ValueError("post-trip steps must match the requested observation clock")
        for k in range(steps):
            now = off + k * dt
            for piece in self.field_parts(now, dt, 1):
                yield now, piece
                now += piece

    def detect(self, tick, sensed_ab):
        if self.chopper is not None and self.frontend is None:
            self.chopper.sample(tick, self.v)
        if self.hit is None and max(abs(v) for v in inverse_clarke(*sensed_ab)) >= self.threshold:
            self.hit = tick
        return tick == self.commanded_off_tick or (self.hit is not None and tick == self.hit + 1)

    def sampled_voltage(self):
        return self.v if self.sense else self.nominal

    def midpoint(self, dt, bridge_a):
        if self.source_r is None:
            return self.nominal
        k = dt / (2 * self.cap)
        stored_v = self.v
        if self.frontend is not None:
            k += self.frontend.esr
            stored_v = self.frontend.cap_v
        free = stored_v - k * bridge_a
        if self.chopper is not None and self.chopper.active:
            conductance = 1 / self.chopper.ohm
            unloaded = free / (1 + k * conductance)
            if unloaded >= self.nominal:
                return unloaded
            return (free + k * self.nominal / self.source_r) / (
                1 + k * (conductance + 1 / self.source_r)
            )
        if free < self.nominal:
            return self.nominal + (free - self.nominal) / (1 + k / self.source_r)
        if self.sink and free > 12:
            return 12 + (free - 12) / (1 + k / 2)
        return free

    def commit(self, dt, bridge_a):
        mid = self.midpoint(dt, bridge_a)
        source = bridge_a if self.source_r is None else max(0, (self.nominal - mid) / self.source_r)
        sink = max(0, (mid - 12) / 2) if self.sink and self.source_r is not None else 0
        resistor = mid / self.chopper.ohm if self.chopper and self.chopper.active else 0
        parasitic = {}
        if self.frontend is None:
            self.v = 2 * mid - self.v
            stored_v = self.v
        else:
            parasitic = self.frontend.advance(dt, source - bridge_a - sink - resistor, self.cap)
            self.v = self.frontend.terminal
            stored_v = self.frontend.cap_v
        if not self.v > 0:
            raise ValueError("invalid DC bus voltage; refine the dwell or check source capacity")
        self.j_source += dt * self.nominal * source
        self.j_source_r += dt * (self.source_r or 0) * source**2
        self.j_inv += dt * mid * bridge_a
        self.j_sink += dt * 12 * sink
        self.j_sink_r += dt * 2 * sink**2
        stored = self.cap * (stored_v**2 - self.nominal**2) / 2 if self.source_r is not None else 0
        discharge = {}
        discharge_j = 0
        if self.chopper is not None:
            amps = resistor
            self.chopper.energy_j += dt * mid * amps
            discharge_j = self.chopper.energy_j
            discharge = dict(
                chopper_on=int(self.chopper.active), discharge_a=amps, discharge_j=discharge_j
            )
        return dict(
            **discharge,
            **parasitic,
            bus_v=self.v,
            mid_bus_v=mid,
            bridge_a=bridge_a,
            source_a=source,
            sink_a=sink,
            source_j=self.j_source,
            source_r_j=self.j_source_r,
            bridge_j=self.j_inv,
            sink_j=self.j_sink,
            sink_r_j=self.j_sink_r,
            capacitor_j=stored,
            balance_j=self.j_source
            - self.j_source_r
            - self.j_inv
            - self.j_sink
            - self.j_sink_r
            - stored
            - discharge_j
            - parasitic.get("esr_j", 0),
        )

    def switched(self, before, dt, gates, blank, bridge, advance_with_voltage, resistance, load):
        old = before.field.current_abc_a
        high = np.where(blank, np.where(old == 0, gates, old < 0), gates)

        def bridge_current(ab):
            return float(high @ ((old + inverse_clarke(*ab)) / 2))

        def poles_at(ab):
            return pole_voltages(gates, blank, old, self.midpoint(dt, bridge_current(ab)), bridge)

        def applied(ab):
            return np.array(clarke(*poles_at(ab))[:2])

        initial = applied(before.current_ab_a)
        step = advance_with_voltage(
            before, dt, initial, resistance, load, applied if self.source_r is not None else None
        )
        ab = step.state.current_ab_a
        poles = poles_at(ab)
        link_row = self.commit(dt, bridge_current(ab))
        return step, np.array(clarke(*poles)[:2]), poles, link_row

    def finish(
        self, directory, case, table, state, tick, tripped, resistance, *, thermal=None, energy=None
    ):
        off = tick * case["sample_period_s"]
        mode = (0, 0, 0)
        commanded_study = self.commanded_off_tick is not None
        if commanded_study and (thermal is None or energy is None or not tripped):
            raise ValueError("commanded gate-off requires the active winding thermal state")
        if tripped:
            for now, dt in self.tail_parts(off):
                load = next(
                    v
                    for t, v in reversed(case["load_schedule"])
                    if t * case["sample_period_s"] <= now + 1e-12
                )
                if any(
                    now + 1e-12 < t * case["sample_period_s"] < now + dt - 1e-12
                    for t, _ in case["load_schedule"]
                ):
                    raise ValueError("align post-cutoff steps with load changes")
                if self.chopper is not None and self.frontend is None:
                    sample = round(now / case["sample_period_s"])
                    if abs(now - sample * case["sample_period_s"]) < 1e-12:
                        self.chopper.sample(sample, self.v)
                old_i = returned_current(state.field.current_abc_a)
                mid = self.v
                for _ in range(40):
                    nxt, next_mode, poles = diode_step(
                        state, dt, table, case | {"dc_bus_v": mid}, resistance, load, mode
                    )
                    amps = -(old_i + returned_current(nxt.field.current_abc_a)) / 2
                    new_mid = self.midpoint(dt, amps)
                    if abs(new_mid - mid) < 1e-10:
                        break
                    mid = new_mid
                else:
                    raise ValueError("post-trip link did not converge")
                if commanded_study:
                    old_abc = state.field.current_abc_a
                    new_abc = nxt.field.current_abc_a
                    energy += dt * resistance * (old_abc**2 + old_abc * new_abc + new_abc**2) / 3
                state, mode = nxt, next_mode
                record(
                    directory / "freewheel.csv",
                    dict(
                        end_s=now + dt,
                        dwell_s=dt,
                        **{
                            f"i_{p}_a": a
                            for p, a in zip("abc", state.field.current_abc_a, strict=True)
                        },
                        **{f"pole_{p}_v": v for p, v in zip("abc", poles, strict=True)},
                        **(
                            dict(theta_rad=state.theta_rad, load_nm=load, resistance_ohm=resistance)
                            if self.end_s is not None
                            else {}
                        ),
                        **(
                            {f"diode_{p}": int(m) for p, m in zip("abc", mode, strict=True)}
                            if commanded_study
                            else {}
                        ),
                        torque_nm=state.field.torque_nm,
                        speed_rad_s=state.speed_rad_s,
                        **self.commit(dt, amps),
                    ),
                )
                if commanded_study:
                    end = now + dt
                    window = round(end / thermal.interval_s)
                    if abs(end - window * thermal.interval_s) <= 1e-12:
                        record_thermal_step(directory, thermal, energy, end)
                        resistance = thermal.resistance_ohm()
        return dict(
            **(
                dict(
                    commanded_off_tick=self.commanded_off_tick,
                    gate_off_reason="overcurrent"
                    if self.hit is not None and tick == self.hit + 1
                    else "commanded",
                    pending_phase_copper_j=energy.tolist(),
                )
                if commanded_study
                else {}
            ),
            **({"chopper": self.chopper.config()} if self.chopper else {}),
            **({"frontend": self.frontend.config()} if self.frontend is not None else {}),
            **({"end_s": self.end_s} if self.end_s is not None else {}),
            schema="oeal.startup-bus.v1",
            source_v=self.nominal,
            capacitance_uf=self.capacitance_uf if self.source_r else None,
            source_ohm=self.source_r,
            sink=self.sink,
            sampled=self.sense,
            threshold_a=self.threshold,
            detect_tick=self.hit,
            off_tick=tick if tripped else None,
            tail_us=self.tail_us,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("protocol", "model", "solver", "output"):
        p.add_argument(key, type=Path)
    p.add_argument("--source-ohm", type=float)
    p.add_argument("--no-sink", action="store_true")
    p.add_argument("--fixed-reading", action="store_true")
    p.add_argument("--threshold", type=float, default=0.95)
    p.add_argument("--substeps", type=int, choices=(1, 2, 4), default=1)
    p.add_argument("--chopper-ohm", type=float)
    p.add_argument("--on-v", type=float, default=14)
    p.add_argument("--off-v", type=float, default=13)
    p.add_argument("--delay-ticks", type=int, default=0)
    p.add_argument("--capacitance-uf", type=float, default=100)
    p.add_argument("--ovp-offset-v", type=float, default=0)
    p.add_argument("--ovp-phase-us", type=float)
    p.add_argument("--ovp-filter-us", type=float)
    p.add_argument("--cap-esr-ohm", type=float)
    p.add_argument("--end-ms", type=float, help="common absolute stop time on the control grid")
    p.add_argument(
        "--ripple-amplitude-a", type=float, help="override periodic q-axis compensation amplitude"
    )
    p.add_argument(
        "--impulse-load-scale", type=float, help="estimated load / scheduled physical load"
    )
    p.add_argument("--impulse-gain", type=float, help="shaft impulse error to q current, A/(N m s)")
    p.add_argument("--observer-bias", type=Path, help="frozen sector bias calibration JSON")
    p.add_argument("--brake-ramp-ms", type=float, help="duration from zero to full braking current")
    p.add_argument(
        "--mean-feedback-gain",
        type=float,
        help="fraction of period-mean error corrected per update, from 0 to 1",
    )
    p.add_argument("--initial-angle-deg", type=float, help="initial mechanical angle in degrees")
    p.add_argument("--load-nm", type=float, help="opposing load after the scheduled load step")
    p.add_argument(
        "--impulse-enable-ms",
        type=float,
        help="trim delay from the braking request in milliseconds",
    )
    p.add_argument(
        "--impulse-limit-a", type=float, help="absolute limit for the added q-axis current in A"
    )
    p.add_argument(
        "--gate-off-ms",
        type=float,
        help="disable PWM on this absolute control-grid edge, then observe diode coast",
    )
    a = p.parse_args()
    if a.ovp_offset_v and a.chopper_ohm is None:
        p.error("--ovp-offset-v requires --chopper-ohm")
    if a.capacitance_uf != 100 and a.source_ohm is None:
        p.error("--capacitance-uf requires a finite source")
    case = json.loads(a.protocol.read_text())
    if not case.get("bridge") or case.get("cycle_allocator") != "period-mean":
        p.error("use the nonideal SPMSM period-mean protocol")
    if a.ripple_amplitude_a is not None:
        if (
            not math.isfinite(a.ripple_amplitude_a)
            or not 0 <= a.ripple_amplitude_a <= case["reference_current_limit_a"]
        ):
            p.error("ripple amplitude must be finite and within the protocol current limit")
        case["ripple_amplitude_a"] = a.ripple_amplitude_a
    if a.brake_ramp_ms is not None:
        if not math.isfinite(a.brake_ramp_ms) or a.brake_ramp_ms < 0:
            p.error("brake ramp must be finite and nonnegative")
        case["brake_ramp_ms"] = a.brake_ramp_ms
    if a.mean_feedback_gain is not None:
        if not math.isfinite(a.mean_feedback_gain) or not 0 <= a.mean_feedback_gain <= 1:
            p.error("mean feedback gain must be finite and in [0, 1]")
        case["mean_feedback_gain"] = a.mean_feedback_gain
    if a.initial_angle_deg is not None:
        if not math.isfinite(a.initial_angle_deg):
            p.error("initial angle must be finite")
        case["initial_theta_mechanical_rad"] = math.radians(a.initial_angle_deg)
    if a.load_nm is not None:
        if not math.isfinite(a.load_nm) or a.load_nm < 0 or len(case["load_schedule"]) != 2:
            p.error("load override requires a nonnegative load and a two-stage schedule")
        case["load_schedule"][1][1] = a.load_nm
    if a.impulse_gain is not None:
        if not math.isfinite(a.impulse_gain) or a.impulse_gain < 0:
            p.error("impulse gain must be finite and nonnegative")
        case["impulse_gain_a_per_nms"] = a.impulse_gain
    if a.impulse_limit_a is not None:
        if (
            not math.isfinite(a.impulse_limit_a)
            or not 0 <= a.impulse_limit_a <= case["reference_current_limit_a"]
        ):
            p.error("impulse trim limit must be finite and within the reference current limit")
        case["impulse_trim_limit_a"] = a.impulse_limit_a
    if a.impulse_enable_ms is not None:
        if (
            not math.isfinite(a.impulse_enable_ms)
            or a.impulse_enable_ms < 0
            or not case.get("impulse_gain_a_per_nms")
        ):
            p.error("impulse enable delay requires active feedback and a finite nonnegative time")
        case["impulse_enable_ms"] = a.impulse_enable_ms
    if a.impulse_load_scale is not None:
        if (
            not math.isfinite(a.impulse_load_scale)
            or a.impulse_load_scale < 0
            or not case.get("impulse_gain_a_per_nms")
        ):
            p.error("estimated load scale must be finite and nonnegative with impulse feedback")
        case["impulse_load_scale"] = a.impulse_load_scale
    if a.observer_bias is not None:
        case["mean_bias"] = json.loads(a.observer_bias.read_bytes())
    if "mean_bias" in case:
        from p7_observer_bias import validate_calibration

        validate_calibration(
            case["mean_bias"], a.model / "cycle-plant.json", a.model / "cycle-envelope.json"
        )
    args = SimpleNamespace(
        slotted_bundle=a.model,
        xfemm=a.solver,
        field_table=a.model / "cycle-plant.json",
        cycle_envelope=a.model / "cycle-envelope.json",
        periodic_field=True,
        startup="back-emf",
        controller="c-f32",
        field_substeps=a.substeps,
    )
    ticks = 80
    if a.end_ms is not None:
        if not math.isfinite(a.end_ms):
            p.error("--end-ms must be finite")
        duration = a.end_ms / 1000
        ticks = round(duration / case["sample_period_s"])
        if (
            not 0 < ticks <= case["control_ticks"]
            or abs(ticks * case["sample_period_s"] - duration) > 1e-12
        ):
            p.error("--end-ms must be a positive control grid time within the protocol")
    gate_tick = case.get("commanded_off_tick")
    if a.gate_off_ms is not None:
        if a.end_ms is None or not math.isfinite(a.gate_off_ms):
            p.error("--gate-off-ms requires a finite time and --end-ms")
        stamp = a.gate_off_ms / 1000
        gate_tick = round(stamp / case["sample_period_s"])
        if not 0 < gate_tick < ticks or abs(stamp - gate_tick * case["sample_period_s"]) > 1e-12:
            p.error("--gate-off-ms must be a positive control-grid edge before --end-ms")
        case["commanded_off_tick"] = gate_tick
    study = StartupBus(
        case["dc_bus_v"],
        a.threshold,
        a.source_ohm,
        not a.no_sink and a.source_ohm is not None,
        not a.fixed_reading,
        ticks,
        5 / a.substeps,
        BrakingChopper(a.on_v, a.off_v, a.chopper_ohm, a.delay_ticks, a.ovp_offset_v)
        if a.chopper_ohm is not None
        else None,
        capacitance_uf=a.capacitance_uf,
        commanded_off_tick=gate_tick,
        end_s=a.end_ms / 1000 if a.end_ms is not None else None,
        frontend=ProtectionFrontend(
            case["dc_bus_v"],
            case["sample_period_s"],
            a.ovp_phase_us or 0,
            a.ovp_filter_us or 0,
            a.cap_esr_ohm or 0,
        )
        if any(v is not None for v in (a.ovp_phase_us, a.ovp_filter_us, a.cap_esr_ohm))
        else None,
    )
    a.output.mkdir(parents=True, exist_ok=False)
    active_protocol = a.protocol
    if any(
        v is not None
        for v in (
            a.ripple_amplitude_a,
            a.brake_ramp_ms,
            a.initial_angle_deg,
            a.load_nm,
            a.mean_feedback_gain,
            a.observer_bias,
            a.impulse_gain,
            a.impulse_limit_a,
            a.impulse_load_scale,
            a.impulse_enable_ms,
            a.gate_off_ms,
        )
    ):
        active_protocol = a.output / "effective-protocol.json"
        active_protocol.write_text(json.dumps(case, indent=2, allow_nan=False) + "\n")
    report = simulate(args, case, a.output, startup_bus=study)
    report.update(
        **({"base_protocol_sha256": sha(a.protocol)} if active_protocol != a.protocol else {}),
        protocol_sha256=sha(active_protocol),
        table_sha256=sha(args.field_table),
        envelope_sha256=sha(args.cycle_envelope),
        solver_sha256=sha(a.solver),
        field_substeps=a.substeps,
    )
    (a.output / "startup.json").write_text(json.dumps(report, allow_nan=False, indent=2) + "\n")
    if study.frontend is None:
        from p7_startup_review import review
    else:
        from p7_frontend_review import review

    audited = review(a.output, case, report)
    (a.output / "review.json").write_text(json.dumps(audited, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
