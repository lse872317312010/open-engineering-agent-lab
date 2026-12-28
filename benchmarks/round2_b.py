"""B paper next-gate witnesses; synthetic, not paper reproduction."""

import argparse
import cmath
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.agent_tools import record_ledger_object
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative


def require(c, v):
    if not c:
        raise ValueError(v)


def huo():
    """Dimensionless z=e/Ibase, g=x/Ibase; transparent hypothetical normalization."""

    def bound(z):
        if not np.isfinite(z) or abs(z) >= math.pi / 2:
            raise ValueError('outside principal domain')
        return 2 if z == 0 else 2 * abs(z) / abs(math.tan(z))
    records = []
    for E in (0.01, 0.25, 0.5, 1.0, 1.25, 1.5):
        g = bound(E)
        z = np.linspace(-E, E, 10001)
        delta = g * np.tan(z)
        largest_violation = float(np.max(np.abs(delta) - 2 * np.abs(z)))
        require(largest_violation < 1e-12, 'derived bound fails')
        reject = g * 1.01
        violation = abs(reject * math.tan(E)) - 2 * E
        require(violation > 0, 'unsafe gain did not violate bound')
        records.append(dict(
            E=E,
            g_max=g,
            maximum_grid_violation=largest_violation,
            endpoint_1pct_excess_violation=violation,
        ))
    guarded = []
    for z in (-2.0, -1.5, -1.0, -0.2, 0.0, 0.2, 1.0, 1.5, 2.0):
        raw = 2 * math.tan(z)
        if abs(z) >= math.pi / 2:
            guarded.append(dict(z=z, raw_delta=raw, status='rejected_outside_domain'))
            continue
        clipped = math.copysign(min(abs(raw), 2 * abs(z)), z)
        require(abs(z - clipped) <= abs(z) + 1e-12, 'guarded hypothetical tracking error worsened')
        guarded.append(dict(
            z=z,
            raw_delta=raw,
            guarded_delta=clipped,
            raw_abs_error=abs(z - raw),
            guarded_abs_error=abs(z - clipped),
        ))
    return dict(
        doi='10.15938/j.emc.2024.09.014',
        status='derived_conditional_gain_bound',
        source='https://emc.hrbust.edu.cn/#/digest?ArticleID=6188',
        assumptions='hypothetical dimensionless normalized error and gain; not author settings',
        proof=(
            'For 0<z<pi/2, derivative of z/tan(z)=(tan(z)-z*sec(z)^2)/tan(z)^2<0; numerator '
            'starts 0 and derivative -2*z*sec(z)^2*tan(z)<0. Hence on |z|<=E<pi/2, fixed '
            'nonnegative g<=2E/tan(E) is necessary and sufficient. At z=0 any finite g satisfies '
            'pointwise bound; at E=0 uniform constraint vacuous.'
        ),
        uniform_cases=records,
        conditional_guard_cases=guarded,
        scientific_acceptance='not_evaluated',
        closed_loop_admission='blocked',
        reason='source normalization and real motor parameters unknown',
    )


