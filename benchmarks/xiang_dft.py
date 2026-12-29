"""Xiang et al. 2026. A bounded native test of Eqs. 7–14 and Table 2 only."""

import argparse
import cmath
import math
from pathlib import Path

import numpy as np

from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    digest,
    equation,
    publish,
    replay,
    reviewed,
)
from oeal import multiphysics
from oeal.models import MotorParameters, PMSMInput, PMSMState, pmsm, state_derivative
from oeal.paper_pipeline import MAX_TICKS

DOI = "10.3390/electronics15122722"
SOURCE = PAPER / "xiang_dft.md"
SHA = "216c27dd851a171d9b91f9b12a7f10edb5c4671ec8ba4359d13b87e48836ed75"
R, L, FS, F = 2.0, 1.2e-3, 10_000, 200
W = math.tau * F
MOTOR = MotorParameters(R, L, L, 1.2, 4, 2.8e-6)
TERMS = {"ur": "V", "ui": "V", "ir": "A", "ii": "A", "up": "V", "ip": "A"}
# Decimal strings preserve the reported precision for the rounding check.
TABLE_2 = (
    ("0.6657", "2.461", "1.983", "1.216"),
    ("0.6224", "2.6395", "2.145", "1.297"),
    ("0.6064", "2.784", "2.288", "1.263"),
    ("0.5926", "2.967", "2.461", "1.319"),
    ("0.5819", "3.171", "2.6495", "1.387"),
    ("0.5746", "3.452", "2.897", "1.493"),
)
CASES = {
    "coherent": (1000, 1000, 0.32),
    "long_window": (20000, 300, 2.10),
    "leakage": (1024, 1000, 0.32),
    "startup": (1000, 1000, 0.32),
    "noisy": (1000, 1000, 0.32),
    "stale": (1000, 1000, 0.32),
    "held": (1000, 1000, 0.32),
}


def source():
    return reviewed(SOURCE, DOI + " Eqs. 7–14, Table 1 and Table 2, Xiang, Zhou and Wang", SHA)


def specification(src, n, ratio=False):
    """Stateless normalized terms at each tick, then one output at the window boundary."""
    if n not in {count for count, _, _ in CASES.values()}:
        raise ValueError("unreviewed DFT length")
    if ratio:
        units = {"den": "A**2", "r_est": "V/A", "l_est": "V*s/A"}
        args = {"ur": "V", "ui": "V", "ir": "A", "ii": "A"}
        params = {"omega": dict(value=W, unit="1/s")}
    else:
        units = TERMS
        args = {"u": "V", "i": "A", "c": "1", "s": "1"}
        params = {"count": dict(value=n, unit="1")}
    equations = []
    for name, unit in units.items():
        prefix = name + " = "
        text = src["pages"][0]["text"]
        line = next(line for line in text.splitlines() if line.startswith(prefix))
        equations.append(equation(src, prefix, name, line[len(prefix) :], unit))
    return dict(
        schema="oeal.algorithm-spec/1",
        id=f"xiang_{'estimate' if ratio else 'terms'}_{n}",
        source_sha256=SHA,
        period_s=(n if ratio else 1) / FS,
        assumptions=[
            "Single rectangular window, aligned u and i, no trained compensator.",
            "Oscillator and summation are external. Only use nonzero current phasors.",
        ],
        inputs=args,
        parameters=params,
        states={},
        equations=equations,
        outputs={k: k for k in units if k != "den"},
        updates={},
    )


