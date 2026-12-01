"""Causal, two-tick current limiting and fixed-frame alignment for the P9 target."""

import math

from p9_target_controller import candidate

LIMIT_A = 0.9 * 0.6  # SPMSM_001's smaller characterized current-axis half-range.
ALIGN_A, ALIGN_RISE_S, ALIGN_HOLD_END_S, ALIGN_END_S = 0.25, 0.002, 0.004, 0.006
ALIGN_RESPONSE_S = 0.001


def handover_weight(t):
    x = min(1.0, max(0.0, (t - ALIGN_HOLD_END_S) / (ALIGN_END_S - ALIGN_HOLD_END_S)))
    return x * x * (3.0 - 2.0 * x)


class StartupPolicy:
    """Wrap upstream PWM so its observer receives the realized final issued command."""

    def __init__(self, vhz, resistance, inductance, ts, limit, startup, guard_enabled):
        self.vhz = vhz
        self.upstream_pwm = vhz.control.pwm
        vhz.control.pwm = self
        self.ts = ts
        self.a = math.exp(-resistance * ts / inductance)
        self.b = -math.expm1(-resistance * ts / inductance) / resistance
        self.align_response = -math.expm1(-ts / ALIGN_RESPONSE_S)
        self.limit = min(limit, LIMIT_A)
        self.startup = startup
        self.guard_enabled = guard_enabled
        self.tick = 0
        self.previous_current = None
        self.previous_applied_voltage = 0j
        self.pending_modulation = 0j
        self.diagnostics = {}
        self.config = dict(
            vhz.config,
            startup=startup,
            guard_enabled=guard_enabled,
            guard_limit_a=self.limit,
            characterized_d_limit_a=0.6,
            align_peak_a=ALIGN_A,
            align_rise_s=ALIGN_RISE_S,
            align_hold_end_s=ALIGN_HOLD_END_S,
            align_end_s=ALIGN_END_S,
            align_response_s=ALIGN_RESPONSE_S,
        )

    def get_realized_voltage(self):
        return self.upstream_pwm.get_realized_voltage()

    def step(self, *, i_abc_a, dc_bus_v, speed_ref_rad_s):
        phases = tuple(i_abc_a)
        if len(phases) != 3 or not all(math.isfinite(i) for i in phases):
            raise ValueError("three finite simultaneous phase currents required")
        t = self.tick * self.ts
        self.current = self.vhz._abc_to_complex(phases)
        self.blend = handover_weight(t) if self.startup == "align" else 1.0
        self.align_current = (
            ALIGN_A * min(t / ALIGN_RISE_S, 1.0)
            if self.startup == "align" and t < ALIGN_END_S
            else 0.0
        )
        reference = self.blend * speed_ref_rad_s
        duty = self.vhz.step(i_abc_a=phases, dc_bus_v=dc_bus_v, speed_ref_rad_s=reference)
        self.diagnostics.update(self.vhz.diagnostics, internal_speed_ref_rad_s=reference)
        self.tick += 1
        return duty

    def __call__(self, ts, raw_reference, bus, electrical_frequency):
        # The source calls its PWM once per tick, after reading get_realized_voltage().
        duty, vhz_voltage = self.upstream_pwm.output(ts, raw_reference, bus, electrical_frequency)
        a, b, current = self.a, self.b, self.current
        # At tick k, the interval just finished used duty k-2 at its measured bus.
        # The upcoming interval uses duty k-1, known at k and still unchangeable.
        disturbance = (
            0j
            if self.previous_current is None
            else self.previous_applied_voltage - (current - a * self.previous_current) / b
        )
        pending_voltage = self.pending_modulation * bus
        pending_i = a * current + b * (pending_voltage - disturbance)
        proposal = vhz_voltage
        if self.blend < 1.0:
            desired_i = pending_i + self.align_response * (self.align_current - pending_i)
            align_voltage = disturbance + (desired_i - a * pending_i) / b
            proposal = (1.0 - self.blend) * align_voltage + self.blend * vhz_voltage
            duty = self.upstream_pwm.duty_ratios(proposal, bus)
            proposal = bus * self.vhz._abc_to_complex(duty)
        raw_i = a * pending_i + b * (proposal - disturbance)
        active = self.guard_enabled and abs(raw_i) > self.limit
        if active:
            target_i = raw_i * (self.limit / abs(raw_i))
            corrected_voltage = disturbance + (target_i - a * pending_i) / b
            # The command is already in the stationary actuated frame. No second angle advance.
            duty = self.upstream_pwm.duty_ratios(corrected_voltage, bus)
        self.pending_modulation = self.vhz._abc_to_complex(duty)
        issued_voltage = self.pending_modulation * bus
        issued_i = a * pending_i + b * (issued_voltage - disturbance)
        self.upstream_pwm.update(issued_voltage)
        self.previous_current = current
        self.previous_applied_voltage = pending_voltage
        self.diagnostics = dict(
            guard_active=int(active),
            guard_limit_a=self.limit,
            startup_blend=self.blend,
            align_iref_a=self.align_current,
            predicted_pending_current_a=float(abs(pending_i)),
            predicted_raw_current_a=float(abs(raw_i)),
            predicted_issued_current_a=float(abs(issued_i)),
            guard_infeasible=int(active and abs(issued_i) > self.limit + 1e-9),
            v_candidate_alpha_v=float(proposal.real),
            v_candidate_beta_v=float(proposal.imag),
            v_vhz_alpha_v=float(vhz_voltage.real),
            v_vhz_beta_v=float(vhz_voltage.imag),
            v_issued_alpha_v=float(issued_voltage.real),
            v_issued_beta_v=float(issued_voltage.imag),
            disturbance_alpha_v=float(disturbance.real),
            disturbance_beta_v=float(disturbance.imag),
        )
        if not all(math.isfinite(v) for v in self.diagnostics.values()):
            raise ValueError("nonfinite startup prediction")
        return duty


def guarded_candidate(
    upstream,
    *,
    ts_s,
    resistance_ohm,
    ld_h,
    lq_h,
    pm_wb,
    pole_pairs,
    current_limit_a,
    startup="direct",
    guard_enabled=True,
):
    if startup not in ("direct", "align") or not isinstance(guard_enabled, bool):
        raise ValueError("unsupported startup or guard configuration")
    if ld_h != lq_h:
        raise ValueError("this stationary-frame guard requires equal commissioned Ld and Lq")
    if startup == "align" and current_limit_a < ALIGN_A:
        raise ValueError("alignment reference exceeds configured current limit")
    vhz = candidate(
        upstream,
        ts_s=ts_s,
        resistance_ohm=resistance_ohm,
        ld_h=ld_h,
        lq_h=lq_h,
        pm_wb=pm_wb,
        pole_pairs=pole_pairs,
        current_limit_a=current_limit_a,
        gain_policy="target_formula",
    )
    return StartupPolicy(vhz, resistance_ohm, ld_h, ts_s, current_limit_a, startup, guard_enabled)
