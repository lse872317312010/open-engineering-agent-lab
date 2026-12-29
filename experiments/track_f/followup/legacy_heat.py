"""Capture and audit OEAL's synthetic Track F heat fixture. No learned parameters."""

import csv
import json
from pathlib import Path
from types import FunctionType

import numpy as np

from oeal.refined_thermal import AMBIENT_LINKS, CAPACITIES, LINKS, NAMES

H = 0.5
STATE = [0, 1, 3, 4]
BOUNDARY = [2, 5]
DELTA = np.array([3.0, -1.0, 5.0, 2.0])
UNITS = {
    "tick": "index",
    "time_s": "s",
    "next_time_s": "s",
    "ambient_c": "degC",
    **{f"power_{name}_w": "W" for name in NAMES},
    **{f"{key}_{name}_c": "degC" for key in ("native", "native_next") for name in NAMES},
    **{
        f"{key}_{NAMES[j]}_c": "degC"
        for key in ("tnn", "tnn_next", "oltem", "oltem_next", "perturbed", "perturbed_next")
        for j in STATE
    },
    **{f"rate_{NAMES[j]}_k_s": "K/s" for j in STATE},
    **{f"expected_delta_{NAMES[j]}_k": "K" for j in STATE},
    "operator_gap_k": "K",
    "rate_error_k_s": "K/s",
    "detuning_error_k": "K",
    "euler_zoh_gap_k": "K",
    "zoh_error_k": "K",
    "balance_error_w": "W",
    "wrong_sign_error_k": "K",
    "wrong_boundary_error_k": "K",
}


def _capture(benchmark):
    """Run the real probe code with local observers. No benchmark globals are changed."""
    native, tnn, si = [], [], []

    class RecordedNetwork(benchmark.ThermalNetwork):
        def advance(self, powers_w):
            start = self.temperatures.copy()
            end = super().advance(powers_w)
            native.append((self.period_s, self.ambient_c, start, powers_w.copy(), end.copy()))
            return end

    def observe(func, log):
        def recorded(*args):
            inputs = tuple(np.copy(arg) for arg in args)
            result = func(*args)
            log.append((*inputs, result.copy()))
            return result

        return recorded

    # Only references in thermal_probe are rebound. tnn_euler still invokes its
    # own original thermal_euler, so the SI log contains the two direct calls.
    probe = benchmark.thermal_probe
    scope = dict(
        probe.__globals__,
        ThermalNetwork=RecordedNetwork,
        tnn_euler=observe(benchmark.tnn_euler, tnn),
        thermal_euler=observe(benchmark.thermal_euler, si),
    )
    result = FunctionType(
        probe.__code__, scope, probe.__name__, probe.__defaults__, probe.__closure__
    )()
    if (len(native), len(tnn), len(si)) != (300, 300, 600):
        raise ValueError("unexpected benchmark call counts")
    return result, zip(native, tnn, si[::2], si[1::2], strict=True)


def _exchange(x, boundary):
    # Explicit signed SI edge transfers, independently of both matrix operators.
    w, c, j, b = x
    case, sink = boundary
    wc, jb = (c - w) / 0.6, (b - j) / 0.8
    return np.array([wc, -wc + (case - c) / 0.4, jb, -jb + (case - b) / 2 + (sink - b) / 1.2])


def _modes():
    # C^(-1/2) L C^(-1/2) is symmetric. Orthogonal modes give an independent
    # one-interval closed form for the native ZOH and the Euler seed response.
    lap = np.zeros((6, 6))
    for a, b, r in LINKS:
        edge = np.zeros(6)
        edge[a], edge[b] = 1, -1
        lap += np.outer(edge, edge) / r
    for i, r in AMBIENT_LINKS:
        lap[i, i] += 1 / r
    root = np.sqrt(CAPACITIES)
    matrix = lap / np.outer(root, root)
    lam, v = np.linalg.eigh(matrix)
    mu, u = np.linalg.eigh(matrix[np.ix_(STATE, STATE)])
    if min(lam) <= 0 or min(mu) <= 0:
        raise ValueError("expected grounded thermal network")

    def held(start, ambient, power):
        z = v.T @ (root * (start - ambient))
        forcing = v.T @ (power / root)
        return ambient + (v @ (np.exp(-H * lam) * z - np.expm1(-H * lam) / lam * forcing)) / root

    def delta(n):
        z = u.T @ (root[STATE] * DELTA)
        return (u @ ((1 - H * mu) ** n * z)) / root[STATE]

    return held, delta


def _error(a, b):
    return float(np.max(np.abs(a - b)))


