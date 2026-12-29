"""Yan et al., DOI 10.3390/electronics13040699. Static dq current commands only."""

from __future__ import annotations

import csv
import math
from dataclasses import astuple, dataclass, replace
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

from oeal.models import pmsm

from .maximum import certify
from .references import compare

DOI = "10.3390/electronics13040699"
UNITS = {
    "motor": "index",
    "scheme": "index",
    "phase_peak_a": "A",
    "id_a": "A",
    "iq_a": "A",
    "within_fit_overlap": "0/1",
    "ld_h": "H",
    "lq_h": "H",
    "flux_wb": "Wb",
    "torque_nm": "N m",
    "equation17_nm": "N m",
    "scheme_torque_nm": "N m",
    "grid_max_nm": "N m",
    "grid_id_a": "A",
    "circle_error_a": "A",
    "residual_wb_a": "Wb A",
    "eq21_id_a": "A",
}


@dataclass(frozen=True)
class _TorquePoint:
    """Exactly the magnetic fields consumed by OEAL's static torque function."""

    pole_pairs: int
    d_inductance_h: float
    q_inductance_h: float
    flux_linkage_wb: float


@dataclass(frozen=True)
class Fit:
    """One current-dependent parameterization, in SI units, on the motoring branch."""

    p: int
    limit: float
    ld: float
    a: float
    b: float
    c: float
    d: float
    e: float

    def __post_init__(self):
        if not (
            type(self.p) is int
            and self.p > 0
            and all(map(math.isfinite, astuple(self)))
            and self.limit > 0
            and max(self.a, self.b, self.d) <= 0
            and self.lq(self.limit) > self.ld > 0
            and self.e + 2 * self.d * self.limit > 0
        ):
            raise ValueError("invalid fit for the saturated IPMSM motoring branch")

    @classmethod
    def read(cls, m):
        return cls(
            m["pole_pairs"],
            m["rated_a"],
            m["ld_h"],
            m["a_h_per_a2"],
            m["b_h_per_a"],
            m["c_h"],
            m["d_wb_per_a"],
            m["e_wb"],
        )

    def scheme(self, number):
        if number == 1:
            return replace(self, a=0, b=0, d=0)
        if number == 2:
            return replace(self, d=0)
        if number == 3:
            return self
        raise ValueError("unknown scheme")

    def flux(self, q):
        return self.d * q + self.e

    def lq(self, q):
        return (self.a * q + self.b) * q + self.c

    def abc(self, q):
        """Eq. (20). Coefficients change with q even on a fixed current circle."""
        return (
            self.ld - 3 * self.a * q**2 - 2 * self.b * q - self.c,
            2 * self.d * q + self.e,
            (self.lq(q) - self.ld) * q**2,
        )

    def direct_at_q(self, q):
        """Eq. (21) evaluates id from a known iq, which generally differs from Is."""
        if not 0 <= q <= self.limit:
            raise ValueError("q current outside rated sweep")
        return eq21(*self.abc(q))

    def torque(self, x, q):
        params = _TorquePoint(self.p, self.ld, self.lq(q), self.flux(q))
        return pmsm.electromagnetic_torque(pmsm.PMSMState(id_a=x, iq_a=q), params)

    def expanded(self, x, q):
        """Eq. (17), independently expanded for scalar checks and the angular reference."""
        return (
            -1.5
            * self.p
            * (
                self.a * x * q**3
                + (self.b * x - self.d) * q**2
                + (self.c * x - self.e) * q
                - self.ld * q * x
            )
        )


def eq21(a, b, c):
    discriminant = b**2 - 4 * a * c
    if not math.isfinite(discriminant) or discriminant < 0 or b <= 0:
        raise ValueError("invalid discriminant or branch")
    return -2 * c / (b + math.sqrt(discriminant))


def current_pair(fit: Fit, current: float) -> tuple[float, float]:
    """Solve the coupled (19)–(20) with SciPy and verify the printed positive-root branch."""
    if not 0 <= current <= fit.limit:
        raise ValueError("phase current outside rated sweep")
    if current == 0:
        return 0.0, 0.0

    def q(x):
        return math.sqrt((current - x) * (current + x))

    def residual(x):
        a, b, c = fit.abc(q(x))
        return (a * x + b) * x + c

    x = brentq(residual, -current, 0, xtol=1e-14)
    if abs(x - fit.direct_at_q(q(x))) > 1e-10:
        raise ValueError("root outside Eq. (21) branch")
    return x, q(x)


