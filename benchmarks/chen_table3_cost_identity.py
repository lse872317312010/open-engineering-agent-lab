# ruff: noqa: E501
"""Chen Table 3: conditional single-vector MPCC/MPVC cost and native parity."""

from __future__ import annotations

import argparse
import cmath
import hashlib
import itertools
import json
import math
import tempfile
from decimal import Decimal
from pathlib import Path

from benchmarks import chen_idv_affrls_loop as prior
from benchmarks.frontier_chen_idv import vectors
from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source

ROOT = Path(__file__).resolve().parents[1]
DOI = prior.DOI
PRIOR_SHA = "d95cedd82f615d65e466966b7212a83a4635e20f8e6ffd47d72a024bc76398b4"
R, L, PSI, P, VDC, TS, W, REF = (
    prior.R,
    prior.L,
    prior.PSI,
    prior.P,
    prior.VDC,
    prior.TS,
    prior.W,
    prior.REF,
)
IDS = (0, 1, 3, 5, 7, 9, 11, 13)
N = 1560
F = 125.0
START, STOP = 5 / F, 13 / F
H = 40
KT = 1.5 * P * PSI
TABLE = (("MPCC", ("0.04", "0.75", "7.08", "0.08")), ("MPVC", ("0.05", "0.9", "7.18", "0.1")))
DERIVED = """Derived ASCII source Eq1/3/4/5 numeric SI algebra; same identified epoch and candidate.
ud = r*idc + ld*(idr-idc)/ts - w*lq*iqc
uq = r*iqc + lq*(iqr-iqc)/ts + w*ld*idc + w*psi
cost = (ud-vd)**2 + (uq-vq)**2
"""


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(pdf):
    p = ROOT / "benchmarks/chen_idv_affrls_loop.py"
    if p.resolve() != p or sha(p.read_bytes()) != PRIOR_SHA:
        raise ValueError("reviewed native integration helper differs")
    table = prior.source_core(pdf)
    if table["table3_simulation"] != [[float(x) for x in row] for _, row in TABLE]:
        raise ValueError("Table3 source values differ")
    return table


def make_model():
    with tempfile.TemporaryDirectory() as root:
        p = Path(root) / "derived.txt"
        p.write_text(DERIVED, encoding="utf-8")
        src = ingest_source(p, citation=DOI + " derived Eq1/3/4/5", source_kind="transcription")
    page = src["pages"][0]["text"]
    equations = []
    for line in DERIVED.splitlines()[1:]:
        name, expr = line.split(" = ")
        start = page.index(line)
        equations.append(
            dict(
                name=name,
                expr=expr,
                unit="1",
                anchor=dict(page=1, start=start, end=start + len(line), sha256=sha(line.encode())),
            )
        )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="chen-table3-cost",
            source_sha256=src["source_sha256"],
            period_s=TS,
            assumptions=[
                "Numeric SI scalar ports. Eq4/5 reference inverse of same Euler predictor. No physical delay inferred."
            ],
            inputs={
                k: "1"
                for k in ("r", "ld", "lq", "w", "psi", "ts", "idc", "iqc", "idr", "iqr", "vd", "vq")
            },
            states={},
            parameters={},
            equations=equations,
            outputs={k: k for k in ("ud", "uq", "cost")},
            updates={},
        ),
        src,
    )


def euler(i, v, ld=L, lq=L):
    # Direct current predictor independently derived from differential Eq1.
    return complex(
        i.real + TS * (v.real - R * i.real + W * lq * i.imag) / ld,
        i.imag + TS * (v.imag - R * i.imag - W * ld * i.real - W * PSI) / lq,
    )


def inverse(i, ref, ld=L, lq=L):
    return complex(
        R * i.real + ld * (ref.real - i.real) / TS - W * lq * i.imag,
        R * i.imag + lq * (ref.imag - i.imag) / TS + W * ld * i.real + W * PSI,
    )


