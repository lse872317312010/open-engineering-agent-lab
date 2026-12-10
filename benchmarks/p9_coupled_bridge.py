"""A switched P9 bridge with finite DC-link supply and two-node winding/case feedback."""

import math

import numpy as np
from p9_startup_switching import dwells
from p9_target_loop import BUS, TRIP, TS, field_step

from oeal.multiphysics import ThermalParameters
from oeal.transforms import clarke

# Same component values as the P7 brake study, with the source branch and capacitor enabled.
SOURCE_R, CAP_F = 1.0, 80e-6
# The P7 target winding law uses 0.3 ohm at 25 C and 0.00393/K.
THERMAL = ThermalParameters()
AMBIENT, R25, ALPHA = THERMAL.ambient_c, 0.3, THERMAL.copper_alpha_per_k
CW, CC = THERMAL.winding_j_per_k, THERMAL.case_j_per_k
RWC, RCA = THERMAL.winding_case_k_per_w, THERMAL.case_ambient_k_per_w
ENERGY_FIELDS = (
    "source_j",
    "source_r_j",
    "bridge_j",
    "capacitor_j",
    "copper_j",
    "cooling_j",
    "winding_storage_j",
    "case_storage_j",
    "dc_balance_j",
    "thermal_balance_j",
)
EDGE_COLUMNS = (
    "tick",
    "start_s",
    "end_s",
    "gate_abc",
    "ia_a",
    "ib_a",
    "ic_a",
    "v_alpha_v",
    "v_beta_v",
    "bus_start_v",
    "bus_mid_v",
    "bus_v",
    "bridge_a",
    "source_a",
    "winding_start_c",
    "winding_mid_c",
    "winding_c",
    "case_start_c",
    "case_mid_c",
    "case_c",
    "resistance_ohm",
    "copper_w",
    "winding_to_case_w",
    "cooling_w",
    *ENERGY_FIELDS,
)


def resistance(winding_c):
    return R25 * (1 + ALPHA * (winding_c - AMBIENT))


SINK_V, SINK_R = 12.0, 2.0  # The receptive branch in p7_startup_bus.StartupBus.
SINK_EDGE_COLUMNS = (
    *EDGE_COLUMNS,
    "sink_a",
    "sink_port_w",
    "sink_port_j",
    "sink_receptive_j",
    "sink_resistor_j",
)


def dc_midpoint(initial_v, bridge_a, dt, regen_sink=False):
    """P7 one-quadrant source: ideal diode followed by the Thevenin series resistance."""
    k = dt / (2 * CAP_F)
    free_v = initial_v - k * bridge_a
    if regen_sink and free_v > SINK_V:
        return SINK_V + (free_v - SINK_V) / (1 + k / SINK_R)
    return free_v if free_v >= BUS else BUS + (free_v - BUS) / (1 + k / SOURCE_R)


def thermal_midpoint(w0, c0, i2, dt, frozen_r):
    """Two-node implicit midpoint in temperatures relative to ambient; heating is affine in Tw."""
    kw, kc = dt / (2 * CW), dt / (2 * CC)
    gw, ga = 1 / RWC, 1 / RCA
    static = frozen_r if frozen_r is not None else R25
    slope = 0.0 if frozen_r is not None else R25 * ALPHA
    d11, d22 = 1 + kw * (gw - slope * i2), 1 + kc * (gw + ga)
    det = d11 * d22 - kw * kc * gw**2
    w_rhs = w0 + kw * i2 * static
    w = (w_rhs * d22 + kw * gw * c0) / det
    c = (d11 * c0 + kc * gw * w_rhs) / det
    return w, c, static + slope * w


