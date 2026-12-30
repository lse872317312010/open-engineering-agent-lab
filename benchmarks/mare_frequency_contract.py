"""Source-pinned generic servo position transfer and sampling-lag definition audit."""

import argparse
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

import numpy as np

from benchmarks import reproduce_hu_fscd as hu

DOI = "10.3390/aerospace9060314"
SOURCE = "https://www.mdpi.com/2226-4310/9/6/314"
PDF_SHA = "56f35bfada94932239db6df11be193d8a7094491ae35950de39b58d9fab2aa9c"
PDF_BYTES = 4799815
HU_SHA = "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
ROOT = Path(__file__).resolve().parents[1]
HALF_POWER = 1 / math.sqrt(2)
CLOCK = "continuous_time_normalized_no_sample_clock"
AXIS = "omega_over_omega_n_dimensionless"


@dataclass(frozen=True)
class Case:
    damping: float
    gain: float


CASES = MappingProxyType(
    {
        # Separately printed Figure 4 scalars, combined only as a diagnostic.
        "text_pair_conditional": Case(0.54, 0.58),
        # A separate chart-like candidate, NOT a source-corrected operating point.
        "chart_gain_candidate": Case(0.58, 0.287),
        # Figure 4 comparison at zeta=1.3: product of reported dimensionless
        # magnitude crossing and Fig.4 stated loop-gain/frequency ratio. Prose
        # divides by that ratio, an incompatible alternative retained separately.
        "ip_1p3_chart_ratio": Case(1.3, 0.1601 * 0.723),
        "ip_1p3_literal_divide": Case(1.3, 0.1601 / 0.723),
    }
)


@dataclass(frozen=True)
class FrequencySweep:
    case: str
    transfer: str
    axis: str
    clock: str
    source_sha256: str
    omega: np.ndarray
    response: np.ndarray


def require(value, reason):
    if not value:
        raise ValueError(reason)


def source_bytes(path):
    path = Path(path).absolute()
    require(
        path.resolve() == path
        and path.is_file()
        and not path.is_symlink()
        and path.stat().st_size == PDF_BYTES,
        "exact local Maré source PDF required",
    )
    raw = path.read_bytes()
    require(
        raw.startswith(b"%PDF-")
        and len(raw) == PDF_BYTES
        and hashlib.sha256(raw).hexdigest() == PDF_SHA,
        "Maré source hash differs",
    )


def transfer(case, omega, kind):
    """From Eq5, zero external load, ideal sensor/unsaturated I-P servo.

    p = physical s / speed-loop omega_n; here p = j*omega_bar.
    Eq9's written repeated omega-bar factors do not redefine normalized p.
    """
    require(case in CASES and kind in {"tracking", "open_loop"}, "unknown frequency transfer")
    m = CASES[case]
    p = 1j * np.asarray(omega)
    den = p * (1 + 2 * m.damping * p + p * p)
    return m.gain / (den + (m.gain if kind == "tracking" else 0))


def sweep(case, kind):
    # This is analytic frequency sampling (not ADC/PWM or time-domain sweep).
    w = np.linspace(0.0001, 3.0, 30000)
    return FrequencySweep(case, kind, AXIS, CLOCK, PDF_SHA, w, transfer(case, w, kind))


def _check(s):
    require(type(s) is FrequencySweep, "untyped CSV/array is not frequency evidence")
    require(
        type(s.case) is str
        and s.case in CASES
        and type(s.transfer) is str
        and s.transfer in {"tracking", "open_loop"}
        and s.axis == AXIS
        and s.clock == CLOCK
        and s.source_sha256 == PDF_SHA,
        "source/transfer/axis/clock scope differs",
    )
    w, h = s.omega, s.response
    require(
        isinstance(w, np.ndarray)
        and isinstance(h, np.ndarray)
        and w.ndim == h.ndim == 1
        and len(w) == len(h) == 30000
        and np.isrealobj(w)
        and np.iscomplexobj(h)
        and np.isfinite(w).all()
        and np.isfinite(h).all()
        and np.array_equal(w, np.linspace(0.0001, 3.0, 30000))
        and np.all(np.diff(w) > 0),
        "unreviewed or nonfinite frequency samples",
    )
    require(
        np.array_equal(h, transfer(s.case, w, s.transfer)),
        "typed response differs from exact source transfer",
    )
    return w, h


