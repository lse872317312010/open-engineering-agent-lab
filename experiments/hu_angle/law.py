"""Single factor profiles, independent of the control algorithm and carrier."""

import json
import math
from bisect import bisect_right
from itertools import product
from pathlib import Path

import numpy as np

plan = json.loads(Path(__file__).with_name("contract.json").read_bytes())
matrix = plan["matrix"]
sheet = plan["part"]
temperatures = sheet["temperature_c"]


def grid(angle=None, model=None, direction=None):
    if angle is None:
        if model is not None or direction is not None:
            raise ValueError("partial sweep")
        settings = [("typ45", v) for v in matrix["angles_deg"]]
        settings.extend((k, matrix["reference_deg"]) for k in plan["profiles"] if k != "typ45")
        signs = matrix["directions"]
    else:
        if not math.isfinite(angle) or not 0 <= angle < 360 or round(angle, 3) != angle:
            raise ValueError("mechanical degrees must be in [0,360), at most three decimals")
        if model not in plan["profiles"] or direction not in matrix["directions"]:
            raise ValueError("unregistered resistance or direction")
        settings = [(model, angle)]
        signs = [direction]
    return [
        (m, round(a * 1000), s, i, n)
        for (m, a), s, i, n in product(settings, signs, matrix["inner"], matrix["grids"])
    ]


def ohms(model, t):
    if model not in plan["profiles"] or not math.isfinite(t):
        raise ValueError("invalid curve")
    if model == "p6":
        return 0.02 * (1 + 0.004 * (t - 25))
    if not temperatures[0] <= t <= temperatures[-1]:
        raise ValueError("out of sheet range")
    data = plan["profiles"][model]
    y = sheet[data["curve"]]
    i = min(len(y) - 2, bisect_right(temperatures, t) - 1)
    f = (t - temperatures[i]) / (temperatures[i + 1] - temperatures[i])
    return data["r25_mohm"] / 1000 * (y[i] + (y[i + 1] - y[i]) * f)


def ratio_audit(model, t):
    # Reconstruct from the published anchors rather than indexing production profiles.
    if not np.isfinite(t).all():
        raise ValueError("invalid temperature")
    if model == "p6":
        return 0.02 + 8e-5 * (t - 25)
    if np.any((t < -25) | (t > 150)):
        raise ValueError("out of range")
    scale, curve = {
        "typ45": (0.026, "factor45"),
        "typ80": (0.024, "factor80"),
        "max45": (0.032, "factor45"),
    }[model]
    return np.interp(t, np.arange(-25, 151, 25), sheet[curve]) * scale


def package(model, count):
    from device import Bridge

    if model == "p6":
        return Bridge("feedback", count)

    class SheetBridge(Bridge):
        def begin(self, k, a, b):
            super().begin(k, a, b)
            # The original C++ step reads this buffer for both the motor and ADC copies.
            self.buffer[0] = ohms(model, 25 + self.temp[0])
            self.log[k, 0] = self.buffer[0]

    return SheetBridge("feedback", count)