def jiang():
    """Independent exact augmented linear propagation + original native physical comparator."""
    from scipy.linalg import expm

    R, LD, LQ, PSI, P = (0.54, 0.0058, 0.0069, 0.18, 22)
    motor = MotorParameters(R, LD, LQ, PSI, P, 0.1)
    records = []
    for fs in (10000, 2000, 1000):
        H = 1 / fs
        for rpm in (-370, 0, 370):
            omega = rpm * P * math.tau / 60
            A = np.array([
                [-R / LD, omega * LQ / LD, 1 / LD, 0, 0],
                [-omega * LD / LQ, -R / LQ, 0, 1 / LQ, -omega * PSI / LQ],
                [0, 0, 0, omega, 0],
                [0, 0, -omega, 0, 0],
                [0, 0, 0, 0, 0],
            ])
            G = expm(A * H)
            M = G[:2, 2:4]
            require(np.linalg.cond(M) < 100, 'ill-conditioned exact inverse')
            for initial in (np.array([1.0, 2.0]), np.array([-3.0, 5.0])):
                target = np.array([0.1, 2.2])
                case = Case(R, LD, omega / math.tau, H, 1, 0)
                turn = cmath.exp(1j * omega * H)
                old = complex(*initial)
                tar = complex(*target) * turn
                emf = PSI * (turn - 1) / H
                corrected = R * old + complex(
                    LD * (tar.real - old.real) / H, LQ * (tar.imag - old.imag) / H,
                ) + emf
                printed = corrected + 1j * R * (old.real - old.imag)
                base = G[:2, :2] @ initial + G[:2, 4]
                exact = np.linalg.solve(M, target - base)
                voltages = [
                    np.array([printed.real, printed.imag]),
                    np.array([corrected.real, corrected.imag]), exact,
                ]
                errors = []
                for u in voltages:
                    native = advance_electrical(case, motor, initial.copy(), 0.0, *u, 128)
                    independently = G[:2] @ np.r_[initial, u, 1.0]
                    require(np.linalg.norm(native - independently) < 3e-09,
                            'native vs matrix exponential mismatch')
                    errors.append(float(np.linalg.norm(native - target)))
                perturbed = MotorParameters(R * 1.1, LD * 0.95, LQ * 1.05, PSI, P, 0.1)
                mismatch = advance_electrical(case, perturbed, initial.copy(), 0.0, *exact, 128)
                records.append(dict(
                    fs=fs,
                    rpm=rpm,
                    initial=initial.tolist(),
                    target=target.tolist(),
                    printed_error_a=errors[0],
                    axis_corrected_euler_error_a=errors[1],
                    independent_exact_hold_error_a=errors[2],
                    exact_parameter_mismatch_error_a=float(np.linalg.norm(mismatch - target)),
                    voltage_norm_v=float(np.linalg.norm(exact)),
                    synthetic_bus_feasible=bool(np.linalg.norm(exact) <= 400 / math.sqrt(3)),
                    printed_voltage=voltages[0].tolist(),
                    corrected_voltage=voltages[1].tolist(),
                    exact_voltage=exact.tolist(),
                ))
    require(max(r['independent_exact_hold_error_a'] for r in records) < 3e-09,
            'inverse not exact')
    feasible = [r for r in records if r['synthetic_bus_feasible']]
    require(bool(feasible), 'no feasible witness')
    return dict(
        doi='10.3390/machines13110995',
        source='https://www.mdpi.com/2075-1702/13/11/995',
        status='independent_exact_stator_hold_alternative',
        scientific_acceptance='not_evaluated',
        closed_loop_admission='blocked',
        cases=records,
        feasible_case_count=len(feasible),
        maxima={k: max(r[k] for r in feasible) for k in (
            'printed_error_a', 'axis_corrected_euler_error_a',
            'independent_exact_hold_error_a', 'exact_parameter_mismatch_error_a')},
        reason=(
            "Exact alternative is not paper's Eq8 Euler, no delay/CM selection/full speed loop; "
            '400V bus synthetic, parameter mismatch remains.'
        ),
    )


