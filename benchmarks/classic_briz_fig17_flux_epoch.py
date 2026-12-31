"""Briz Fig17 cancellation-port epoch diagnostic, not author observer replay."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import zipfile
from pathlib import Path

import numpy as np

from oeal.multiphysics import rk4

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1109/28.845057"
PDF_SHA = "4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10"
ARCHIVE_SHA = "474d921d4e03714eb6000e175f8d12ff87a2be33ac23595fa6fcc3273523cf21"
MEMBERS = {
    "README.md": (6260, "f541f26f76960153954d11e361a0f04170ad641700227684873d451459682dcb"),
    "results.json": (162302, "6ec94d08eb2aa321d869153fab2bdfcc245c970590fa777c5e8342b9865a4ee9"),
}
PINS = {
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "docs/classic-briz-fig17-flux-epoch.md": (
        "c7578f049409a96143c3f51054cfb52386547b45c8cfa3cfb87281eab1da9d02"
    ),
}
RS, LS, LM, LR, RR = .82, .0055, .148, .15, .36
TS, BW = .0001, 200.
MODES = ("instantaneous_oracle", "sampled_oracle", "stale_oracle")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(path):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != 3872298:
        raise ValueError("exact unlinked reviewed archive required")
    with p.open("rb") as f:
        raw = f.read(3872299)
    if sha(raw) != ARCHIVE_SHA:
        raise ValueError("reviewed archive differs")
    for name, digest in PINS.items():
        q = ROOT / name
        if q.resolve() != q or sha(q.read_bytes()) != digest:
            raise ValueError("native core differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("duplicate archive names")
        members = {}
        for name, (n, digest) in MEMBERS.items():
            if z.getinfo(name).file_size != n:
                raise ValueError("reviewed member size differs")
            data = z.read(name)
            if sha(data) != digest:
                raise ValueError("reviewed member differs")
            members[name] = data
    r = json.loads(members["results.json"])
    if r["source_pdf_sha256"] != PDF_SHA:
        raise ValueError("historical PDF identity differs")
    return r


def matrices(w, slip, mode):
    if mode not in MODES:
        raise ValueError("unreviewed cancellation epoch")
    b = LM / LR * (RR / LR - 1j * (w - slip))
    coupling = 0j if mode == MODES[0] else b
    # Perturbation about unspecified steady state; dimensionally consistent Eq10.
    A = np.array([
        [-RS / LS - 1j * w, coupling / LS],
        [LM / LR * RR, -RR / LR - 1j * slip],
    ], dtype=complex)
    return A, b


def exact_map(A, dt):
    # Independent spectral variation-of-constants for held input.
    eig, V = np.linalg.eig(A)
    F = (V * np.exp(eig * dt)) @ np.linalg.inv(V)
    G = np.linalg.solve(A, F - np.eye(2))
    return F, G


def trajectory(fe, kind, mode, substeps):
    if fe not in (60, 160) or kind not in ("classic", "complex") or substeps not in (4, 8):
        raise ValueError("unreviewed Fig17 conditional case")
    w = math.tau * fe
    # Zero slip is a declared comparison, not measured or author-identified.
    A, b = matrices(w, 0., mode)
    h = TS / substeps
    F, G = exact_map(A, h)
    kp = math.tau * BW * LS
    gain = math.tau * BW * RS + (1j * w * kp if kind == "complex" else 0j)
    states = [np.zeros(2, dtype=complex) for _ in range(2)]
    integrals = [0j, 0j]
    stale = [0j, 0j]
    actual = []
    max_current = max_flux = max_residual_voltage = 0.
    max_pi = max_total = 0.
    for tick in range(1000):
        ref = 0j if tick < 100 else -25j
        drive = []
        for j, q in enumerate(states):
            err = ref - q[0]
            command = kp * err + integrals[j]
            hold_flux = stale[j] if mode == MODES[2] else q[1]
            if j == 0:
                max_pi = max(max_pi, abs(command))
            if mode != MODES[0]:
                command -= b * hold_flux
            drive.append((np.array([command / LS, 0j]), hold_flux))
            integrals[j] += TS * gain * err
            stale[j] = q[1]
            if j == 0:
                total = command - b * q[1] if mode == MODES[0] else command
                max_total = max(max_total, abs(total))
        for step in range(substeps):
            u0, hold_flux = drive[0]
            u1, _ = drive[1]
            states[0] = rk4(lambda _, s, u0=u0: A @ s + u0, tick * TS + step * h, states[0], h)
            states[1] = F @ states[1] + G @ u1
            i, lam = states[0]
            max_current = max(max_current, abs(i - states[1][0]))
            max_flux = max(max_flux, abs(lam - states[1][1]))
            if mode != MODES[0]:
                max_residual_voltage = max(max_residual_voltage, abs(b * (lam - hold_flux)))
            if mode == MODES[0]:
                max_total = max(max_total, abs(u0[0] * LS - b * lam))
            actual.append(i)
    return np.asarray(actual), dict(
        mode=mode, substeps=substeps, native_steps=len(actual),
        max_native_reference_current_A=max_current, max_native_reference_flux_Wb=max_flux,
        max_sampled_cancellation_residual_V=max_residual_voltage,
        max_native_pi_command_V=max_pi,
        max_sampled_total_voltage_oracle_V=max_total,
    )


def run(archive):
    previous = source(archive)
    results = []
    # Same-state sign and timing witnesses, no additional source trajectory.
    for fe in (60, 160):
        A, b = matrices(math.tau * fe, 0., MODES[1])
        ideal, _ = matrices(math.tau * fe, 0., MODES[0])
        x = np.array([1+2j, .03-.04j])
        y = .01-.02j
        full = A @ x
        correct = full[0] - b * x[1] / LS
        stale = full[0] - b * y / LS
        wrong = full[0] + b * x[1] / LS
        if (abs(correct - (ideal @ x)[0]) > 1e-10
                or abs(stale-correct-b*(x[1]-y)/LS) > 1e-10
                or abs(wrong-correct-2*b*x[1]/LS) > 1e-10):
            raise ValueError("cancellation sign or sample identity differs")
    for fe in (60, 160):
        for kind in ("classic", "complex"):
            key = f"{kind}{fe}"
            s = previous["source"][key]
            rows = []
            traces = {}
            for mode in MODES:
                coarse, row = trajectory(fe, kind, mode, 4)
                fine, review = trajectory(fe, kind, mode, 8)
                traces[mode] = fine
                # End of each base 100us interval, same physical epoch.
                row["refinement_current_error_A"] = float(np.max(abs(coarse - fine[1::2])))
                row["fine"] = review
                # Archived feature window 0.01..0.05 inclusive; no pixel re-extraction.
                window = fine[799:4000]
                val = float(min(window.imag))
                row["minimum_q_A"] = val
                row["prior_display_minimum_A"] = s["ink_minimum_A"]
                row["prior_display_two_pixel_margin_A"] = s["two_pixel_current_A"]
                row["minimum_within_prior_display_margin"] = (
                    abs(val - s["ink_minimum_A"]) <= s["two_pixel_current_A"]
                )
                rows.append(row)
            for row in rows:
                row["max_current_delta_from_instantaneous_A"] = float(np.max(abs(
                    traces[row["mode"]] - traces[MODES[0]]
                )))
                row["max_q_delta_from_instantaneous_A"] = float(np.max(abs(
                    (traces[row["mode"]] - traces[MODES[0]]).imag
                )))
            results.append(dict(frequency_hz=fe, controller=kind, rows=rows))
    return dict(
        doi=DOI, prior_pdf_sha256=PDF_SHA, prior_archive_sha256=ARCHIVE_SHA,
        runner_sha256=sha(Path(__file__).read_bytes()), code_pins=PINS,
        source_pdf_reverified=False, prior_archive_replay=False, source_step_assumed_A=-25,
        source_initial_synchronous_hz=[60,160], synthetic_fixed_slip_hz=0.,
        conditional_clock_s=TS, mode_names=list(MODES), cases=results,
        original_numerical_acceptance=False, independent_hardware=False,
        actual_flux_observer_replayed=False,
        same_state_sign_negative_checked=True,
        scope="conditional perturbation, exact rotor-flux oracle; no actual observer or hardware",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().archive), sort_keys=True, indent=2, allow_nan=False))