def measure(s, metric):
    w, h = _check(s)
    if metric == "tracking_phase_45":
        require(s.transfer == "tracking", "tracking phase requires tracking transfer")
        y = np.unwrap(np.angle(h)) * 180 / math.pi
        candidates = np.flatnonzero((y[:-1] >= -45) & (y[1:] < -45))
        require(len(candidates) == 1, "ambiguous/missing downward phase crossing")
        i = int(candidates[0])
        u = (-45 - y[i]) / (y[i + 1] - y[i])
        return float(w[i] + u * (w[i + 1] - w[i])), -45.0
    if metric == "tracking_half_power":
        require(s.transfer == "tracking", "half-power requires tracking transfer")
        threshold = HALF_POWER
    elif metric == "open_loop_unity":
        require(s.transfer == "open_loop", "unity crossover requires open-loop transfer")
        threshold = 1.0
    else:
        raise ValueError("unknown frequency metric")
    magnitude = np.abs(h)
    candidates = np.flatnonzero((magnitude[:-1] >= threshold) & (magnitude[1:] < threshold))
    require(len(candidates) == 1, "ambiguous/missing downward magnitude crossing")
    return hu.crossing(w, h, threshold)


def _positive_real(roots):
    return [float(x.real) for x in roots if abs(x.imag) < 1e-9 and x.real > 0]


def reference(case):
    """Independent real-polynomial equations for each crossing, not grid interpolation."""
    m = CASES[case]
    d, g = m.damping, m.gain
    phi = [
        x
        for x in _positive_real(np.roots([1.0, -2 * d, -1.0, g]))
        if g - 2 * d * x * x > 0 and x - x**3 > 0
    ]
    hp = _positive_real(np.roots([1.0, 4 * d * d - 2.0, 1.0 - 4 * d * g, -g * g]))
    unity = _positive_real(np.roots([1.0, 4 * d * d - 2.0, 1.0, -g * g]))
    require(len(phi) == len(hp) == len(unity) == 1, "independent crossing is nonunique")
    w_phi, w_hp, w_unity = phi[0], math.sqrt(hp[0]), math.sqrt(unity[0])
    # Independently evaluate complex phases from real/imaginary polynomials.
    pm = 180 - math.degrees(math.atan2(w_unity - w_unity**3, -2 * d * w_unity**2))
    return w_phi, w_hp, w_unity, pm


def crossings(case):
    tr, op = sweep(case, "tracking"), sweep(case, "open_loop")
    p, _ = measure(tr, "tracking_phase_45")
    m, m_phase = measure(tr, "tracking_half_power")
    u, phase = measure(op, "open_loop_unity")
    p_ref, m_ref, u_ref, pm = reference(case)
    diff = max(abs(p - p_ref), abs(m - m_ref), abs(u - u_ref))
    require(diff < 1e-7 and abs(180 + phase - pm) < 1e-4, "independent crossing mismatch")
    h = transfer(case, p_ref, "tracking")
    return dict(
        damping=CASES[case].damping,
        normalized_gain=CASES[case].gain,
        tracking_phase_45_omega_bar=p_ref,
        tracking_magnitude_at_phase_45_db=float(20 * np.log10(abs(h))),
        tracking_half_power_omega_bar=m_ref,
        tracking_phase_at_half_power_deg=m_phase,
        open_loop_unity_omega_bar=u_ref,
        open_loop_phase_at_unity_deg=pm - 180,
        open_loop_phase_margin_deg=pm,
        existing_grid_max_crossing_difference=diff,
        existing_grid_phase_margin_difference_deg=abs(180 + phase - pm),
        source_axis=AXIS,
        source_clock=CLOCK,
        source_declared_phase_definition_eligible=True,
        source_operating_point_identity="conditional_not_exact_author_case",
        physical_frequency_hz=None,
        phase_crossing_is_half_power=False,
    )


def lag(n, processing_cycles=0.0):
    """Printed Eq10; valid f < fs/2, processing_cycles=f*Delta_c."""
    require(
        math.isfinite(n) and n > 2 and math.isfinite(processing_cycles) and processing_cycles >= 0,
        "invalid sampling ratio or processing delay",
    )
    return math.degrees(
        math.pi / n + math.atan((2.8 / n) / (1 - (2 / n) ** 2)) + math.tau * processing_cycles
    )


def independent_butterworth(n, processing_cycles=0.0):
    """Exact normalized complex anti-alias transfer and ZOH, not a discrete closed loop."""
    x = 2 / n
    filt = 1 / complex(1 - x * x, math.sqrt(2) * x)
    zoh = np.sinc(1 / n) * np.exp(-1j * math.pi / n)
    delay = np.exp(-1j * math.tau * processing_cycles)
    h = filt * zoh * delay
    return dict(
        exact_butterworth_total_lag_deg=180 / n
        + math.degrees(math.atan2(math.sqrt(2) * x, 1 - x * x))
        + 360 * processing_cycles,
        filter_magnitude_db=float(20 * np.log10(abs(filt))),
        zoh_magnitude_db=float(20 * np.log10(abs(zoh))),
        complex_product_magnitude_db=float(20 * np.log10(abs(h))),
    )


