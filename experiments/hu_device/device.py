"""Adapt P6's two separate loss terms and the P6 junction/board/sink block."""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.linalg import expm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from oeal.energy import auxiliary_device_power  # noqa: E402
from oeal.refined_thermal import CAPACITIES, ThermalNetwork  # noqa: E402

PLAN = json.loads((HERE / "contract.json").read_bytes())
FIELDS = ("leg_ohm", "switch_w", "series_w", "junction_c", "board_c", "sink_c")
T = 50e-6


class Bridge:
    def __init__(self, arm, n):
        _, series, sw, feedback = PLAN["profiles"][arm]
        model = PLAN["model"]
        p = auxiliary_device_power(1.0, T, False)
        ds = auxiliary_device_power(1.0, T, True) - p
        if not np.allclose(
            [p / 1.5, ds * T / 6],
            [model["r25_ohm"], model["coefficient_j_per_a"]],
            rtol=1e-14,
            atol=0,
        ):
            raise ValueError("P6 loss parameters changed")
        self.base = float(p / 1.5) if series else 0.0
        self.alpha = model["slope_per_k"] if feedback else 0.0
        self.rate = float(ds) if sw else 0.0
        # Restrict P6 to the package. The motor-case terminal of its board
        # resistor is an independent 25 C boundary, not the P9 motor case.
        matrix = np.zeros((4, 4))
        matrix[:3, :3] = ThermalNetwork(T).matrix[3:, 3:]
        matrix[0, 3] = 1.0 / CAPACITIES[3]
        held = expm(T * matrix)
        self.step = held[:3, :3]
        self.source = held[:3, 3]
        self.temp = np.zeros(3)
        self.log = np.zeros((n, len(FIELDS)))
        # Read by half() and capture(). Only main solves credit energy.
        self.buffer = np.zeros(3, dtype=np.float64)
        self.pointer = self.buffer.ctypes.data

    def begin(self, k, a, b):
        self.buffer[0] = self.base * (1.0 + self.alpha * self.temp[0])
        self.buffer[1] = self.rate * (a * a + b * b) ** 0.5
        self.buffer[2] = 0.0
        self.log[k, :2] = self.buffer[:2]

    def finish(self, k):
        watts = self.buffer[2] / T
        self.temp = self.step @ self.temp + self.source * (watts + self.buffer[1])
        self.log[k, 2] = watts
        self.log[k, 3:] = 25.0 + self.temp

    def channels(self):
        return {name: self.log[:, i] for i, name in enumerate(FIELDS)}
