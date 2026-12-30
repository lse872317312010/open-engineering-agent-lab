"""Wolf/Iskandar ILM85 published static coefficients and CSD25 display audit."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1109/ICRA.2018.8460613"
URL = "https://elib.dlr.de/120472/1/dynamic_friction_model.pdf"
TRANS_SHA = "64937dd9a91d42d9fcf4546bdc5801dd3ba5f25d921b6dc321aa27727ee1f408"
MODEL_SHA = "089edd99ee7184c083288e841164f279a8c993fcf40d7f93ed1d457837845dd9"
TEXT = (
    "Reviewed source equations 7 and 9 through 11: signed Stribeck weakening "
    "plus linear, fractional-power, or signed quadratic and cubic viscous "
    "strengthening. Gaussian exponent two is used. Equation 6 correlates "
    "motor torque with acceleration and divides by squared acceleration."
)
# Order Fs, Fc, vs, viscous coefficients; units normalized explicitly below.
TABLE = (
    (.0325, .0196, 2.2, .0001),
    (.0325, .0145, 2.893, .0015, .552),
    (.0325, .0176, 2.73, .00025, -.0000009252, .00000000172),
)
SPREADS = (
    (.0005, .0002, .4, 0.0),
    (.0005, .0009, .2, .0004, .041),
    (.0005, .00005, .28, .00005, .000000075, .00000000015),
)
J = 7.70919e-5
KT = .1223
# Broad source-display intervals, manually read from Fig. 3 measured red markers.
# x = motor rad/s, y = Nm. Not raw samples or exact digitization.
FIG3 = (
    (5., 14., .0178, .0210),
    (42., 51., .0245, .0280),
    (69., 79., .0280, .0315),
    (92., 102., .0305, .0338),
    (137., 150., .0345, .0380),
    (164., 176., .0380, .0415),
    (213., 226., .0400, .0440),
    (265., 276., .0460, .0495),
)
FIG9_24 = (.243, .263)  # high-speed visible measured circles near 270–275 rad/s
FIG9_50 = (.103, .113)  # high-speed visible measured crosses near 275 rad/s


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def sign(v):
    return int(v > 0) - int(v < 0)


def model():
    digest = sha(TEXT.encode())
    if digest != TRANS_SHA:
        raise ValueError("reviewed equation transcription differs")
    source = verify_source(dict(
        schema="oeal.paper-source/1", citation=DOI, source_kind="transcription",
        source_sha256=digest, extractor="utf8",
        pages=[dict(page=1, text=TEXT, sha256=digest)],
    ))
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=digest)
    equations = [
        ("linear_only", "pure_fv*v"),
        ("g", "sgn*(fc+(fs-fc)*gaussian)"),
        ("case1", "g+fv*v"),
        ("case2", "g+fv*fractional"),
        ("case3", "g+fv*v+fv2*sgn*v**2+fv3*v**3"),
        ("corr_n", "motor_torque*a"),
        ("corr_d", "a*a"),
    ]
    m = compile_model(dict(
        schema="oeal.algorithm-spec/1", id="wolf-iskandar-static-friction",
        source_sha256=digest, period_s=1.,
        assumptions=[
            "Static enumeration clock; no dynamic plant or source timestep.",
            "Normalized numeric coordinates in Nm, rad/s and rad/s^2.",
            "Explicit external sign, Gaussian and fractional-power primitives; "
            "the native arithmetic DAG does not implement transcendentals.",
            "Case branches share inputs but only declared branch output is used.",
            "Correlation products do not infer source current or acceleration.",
        ],
        inputs={name: "1" for name in (
            "v", "sgn", "fc", "fs", "gaussian", "fv", "fractional",
            "fv2", "fv3", "motor_torque", "a",
        )},
        parameters={"pure_fv": dict(value=.00022, unit="1")},
        states={}, updates={}, outputs={n: n for n, _ in equations},
        equations=[dict(name=n, expr=e, unit="1", anchor=anchor) for n, e in equations],
    ), source)
    if document_hash(m.description) != MODEL_SHA:
        raise ValueError("reviewed model identity differs")
    return m, source


def evaluate(m, case, v, p, *, motor_torque=0., a=0.):
    fs, fc, vs, fv, *extra = p
    if case not in (1, 2, 3) or not all(math.isfinite(x) for x in (v, *p, a, motor_torque)):
        raise ValueError("invalid static condition")
    if min(fs, fc, vs) <= 0 or fs < fc or fv <= 0:
        raise ValueError("unphysical static coefficients")
    if len(p) != case + 3:
        raise ValueError("wrong coefficient arity")
    power = extra[0] if case == 2 else 1.
    if power <= 0:
        raise ValueError("invalid fractional exponent")
    return m.step(dict(
        v=v, sgn=sign(v), fc=fc, fs=fs, gaussian=math.exp(-(v / vs)**2),
        fv=fv, fractional=sign(v)*abs(v)**power,
        fv2=extra[0] if case == 3 else 0.,
        fv3=extra[1] if case == 3 else 0.,
        motor_torque=motor_torque, a=a,
    ), {})["outputs"]


def reference(case, v, p):
    fs, fc, vs, fv, *extra = p
    x = abs(v)
    if not x:
        return 0.
    weakening = fc + (fs - fc) * math.pow(math.e, -math.pow(x / vs, 2))
    if case == 1:
        strengthening = fv*x
    elif case == 2:
        strengthening = fv*math.pow(x, extra[0])
    else:
        strengthening = x*(fv + x*(extra[0] + x*extra[1]))
    return sign(v)*(weakening + strengthening)


def bounds_overlap(a, b):
    return max(a[0], b[0]) <= min(a[1], b[1])


def correlation(m, case, *, end_v, hysteresis, wrong_kt):
    # Synthetic piecewise-linear velocity trajectory 0→100→end_v.
    # Midpoint quadrature; static f(v)dv cancels only for closed equal endpoints.
    count = 4000
    n_terms, d_terms = [], []
    for start, end in ((0., 100.), (100., end_v)):
        a = end - start  # duration = one second per leg
        for i in range(count):
            v = start + (i + .5)/count*a
            torque = J*a + reference(case, v, TABLE[case-1]) + hysteresis*sign(a)
            current = torque/KT
            out = evaluate(
                m, case, v, TABLE[case-1], motor_torque=current*wrong_kt, a=a,
            )
            n_terms.append(out["corr_n"])
            d_terms.append(out["corr_d"])
    return math.fsum(n_terms)/math.fsum(d_terms)


def run():
    m, source = model()
    errs = []
    samples = []
    static = []
    for case, (p, spread) in enumerate(zip(TABLE, SPREADS, strict=True), 1):
        velocities = [-275. + i for i in range(551)] + [-.001, .001]
        for v in velocities:
            got = evaluate(m, case, v, p)[f"case{case}"]
            ref = reference(case, v, p)
            errs.append(abs(got - ref))
            if v*got < -1e-15:
                raise ValueError("central static curve is not dissipative")
            samples.append((case, v, got, ref))
        # The source spreads are directional differences, not confidence intervals;
        # full Cartesian corner sensitivity is conservative and not statistical.
        corners = list(itertools.product(*[
            (x-d, x+d) if d else (x,) for x, d in zip(p, spread, strict=True)
        ]))
        interval_rows = []
        for lo, hi, ylo, yhi in FIG3:
            vals = [reference(case, lo + (hi-lo)*j/20, q)
                    for q in corners for j in range(21)]
            central = [reference(case, lo + (hi-lo)*j/20, p) for j in range(21)]
            interval_rows.append(dict(
                velocity_display=[lo, hi], measured_display=[ylo, yhi],
                central_sampled_range=[min(central), max(central)],
                corner_sampled_range=[min(vals), max(vals)],
                central_intersects_display=bounds_overlap((min(central), max(central)), (ylo, yhi)),
                corner_intersects_display=bounds_overlap((min(vals), max(vals)), (ylo, yhi)),
            ))
        static.append(dict(
            case=case, source_parameters=p, directional_spreads=spread,
            corner_count=len(corners), display_checks=interval_rows,
        ))
    cases = []
    for c in (1, 2, 3):
        for label, end, h, kt in (
            ("closed_static", 0., 0., KT),
            ("open_endpoint", 20., 0., KT),
            ("history_dependent", 0., .005, KT),
            ("manufacturer_kt", 0., 0., .13),
        ):
            jhat = correlation(m, c, end_v=end, hysteresis=h, wrong_kt=kt)
            cases.append(dict(case=c, mode=label, estimated_J=jhat,
                              relative_error=(jhat/J-1)))
            if label == "closed_static" and abs(jhat-J)>1e-12:
                raise ValueError("closed correlation failed")
    # Eq8 printed signed g conflicts with a positive relaxation rate for negative
    # velocities. Witness uses assumed sigma0 (not an author parameter).
    v, sigma0, dt = -10., 1000., 1e-5
    fs, fc, vs, _ = TABLE[0]
    g = fc+(fs-fc)*math.exp(-(v/vs)**2)
    grow = math.exp(-sigma0*abs(v)/(-g)*dt)
    relax = math.exp(-sigma0*abs(v)/g*dt)
    if not grow > 1. > relax:
        raise ValueError("signed denominator witness failed")
    if max(errs) > 1e-14:
        raise ValueError("native static reference differs")
    return dict(
        paper_doi=DOI, source_url=URL,
        source_status="institutional paper PDF visually reviewed online; local bytes unavailable",
        source_transcription_sha256=source["source_sha256"],
        model_description_sha256=document_hash(m.description),
        trace_sha256=sha(canonical(samples)),
        source_conditions=dict(
            motor="ILM85", motor_temperature_C=30., motor_J_kgm2=J, kt_Nm_per_A=KT,
            manufacturer_kt_Nm_per_A=.13, reducer="CSD25", reducer_ratio=80,
            reducer_rated_Nm=75, reducer_temperature_C=[24, 27, 30, 35, 40, 45, 50],
            experiments_per_temperature=30,
            printed_MSE=[1434, 81, 73, 54], MSE_units_not_given_in_table=True,
        ),
        static_cases=static, native_static_count=len(samples), max_reference_error_Nm=max(errs),
        synthetic_correlation=dict(cases=cases, native_products_per_case=8000),
        reducer_display=dict(
            motor_side=True, near_275rad_s_not_an_exact_shared_velocity=True,
            measured_display_24C=FIG9_24, measured_display_50C=FIG9_50,
            visually_implied_ratio_range=[FIG9_50[0]/FIG9_24[1], FIG9_50[1]/FIG9_24[0]],
            source_reported_ratio=.42,
            figure10_reported_drop_over_10C_at_100rad_s=.18,
            figure10_holdout_duration_min=23,
            ratio_compatible=FIG9_50[0]/FIG9_24[1] <= .42 <= FIG9_50[1]/FIG9_24[0],
            no_author_NN_weights_or_measured_arrays=True,
        ),
        printed_eq8_signed_denominator_witness=dict(
            sigma0_assumed=sigma0, v=v, dt=dt, negative_velocity_literal_growth=grow,
            magnitude_denominator_relaxation=relax,
            not_author_dynamic_reproduction=True,
        ),
        measured_raw_rows=0, original_numeric_MSE_reproduced=False,
        full_dynamic_model_reproduced=False, hardware_acceptance=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    args = p.parse_args(argv)
    result = canonical(run())
    if args.verify_only:
        if args.out.read_bytes() != result:
            raise ValueError("result replay differs")
    else:
        with args.out.open("xb") as stream:
            stream.write(result)
    print(sha(result))


if __name__ == "__main__":
    main()
