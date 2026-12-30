"""Kim/Han 2026 source-scoped carrier sampling and voltage-conservation witness."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.algorithm_model import compile_model
from oeal.models import MotorParameters
from oeal.paper_source import ingest_source, verify_source
from oeal.transforms import clarke, inverse_clarke, inverse_park

DOI = "10.3390/electronics15163510"
PDF_SHA = "345fd38cb15071fea865b29f75afbd8cddc6a41247f23628bcaf595796604d3b"
BUS, TS, TMIN, DEAD = 300.0, 200e-6, 7e-6, 0.7e-6
R, LD, LQ, FLUX, P = 0.9, 0.0094, 0.0181, 0.183, 4
W = math.tau * 90 / 60 * P
MOTOR = MotorParameters(R, LD, LQ, FLUX, P, 1.0)  # fixed speed; inertia unused
VQ_MIN = TMIN / (TS / 2) * (2 * BUS / 3) * math.sin(math.pi / 3)
SOURCE_TEXT = (
    "Eq13: q=0.5*vmin*vh/vref.\n"
    "Eq14 printed: d=sqrt(vh**2-q).\n"
    "Independent dimensional candidate: d=sqrt(vh**2-q**2).\n"
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def compile_geometry(literal=False):
    h = sha(SOURCE_TEXT.encode())
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI + " p14 typed review",
            source_kind="transcription",
            extractor="utf8",
            source_sha256=h,
            pages=[dict(page=1, text=SOURCE_TEXT, sha256=h)],
        )
    )

    def eq(name, expr, line):
        word = SOURCE_TEXT.splitlines()[line]
        start = SOURCE_TEXT.index(word)
        return dict(
            name=name,
            unit="V**2" if name == "radicand" else "V",
            expr=expr,
            anchor=dict(page=1, start=start, end=start + len(word), sha256=sha(word.encode())),
        )

    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="kim-rvi-geometry",
            source_sha256=h,
            period_s=TS,
            assumptions=["Geometry only"],
            inputs={"vmin": "V", "vh": "V", "vref": "V"},
            parameters={},
            states={},
            equations=[
                eq("q", "0.5*vmin*vh/vref", 0),
                eq("radicand", "vh**2-q" if literal else "vh**2-q**2", 1 if literal else 2),
            ],
            outputs={"q": "q", "radicand": "radicand"},
            updates={},
        ),
        src,
    )


def rvi_geometry(vh, reference, angle):
    if not math.isfinite(vh) or not math.isfinite(reference) or vh <= 0 or reference <= 0:
        raise ValueError("invalid amplitude")
    if angle not in (60, 180, 300):
        raise ValueError("not source RVI rotation")
    q = 0.5 * VQ_MIN * vh / reference
    if q > vh:
        raise ValueError("nonreal geometric amplitude")
    d = math.sqrt(vh * vh - q * q)
    h = np.array(inverse_park(d, q, math.radians(angle)))
    return h, q, math.sqrt(vh * vh - q) if vh * vh >= q else None


def half_schedule(voltage, measure=False, offset=False, polarity="below"):
    """Ideal carrier-comparator holds. No silent radial limiter."""
    if polarity not in ("below", "above_inverted_threshold"):
        raise ValueError("unreviewed comparator convention")
    pole = np.array(inverse_clarke(*voltage))
    if polarity == "above_inverted_threshold":
        pole = -pole
    common = BUS / 2 - max(pole) if offset else -(max(pole) + min(pole)) / 2
    duties = 0.5 + (pole + common) / BUS
    if duties.min() < -1e-12 or duties.max() > 1 + 1e-12:
        raise ValueError("half-carrier voltage infeasible")
    levels = sorted(set(np.clip(np.r_[0.0, duties, 1.0], 0.0, 1.0)))
    segments = []
    for lower, upper in zip(levels[:-1], levels[1:], strict=True):
        if upper - lower < 1e-13:
            continue
        state = tuple(int(d > (lower + upper) / 2) for d in duties)
        if polarity == "above_inverted_threshold":
            state = tuple(1 - v for v in state)
        segments.append((state, (upper - lower) * TS / 2))
    if measure:
        segments.reverse()
    volt = sum(np.array(clarke(*s)[:2]) * BUS * d for s, d in segments)
    if np.linalg.norm(volt - voltage * TS / 2) > 1e-11:
        raise ValueError("half carrier average voltage identity failed")
    return segments


def acquisition(comp, meas, theta, load, offset, adc, early=False, polarity="below"):
    """Actual native switched-state trajectory at source 90rpm with conditional ADC."""
    from scipy.integrate import solve_ivp

    cs = half_schedule(comp, polarity=polarity)
    ms = half_schedule(meas, measure=True, offset=offset, polarity=polarity)
    active = [(s, d) for s, d in ms if sum(s) in (1, 2)]
    if len(active) != 2 or min(d for _, d in active) < TMIN - 1e-12:
        return {"status": "sampling_window_reject", "active_us": [d * 1e6 for _, d in active]}
    if not 0 < adc < TMIN - DEAD:
        raise ValueError("ADC split not physically admissible")
    i = np.array([0.0, load * math.sqrt(2) * 2.97])
    oracle = i.copy()
    time = theta / W
    start = time
    midpoint = None
    samples = []
    switches = 0
    parity = 0.0
    conserved = np.zeros(2)
    for measure, seq in ((False, cs), (True, ms)):
        for state, duration in seq:
            u = np.array(clarke(*state)[:2]) * BUS
            conserved += u * duration
            is_active = measure and sum(state) in (1, 2)
            intervals = [duration]
            if is_active:
                # End minus aperture, or first valid-window conventional trigger.
                trigger = TMIN - adc if early and not samples else duration - adc
                intervals = [trigger, duration - trigger]
            for index, dt in enumerate(intervals):
                i = advance_electrical(SimpleNamespace(w=W, h=dt), MOTOR, i, time, *u, 4)

                def rhs(t, x, u=u):
                    cos, sin = math.cos(W * t), math.sin(W * t)
                    vd, vq = u[0] * cos + u[1] * sin, -u[0] * sin + u[1] * cos
                    return [
                        (vd - R * x[0] + W * LQ * x[1]) / LD,
                        (vq - R * x[1] - W * (LD * x[0] + FLUX)) / LQ,
                    ]

                oracle = solve_ivp(rhs, (time, time + dt), oracle, rtol=1e-11, atol=1e-13).y[:, -1]
                parity = max(parity, float(np.max(abs(i - oracle))))
                time += dt
                switches += 1
                if is_active and index == 0:
                    abc = inverse_clarke(*inverse_park(*i, W * time))
                    samples.append([state, float(np.dot(state, abc)), time - start, abc])
        if not measure:
            midpoint = np.array(inverse_clarke(*inverse_park(*i, W * time)))
    require = np.array([samples[0][0], samples[1][0], [1, 1, 1]])
    estimated = np.linalg.solve(require, [samples[0][1], samples[1][1], 0.0])
    independent = np.linalg.solve(require, [np.dot(s[0], midpoint) for s in samples] + [0.0])
    return dict(
        status="complete",
        active_us=[d * 1e6 for _, d in active],
        sample_us=[s[2] * 1e6 for s in samples],
        midpoint_error_a=float(np.max(abs(estimated - midpoint))),
        second_epoch_error_a=float(np.max(abs(estimated - samples[1][3]))),
        sample_spacing_us=(samples[1][2] - samples[0][2]) * 1e6,
        same_epoch_kcl_error_a=float(np.max(abs(independent - midpoint))),
        independent_current_error_a=parity,
        native_subholds=switches,
        voltage_balance_error_vs=float(np.max(abs(conserved - (comp + meas) * TS / 2))),
        estimated_abc=estimated.tolist(),
        midpoint_abc=midpoint.tolist(),
    )


def run(pdf):
    with Path(pdf).open("rb") as f:
        data = f.read(20 * 1024**2 + 1)
    if sha(data) != PDF_SHA:
        raise ValueError("exact original PDF required")
    try:
        source = ingest_source(pdf, citation=DOI + " publisher PDF")
        intake = dict(status="accepted", pages=len(source["pages"]))
    except ValueError as exc:
        intake = dict(status="rejected", reason=str(exc))
    try:
        compile_geometry(True)
    except ValueError as exc:
        rejected = str(exc)
    else:
        raise ValueError("literal dimensionally inconsistent Eq14 unexpectedly admitted")
    compiler = compile_geometry()
    rows = []
    geometry = []
    for reference in (25.0, 50.0, 75.0):
        for actual in (25.0, 50.0, 75.0):
            for angle in (60, 180, 300):
                h, q, d_literal = rvi_geometry(actual, reference, angle)
                u = compiler.step({"vmin": VQ_MIN, "vh": actual, "vref": reference}, {})["outputs"]
                schedule = half_schedule(2 * h, measure=True, offset=True)
                active = [d * 1e6 for s, d in schedule if sum(s) in (1, 2)]
                geometry.append(
                    dict(
                        reference_v=reference,
                        actual_v=actual,
                        rotation_deg=angle,
                        active_us=active,
                        sampling_feasible=bool(min(active) >= 7 - 1e-9),
                        candidate_norm_v=float(np.linalg.norm(h)),
                        literal_numeric_norm_v=math.hypot(q, d_literal),
                        compiler_error_v=abs(
                            math.sqrt(u["radicand"]) - math.sqrt(actual**2 - q * q)
                        )
                        + abs(u["q"] - q),
                    )
                )
    for load in (0.0, 0.5, 1.0):
        for theta_deg in range(0, 360, 30):
            theta = math.radians(theta_deg)
            iq = load * math.sqrt(2) * 2.97
            fundamental = np.array(inverse_park(-W * LQ * iq, R * iq + W * FLUX, theta))
            # Separately test the exact source Eq7/8 and Eq11/12 commands.
            for rotation in (60, 180, 300):
                h, _, _ = rvi_geometry(50.0, 50.0, rotation)
                for method, meas, comp in (
                    ("rvi", 2 * h, 2 * fundamental),
                    (
                        "pvi",
                        2
                        * BUS
                        / 3
                        * (TMIN / (TS / 2))
                        * np.array(
                            [
                                math.cos(theta) + math.cos(theta + math.pi / 3),
                                math.sin(theta) + math.sin(theta + math.pi / 3),
                            ]
                        ),
                        None,
                    ),
                ):
                    if method == "pvi":
                        if rotation != 60 or theta_deg % 60:
                            continue
                        pvi = 50 * np.array([math.cos(theta), math.sin(theta)])
                        comp = 2 * (fundamental + pvi) - meas
                    for adc in (1e-6, 3e-6):
                        for label, offset, early in (
                            ("centered", False, False),
                            ("source_offset", True, False),
                            ("source_offset_early_first", True, True),
                        ):
                            for polarity in ("below", "above_inverted_threshold"):
                                out = acquisition(
                                    comp, meas, theta, load, offset, adc, early, polarity
                                )
                                rows.append(
                                    dict(
                                        method=method,
                                        load_fraction=load,
                                        theta_deg=theta_deg,
                                        rotation_deg=rotation,
                                        adc_us=adc * 1e6,
                                        branch=label,
                                        polarity=polarity,
                                        **out,
                                    )
                                )

    return dict(
        doi=DOI,
        source_sha256=PDF_SHA,
        source_bytes=len(data),
        intake=intake,
        literal_eq14_compiler_rejection=rejected,
        candidate_spec_sha256=compiler.description["spec_sha256"],
        vmin_q_v=VQ_MIN,
        geometry=geometry,
        rows=rows,
        source_reported_sim_position_error_deg={"pvi": [43.0, 0.006], "rvi": [39.0, 0.6]},
        source_reported_artificial_position_deg={
            "applied": [50.0, -50.0],
            "reported_error_rad": [-0.8, 0.8],
        },
        limitations="No actual ADC split, demodulation/filter gains, raw current, or PLL.",
        hardware_acceptance=False,
        scientific_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    result = run(args.pdf)
    with args.output.open("x") as f:
        f.write(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
    receipt = dict(
        schema="oeal.kim-single-shunt/1",
        doi=DOI,
        source_sha256=PDF_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        result_sha256=sha(args.output.read_bytes()),
        hardware_acceptance=False,
        scientific_acceptance=False,
    )
    with args.output.with_suffix(".receipt.json").open("x") as f:
        f.write(json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n")
    print(receipt["result_sha256"])


if __name__ == "__main__":
    main()
