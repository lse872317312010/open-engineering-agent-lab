"""Production timing adapter at the sensor and compare-register boundaries."""

import ctypes as ct
from dataclasses import replace
from pathlib import Path

import numpy as np
from paired import TICKS, check, read

CFG = read(Path(__file__).with_name("contract.json"))
SIGNALS = ("ia", "ib", "bus", "theta", "speed", "tw", "tc")


def launch(profile):
    jitter, slow, advance = CFG["profiles"][profile]
    c = CFG["clock"]
    offsets = np.zeros(TICKS, dtype="<i4")
    if jitter:
        seq = np.random.Generator(np.random.PCG64(c["jitter_seed"]))
        offsets[:] = seq.integers(-2, 3, size=TICKS, dtype=np.int64) * c["jitter_unit_ns"]
    offsets[0] = 0
    cost = np.full(TICKS, c["fast_ns"], dtype="<i4")
    if slow:
        for k in range(20, TICKS, 20):
            cost[k] = c["speed_ns"][(k // 20 - 1) % 4]
        for cycle in (0, 681, 1362):
            for ms in (61, 86, 361, 386):
                i = 20 * (cycle + ms)
                cost[i : i + 4] = c["burst_ns"]
    release = np.full(TICKS, -advance, dtype="<i4")
    release[0] = 0
    slack = c["half_ns"] - (release + cost)
    stamp = np.arange(TICKS, dtype="<i8") * c["period_ns"] - c["half_ns"] + offsets
    stamp[0] = 0
    return dict(
        adc_time_ns=stamp,
        jitter_ns=offsets,
        release_ns=release,
        compute_ns=cost,
        slack_ns=slack,
        missed=(slack <= 0).astype("u1"),
    )


class Timing:
    def __init__(self, profile, library, grid):
        self.clock = launch(profile)
        self.miss = self.clock["missed"]
        self.sample = np.zeros((TICKS, 7))
        self.edge = np.full(TICKS, -1, dtype="<i4")
        self.grid = grid
        fn = ct.CDLL(str(library)).capture
        ptr = ct.c_void_p
        fn.argtypes = [
            ptr,
            ptr,
            ct.c_int,
            ct.c_double,
            ptr,
            ct.c_int,
            ct.c_longlong,
            ct.c_double,
            ptr,
        ]
        fn.restype = ct.c_int
        self.fn = fn

    def capture(self, k, edges, begin, end, feedback, nominal, applied):
        idx = k + 1
        if idx == TICKS:
            return
        tick = (2 * k + 1) * 204800 + int(self.clock["jitter_ns"][idx]) // 1250 * 10240
        a = self.sample[idx]
        at = self.fn(
            *self.grid,
            edges.ctypes.data + begin * edges.strides[0],
            end - begin,
            tick,
            feedback.load[k],
            a.ctypes.data,
        )
        check(0 <= at < end - begin, f"ADC aperture {idx} solver status {at}")
        self.edge[idx] = begin + at
        # Only ADC inputs shift. Encoder position stays at nominal mid-carrier.
        abc = np.array([a[0], a[1], -a[0] - a[1]])
        delayed = replace(nominal, field=replace(nominal.field, current_abc_a=abc))
        feedback.capture_half(k, delayed, a[2], applied)

    def channels(self, setup, bus):
        self.sample[0] = [
            0,
            0,
            bus,
            np.deg2rad(setup["angle_deg"]),
            setup["initial_rad_s"],
            setup["winding_c"],
            25.0,
        ]
        probes = {"probe_" + name: self.sample[:, j] for j, name in enumerate(SIGNALS)}
        return dict(**self.clock, probe_edge=self.edge, **probes)
