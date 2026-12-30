"""Wu 2026: source-conditioned differential current loop and ideal phase-error witness."""

import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.algorithm_model import compile_model
from oeal.models import MotorParameters
from oeal.paper_source import ingest_source, verify_source

DOI = "10.3390/en19071660"
PDF = "199e96889854fdbbe711c67ea1d0955047361c8bb61d526a76b21a9112594965"
PAGES = {
    "08": "935a8b957c56e397b93a58b2bdffc66b9f9a9966df13c1e60a14b3ff2ef53e6a",
    "09": "6f79df5028a6c4a16557528dc5df7913878be6ef55d5a308e244edd4cbe0d5f7",
    "10": "4a5dd0c07b00a320f4ec1eac21981c053dbd412a042c20a58ec3e479b3c00a33",
    "11": "91e1af88abd6a56bdea47d4fef5eb6c646c10fc8f333dc70343773602aaaa98f",
    "12": "11cd7a4453d44c99becb3ac1b843718f0eeea97005452557fb9db7f771948182",
    "15": "c20086270e9432c02f95ed636a94b7a9be9f27c58df96a51a91e5b44a4fdce5b",
}
R, LD, LQ, T, GAMMA, LAMBDA = 0.000257, 0.000104, 0.000156, 0.0005, 0.25, 0.5
L = (LD + LQ) / 2
P = 9
W_RATED = math.tau * 96
TEXT = "Eq32 typed: y2=y1-g*y0+g*r0 under two sample command-to-current delay."


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path, digest, size=None):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 10_000_000:
        raise ValueError("missing, linked or oversized source")
    raw = path.read_bytes()
    if sha(raw) != digest or (size is not None and len(raw) != size):
        raise ValueError("source identity mismatch")
    return raw


def source(pdf, pages):
    pin(pdf, PDF, 3628194)
    for page, digest in PAGES.items():
        pin(pages / f"page-{page}.png", digest)
    s = ingest_source(pdf, citation=DOI)
    if s["source_sha256"] != PDF or len(s["pages"]) != 19:
        raise ValueError("source identity mismatch")
    return dict(
        status="accepted",
        extractor=s["extractor"],
        page_sha256={str(row["page"]): row["sha256"] for row in s["pages"]},
    )


def compiler():
    h = sha(TEXT.encode())
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI + " typed Eq32",
            source_kind="transcription",
            extractor="utf8",
            source_sha256=h,
            pages=[dict(page=1, text=TEXT, sha256=h)],
        )
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="wu-eq32",
            source_sha256=h,
            period_s=T,
            assumptions=["Scalar axis; exact averaged model, two-sample delay."],
            inputs={"y1": "A", "y0": "A", "g": "1", "r0": "A"},
            parameters={},
            states={},
            equations=[
                dict(
                    name="y2",
                    expr="y1-g*y0+g*r0",
                    unit="A",
                    anchor=dict(page=1, start=0, end=len(TEXT), sha256=h),
                )
            ],
            outputs={"y2": "y2"},
            updates={},
        ),
        src,
    )


def transition(w, ld, lq):
    # Independent power series for full held stationary-frame differential voltage.
    a = np.array(
        [
            [-R / ld, w * lq / ld, 1 / ld, 0],
            [-w * ld / lq, -R / lq, 0, 1 / lq],
            [0, 0, 0, w],
            [0, 0, -w, 0],
        ]
    )
    term = np.eye(4)
    m = term.copy()
    for n in range(1, 45):
        term = term @ (a * T) / n
        m += term
    return m


def b_terms(w):
    a = cmath.exp(-(R + 1j * w * LQ) * T / LD)
    num = cmath.exp(-1j * w * T) - a
    phase = cmath.exp(-1j * w * T)
    literal = phase * num / (R - 1j * w * (LQ - LD))
    independent = phase * num / (R + 1j * w * (LQ - LD))
    average = phase * phase * (-math.expm1(-R * T / L)) / R
    # Independent composite Simpson integration of the frozen-EEMF ODE.
    n = 2048
    dt = T / n

    def integrand(t):
        return cmath.exp(-(R + 1j * w * LQ) * (T - t) / LD - 1j * w * (t + T)) / LD

    integral = (
        dt
        / 3
        * (
            integrand(0)
            + integrand(T)
            + sum((4 if k % 2 else 2) * integrand(k * dt) for k in range(1, n))
        )
    )
    return dict(
        neglected_ratio=abs(w * (LQ - LD)) / R,
        independent_quadrature_relative_error=abs(integral - independent) / abs(independent),
        literal_eq27_relative_error=abs(literal - independent) / abs(independent),
        averaged_eq28_relative_difference=abs(average - independent) / abs(independent),
    )