def simulate(name, substeps=4):
    """Eq. 7 with ideal continuously updated cross-coupling cancellation in native dq."""
    n, rpm, phase = CASES[name]
    speed = math.tau * rpm / 60
    we = speed * MOTOR.pole_pairs
    t = np.arange(n) / FS
    voltage = 5 * np.cos(W * t + phase)
    # Independent solution of scalar forced RL dynamics, continuous and ZOH variants.
    decay = math.exp(-R / (FS * L))
    z = R + 1j * W * L if name != "held" else R * (cmath.exp(1j * W / FS) - decay) / (1 - decay)
    exact = (5 * np.exp(1j * (W * t + phase)) / z).real
    if name == "startup":
        exact -= exact[0] * np.exp(-R * t / L)
    current = np.zeros((n, 2))
    current[0, 0] = exact[0]
    dt = 1 / (FS * substeps)
    held = 0.0

    def derivative(time, state):
        u = held if name == "held" else 5 * math.cos(W * time + phase)
        d, q = state
        command = PMSMInput(u - we * L * q, we * (L * d + MOTOR.flux_linkage_wb), 0)
        dx = state_derivative(PMSMState(d, q, speed, speed * time), command, MOTOR)
        return np.array([dx.id_a, dx.iq_a])

    for k in range(n - 1):
        held = voltage[k]
        x = current[k]
        for j in range(substeps):
            x = multiphysics.rk4(derivative, t[k] + j * dt, x, dt)
        current[k + 1] = x
    measured = current[:, 0].copy()
    if name == "noisy":
        measured += np.random.default_rng(31).normal(0, 0.1, n)
    if name == "stale":
        # Periodic steady state. A circular shift gives the previous current sample.
        measured = np.roll(measured, 1)
    qv = we * (L * current[:, 0] + MOTOR.flux_linkage_wb)
    return np.column_stack((t, voltage, current, measured, exact, qv))


def _window(root, name, src, raw, runs):
    n = len(raw)
    k = F * n // FS
    phase = math.tau * k * np.arange(n) / n
    values = zip(raw[:, 1], raw[:, 4], np.cos(phase), np.sin(phase), strict=True)
    samples = [dict(u=float(u), i=float(i), c=float(c), s=float(s)) for u, i, c, s in values]
    terms = []
    # Respect the CLI tick bound. The oscillator uses the absolute sample number.
    for offset in range(0, n, MAX_TICKS):
        key = f"{name}_{offset}"
        receipt, fields, rows = replay(
            root / key, SOURCE, src, specification(src, n), samples[offset : offset + MAX_TICKS]
        )
        runs[key] = dict(receipt=receipt, window_start_tick=offset, window_samples=n)
        terms.extend(np.array(rows)[:, [fields.index("output." + col) for col in TERMS]])
    totals = dict(zip(TERMS, map(math.fsum, zip(*terms, strict=True)), strict=True))
    u = complex(totals["ur"], totals["ui"])
    i = complex(totals["ir"], totals["ii"])
    if abs(i) < 1e-10:
        raise ValueError("unobservable injection")
    key = name + "_estimate"
    estimate = {key: totals[key] for key in ("ur", "ui", "ir", "ii")}
    receipt, fields, rows = replay(root / key, SOURCE, src, specification(src, n, True), [estimate])
    runs[key] = dict(receipt=receipt, window_end_s=n / FS)
    resistance = rows[0][fields.index("output.r_est")]
    inductance = rows[0][fields.index("output.l_est")]
    fft = np.fft.rfft(raw[:, [1, 4]], axis=0)[k] / n
    phasor_error = float(max(abs(fft - [u, i])))
    ratio = fft[0] / fft[1]
    literal = complex(u.real, totals["up"]) / complex(i.real, totals["ip"])
    angle = math.atan(u.imag / u.real) - math.atan(i.imag / i.real)
    angle2 = math.atan2(u.imag, u.real) - math.atan2(i.imag, i.real)
    least = np.column_stack([np.cos(W * raw[:, 0]), -np.sin(W * raw[:, 0]), np.ones(n)])
    fitted = np.linalg.lstsq(least, raw[:, [1, 4]], rcond=None)[0]
    true_freq = fitted[0] + 1j * fitted[1]
    return dict(
        samples=n,
        speed_rpm=CASES[name][1],
        phase_rad=CASES[name][2],
        bin=k,
        cycles=n * F / FS,
        phasors=totals,
        r_ohm=resistance,
        l_h=inductance,
        max_fft_difference=phasor_error,
        max_ratio_error_ohm=abs(complex(resistance, W * inductance) - complex(ratio)),
        positive_sine_l_h=literal.imag / W,
        atan_r_ohm=abs(u / i) * math.cos(angle),
        atan2_r_ohm=abs(u / i) * math.cos(angle2),
        true_frequency_fit_r_ohm=float((true_freq[0] / true_freq[1]).real),
        max_native_error_a=float(abs(raw[:, 2] - raw[:, 5]).max()),
        max_q_a=float(abs(raw[:, 3]).max()),
        max_q_voltage_v=float(abs(raw[:, 6]).max()),
    )


