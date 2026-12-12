"""Keep the actual OEAL and motulator calls. Batch just one resolved half carrier."""

import ctypes as ct
import math
import subprocess
from dataclasses import dataclass, replace

import numpy as np
from paired import CFG, HERE, PERIOD, TICKS, TrialPI, check

# isort: split
from drive import EDGE, HALF, INTS, TICK, Loop, Word, calibrate, compare, prepare


def compile_step(folder):
    path = folder / "dwell.so"
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-O3",
            "-fPIC",
            "-shared",
            "-ffp-contract=off",
            "-Wall",
            "-Wextra",
            HERE / "dwell.cpp",
            "-o",
            path,
        ],
        check=True,
    )
    return path


def bind(library):
    step = ct.CDLL(str(library)).half
    buf = ct.c_void_p
    integer = ct.c_int
    number = ct.c_double
    step.restype = integer
    step.argtypes = [
        buf,
        buf,
        integer,
        number,
        buf,
        integer,
        integer,
        number,
        integer,
        buf,
        buf,
        buf,
        buf,
        integer,
    ]
    return step


@dataclass(frozen=True)
class Phases:
    current_abc_a: np.ndarray


@dataclass(frozen=True)
class Sample:
    current_ab_a: np.ndarray
    theta_rad: float
    speed_rad_s: float
    field: Phases


def view(names, rows, prefix=""):
    check(rows.shape[1] == len(names), "column count")
    return {
        prefix + k: rows[:, i].astype("<i4" if k in INTS else "<f8") for i, k in enumerate(names)
    }


class Bench:
    def __init__(self, sources, table, library):
        self.hu = prepare(sources)
        from p9_target_loop import MODEL_ZERO, CyclePlant

        plant = CyclePlant(table, MODEL_ZERO)
        self.zero = plant.zero
        self.table = table
        self.c = np.ascontiguousarray(plant.coeff.transpose(1, 2, 3, 4, 0), dtype=np.float64)
        check(
            self.c.shape == (90, 3, 3, 6, 4) and len(EDGE) == 27 and EDGE[19] == "speed_rad_s",
            "P7 grid or edge layout",
        )
        self.step = bind(library)
        self.tuning = {d: calibrate(self.hu, CFG, d * 9 * 4 / math.tau) for d in [-1, 1]}

    def run(self, cell, count=TICKS):
        from motulator.common.model._pwm import CarrierComparison

        from oeal.transforms import park

        nominal, tune, _ = self.tuning[cell.direction]
        loop = Loop(self.hu, CFG, nominal, 1, cell.inner, tune)
        fb = TrialPI(cell, self.table, count)
        fb.configure(loop.g, loop.h / nominal.inductance, loop.eq)
        levels = CFG["counter_levels"]
        carrier = CarrierComparison(t_d=cell.case[-1], delay=0, N=levels)
        s = cell.setup
        h = PERIOD / 2
        angle = math.radians(s["angle_deg"])
        state = np.array(
            [
                0.0,
                0.0,
                angle,
                s["initial_rad_s"],
                CFG["bus_v"],
                s["winding_c"] - 25.0,
                0.0,
                0.0,
                0.0,
            ]
        )
        sample = Sample(state[:2].copy(), angle, state[3], Phases(np.zeros(3)))
        offsets = np.array(list(map(math.radians, cell.shifts)), dtype=np.float64)
        check(offsets.shape == (cell.packets,) and cell.n in (1, 2), "registered geometry")
        fixed = self.c.ctypes.data, offsets.ctypes.data, cell.packets, self.zero, state.ctypes.data
        previous = compare(loop, Word(loop.eq, loop.eq).sent, self.zero + 4 * angle)
        pending = Word(loop.eq, loop.eq)
        memory = error = 0j
        ticks = np.empty((count, len(TICK)))
        halves = np.empty((2 * count, len(HALF)))
        edges = np.empty((2 * count * 10 * cell.n, 27))
        num = 0
        for k in range(count):
            bus = state[4]
            physical = park(*sample.current_ab_a, self.zero + 4 * sample.theta_rad)
            current, frame, speed, loop.bus = fb.sample(k, sample, bus, self.zero)
            loop.pi = replace(loop.pi, voltage_limit_v=loop.bus / math.sqrt(3))
            ref = fb.command(k, speed)
            u1, u2, mem, err, _, reason, horizon = loop.issue(
                current, memory, error, 1j * ref, pending, False, False, 0
            )
            lead = 4 * speed * h
            first = compare(loop, u1.sent, frame + lead)
            second = compare(loop, u2.sent, frame + 2 * lead)
            ticks[k] = (
                k * PERIOD,
                ref,
                *physical,
                sample.theta_rad,
                sample.speed_rad_s,
                bus,
                memory.real,
                memory.imag,
                u1.request.real,
                u1.request.imag,
                u2.request.real,
                u2.request.imag,
                reason,
                horizon,
                *first,
                *second,
            )
            for slot, counts in enumerate((previous, first)):
                j = 2 * k + slot
                duty = counts / levels
                durations, gate = carrier(h, duty)
                durations = np.ascontiguousarray(durations, dtype=np.float64)
                gate = np.ascontiguousarray(gate, dtype=np.float64)
                size = len(durations)
                check(
                    durations.shape == (size,)
                    and gate.shape == (size, 2, 3)
                    and duty.shape == (3,)
                    and duty.flags.c_contiguous
                    and duty.dtype == np.float64,
                    "carrier buffers",
                )
                status = self.step(
                    *fixed,
                    j,
                    cell.n,
                    fb.load[k],
                    size,
                    durations.ctypes.data,
                    gate.ctypes.data,
                    duty.ctypes.data,
                    edges.ctypes.data + num * edges.strides[0],
                    len(edges) - num,
                )
                check(not status, f"{cell.key} half {j} dwell error {status}")
                num += size * cell.n
                sample = Sample(
                    state[:2].copy(), state[2], state[3], Phases(edges[num - 1, 5:8].copy())
                )
                halves[j] = (j * h, k - 1 + slot, 2 - slot, *counts, state[7], state[8])
                if slot == 0:
                    fb.capture_half(k, sample, state[4], first)
            previous, pending, memory, error = second, u2, mem, err
        return {
            **view(TICK, ticks),
            **view(HALF, halves),
            **view(EDGE, edges[:num], "edge_"),
            **fb.channels(),
        }