def closed_case(speed, plant, tune, delay):
    if (
        plant not in ("average", "salient")
        or tune not in ("nominal", "fig7")
        or delay not in (0, 1)
    ):
        raise ValueError("unknown branch")
    if not math.isfinite(speed) or not 0 <= speed <= 1:
        raise ValueError("outside reviewed speed")
    w = W_RATED * speed
    ld, lq = (L, L) if plant == "average" else (LD, LQ)
    rn, ln = (R, L) if tune == "nominal" else (0.7 * R, 1.3 * L)
    an = cmath.exp(-(rn / ln + 1j * w) * T)
    kn = GAMMA * rn / (-math.expm1(-rn * T / ln)) * cmath.exp(2j * w * T)
    cfg = SimpleNamespace(w=w, h=T)
    # Dummy PM flux cancels between the native electrical trajectories.
    motor = MotorParameters(R, ld, lq, 0.1, P, 750.0)
    other = MotorParameters(R, ld, lq, 0.2, P, 750.0)
    prop = transition(w, ld, lq)
    currents = np.zeros(2)
    prev_error = cmd = pending = 0j
    target = 1j
    max_local = max_cancel = max_delta = max_cross = max_u = 0.0
    ideal0 = ideal1 = 0.0
    tail = []
    trace = []
    for k in range(100):
        error = target - complex(*currents)
        cmd += kn * (error - an * prev_error)
        prev_error = error
        applied = pending if delay else cmd
        pending = cmd
        # Command issued at k-1 retains the stationary angle at k-1.
        at = k * T
        stat = applied * cmath.exp(1j * w * (at - delay * T))
        dx = advance_electrical(cfg, motor, currents, at, stat.real, stat.imag, 8)
        zero = advance_electrical(cfg, motor, np.zeros(2), at, 0, 0, 8)
        nxt = dx - zero
        rot = stat * cmath.exp(-1j * w * at)
        exact = (prop @ np.array([*currents, rot.real, rot.imag]))[:2]
        max_local = max(max_local, float(np.linalg.norm(nxt - exact)))
        if k in (0, 5, 99):
            alternate = advance_electrical(cfg, other, currents, at, stat.real, stat.imag, 8)
            base = advance_electrical(cfg, other, np.zeros(2), at, 0, 0, 8)
            max_cancel = max(max_cancel, float(np.linalg.norm(nxt - (alternate - base))))
        currents = nxt
        # Eq32 exact recurrence; first post-hold sample remains zero.
        expected = ideal1
        ideal0, ideal1 = ideal1, ideal1 - GAMMA * ideal0 + GAMMA
        max_delta = max(max_delta, abs(complex(*currents) - 1j * expected))
        max_cross = max(max_cross, abs(currents[0]))
        max_u = max(max_u, abs(cmd))
        if k >= 80:
            tail.append(abs(complex(*currents) - target))
        if k % 5 == 0 or k == 99:
            trace.append([k + 1, *map(float, currents), expected, abs(cmd)])
    return dict(
        speed_fraction=speed,
        plant=plant,
        tune=tune,
        command_delay_samples=delay,
        native_hold_intervals=100,
        independent_defect_a=max_local,
        flux_cancel_defect_a=max_cancel,
        max_ideal_error_a=max_delta,
        max_cross_axis_a=max_cross,
        peak_differential_command_v=max_u,
        terminal_error_a=tail[-1],
        max_tail_error_a=max(tail),
        trace=trace,
    )