def costs(i, ref, theta, ld=L, lq=L, model=None):
    if (
        not all(math.isfinite(a) for a in (i.real, i.imag, ref.real, ref.imag, theta, ld, lq))
        or min(ld, lq) <= 0
    ):
        raise ValueError("finite current/angle and positive inductances required")
    ref_v = inverse(i, ref, ld, lq)
    vs = vectors()
    voltage = {}
    current = {}
    compiled_voltage_error = compiled_cost_error = 0.0
    for k in IDS:
        v = vs[k] * cmath.exp(-1j * theta)
        voltage[k] = abs(ref_v - v) ** 2
        error = ref - euler(i, v, ld, lq)
        current[k] = (error.real**2 + error.imag**2) * (L / TS) ** 2
        if model is not None:
            u = model.step(
                dict(
                    r=R,
                    ld=ld,
                    lq=lq,
                    w=W,
                    psi=PSI,
                    ts=TS,
                    idc=i.real,
                    iqc=i.imag,
                    idr=ref.real,
                    iqr=ref.imag,
                    vd=v.real,
                    vq=v.imag,
                ),
                {},
            )["outputs"]
            compiled_cost_error = max(compiled_cost_error, abs(u["cost"] - voltage[k]))
            compiled_voltage_error = max(
                compiled_voltage_error, abs(complex(u["ud"], u["uq"]) - ref_v)
            )
    return voltage, current, (compiled_voltage_error, compiled_cost_error)


def winner(cost):
    # Inclusive numerical tie band on normalized voltage-squared costs.
    if tuple(cost) != IDS or not all(math.isfinite(v) and v >= 0 for v in cost.values()):
        raise ValueError("eight finite nonnegative labeled costs required")
    best = min(cost.values())
    tol = 1e-12 * max(1.0, max(cost.values()))
    return tuple(k for k in IDS if cost[k] <= best + tol)


def pairwise_inversions(a, b):
    tol = 1e-12 * max(1.0, max(a.values()), max(b.values()))
    return sum(
        (a[i] - a[j]) * (b[i] - b[j]) < 0 and abs(a[i] - a[j]) > tol and abs(b[i] - b[j]) > tol
        for i, j in itertools.combinations(IDS, 2)
    )


def negative_costs(i, theta, previous):
    vs = vectors()
    now = {k: vs[k] * cmath.exp(-1j * theta) for k in IDS}
    later = {k: vs[k] * cmath.exp(-1j * (theta + W * TS)) for k in IDS}
    scale = (L / TS) ** 2
    # These policies deliberately differ from the common-cost hypotheses,
    # not alternative source-author implementations.
    weighted = {}
    angle = {}
    delayed = {}
    salient_v, salient_i, _ = costs(i, REF, theta, L, 2 * L)
    i1 = euler(i, now[previous])
    for k in IDS:
        err = REF - euler(i, now[k])
        weighted[k] = (4 * err.real**2 + err.imag**2) * scale
        angle[k] = abs(REF - euler(i, later[k])) ** 2 * scale
        delayed[k] = abs(REF - euler(i1, later[k])) ** 2 * scale
    return (
        {
            "weighted_d_cost": weighted,
            "different_angle_epoch": angle,
            "one_queued_tick_then_candidate": delayed,
        },
        salient_v,
        salient_i,
    )