def dong():
    """Native stationary vector hold, dimensionally corrected slope, distinct staged hypothesis."""
    R, L, TS, omega, PSI, V, P = (0.15, 0.001625, 0.0001, 1600 * math.tau * 4 / 60, 0.09, 300.0, 4)
    m = MotorParameters(R, L, L, PSI, P, 1.0)
    vectors = [0j] + [2 * V / 3 * cmath.exp(1j * k * math.pi / 3) for k in range(6)]

    def adj(k):
        return ((k - 2) % 6 + 1, k % 6 + 1)

    def slope(i, t, j):
        u = vectors[j] * cmath.exp(-1j * omega * t)
        a = state_derivative(PMSMState(*i, omega / P, omega * t / P), PMSMInput(u.real, u.imag), m)
        return np.array([a.id_a, a.iq_a])

    def predict(i, ref, t, old, werr, full):
        s = np.stack([slope(i, t, k) for k in range(7)])
        if werr == 1:
            raise ValueError('paper threshold equality undefined')
        if full or werr > 1 or old == 0:
            cand = list(range(1, 7))
        else:
            cand = [adj(old)[0], old, adj(old)[1]]

        def cost(x):
            return float(np.abs(x - ref).sum())

        first = min(cand, key=lambda k: cost(i + TS * s[k]))
        outputs = []
        for second in (0, *adj(first)):
            den = s[first, 1] - s[second, 1]
            if abs(den) < 1e-09:
                continue
            raw = (ref[1] - i[1] - s[second, 1] * TS) / den
            tau = float(np.clip(raw, 0, TS))
            pred = i + tau * s[first] + (TS - tau) * s[second]
            lit_s = i + TS * s
            printed = i + tau * lit_s[first] + (TS - tau) * lit_s[second]
            outputs.append((cost(pred), second, tau, raw, pred, printed))
        if not outputs:
            raise ValueError('all pairs singular')
        best = min(outputs, key=lambda v: v[0])
        return (first, best, len(cand), int(sum(v[3] < 0 for v in outputs)),
                int(sum(v[3] > TS for v in outputs)))

    def run(full):
        i = np.zeros(2)
        old = 0
        rows = []
        lower = upper = changes = 0
        for n in range(300):
            t = n * TS
            ref = np.array([0.0, 2.0 if n < 100 else -2.0 if n < 200 else 1.0])
            werr = 2.0 if n in (0, 100, 200) else 0.2
            first, b, cand, lo, hi = predict(i, ref, t, old, werr, full)
            _cost, second, tau, raw, pred, printed = b
            prior = i.copy()
            for duration, j, start in ((tau, first, t), (TS - tau, second, t + tau)):
                if duration > 0:
                    case = Case(R, L, omega / math.tau, duration, 1, 0)
                    i = advance_electrical(case, m, i, start, vectors[j].real, vectors[j].imag, 8)
            lower += lo
            upper += hi
            changes += first != old
            rows.append(dict(
                t=t,
                ref=ref.tolist(),
                initial=prior.tolist(),
                actual=i.tolist(),
                predicted=pred.tolist(),
                printed_numeric=printed.tolist(),
                first=first,
                second=second,
                dwell=tau,
                raw_dwell=float(raw),
                candidate_count=cand,
                actual_error=float(np.linalg.norm(i - ref)),
                printed_minus_corrected_numeric=float(np.linalg.norm(printed - pred)),
            ))
            old = first
        return dict(
            rows=rows,
            lower_clip_count=lower,
            upper_clip_count=upper,
            first_changes=changes,
            mean_error=float(np.mean([r['actual_error'] for r in rows])),
            rms_error=float(np.sqrt(np.mean([r['actual_error'] ** 2 for r in rows]))),
            mean_first_count=float(np.mean([r['candidate_count'] for r in rows])),
        )
    limited = run(False)
    full = run(True)
    require(limited['mean_first_count'] < full['mean_first_count'],
            'candidate reduction not witnessed')
    require(limited['lower_clip_count'] > 0, 'missing lower clip not exercised')
    try:
        predict(np.zeros(2), np.zeros(2), 0.0, 1, 1.0, False)
    except ValueError:
        pass
    else:
        raise ValueError('undefined exact threshold was accepted')
    return dict(
        doi='10.3390/en17010147',
        source='https://www.mdpi.com/1996-1073/17/1/147',
        status='dimension_corrected_experimental_closed_loop',
        scientific_acceptance='not_evaluated',
        closed_loop_admission='blocked',
        restricted=limited,
        all_six=full,
        assumptions=(
            'synthetic flux,bus,Ts; stationary voltage vectors, first then second hold; external '
            'regime flag not real outer loop; two-sided dwell clipping is correction hypothesis; '
            'printed Eq6–9 current values cannot be used as A/s; literal numeric diagnostic only;'
            ' no PWM/switching sequence timing or source reported results reproduced'
        ),
    )


