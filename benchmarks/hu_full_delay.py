"""Hu FSCD endpoint m=n: distinct finite 1-DOF branch, not the AR experiment."""

import argparse
import cmath
import math
from collections import deque
from pathlib import Path

import numpy as np

from benchmarks.reproduce_hu_fscd import (
    Case,
    advance_electrical,
    paper_normalizer,
    paper_parts,
)
from oeal.agent_tools import record_ledger_object
from oeal.foc import average_svpwm
from oeal.models import MotorParameters
from oeal.paper_pipeline import _write_json
from oeal.studies import stream

DOI = "10.1109/TTE.2025.3619989"
R, L, W = .57, .00375, 125 * math.tau
FLUX = .03  # synthetic, not given in inspected Table I
BUS = 300.
TARGET = .1
START = 10
SIZE = 160


def trial(n, ts, m):
    if (n, ts) not in ((2, .0001), (4, .001)) or not 0 < m <= n:
        raise ValueError("unsupported endpoint fixture")
    case = Case(R, L, W / math.tau, ts, n, m)
    g, h, emf = case.substep()
    G, p1, p2 = case.matrices()
    K = .4 if n == 2 else .5
    if m == n:
        # No u1 subslots reach the plant. Do not evaluate singular Eq. (16).
        # Keep Y2(z)=adj(Phi2), no need to assign a value to inactive u1.
        if p1 != 0 or abs(p2) == 0:
            raise ValueError("endpoint requires zero Phi1 and nonzero Phi2")
        a, b, cc, d = 0j, 0j, p2.conjugate(), 0j
        endpoint = True
        try:
            paper_parts(case, True)
        except ZeroDivisionError:
            legacy_status = "blocked_division_by_zero"
        else:
            legacy_status = "legacy_endpoint_now_supported"
    else:
        _, _, _, (a, b, cc, d) = paper_parts(case, True)
        endpoint, legacy_status = False, "existing_coefficients"
    beta = paper_normalizer(p1, p2)
    motor = MotorParameters(R, L, L, FLUX, 5, .1)
    feed = 1j * W * FLUX
    eq = emf * feed / h
    limit = BUS / math.sqrt(3)
    queue = deque([(eq, -1, "equilibrium")] * m)
    native = np.zeros(2)
    exact = 0j
    v, prev_e = 0j, 0j
    rows, slots = [], []
    refs = [1j * TARGET if k >= START else 0j for k in range(SIZE)]
    independently_reduced = [0j] * (SIZE + 2)
    for k in range(SIZE):
        independently_reduced[k + 2] = (independently_reduced[k + 1] - 
                                      K * independently_reduced[k] + K * refs[k])
    max_exact = max_reduced = 0.
    first_application, first_response = None, None
    peak = 0.
    for k, ref in enumerate(refs):
        i = complex(*native)
        if abs(i) > 1e-8 and first_response is None:
            first_response = k
        max_exact = max(max_exact, abs(i - exact))
        if endpoint:
            max_reduced = max(max_reduced, abs(i - independently_reduced[k]))
        e = ref - i
        vnext = v + K / beta * L * (e - G * prev_e)
        u2 = eq + cc * vnext + d * v
        if endpoint:
            queue.extend([(u2, k, "u2")] * m)
        else:
            u1 = eq + a * vnext + b * v
            queue.extend([(u1, k, "u1")] * (n - m) + [(u2, k, "u2")] * m)
        rows.append([k * ts, i.real, i.imag, ref.imag, exact.real, exact.imag,
                     independently_reduced[k].real, independently_reduced[k].imag])
        v, prev_e = vnext, e
        for j in range(n):
            cmd, issued, label = queue.popleft()
            if issued == START and first_application is None:
                first_application = [k, j, label]
            if abs(cmd) >= limit:
                raise ValueError("voltage limit exceeded; candidate no saturation recovery")
            peak = max(peak, abs(cmd))
            t = k * ts + j * case.h
            stationary = cmd * cmath.exp(1j * W * t)
            alpha, beta_v, _ = average_svpwm(stationary.real, stationary.imag, BUS)
            native = advance_electrical(case, motor, native, t, alpha, beta_v, 64)
            exact = g * exact + (h * cmd - emf * feed) / L
            slots.append(dict(k=k, subslot=j, issued=issued, command=label,
                              alpha_v=alpha, beta_v=beta_v))
    return dict(
        doi=DOI, n=n, m=m, period_s=ts, electrical_hz=W / math.tau,
        status="bounded_endpoint" if endpoint else "adjacent_comparator",
        legacy_status=legacy_status, scope="1-DOF only; synthetic flux and 0.1A step; "
        "paper Fig12c/13 uses active resistance and different current reference. "
        "Inactive u1 omitted, no computation of undefined x.",
        scientific_acceptance="not_evaluated", closed_loop_admission="blocked",
        max_native_error_a=max_exact, max_reduced_error_a=max_reduced if endpoint else None,
        first_application=first_application, first_response=first_response,
        voltage_margin_v=limit - peak, subslots=slots,
        trace=stream("time_s native_d_a native_q_a ref_q_a exact_d_a exact_q_a "
                     "endpoint_reduced_d_a endpoint_reduced_q_a".split(), rows,
                     "Controller sampled at beginning of interval; subslots separately recorded. "
                     "Reduced recurrence only valid at m=n."),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    ledger = args.output / "ledger"
    ledger.mkdir()
    summary = []
    for n, ts in ((2, .0001), (4, .001)):
        for m in (n - 1, n):
            record = trial(n, ts, m)
            digest = record_ledger_object(ledger, record)
            _write_json(args.output / f"n{n}-m{m}.json", record)
            summary.append({k:v for k, v in record.items() if k not in ("trace", "subslots")}
                           | dict(digest=digest))
    _write_json(args.output / "summary.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