def _rows(capture):
    held, delta = _modes()
    inv = 1 / CAPACITIES[STATE]
    scalar = np.array([35.0, 30.0, 38.0, 32.0])
    previous = (np.array([35.0, 30.0, 28.0, 38.0, 32.0, 26.0]), scalar, scalar, scalar + DELTA)
    for n, (native, tnn, nominal, perturbed) in enumerate(capture):
        dt, ambient, start, power, end = native
        x, z, gamma, theta, loss, updated = tnn
        a, an = previous[1], updated * 100
        b, boundary, g, k, p, h, bn = nominal
        d, dz, dg, dk, dp, dh, dn = perturbed
        expected_p = np.array(
            [8 + 3 * np.sin(n / 15), 4 + 2 * np.cos(n / 7), 1, 4 + 2 * np.sin(n / 5), 2, 0.5]
        )
        if not (
            dt == h == dh == H
            and ambient == 25
            and all(
                np.array_equal(actual, expected)
                for actual, expected in (
                    (start, previous[0]),
                    (b, previous[2]),
                    (d, previous[3]),
                    (x, a / 100),
                    (boundary, start[BOUNDARY]),
                    (dz, boundary),
                    (z, boundary / 100),
                    (power, expected_p),
                    (p, power[STATE]),
                    (dp, p),
                    (loss, p / 100),
                    (k, inv),
                    (dk, k),
                    (theta, np.log10(inv)),
                    (dg, g),
                    (gamma, np.concatenate([row[i + 1 :] for i, row in enumerate(g)] + [[0]])),
                )
            )
        ):
            raise ValueError(f"heat port, state or timebase mismatch at tick {n}")
        previous = (end, an, bn, dn)
        rate = inv * (p + _exchange(a, boundary))
        scalar = scalar + H * inv * (p + _exchange(scalar, boundary))
        increments = [(an - a) / H, (bn - b) / H, (dn - d) / H]
        rate_error = max(
            _error(observed, inv * (p + _exchange(old, boundary)))
            for old, observed in zip((a, b, d), increments, strict=True)
        )
        # Internal edge powers cancel, leaving three state-to-boundary links.
        external = (
            (boundary[0] - a[1]) / 0.4 + (boundary[0] - a[3]) / 2 + (boundary[1] - a[3]) / 1.2
        )
        balance = abs(CAPACITIES[STATE] @ increments[0] - p.sum() - external)
        expected = delta(n + 1)
        yield [
            n,
            n * H,
            (n + 1) * H,
            ambient,
            *power,
            *start,
            *end,
            *a,
            *an,
            *b,
            *bn,
            *d,
            *dn,
            *rate,
            *expected,
            max(_error(an, bn), _error(an, scalar)),
            rate_error,
            _error(dn - bn, expected),
            _error(bn, end[STATE]),
            _error(held(start, ambient, power), end),
            float(balance),
            _error(b + H * inv * (p - _exchange(b, boundary)), bn),
            _error(b + H * inv * (p + _exchange(b, end[BOUNDARY])), bn),
        ]


def audit(benchmark, reference_dir: Path, output: Path) -> dict:
    """Supplement benchmark.run's scalar summary with a 300-interval numeric witness."""
    reference = json.loads((reference_dir / "summary.json").read_bytes())
    result, capture = _capture(benchmark)
    if (
        reference.get("TNN_and_OLTEM") != result
        or result["steps"] != 300
        or result["weights"] != "none"
        or result["data"] != "synthetic"
    ):
        raise ValueError("thermal summary mismatch")
    rows = list(_rows(capture))
    if not np.isfinite(rows).all() or len(rows[0]) != len(UNITS):
        raise ValueError("invalid synthetic heat trace")
    with (output / "heat.csv").open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(UNITS)
        writer.writerows(rows)
    maxima = np.max(np.array(rows)[:, -8:], axis=0)
    labels = ["operator_degC", "native_rate_K_s", "detuning_K", "euler_zoh_gap_K"]
    difference = _error(maxima[:4], np.array([result[key] for key in labels]))
    metrics = {f"max_{k}": float(v) for k, v in zip(list(UNITS)[-8:], maxima, strict=True)}
    metrics.update(intervals=len(rows), duration_s=len(rows) * H, max_summary_difference=difference)
    return {
        "units": UNITS,
        "metrics": metrics,
        "time_semantics": "Tick n starts at time_s = 0.5n. Powers are held through next_time_s. "
        "All four-state updates use the initial case and sink. Rates are for the initial TNN "
        "state. Detuning and gap columns refer to next_time_s. Temperatures are in degrees C.",
        "checks": {
            "benchmark_summary": difference < 1e-10,
            "thermal_operators": bool(maxima[0] < 1e-10),
            "signed_rates": bool(maxima[1] < 1e-10),
            "affine_detuning": bool(maxima[2] < 1e-10),
            "euler_zoh_difference": bool(maxima[3] > 0.01),
            "native_modal_zoh": bool(maxima[4] < 1e-10),
            "boundary_power_balance": bool(maxima[5] < 1e-9),
            "reject_reversed_exchange": bool(maxima[6] > 1e-3),
            "reject_future_boundaries": bool(maxima[7] > 1e-6),
        },
    }