def lan():
    examples = []
    for eps in (0.94 / 1.08, 1.04 / 0.98, 1.0):
        for x in (0.2, 1.0, 3.0, 10.0, 50.0, 100.0):
            exact = eps / (1 + (eps * x) ** 2) - 1 / (1 + x * x)
            derived = (1 - eps) * (eps * x * x - 1) / ((1 + x * x) * (1 + eps * eps * x * x))
            printed = (1 - eps) * (eps * x * x - 1) / ((1 + x * x) * (1 + eps * eps / (x * x)))
            delta = 0.0001
            hi, lo = x + delta, x - delta
            finite = ((math.atan(eps * hi) - math.atan(hi))
                      - (math.atan(eps * lo) - math.atan(lo))) / (2 * delta)
            require(abs(exact - derived) < 1e-15, 'algebraic derivative failed')
            require(abs(finite - exact) < 3e-08, 'finite-difference derivative failed')
            examples.append(dict(
                eps=eps,
                x=x,
                exact=exact,
                derived=derived,
                printed_html=printed,
                finite_difference=finite,
            ))
    require(abs(examples[5]['printed_html'] - examples[5]['exact']) > 0.05,
            'counterexample missing')
    estimates = []
    for motor, R, L in ((1, 0.063, 0.00013), (2, 0.232, 0.00031)):
        variants = (('matched', 1.0), ('lowL_highR', 0.94 / 1.08),
                    ('highL_lowR', 1.04 / 0.98))
        for label, eps in variants:
            for f0, f1 in ((100, 900), (1100, 1800), (1100, 4500)):
                f = np.linspace(f0, f1, 36)
                w = math.tau * f
                x = w * L / R
                phi = np.arctan(eps * x) - np.arctan(x)
                true = 0.0001
                phase = -math.pi / 2 - w * true + phi
                est = -np.polyfit(w, phase, 1)[0]
                estimates.append(dict(
                    motor=motor,
                    case=label,
                    f0=f0,
                    f1=f1,
                    delay_estimate_us=float(est * 1000000.0),
                    bias_us=float((est - true) * 1000000.0),
                ))
    require(max(abs(r['bias_us']) for r in estimates if r['case'] == 'matched') < 1e-10,
            'nominal regression not exact')
    return dict(
        doi='10.3390/en18164306',
        source='https://www.mdpi.com/1996-1073/18/16/4306',
        status='derivative_and_fit_condition_witness',
        scientific_acceptance='not_evaluated',
        closed_loop_admission='blocked',
        cases=examples,
        regression=estimates,
        provenance=(
            'Official publisher HTML Eq10–12 inspected; Eq11 rendered denominator 1+eps^2/x^2, '
            'not visually confirmed PDF. Correction is mathematically derived from Eq10, not '
            'author erratum. Printed asymptote inconsistent with literal denominator.'
        ),
        limitations=(
            'Synthetic ideal phase responses, no real sweep, ADC, filter or motor identification.'
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    result = {'huo': huo(), 'jiang': jiang(), 'dong': dong(), 'lan': lan()}
    ld = output / 'ledger'
    ld.mkdir(exist_ok=True)
    for k, r in result.items():
        sha = record_ledger_object(ld, r)
        require(record_ledger_object(ld, r, verify_existing=True) == sha, 'ledger replay mismatch')
        (output / (k + '.json')).write_text(json.dumps(r | {'ledger_sha256': sha}, indent=2) + '\n')
        print(k, sha)
    print('Jiang', result['jiang']['maxima'], 'feasible', result['jiang']['feasible_case_count'])
    for k in ('restricted', 'all_six'):
        r = result['dong'][k]
        keys = ('rms_error', 'mean_first_count', 'lower_clip_count', 'upper_clip_count')
        print('Dong', k, {x: r[x] for x in keys})

if __name__ == '__main__':
    main()