def _sweep(motors):
    angles = np.linspace(-math.pi / 2, math.pi / 2, 32769)
    sine, cosine = np.sin(angles), np.cos(angles)
    for index, motor in enumerate(motors, 1):
        full = Fit.read(motor)
        lo, hi = motor["approx_common_iq_support_a"]
        sweep = motor["phase_peak_a"]
        if not (
            sweep
            and sweep[0] == 0
            and sweep[-1] == full.limit
            and all(np.diff(sweep) > 0)
            and 0 <= lo < hi <= full.limit
        ):
            raise ValueError("invalid current sweep or support")
        for current in sweep:
            grid_x, grid_q = current * sine, current * cosine
            for number in (1, 2, 3):
                law = full.scheme(number)
                x, q = current_pair(law, current)
                a, b, c = law.abc(q)
                # Compare the optimization objective to an independent Eq. (17) grid,
                # then score each command on the same full magnetic map with OEAL.
                samples = law.expanded(grid_x, grid_q)
                best = int(np.argmax(samples))
                yield {
                    "motor": index,
                    "scheme": number,
                    "phase_peak_a": current,
                    "id_a": x,
                    "iq_a": q,
                    "within_fit_overlap": int(lo <= q <= hi),
                    "ld_h": full.ld,
                    "lq_h": full.lq(q),
                    "flux_wb": full.flux(q),
                    "torque_nm": full.torque(x, q),
                    "equation17_nm": full.expanded(x, q),
                    "scheme_torque_nm": law.torque(x, q),
                    "grid_max_nm": float(samples[best]),
                    "grid_id_a": float(grid_x[best]),
                    "circle_error_a": math.hypot(x, q) - current,
                    "residual_wb_a": a * x**2 + b * x + c,
                    "eq21_id_a": eq21(a, b, c),
                }


def run(inputs: dict, output: Path) -> dict:
    motors = inputs["motors"]
    if inputs["doi"] != DOI or len(motors) != 2:
        raise ValueError("expected both Yan prototypes")
    rows = list(_sweep(motors))
    with (output / "trace.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, UNITS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    gaps = [r["scheme_torque_nm"] - r["grid_max_nm"] for r in rows]
    metrics = {
        "max_circle_error_a": max(abs(r["circle_error_a"]) for r in rows),
        "max_residual_wb_a": max(abs(r["residual_wb_a"]) for r in rows),
        "max_branch_error_a": max(abs(r["id_a"] - r["eq21_id_a"]) for r in rows),
        "max_native_error_nm": max(abs(r["torque_nm"] - r["equation17_nm"]) for r in rows),
        "min_grid_gap_nm": min(gaps),
        "max_grid_gap_nm": max(gaps),
        "outside_overlap_count": sum(1 - r["within_fit_overlap"] for r in rows),
    }
    primary = [Fit.read(m) for m in motors]
    a, b, c = primary[0].abc(primary[0].limit)
    metrics["frozen_iq_discriminant_wb2"] = b**2 - 4 * a * c
    rated = {
        (r["motor"], r["scheme"]): r
        for r in rows
        if r["phase_peak_a"] == primary[r["motor"] - 1].limit
    }
    sensitivity = {}
    for i, motor in enumerate(motors, 1):
        prefix = f"motor{i}_rated"
        torque = rated[i, 3]["torque_nm"]
        metrics[f"{prefix}_nm"] = torque
        metrics[f"{prefix}_gain_pct"] = 100 * (torque / rated[i, 1]["torque_nm"] - 1)
        nominal = replace(primary[i - 1], ld=motor["nominal_ld_h"])
        for s in (1, 2, 3):
            x, q = current_pair(nominal.scheme(s), nominal.limit)
            sensitivity[i, s] = (x, q, nominal.torque(x, q))

    refs = compare(inputs, primary, rated, sensitivity, output)
    maximum = certify(motors, rows, output)
    refs["angular_bounds"] = maximum
    identification = refs["identification"]
    checks = {
        "circle": metrics["max_circle_error_a"] <= 1e-10,
        "stationarity": metrics["max_residual_wb_a"] <= 1e-10,
        "equation21_branch": metrics["max_branch_error_a"] <= 1e-10,
        "native_vs_equation17": metrics["max_native_error_nm"] <= 1e-10,
        "angular_reference": min(gaps) >= -1e-10 and max(gaps) <= 5e-7,
        "exact_angular_bounds": (
            maximum["nonzero_circles"] == 96
            and maximum["scheme_torques_outside_intervals"] == 0
            and maximum["max_interval_width_nm"] < 1e-9
        ),
        "frozen_iq_negative_control": metrics["frozen_iq_discriminant_wb2"] < 0,
        "phase_signs_at_standstill": abs(identification["dd"] - 4) <= 1e-12,
        "equation13_printed_rounding": abs(identification["ld_printed_pi_h"] - primary[0].ld)
        <= 5e-6,
    }
    return {
        "scope": "Static Eqs. (14)–(21), two motors, three command laws, OEAL torque. "
        "Partial identification arithmetic. Experimental gain claims unresolved.",
        "time_semantics": "Independent phase-current amplitudes. The rig's "
        f"{inputs['rig_sample_s'] * 1e6:g} us sampling period is contextual. "
        "No integration, controller or PWM clock.",
        "missing": [
            "Raw position-offset records, voltage scaling, RLS data, shaft and scale logs.",
            "Fixed-law operating point at id=0. Here schemes 1 and 2 freeze terms at iq=0.",
            "Verified setpoints and Ld used for Fig. 14. Endpoints disagree with identified Ld.",
            "Dynamic inertia and voltage-limited operation are outside the static comparison.",
        ],
        "units": UNITS,
        "checks": checks,
        "metrics": metrics,
        "source_comparison": refs,
    }