def paired_native(model, n=N):
    if type(n) is not int or not 1 <= n <= N:
        raise ValueError("bounded native number of ticks required")
    states = {"MPCC": REF, "MPVC": REF}
    history = {key: [value] for key, value in states.items()}
    error = 0.0
    cost_error = compiled_voltage = compiled_cost = state_gap = 0.0
    inversions = tie_ticks = previous_tie_mismatch = substeps = 0
    negative = {
        key: {
            "winner_set_differs": 0,
            "winner_sets_disjoint": 0,
            "stable_selected_physical_vector_changed": 0,
            "strict_pairwise_inversions": 0,
        }
        for key in (
            "weighted_d_cost",
            "different_angle_epoch",
            "one_queued_tick_then_candidate",
            "salient_model",
        )
    }
    previous = 0
    vs = vectors()
    for k in range(n):
        theta = W * k * TS
        i = states["MPVC"]
        cv, ci, ce = costs(i, REF, theta, model=model)
        # Both selectors work on the actual separate state trajectories.
        _, independent, _ = costs(states["MPCC"], REF, theta)
        va, ia = winner(cv), winner(independent)
        if va != ia:
            raise RuntimeError("same-epoch equal-cost selector winner sets disagree")
        tie_ticks += int(len(va) > 1)
        inversions += pairwise_inversions(cv, ci)
        cost_error = max(cost_error, max(abs(cv[j] - ci[j]) for j in IDS))
        compiled_voltage = max(compiled_voltage, ce[0])
        compiled_cost = max(compiled_cost, ce[1])
        if max(cost_error, compiled_cost) > 1e-8 or compiled_voltage > 1e-10 or inversions:
            raise RuntimeError("all-eight source cost identity failed")
        # Existing source helper selects in stationary frame; check co-equal physical vector.
        _, old, _ = prior.choose(model, inverse(i, REF) * cmath.exp(1j * theta), "mpvc")
        if not any(abs(old - vs[j]) <= 1e-10 for j in va):
            raise RuntimeError("existing stationary MPVC helper differs from minimum tie set")
        previous_tie_mismatch += int(abs(old - vs[va[0]]) > 1e-10)
        neg, sv, si = negative_costs(i, theta, previous)
        for label, other in neg.items():
            row = negative[label]
            wb = winner(other)
            row["winner_set_differs"] += int(wb != va)
            row["winner_sets_disjoint"] += int(not set(wb) & set(va))
            row["stable_selected_physical_vector_changed"] += int(
                abs(vs[wb[0]] - vs[va[0]]) > 1e-10
            )
            row["strict_pairwise_inversions"] += pairwise_inversions(cv, other)
        row = negative["salient_model"]
        wa, wb = winner(sv), winner(si)
        row["winner_set_differs"] += int(wa != wb)
        row["winner_sets_disjoint"] += int(not set(wa) & set(wb))
        row["stable_selected_physical_vector_changed"] += int(abs(vs[wa[0]] - vs[wb[0]]) > 1e-10)
        row["strict_pairwise_inversions"] += pairwise_inversions(sv, si)
        # Stable lowest-index tie resolution shared by both selectors.
        for label, selected in (("MPCC", ia[0]), ("MPVC", va[0])):
            y, _start, _mean, gap, steps = prior.integrate(states[label], theta, [(selected, 1.0)])
            if abs(y) > 50 or not math.isfinite(abs(y)):
                raise RuntimeError("conditional numerical current guard reached")
            error = max(error, gap)
            substeps += steps
            states[label] = y
            history[label].append(y)
        state_gap = max(state_gap, abs(states["MPCC"] - states["MPVC"]))
        previous = va[0]
    if state_gap > 1e-12:
        raise RuntimeError("same selected physical voltage trajectories disagree")
    return history, dict(
        holds=2 * n,
        native_rk4_substeps=substeps,
        all_eight_cost_comparisons=n * 8,
        pairwise_cost_comparisons=n * 28,
        strict_pairwise_inversions=inversions,
        max_scaled_cost_identity_error_V2=cost_error,
        max_compiled_eq4_error_V=compiled_voltage,
        max_compiled_eq5_error_V2=compiled_cost,
        max_native_exact_endpoint_error_A=error,
        max_paired_state_difference_A=state_gap,
        tied_winner_ticks=tie_ticks,
        old_helper_different_coequal_physical_vector_ticks=previous_tie_mismatch,
        negatives=negative,
    )


def tie_check(model):
    i = REF
    vs = vectors()
    results = {}
    for name, v in (("zero", 0j), ("zero_active_midpoint", vs[1] / 2)):
        ref = euler(i, v)
        a, b, _ = costs(i, ref, 0.0, model=model)
        results[name] = list(winner(a))
        if winner(a) != winner(b):
            raise RuntimeError("co-equal tie sets differ")
    if results != {"zero": [0, 13], "zero_active_midpoint": [0, 1, 13]}:
        raise RuntimeError("explicit duplicate/tie fixture differs")
    return results


def harmonic_matrix(t, order=H):
    if type(order) is not int or order < 2 or order * F >= 0.5 / TS:
        raise ValueError("bounded harmonic order below Nyquist required")
    phase = [math.tau * F * u for u in t]
    columns = [[1.0] * len(t)]
    for h in range(1, order + 1):
        columns.extend(([math.cos(h * p) for p in phase], [math.sin(h * p) for p in phase]))
    return columns