class CoupledBridge:
    """Advance the field, shaft, capacitor and winding/case state on each resolved gate dwell."""

    def __init__(
        self,
        carrier,
        writer,
        initial_winding_c,
        *,
        freeze_resistance=False,
        fixed_bus_reading=False,
        regen_sink=False,
        field_solver=None,
    ):
        if not math.isfinite(initial_winding_c) or not 0 <= initial_winding_c <= 125:
            raise ValueError("finite initial winding temperature in [0,125] Celsius required")
        self.carrier, self.writer = carrier, writer
        self.field_solver = field_step if field_solver is None else field_solver
        self.initial = float(initial_winding_c)
        self.w, self.c = self.initial - AMBIENT, 0.0
        self.bus = self.measured = BUS
        self.frozen_r = resistance(self.initial) if freeze_resistance else None
        self.fixed_bus_reading = fixed_bus_reading
        self.regen_sink = regen_sink
        self.j_sink = self.j_receptive = self.j_sink_r = 0.0
        self.config = dict(
            source_v=BUS,
            source_ohm=SOURCE_R,
            capacitance_f=CAP_F,
            source_receptive=False,
            initial_winding_c=self.initial,
            initial_case_c=AMBIENT,
            ambient_c=AMBIENT,
            winding_j_per_k=CW,
            case_j_per_k=CC,
            winding_case_k_per_w=RWC,
            case_ambient_k_per_w=RCA,
            phase_resistance_at_25c_ohm=R25,
            copper_alpha_per_k=ALPHA,
            freeze_resistance=freeze_resistance,
            fixed_bus_reading=fixed_bus_reading,
            bus_voltage_iteration_tolerance_v=1e-10,
            phase_resistance_iteration_tolerance_ohm=1e-12,
        )
        self.j_source = self.j_sr = self.j_bridge = self.j_copper = self.j_cooling = 0.0
        if regen_sink:
            self.config.update(sink_reference_v=SINK_V, sink_series_ohm=SINK_R)
        self.n = 0
        self.last_time = self.peak_a = self.peak_time = self.max_duty_error = 0.0
        self.max_dc_error = self.max_thermal_error = 0.0
        self.first_over = None
        self.min_v = self.max_v = BUS
        self.min_tw = self.max_tw = self.initial

    def sampled_voltage(self):
        self.measured = BUS if self.fixed_bus_reading else self.bus
        return self.measured

    def energies(self):
        stored = 0.5 * CAP_F * (self.bus**2 - BUS**2)
        winding = CW * (self.w - (self.initial - AMBIENT))
        case = CC * self.c
        return (
            self.j_source,
            self.j_sr,
            self.j_bridge,
            stored,
            self.j_copper,
            self.j_cooling,
            winding,
            case,
            self.j_source - self.j_sr - self.j_bridge - stored - self.j_sink,
            self.j_copper - self.j_cooling - winding - case,
        )

    def observations(self):
        return dict(
            bus_v=self.bus,
            controller_bus_v=self.measured,
            winding_c=self.w + AMBIENT,
            case_c=self.c + AMBIENT,
            resistance_ohm=self.frozen_r
            if self.frozen_r is not None
            else resistance(self.w + AMBIENT),
            **dict(zip(ENERGY_FIELDS, self.energies(), strict=True)),
            **(
                dict(
                    sink_port_j=self.j_sink,
                    sink_receptive_j=self.j_receptive,
                    sink_resistor_j=self.j_sink_r,
                )
                if self.regen_sink
                else {}
            ),
        )

    def summary(self):
        return dict(
            **self.observations(),
            min_bus_v=self.min_v,
            max_bus_v=self.max_v,
            edge_peak_a=self.peak_a,
            edge_peak_time_s=self.peak_time,
            first_edge_ge_trip_s=self.first_over,
            substep_count=self.n,
            peak_winding_c=self.max_tw,
            min_winding_c=self.min_tw,
            max_dc_balance_j=self.max_dc_error,
            max_thermal_balance_j=self.max_thermal_error,
            bridge_observed_s=self.last_time,
            max_duty_quantization=self.max_duty_error,
        )

    def advance(self, table, state, tick, start, dt, gates, load, tangent):
        before = state.field.current_abc_a
        unit_voltage = np.asarray(clarke(*gates)[:2])
        gate_vector = np.asarray(gates)
        bus_mid = dc_midpoint(self.bus, float(gate_vector @ before), dt, self.regen_sink)
        r_mid = self.frozen_r if self.frozen_r is not None else resistance(self.w + AMBIENT)
        for _ in range(24):
            if bus_mid <= 0 or r_mid <= 0:
                raise ValueError("nonpositive midpoint voltage or phase resistance")
            voltage = bus_mid * unit_voltage
            nxt, fr, wr = self.field_solver(
                table, state, start, dt, voltage, load, tangent, resistance=r_mid
            )
            after = nxt.field.current_abc_a
            bridge_a = float(gate_vector @ ((before + after) / 2))
            current_square = float(before @ before + after @ after) / 2
            checked_v = dc_midpoint(self.bus, bridge_a, dt, self.regen_sink)
            wmid, cmid, checked_r = thermal_midpoint(
                self.w, self.c, current_square, dt, self.frozen_r
            )
            if abs(checked_v - bus_mid) <= 1e-10 and abs(checked_r - r_mid) <= 1e-12:
                break
            bus_mid, r_mid = checked_v, checked_r
        else:
            raise ValueError("field/bus/thermal midpoint iteration did not converge")
        v0, w0, c0 = self.bus, self.w, self.c
        source_a = max(0.0, (BUS - checked_v) / SOURCE_R)
        copper_w, to_case_w, cooling_w = checked_r * current_square, (wmid - cmid) / RWC, cmid / RCA
        sink_a = max(0.0, (checked_v - SINK_V) / SINK_R) if self.regen_sink else 0.0
        self.bus = v0 + dt * (source_a - bridge_a - sink_a) / CAP_F
        self.w = w0 + dt * (copper_w - to_case_w) / CW
        self.c = c0 + dt * (to_case_w - cooling_w) / CC
        if not math.isfinite(self.bus) or self.bus <= 0 or not 0 <= self.w + AMBIENT <= 125:
            raise ValueError("bus or temperature outside the target model domain")
        self.j_source += dt * BUS * source_a
        self.j_sr += dt * SOURCE_R * source_a**2
        self.j_bridge += dt * checked_v * bridge_a
        self.j_copper += dt * copper_w
        self.j_cooling += dt * cooling_w
        sink_extra = ()
        if self.regen_sink:
            self.j_sink += dt * checked_v * sink_a
            self.j_receptive += dt * SINK_V * sink_a
            self.j_sink_r += dt * SINK_R * sink_a**2
            sink_extra = (sink_a, checked_v * sink_a, self.j_sink, self.j_receptive, self.j_sink_r)
        self.last_time = start + dt
        self.n += 1
        peak = float(max(abs(after)))
        if self.n == 1 or peak > self.peak_a:
            self.peak_a, self.peak_time = peak, self.last_time
        if self.first_over is None and peak >= TRIP:
            self.first_over = self.last_time
        self.min_v, self.max_v = min(self.min_v, self.bus), max(self.max_v, self.bus)
        self.min_tw, self.max_tw = (
            min(self.min_tw, self.w + AMBIENT),
            max(self.max_tw, self.w + AMBIENT),
        )
        energy = self.energies()
        self.max_dc_error = max(self.max_dc_error, abs(energy[-2]))
        self.max_thermal_error = max(self.max_thermal_error, abs(energy[-1]))
        self.writer.writerow(
            (
                tick,
                start,
                self.last_time,
                "".join(map(str, gates)),
                *after,
                *voltage,
                v0,
                checked_v,
                self.bus,
                bridge_a,
                source_a,
                w0 + AMBIENT,
                wmid + AMBIENT,
                self.w + AMBIENT,
                c0 + AMBIENT,
                cmid + AMBIENT,
                self.c + AMBIENT,
                checked_r,
                copper_w,
                to_case_w,
                cooling_w,
                *energy,
                *sink_extra,
            )
        )
        return nxt, fr, wr, voltage

    def __call__(self, table, state, t, applied, load, tangent, substeps):
        if substeps not in (1, 2, 4, 8) or abs(t - self.last_time) > 1e-12:
            raise ValueError("invalid coupled bridge subdivision or discontinuous control clock")
        spans, realized = dwells(self.carrier, applied)
        self.max_duty_error = max(self.max_duty_error, float(np.max(abs(realized - applied))))
        flux_error = speed_error = 0.0
        volt_seconds = np.zeros(2)
        elapsed = t
        tick = round(t / TS)
        for gates, duration in spans:
            dt = duration / substeps
            for _ in range(substeps):
                state, fr, wr, voltage = self.advance(
                    table, state, tick, elapsed, dt, gates, load, tangent
                )
                elapsed += dt
                volt_seconds += dt * voltage
                flux_error, speed_error = max(fr, flux_error), max(wr, speed_error)
        return state, flux_error, speed_error, volt_seconds / TS