def pll(lam, a, count=40):
    # Eq15 acts on third finite difference of a conditional ideal rotor phase.
    phase = [0.5 * a * (k * T) ** 2 for k in range(count)]
    previous = 0.0
    errors = []
    diffs = []
    for k in range(count):
        d = sum(c * phase[k - n] for n, c in enumerate((1, -3, 3, -1)) if k >= n)
        prev = lam * previous + d
        expected = (
            0.0
            if k == 0
            else 0.5 * a * T * T
            if k == 1
            else 0.5 * a * T * T * (lam ** (k - 1) + lam ** (k - 2))
        )
        diffs.append(abs(prev - expected))
        errors.append(prev)
        previous = prev
    return dict(
        lambda_value=lam,
        acceleration_rad_s2=a,
        peak_error_rad=max(map(abs, errors)),
        terminal_error_rad=errors[-1],
        eq19_max_error_rad=max(diffs),
        trace=errors[:12],
    )


def run(pdf, pages):
    intake = source(pdf, pages)
    comp = compiler()
    errors = []
    for y1, y0, r0 in ((0.2, 0.1, 1.0), (-0.5, 0.3, -1.0), (0.0, 0.0, 1.0)):
        out = comp.step(inputs=dict(y1=y1, y0=y0, r0=r0, g=GAMMA), state={})
        errors.append(abs(out["outputs"]["y2"] - (y1 - GAMMA * y0 + GAMMA * r0)))
    # Approximate Fig10 ramp x632–658, conservative endpoints 23–32 px;
    # horizontal scale 30.7 px/100ms. Not raw source trajectory.
    dtheta = (0.10 - 0.03) * W_RATED
    durations = [23 / 30.7 * 0.1, 32 / 30.7 * 0.1]
    acceleration = [dtheta / durations[1], dtheta / durations[0]]
    cases = []
    for speed in (0.0, 0.03, 0.1, 1.0):
        cases.extend(
            closed_case(speed, p, t, d)
            for p, t, d in (
                ("average", "nominal", 1),
                ("average", "fig7", 1),
                ("salient", "nominal", 1),
                ("salient", "fig7", 1),
                ("average", "nominal", 0),
            )
        )
    return dict(
        doi=DOI,
        pdf_sha256=PDF,
        page_png_sha256=PAGES,
        intake=intake,
        scientific_acceptance=False,
        scope=(
            "Conditional differential electrical recurrence and ideal linear PLL; "
            "source HIL display only, no author hardware or full sensorless reproduction."
        ),
        source=dict(
            pwm_hz=2000,
            ts_s=T,
            r_ohm=R,
            ld_h=LD,
            lq_h=LQ,
            rated_rpm=640,
            rated_electrical_hz=96,
            inferred_pole_pairs=P,
            rated_current_rms_a=7270,
            rated_torque_nm=129500,
            j_kg_m2=750,
            gamma=GAMMA,
            lambda_value=LAMBDA,
            figure10_conventional_prose_rad=0.12,
            figure10_inset_proposed_rad=0.00005,
            fig10_conventional_display_positive_rad=0.051,
            fig10_conventional_display_negative_rad=-0.060,
            figure10_proposed_ramp_duration_conditional_s=durations,
            implied_constant_electrical_acceleration_rad_s2=acceleration,
            display_note=(
                "Conventional .12 rad could refer peak-to-peak, inset .00005 not independently "
                "resolved; ramp endpoints approximate; no raw HIL trajectory."
            ),
        ),
        math=dict(
            eq32_compiler_points=len(errors),
            eq32_compiler_max_a=max(errors),
            eq27=[dict(speed_fraction=s, **b_terms(W_RATED * s)) for s in (0.0, 0.03, 0.1, 1.0)],
            eq22_literal_duplicate_id=True,
            eq24_printed_iqd=True,
            pll=[pll(lam, a) for a in acceleration for lam in (0.0, 0.5, 1.0, 1.05)],
        ),
        native=cases,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--pages", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    output_paths(a.output)
    r = run(a.pdf, a.pages)
    raw = (json.dumps(r, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    receipt = dict(
        doi=DOI,
        pdf_sha256=PDF,
        entry_sha256=sha(Path(__file__).read_bytes()),
        result_sha256=sha(raw),
    )
    publish(
        a.output, raw, (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode()
    )


if __name__ == "__main__":
    main()