def solve_harmonics(t, y, order=H):
    if len(t) != len(y) or len(t) < 2 * order + 1 or not all(math.isfinite(v) for v in (*t, *y)):
        raise ValueError("finite sufficient time series required")
    if not all(b > a for a, b in zip(t[:-1], t[1:], strict=True)):
        raise ValueError("strictly increasing timestamps required")
    cols = harmonic_matrix(t, order)
    # Deterministic Gram/Cholesky on fixed narrow harmonic basis, no BLAS
    # threading or FFT nearest-bin substitution. Near-coherent aperture.
    d = len(cols)
    gram = [[0.0] * d for _ in range(d)]
    rhs = [math.fsum(a * b for a, b in zip(c, y, strict=True)) for c in cols]
    lower = [[0.0] * d for _ in range(d)]
    for i in range(d):
        for j in range(i + 1):
            gij = math.fsum(a * b for a, b in zip(cols[i], cols[j], strict=True))
            gram[i][j] = gram[j][i] = gij
            a = gij - math.fsum(lower[i][k] * lower[j][k] for k in range(j))
            if i == j:
                if a <= 1e-8:
                    raise ValueError("rank-deficient harmonic basis")
                lower[i][j] = math.sqrt(a)
            else:
                lower[i][j] = a / lower[j][j]
    z = []
    for i in range(d):
        z.append((rhs[i] - math.fsum(lower[i][j] * z[j] for j in range(i))) / lower[i][i])
    beta = [0.0] * d
    for i in reversed(range(d)):
        beta[i] = (z[i] - math.fsum(lower[j][i] * beta[j] for j in range(i + 1, d))) / lower[i][i]
    amp = [math.hypot(beta[2 * h - 1], beta[2 * h]) for h in range(1, order + 1)]
    if amp[0] < 1e-9:
        raise ValueError("fundamental absent; THD undefined")
    residual = [
        value - math.fsum(c[k] * b for c, b in zip(cols, beta, strict=True))
        for k, value in enumerate(y)
    ]
    equation = max(
        abs(math.fsum(a * b for a, b in zip(row, beta, strict=True)) - v)
        for row, v in zip(gram, rhs, strict=True)
    )
    return dict(
        thd_percent=100 * math.sqrt(math.fsum(a * a for a in amp[1:])) / amp[0],
        fundamental_peak_A=amp[0],
        dc_A=beta[0],
        unexplained_residual_rms_A=math.sqrt(math.fsum(e * e for e in residual) / len(y)),
        normal_equation_max_residual=equation,
    ), beta


def qr_reference(t, y, order=H):
    # Modified Gram-Schmidt, independent of the normal-equation/Cholesky implementation.
    columns = harmonic_matrix(t, order)
    d = len(columns)
    orthogonal = []
    r = [[0.0] * d for _ in range(d)]
    for j, column in enumerate(columns):
        v = column.copy()
        for i, q in enumerate(orthogonal):
            coeff = math.fsum(a * b for a, b in zip(q, v, strict=True))
            r[i][j] = coeff
            v = [a - coeff * b for a, b in zip(v, q, strict=True)]
        norm = math.sqrt(math.fsum(a * a for a in v))
        if norm < 1e-8:
            raise ValueError("rank-deficient harmonic QR reference")
        r[j][j] = norm
        orthogonal.append([a / norm for a in v])
    projected = [math.fsum(a * b for a, b in zip(q, y, strict=True)) for q in orthogonal]
    answer = [0.0] * d
    for i in reversed(range(d)):
        answer[i] = (projected[i] - math.fsum(r[i][j] * answer[j] for j in range(i + 1, d))) / r[i][
            i
        ]
    return answer


def metrics(history):
    selected = [(k * TS, i) for k, i in enumerate(history) if START <= k * TS < STOP]
    if len(selected) != 960:
        raise ValueError("reviewed eight-cycle time aperture differs")
    time = [t for t, _ in selected]
    phase_a = [(i * cmath.exp(1j * W * t)).real for t, i in selected]
    spectrum, beta = solve_harmonics(time, phase_a)
    reference = qr_reference(time, phase_a)
    qr_gap = max(abs(a - b) for a, b in zip(beta, reference, strict=True))
    if qr_gap > 1e-9:
        raise RuntimeError("independent harmonic QR coefficients disagree")
    d = [i.real for _, i in selected]
    q = [i.imag for _, i in selected]
    dpp = max(d) - min(d)
    qpp = max(q) - min(q)
    return dict(
        samples=len(selected),
        first_sample_s=time[0],
        last_sample_s=time[-1],
        d_current_peak_to_peak_A=dpp,
        q_current_peak_to_peak_A=qpp,
        torque_peak_to_peak_Nm=KT * qpp,
        independent_qr_max_coefficient_error_A=qr_gap,
        **spectrum,
    )


def rounding(text):
    x = Decimal(text)
    y = Decimal(1).scaleb(x.as_tuple().exponent) / 2
    return float(x - y), float(x + y)


