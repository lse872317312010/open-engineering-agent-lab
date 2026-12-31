"""Conditional fixed-speed He ZOH common ADC aperture nuisance-parameter audit."""

from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks import he_table4_excitation as old
from benchmarks import he_zoh_binding as hz
from benchmarks import jakobeit_stratified as atom
from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.models.pmsm import PMSMInput, PMSMState, state_derivative

ROOT = Path(__file__).resolve().parents[1]
H, T, NOMINAL = old.H, old.T, old.NOMINAL
PINS = {
    "benchmarks/jakobeit_stratified.py": (
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43"
    ),
    "benchmarks/he_table4_excitation.py": (
        "4a5a83c3bfe2245b9b4ff9bf90d547eb33027257fc225d5677a1ca9102d5584a"
    ),
    "benchmarks/he_zoh_binding.py": (
        "a911c551fe9660881d342d1ccdbcab28b5d887a49d85d2467bbd30aa0c5b3727"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
OFFSET = 0.125  # dimensionless delta/H, 15.625 us
BURST_N = 8
PHASES = (0.0, 0.025, 0.05, 0.075)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def step(i, stat, t, duration, w, pars):
    if duration == 0:
        return i
    return old.prediction(i, stat * cmath.exp(-1j * w * t), w, duration, pars)


def segments(k, kind, d, edges, volt):
    """Absolute command clock, one positive common sample offset d in half periods.
    Half 2 crosses a known command edge; split exactly, never use a future hold early.
    """
    if not 0 <= d < 1:
        raise ValueError("only positive common delay less than H is supported")
    t, delta = edges[k], d * H
    if kind == "first":
        return [(t + delta, H, volt[k])]
    if kind == "second":
        return [(t + H + delta, H - delta, volt[k]), (edges[k + 1], delta, volt[k + 1])]
    if kind == "full":
        return [(t + delta, T - delta, volt[k]), (edges[k + 1], delta, volt[k + 1])]
    raise ValueError("unknown sample interval")


def predict(i, k, kind, d, edges, volt, w, pars):
    for t, dt, u in segments(k, kind, d, edges, volt):
        i = step(i, u, t, dt, w, pars)
    return i


def native(i, pieces, w, refinements=16):
    for t, dt, u in pieces:
        if dt:
            result = advance_electrical(
                SimpleNamespace(w=w, h=dt),
                hz.MOTOR,
                np.array([i.real, i.imag]),
                t,
                u.real,
                u.imag,
                refinements,
            )
            i = complex(*result)
    return i


def analytic_jac(i, k, kind, d, edges, volt, w):
    pieces = segments(k, kind, d, edges, volt)
    start = i
    param = np.zeros(3, dtype=complex)
    transition = 1 + 0j
    for t, dt, u in pieces:
        a, _, _ = old.coefficients(w, dt)
        local = u * cmath.exp(-1j * w * t)
        param = a * param + old.jacobian(i, local, w, dt)
        transition *= a
        i = step(i, u, t, dt, w, NOMINAL)

    # Moving both observation endpoints with a fixed absolute switching edge:
    # derivative = f_end - Phi f_start. Interior edge is not shifted.
    def rhs(t, x, u):
        vdq = u * cmath.exp(-1j * w * t)
        deriv = state_derivative(
            PMSMState(x.real, x.imag, w / hz.P, w * t / hz.P),
            PMSMInput(vdq.real, vdq.imag),
            hz.MOTOR,
        )
        return complex(deriv.id_a, deriv.iq_a)

    t0, _, u0 = pieces[0]
    tf, df, uf = pieces[-1]
    offset = H * (rhs(tf + df, i, uf) - transition * rhs(t0, start, u0))
    return np.array([*param, offset])


def jac(i, k, kind, d, edges, volt, w, eps):
    def evaluate(x):
        return predict(i, k, kind, d + x[3], edges, volt, w, NOMINAL * np.exp(x[:3]))

    cols = []
    for j in range(4):
        x = np.zeros(4)
        x[j] = eps
        cols.append((evaluate(x) - evaluate(-x)) / (2 * eps))
    return np.array(cols)


def rank(a):
    sig = np.linalg.svd(a, compute_uv=False)
    n = int(sum(sig > sig[0] * 1e-8))
    return dict(
        rank=n,
        rank_at_relative_1e_minus6=int(sum(sig > sig[0] * 1e-6)),
        singular_values_a=list(map(float, sig)),
        relative_condition=float(sig[0] / sig[-1]) if n == a.shape[1] else None,
    )


def matrix(values):
    return np.array([part for v in values for part in (v.real, v.imag)])


def residual(values):
    return dict(
        rms_a=float(np.sqrt(np.mean(np.abs(values) ** 2))), max_a=float(np.max(np.abs(values)))
    )


def analyze(rpm, amplitude):
    w = hz.P * rpm * math.tau / 60
    iq = 3 / (1.5 * hz.P * hz.PSI)

    def target(t):
        return complex(amplitude * math.sin(math.tau * 10 * t), iq)

    samples = {k: [] for k in ("first", "second", "full")}
    defects = []
    derivative_errors = []
    segment_count = 0
    for origin in PHASES:
        edges = [origin + k * T for k in range(BURST_N + 2)]
        volt = []
        a, b, c = old.coefficients(w, T)
        for t in edges[:-1]:
            u = (target(t + T) - a * target(t) - c) / b
            volt.append(u * cmath.exp(1j * w * t))
        # Reset between short bursts. Only first initial state is externally set.
        i = native(target(origin), [(origin, OFFSET * H, volt[0])], w)
        segment_count += 1
        for k in range(BURST_N):
            mid = native(i, segments(k, "first", OFFSET, edges, volt), w)
            end = native(mid, segments(k, "second", OFFSET, edges, volt), w)
            segment_count += 3
            for kind, start, finish in (("first", i, mid), ("second", mid, end), ("full", i, end)):
                j = analytic_jac(start, k, kind, OFFSET, edges, volt, w)
                check = jac(start, k, kind, OFFSET, edges, volt, w, 5e-6)
                derivative_errors.append(float(max(abs(j - check))))
                true = predict(start, k, kind, OFFSET, edges, volt, w, NOMINAL)
                wrong = predict(start, k, kind, 0, edges, volt, w, NOMINAL)
                defects.append(abs(true - finish))
                samples[kind].append((j, finish, true, wrong, start, k, edges, volt))
            i = end
    groups = {}
    for name, rows in (
        ("first", samples["first"]),
        ("second", samples["second"]),
        ("full", samples["full"]),
        ("dual", samples["first"] + samples["second"]),
    ):
        a = matrix([r[0] for r in rows])
        known, unknown = a[:, :3], a
        fixed = rank(known)
        joint = rank(unknown)
        offset_col = a[:, 3]
        nuisance = offset_col - known @ np.linalg.lstsq(known, offset_col, rcond=1e-8)[0]
        true_err = np.array([r[2] - r[1] for r in rows])
        wrong_err = np.array([r[3] - r[1] for r in rows])
        # Local tangent bias if model fixes wrong offset. Not a fit or guarantee.
        # Solve at true aperture parameterization, first-order shift delta/H=-OFFSET.
        bias = np.linalg.lstsq(known, offset_col * OFFSET, rcond=1e-8)[0]
        candidate = None
        # The local tangent may suggest enormous unphysical shifts on poorly
        # conditioned data; refuse extrapolation instead of clipping.
        if np.max(abs(bias)) <= 0.2 and fixed["rank"] == 3:
            shifted = NOMINAL * np.exp(bias)
            candidate = np.array(
                [
                    predict(
                        r[4],
                        r[5],
                        "first"
                        if name == "dual" and i < len(samples["first"])
                        else "second"
                        if name == "dual"
                        else name,
                        0,
                        r[6],
                        r[7],
                        w,
                        shifted,
                    )
                    - r[1]
                    for i, r in enumerate(rows)
                ]
            )
        groups[name] = dict(
            complex_rows=len(rows),
            known_time=fixed,
            shared_offset_unknown=joint,
            offset_column_rms_a=float(np.sqrt(np.mean(offset_col**2))),
            independent_offset_column_rms_a=float(np.sqrt(np.mean(nuisance**2))),
            known_true_offset=residual(true_err),
            wrong_zero_offset=residual(wrong_err),
            tangent_minimum_norm_log_parameter_shift=list(map(float, bias)),
            tangent_shift_is_unique=fixed["rank"] == 3,
            nonlinear_check_at_wrong_time_and_tangent_shift=(
                residual(candidate) if candidate is not None else None
            ),
            tangent_extrapolation_rejected=candidate is None,
        )
    return dict(
        rpm=rpm,
        injection_a=amplitude,
        segments=segment_count,
        max_native_exact_error_a=max(defects),
        max_analytic_fd_column_error_a=max(derivative_errors),
        groups=groups,
    )


def run():
    for name, pin in PINS.items():
        if sha((ROOT / name).read_bytes()) != pin:
            raise ValueError("reviewed dependency differs: " + name)
    rows = [analyze(rpm, a) for rpm in (500, 1500, 3000) for a in (0.0, 0.5)]
    return dict(
        doi=old.DOI,
        previous_exact_pdf_sha256=old.PDF,
        source_pdf_reverified=False,
        source_scope="Official source text Sec2.2 and Fig2, prior Table4 source anchors only.",
        source_url="https://www.mdpi.com/1424-8220/26/3/1072",
        dependency_sha256=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        aperture_delay_over_half_period=OFFSET,
        aperture_delay_s=OFFSET * H,
        bursts_s=list(PHASES),
        pwm_periods_per_burst=BURST_N,
        conditional_10hz_carryover=True,
        original_4800_holds_replayed=False,
        original_numerical_acceptance=False,
        independent_hardware=False,
        rows=rows,
        new_native_segments=sum(r["segments"] for r in rows),
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    path = atom.checked_output(a.output, ROOT, a.verify_only)
    with atom.output_directory(path) as fd:
        raw = (json.dumps(run(), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        atom.checked_output(path, ROOT, a.verify_only)
        atom.same_parent(path, fd)
        if a.verify_only:
            f = os.open(path.name, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_size != len(raw)
                    or (stream.read(len(raw) + 1) != raw)
                ):
                    raise ValueError("exact existing result differs")
            return
        name = ".he-aperture-stage-" + secrets.token_hex(16)
        stage = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            atom.write_stage(stage, raw)
            atom.checked_output(path, ROOT, False)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