def lag_checks():
    rows = []
    budget = 10.0
    n_approx = 340.4 / budget
    for n in (4.35, 10.0, 17.02, 20.0, 34.04, 35.0, 68.08):
        printed = lag(n)
        rows.append(
            dict(
                sample_ratio=n,
                printed_eq10_deg=printed,
                approx_eq12_deg=340.4 / n,
                literal_eq17_eligible=n <= n_approx,
                derived_approx_lower_bound_eligible=n >= n_approx,
                printed_eq10_within_10deg=printed <= budget,
                **independent_butterworth(n),
            )
        )
    # Monotone Eq10 comparison via explicit bracket, not a guessed clock.
    lo, hi = 2.01, 1000.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if lag(mid) > budget:
            lo = mid
        else:
            hi = mid
    n_exact = (lo + hi) / 2
    require(
        rows[2]["literal_eq17_eligible"]
        and not rows[2]["printed_eq10_within_10deg"]
        and not rows[-1]["literal_eq17_eligible"]
        and rows[-1]["printed_eq10_within_10deg"]
        and rows[0]["filter_magnitude_db"] < -0.003
        and n_exact > n_approx,
        "sampling inequality counterexamples not retained",
    )
    return dict(
        reference="dimensionless sample ratio fs/f; no real digital clock supplied",
        budget_deg=budget,
        processing_cycles_for_table=0.0,
        rows=rows,
        literal_eq17_max_ratio=n_approx,
        derived_eq12_min_ratio=n_approx,
        printed_eq10_min_ratio=n_exact,
        filter_abs_0p003db_min_ratio=2 / ((10 ** (0.003 / 10) - 1) ** 0.25),
        processing_example=dict(
            sample_ratio=34.04,
            cycles_of_probe=0.005,
            printed_eq10_deg=lag(34.04, 0.005),
            zero_processing_deg=lag(34.04),
        ),
    )


def run(pdf):
    source_bytes(pdf)
    expected = ROOT / "benchmarks/reproduce_hu_fscd.py"
    require(
        Path(hu.__file__).resolve() == expected
        and hashlib.sha256(expected.read_bytes()).hexdigest() == HU_SHA,
        "existing OEAL magnitude crossing implementation changed",
    )
    results = {case: crossings(case) for case in CASES}
    chart = results["ip_1p3_chart_ratio"]
    literal = results["ip_1p3_literal_divide"]
    require(
        abs(chart["tracking_phase_45_omega_bar"] - 0.0937) < 0.001
        and abs(chart["tracking_half_power_omega_bar"] - 0.1601) < 0.001
        and abs(literal["tracking_phase_45_omega_bar"] - 0.0937) > 0.05,
        "source ratio comparison does not distinguish interpretations",
    )
    return dict(
        schema="oeal.mare.frequency-contract/1",
        doi=DOI,
        source_url=SOURCE,
        source_pdf_sha256=PDF_SHA,
        source_pdf_bytes=PDF_BYTES,
        source_kind="exact_open_access_publisher_pdf",
        source_scope="Eq5 nonsaturated zero-load ideal position tracking; Eq10 lag only",
        source_declared_phase_crossing=dict(
            equation_scope="I-P position pursuit",
            definition="-45 degrees tracking phase",
            axis=AXIS,
            clock=CLOCK,
            source_pages=[4, 5, 6, 7],
            physical_clock_known=False,
            author_virtual_bench_reproduced=False,
        ),
        source_conflict=dict(
            printed_page5_phase_omega_bar=0.287,
            printed_page5_gain_bar=0.58,
            figure4_gain_axis_upper=0.4,
            figure4d_gain_axis_upper=0.3,
            note="Printed gain exceeds chart axes; text-pair diagnostic combines separately "
            "stated scalars. Chart-like candidate is not a source correction.",
            page7_literal_gain_division_by_ratio=0.1601 / 0.723,
            page7_chart_gain_product=0.1601 * 0.723,
            reported_ip_1p3_phase=0.0937,
            reported_ip_1p3_half_power=0.1601,
            ratio_fig4_gain_over_phase=1.236,
            ratio_fig4_gain_over_half_power=0.723,
        ),
        crossings=results,
        sample_lag=lag_checks(),
        existing_oeal_magnitude_crossing_sha256=HU_SHA,
        publication_acceptance="not_evaluated_full_publication",
        hardware_acceptance=False,
        scientific_acceptance=False,
        native_closed_loop=False,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    a = parser.parse_args(argv)
    try:
        raw = (
            json.dumps(run(a.source_pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode()
        if a.out.is_symlink():
            raise ValueError("linked output prohibited")
        if a.verify_only:
            require(a.out.is_file() and a.out.read_bytes() == raw, "frequency evidence differs")
        else:
            with a.out.open("xb") as stream:
                stream.write(raw)
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