def table_comparison(rows):
    keys = (
        "torque_peak_to_peak_Nm",
        "q_current_peak_to_peak_A",
        "thd_percent",
        "d_current_peak_to_peak_A",
    )
    result = {}
    for label, printed in TABLE:
        row = rows[label]
        values = {}
        for name, s in zip(keys, printed, strict=True):
            interval = rounding(s)
            val = row[name]
            values[name] = dict(
                printed=s,
                printed_rounding_interval=list(interval),
                conditional_peak_to_peak_or_THD=val,
                overlap=interval[0] <= val <= interval[1],
                half_peak_to_peak_overlap=None
                if name == "thd_percent"
                else interval[0] <= val / 2 <= interval[1],
            )
        qlo, qhi = rounding(printed[1])
        tlo, thi = rounding(printed[0])
        result[label] = dict(
            metrics=values,
            printed_q_to_torque_interval_Nm=[KT * qlo, KT * qhi],
            printed_torque_consistent_with_q_ripple_same_metric=max(tlo, KT * qlo)
            <= min(thi, KT * qhi),
        )
    disjoint = {
        k: max(rounding(a)[0], rounding(b)[0]) > min(rounding(a)[1], rounding(b)[1])
        for k, a, b in zip(keys, TABLE[0][1], TABLE[1][1], strict=True)
    }
    return result, disjoint


def build(pdf):
    table = source(pdf)
    model = make_model()
    h, native = paired_native(model)
    if not all(
        row["winner_sets_disjoint"] > 0 and row["stable_selected_physical_vector_changed"] > 0
        for row in native["negatives"].values()
    ):
        raise RuntimeError("negative cost policies did not produce distinct winning sets")
    rows = {label: metrics(values) for label, values in h.items()}
    comparisons, disjoint = table_comparison(rows)
    return dict(
        schema="oeal-chen-table3-cost/1",
        doi=DOI,
        source_kind="publisher VOR",
        source_license="CC BY 4.0",
        source_sha256=prior.PDF_SHA,
        source_bytes=prior.PDF_BYTES,
        code_sha256=sha(Path(__file__).read_bytes()),
        core_sha256=prior.CORE | {"benchmarks/chen_idv_affrls_loop.py": PRIOR_SHA},
        derived_ascii_sha256=sha(DERIVED.encode()),
        source_parameters=dict(
            R_ohm=R,
            Ld_H=L,
            Lq_H=L,
            flux_Wb=PSI,
            pole_pairs=P,
            Vdc_V=VDC,
            rpm=1500,
            load_Nm=0.5,
            period_s=TS,
            rotor_inertia_kgm2=0.000029,
        ),
        table3_verified=table["table3_simulation"],
        source_original_MPCC_policy_known=False,
        source_speed_loop_gains_known=False,
        source_sampling_PWM_epoch_known=False,
        source_raw_current_and_THD_window_known=False,
        conditional_initial_angle_rad=0.0,
        conditional_initial_current_and_reference_dq_A=[REF.real, REF.imag],
        source_torque_constant_Nm_per_A=KT,
        scope="Identical-clock, unweighted squared Euler prediction/inverse, same eight voltage vectors; fixed speed and torque-derived q target, not complete speed loop or source implementation.",
        equality="g_mpvc = (L/Ts)^2 g_mpcc for equal isotropic inductance, same state/ref/electrical angle and unweighted squared current cost. Duplicate zero states co-equal.",
        tie_fixture=tie_check(model),
        native=native,
        metric_aperture=dict(
            start_s=START,
            stop_exclusive_s=STOP,
            fundamental_Hz=F,
            cycles=8,
            actual_printed_clock_s=TS,
            endpoint_sampling=True,
            conditional_harmonic_orders=list(range(2, H + 1)),
            regression="joint DC and exact-frequency cosine/sine basis, no nearest FFT bin; phase-A real stationary current from amplitude-invariant dq",
            thd_definition="100*sqrt(sum harmonic peak amplitude^2 orders2..40)/fundamental peak amplitude; nonharmonic residual separate",
            ripple_definition="sampled endpoint peak-to-peak; half-span sensitivity; source metric windows not published",
        ),
        metrics=rows,
        table3_comparisons=comparisons,
        source_printed_intervals_disjoint=disjoint,
        unresolved=[
            "actual source MPCC weights/prediction horizon/clock/angle/tie and operating reference trajectory",
            "speed-loop gains/current reference dynamics, actual PWM/measurement epoch",
            "source ripple and THD precise window/bandwidth/FFT setup and raw records",
        ],
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--verify-only", type=Path)
    a = p.parse_args()
    raw = (json.dumps(build(a.pdf), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if a.out:
        with a.out.open("xb") as f:
            f.write(raw)
    elif a.verify_only.read_bytes() != raw:
        raise SystemExit("reviewed aggregate differs")


if __name__ == "__main__":
    main()