def table_audit():
    def bounds(text):
        half = 0.5 * 10 ** (-len(text.split(".")[1]))
        return float(text) - half, float(text) + half

    result = []
    for dead_time, printed in enumerate(TABLE_2):
        (a, b), (v, w), (r0, r1), (l0, l1) = map(bounds, printed)
        # Phase in the first quadrant. Compare the complete rounding intervals.
        rmin, rmax = v * math.cos(b), w * math.cos(a)
        lmin, lmax = v * math.sin(a) * 1000 / W, w * math.sin(b) * 1000 / W
        result.append(
            dict(
                dead_time_us=dead_time,
                printed=printed,
                r_range_ohm=[rmin, rmax],
                l_range_mh=[lmin, lmax],
                r_overlap=max(r0, rmin) <= min(r1, rmax),
                l_overlap=max(l0, lmin) <= min(l1, lmax),
            )
        )
    return result


def run(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    src = source()
    runs, streams, checks, results = {}, {}, {}, {}
    for name in CASES:
        raw = simulate(name)
        streams[name] = archive_stream(
            folder,
            name,
            "time_s injection_v id_a iq_a sampled_a analytic_a decoupling_q_v",
            raw,
            "Aligned at k/10000 s. sampled_a is the DFT input. No post-window sample."
            " Continuous injection except the held case. Noise and delay are synthetic.",
        )
        result = results[name] = _window(folder, name, src, raw, runs)
        checks[name + "_plant"] = result["max_native_error_a"] < 2e-6 and result["max_q_a"] < 1e-10
        checks[name + "_fft"] = (
            result["max_fft_difference"] < 1e-10 and result["max_ratio_error_ohm"] < 1e-10
        )
        checks[name + "_atan2"] = abs(result["atan2_r_ohm"] - result["r_ohm"]) < 1e-10
        if name in ("coherent", "long_window"):
            checks[name + "_rl"] = abs(result["r_ohm"] - R) < 1e-6 and abs(result["l_h"] - L) < 1e-9
            checks[name + "_reject_sine_sign"] = result["positive_sine_l_h"] < 0
        else:
            checks[name + "_bias_observed"] = abs(result["r_ohm"] - R) > 1e-5
    checks["reject_wrong_quadrant"] = results["long_window"]["atan_r_ohm"] < 0
    checks["frequency_fit"] = abs(results["leakage"]["true_frequency_fit_r_ohm"] - R) < 1e-6
    audit = table_audit()
    checks["table2_r"] = all(row["r_overlap"] for row in audit)
    checks["table2_l"] = all(row["l_overlap"] for row in audit)
    settings = dict(
        source_sha256=SHA,
        frequency_hz=F,
        sampling_hz=FS,
        amplitude_v=5,
        substeps=4,
        motor=vars(MOTOR),
        model="Synthetic injection port only, perfect continuous decoupling and fixed speed.",
        results=results,
        table2=audit,
        table_columns=["phase_rad", "ratio_v_per_a", "R_ohm", "L_mH"],
        native_modules_sha256={x.__name__: digest(x.__file__) for x in (multiphysics, pmsm)},
        noise="PCG64 seed 31, synthetic iid 0.1 A standard deviation.",
        windows="One window per case. Two stateless 10000-tick batches share the long window.",
    )
    blockers = [
        "No original raw windows, training data, separate holdout, FFNN weights or trained biases.",
        "No sensorless observer, PWM nonlinearity or physical test. No bus feasibility assumed.",
        "Eq. 8 at 200 Hz disagrees with some Table 2 rounding intervals. Averaging unknown.",
    ]
    return publish(folder, Path(__file__), DOI, runs, streams, settings, blockers, checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
