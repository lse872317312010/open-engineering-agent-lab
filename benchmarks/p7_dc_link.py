"""Couple rectifier freewheeling, a DC-link capacitor and an optional receptive supply."""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from p7_cycle_plant import CyclePlant
from p7_gate_trip import diode_step, simulate
from p7_local_field_table import sha


def returned_current(abc):
    return float(-np.minimum(abc, 0).sum())


class DCLink:
    def __init__(self, capacitance_uf=None, sink_v=None, series_ohm=None):
        if capacitance_uf is not None and not (
            math.isfinite(capacitance_uf) and capacitance_uf > 0
        ):
            raise ValueError("capacitance must be finite and positive")
        if (sink_v is None) != (series_ohm is None):
            raise ValueError("supply both sink voltage and resistance")
        if sink_v is not None and (
            capacitance_uf is None
            or not math.isfinite(sink_v)
            or not math.isfinite(series_ohm)
            or sink_v <= 0
            or series_ohm <= 0
        ):
            raise ValueError(
                "a receptive branch requires finite positive voltage, resistance and capacitance"
            )
        self.cap = None if capacitance_uf is None else capacitance_uf * 1e-6
        self.sink_v = sink_v
        self.series_ohm = series_ohm

    def initialize(self, voltage, abc):
        if self.sink_v is not None and self.sink_v < voltage:
            raise ValueError("sink reference must be at least the initial voltage in this study")
        self.initial_v = self.voltage = voltage
        self.return_j = self.sink_j = self.resistor_j = 0.0
        amps = returned_current(abc)
        self.sample = self.observe(amps, amps if self.cap is None else 0.0)
        return self.sample

    def observe(self, rectified, absorbed):
        stored = 0 if self.cap is None else self.cap * (self.voltage**2 - self.initial_v**2) / 2
        return dict(
            bus_v=self.voltage,
            returned_a=rectified,
            absorbed_a=absorbed,
            returned_j=self.return_j,
            sink_j=self.sink_j,
            resistor_j=self.resistor_j,
            capacitor_delta_j=stored,
            balance_j=self.return_j - self.sink_j - self.resistor_j - stored,
        )

    def step(self, state, dt, plant, case, resistance, load, mode):
        v0 = self.voltage
        old_i = returned_current(state.field.current_abc_a)
        vmid = v0
        for _ in range(40):
            nxt, next_mode, poles = diode_step(
                state, dt, plant, case | {"dc_bus_v": vmid}, resistance, load, mode
            )
            current = returned_current(nxt.field.current_abc_a)
            avg_i = (old_i + current) / 2
            # For a proposed rectifier current, solve the midpoint capacitor and sink law exactly.
            mid = v0
            if self.cap is not None:
                k = dt / (2 * self.cap)
                mid += k * avg_i
                if self.sink_v is not None and mid > self.sink_v:
                    mid = self.sink_v + (mid - self.sink_v) / (1 + k / self.series_ohm)
            if abs(mid - vmid) <= 1e-10:
                break
            vmid = mid
        else:
            raise ValueError("DC link and field did not converge; reduce the time step")
        end_v = 2 * mid - v0
        if self.sink_v is not None and end_v < min(v0, self.sink_v) - 1e-9:
            raise ValueError("time step exceeded the receptive branch discharge interval")
        self.voltage = end_v
        self.return_j += dt * mid * avg_i
        sink = 0.0
        if self.cap is None:
            self.sink_j += dt * mid * avg_i
            sink = current
        elif self.sink_v is not None:
            sink_mid = max(0, (mid - self.sink_v) / self.series_ohm)
            self.sink_j += dt * self.sink_v * sink_mid
            self.resistor_j += dt * self.series_ohm * sink_mid**2
            sink = max(0, (self.voltage - self.sink_v) / self.series_ohm)
        self.sample = self.observe(current, sink)
        return nxt, next_mode, poles


def run(result_path, table_path, settings):
    result = json.loads(result_path.read_bytes())
    table_sha = sha(table_path)
    if result["table_sha256"] != table_sha:
        raise ValueError("source field table identity mismatch")
    plant = CyclePlant(table_path, json.loads(table_path.read_bytes())["electrical_zero_rad"])
    link = DCLink(settings["capacitance_uf"], settings["sink_v"], settings["series_ohm"])
    data = simulate(
        result, plant, settings["threshold_a"], 1, 1, settings["step_us"], 2, dc_link=link
    )
    data.update(
        schema="oeal.dc-link.v1",
        settings=settings,
        source_sha256=sha(result_path),
        table_sha256=table_sha,
    )
    samples = data["samples"]
    if samples:
        data["peak_bus_v"] = max(s["bus_v"] for s in samples)
        data["max_balance_j"] = max(abs(s["balance_j"]) for s in samples)
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("result", "table", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--threshold", type=float, default=0.95)
    p.add_argument("--cap-uf", type=float)
    p.add_argument("--sink-v", type=float)
    p.add_argument("--series-ohm", type=float)
    p.add_argument("--step-us", type=float, default=5)
    a = p.parse_args()
    settings = dict(
        threshold_a=a.threshold,
        capacitance_uf=a.cap_uf,
        sink_v=a.sink_v,
        series_ohm=a.series_ohm,
        step_us=a.step_us,
    )
    a.output.write_text(json.dumps(run(a.result, a.table, settings), allow_nan=False) + "\n")
