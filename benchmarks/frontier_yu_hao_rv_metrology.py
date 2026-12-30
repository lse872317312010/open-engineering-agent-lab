"""Yu/Hao RV-40E source-conditioned static fixture metrology, not a reducer fit."""

import argparse
import hashlib
import json
import os
from fractions import Fraction as F
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1038/s41598-022-25683-4"
PAPER = "https://pmc.ncbi.nlm.nih.gov/articles/PMC9758195/pdf/#page=15"
VENDOR = (
    "https://www.nabtescoprecision.com/wp-content/uploads/2026/10/"
    "nabtesco_productguide_en.pdf#page=11"
)
VENDOR_DETAIL = (
    "https://www.nabtesco.de/fileadmin/04_Service/05_Downloads/"
    "01_Produktkataloge/RV_Katalog_EN.pdf#page=101"
)
TEXT = (
    "Independent Eq3 and Eq41 metrology transcription, output-equivalent angular quantities. "
    "Measured relative angle = out - input_equivalent. "
    "Compensated relative angle = measured_relative - calibrated_fixture. "
    "This subtraction is source-grounded, not source calibration coefficients."
)
TRANS_SHA = "3479d2c86d472a0c37e67fe6d40bd2ddf374da37203d9165c1aaee1ea022efc4"
MODEL_SHA = "1445f4c7004c0ea665fbf8421aa1080e9a652cac84fa32c42d543f0305923ae8"
TRACE_SHA = "9e62275e14a643b127077202fd030a077200e5b20c860cb36855092ac8057308"
PAPER_K1 = tuple(F(x) for x in ("15.51", "15.52", "15.50"))
PAPER_K2 = tuple(F(x) for x in ("1.04", "1.06", "1.05"))
CAT_K = F(108, 60)
RATED = F(412)
ALPHAS = (F(3, 100), F(1, 10), F(1, 5))
RATIOS = (57, 81, 105, 121, 153)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def model():
    """Bind exact reviewed typed equation excerpt, not unavailable original PDF bytes."""
    digest = sha(TEXT.encode())
    if digest != TRANS_SHA:
        raise ValueError("unreviewed metrology equation transcription")
    source = verify_source(dict(
        schema="oeal.paper-source/1",
        citation=DOI,
        source_kind="transcription",
        source_sha256=digest,
        extractor="utf8",
        pages=[dict(page=1, text=TEXT, sha256=digest)],
    ))
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=digest)
    m = compile_model(dict(
        schema="oeal.algorithm-spec/1",
        id="yu-hao-fixture-correction",
        source_sha256=digest,
        period_s=1.0,
        assumptions=[
            "Static synthetic conditions, period=1s is enumeration clock only.",
            "Angles are scalar coordinates normalized to one arcsecond; "
            "input already output-equivalent.",
            "Only Eq3 and Eq41 subtraction compiled, no source B-spline/RBF reconstruction.",
        ],
        inputs=dict(out="1", input_equivalent="1", calibrated_fixture="1"),
        parameters={},
        states={},
        updates={},
        outputs=dict(relative="relative", corrected="corrected"),
        equations=[
            dict(name="relative", expr="out-input_equivalent", unit="1", anchor=anchor),
            dict(name="corrected", expr="relative-calibrated_fixture", unit="1", anchor=anchor),
        ],
    ), source)
    if document_hash(m.description) != MODEL_SHA:
        raise ValueError("reviewed metrology model identity differs")
    return m, source


def sgn(x):
    return (x > 0) - (x < 0)


def angle(t, alpha, outer, inner):
    x = abs(t)
    knee = RATED * alpha
    return sgn(t) * (min(x, knee) / inner + max(F(0), x - knee) / outer)


def fixture(t, shape):
    """Synthetic apparatus shapes, not digitized curves; approximate common endpoint only."""
    x = abs(t)
    if shape == "linear":
        return F(9, 40) * t
    if shape == "piecewise":
        return sgn(t) * (F(3, 5) * min(x, F(500)) + F(1, 10) * max(F(0), x - 500))
    raise ValueError("unreviewed fixture shape")


def slope(ts, ys):
    n = len(ts)
    mean_t = sum(ts) / n
    mean_y = sum(ys) / n
    return (
        sum((t - mean_t) * (y - mean_y) for t, y in zip(ts, ys, strict=True))
        / sum((t - mean_t) ** 2 for t in ts)
    )


def ls_interval(ts, k, eps):
    mean = sum(ts) / len(ts)
    bound = eps * sum(abs(t-mean) for t in ts) / sum((t-mean)**2 for t in ts)
    c = 1 / k
    return (1 / (c + bound), 1 / (c - bound)) if c > bound else (1 / (c + bound), None)


def endpoint_interval(span, k, eps, torque_endpoint=F(11, 5)):
    """Rectangular sensitivity, not a calibrated uncertainty or author LS interval."""
    d = span / k
    lo = (span - 2 * torque_endpoint) / (d + 2 * eps)
    hi = (span + 2 * torque_endpoint) / (d - 2 * eps) if d > 2 * eps else None
    return lo, hi


def run():
    m, src = model()
    records = []
    maxerr = 0.0
    required_over = 1 / CAT_K - 1 / PAPER_K1[0]
    cases = []
    for alpha in ALPHAS:
        knee = RATED * alpha
        ts = [knee + (RATED - knee) * F(i, 40) for i in range(41)]
        signed = [-t for t in reversed(ts)] + ts
        for label, outer, inner in (
            ("paper_repeat1", PAPER_K1[0], PAPER_K2[0]),
            ("paper_repeat2", PAPER_K1[1], PAPER_K2[1]),
            ("paper_repeat3", PAPER_K1[2], PAPER_K2[2]),
            # The paper inner slope isolates the vendor outer sensitivity, not vendor K2.
            ("vendor_outer_sensitivity", CAT_K, PAPER_K2[0]),
        ):
            for shape in ("linear", "piecewise"):
                for mode in ("ideal_calibration", "uncalibrated", "finite_artifact_hypothesis"):
                    if mode == "finite_artifact_hypothesis" and label != "vendor_outer_sensitivity":
                        continue
                    recovered = []
                    for t in signed:
                        theta = angle(t, alpha, outer, inner)
                        fix = fixture(t, shape)
                        artifact = (
                            t * required_over if mode == "finite_artifact_hypothesis" else F(0)
                        )
                        common = F(1, 10) * t
                        calibrated = F(0) if mode == "uncalibrated" else fix + artifact
                        result = m.step(dict(
                            out=float(theta + fix + common),
                            input_equivalent=float(common),
                            calibrated_fixture=float(calibrated),
                        ), {})
                        expected = theta + fix - calibrated
                        got = result["outputs"]["corrected"]
                        error = abs(got - float(expected))
                        maxerr = max(maxerr, error)
                        if error >= 1e-10:
                            raise ValueError("compiled relative-angle correction mismatch")
                        recovered.append(expected)
                        records.append(dict(
                            alpha=float(alpha), branch=label, fixture=shape, mode=mode,
                            torque_Nm=float(t), corrected_arcsec=got,
                            reference_arcsec=float(expected),
                        ))
                    kpos = 1 / slope(ts, recovered[41:])
                    kneg = 1 / slope(signed[:41], recovered[:41])
                    mean = (kpos + kneg) / 2
                    if mode == "ideal_calibration" and mean != outer:
                        raise ValueError("ideal fixture subtraction differs")
                    if mode == "finite_artifact_hypothesis" and mean != PAPER_K1[0]:
                        raise ValueError("conditional artifact witness differs")
                    cases.append(dict(
                        alpha=float(alpha), branch=label, fixture=shape, mode=mode,
                        apparent_outer_Nm_per_arcsec=float(mean),
                    ))
    intervals = []
    for alpha in ALPHAS:
        knee = RATED * alpha
        ts = [knee + (RATED - knee) * F(i, 40) for i in range(41)]
        frames = [(f"input_divided_by_{n}", F(2) + F(1, n)) for n in RATIOS]
        frames.append(("both_already_output_equivalent", F(3)))
        for frame, eps in frames:
            for label, k in (("paper_repeat1", PAPER_K1[0]), ("vendor_outer", CAT_K)):
                lo, hi = ls_interval(ts, k, eps)
                e1, e2 = endpoint_interval(RATED-knee, k, eps)
                intervals.append(dict(
                    alpha=float(alpha), frame=frame, branch=label,
                    residual_endpoint_arcsec=float(eps),
                    ls_angle_only_Nm_per_arcsec=[float(lo), float(hi) if hi else None],
                    two_point_with_torque_bound_Nm_per_arcsec=[
                        float(e1), float(e2) if e2 else None
                    ],
                ))
    for a, b in zip(intervals[::2], intervals[1::2], strict=True):
        for key in ("ls_angle_only_Nm_per_arcsec", "two_point_with_torque_bound_Nm_per_arcsec"):
            if not a[key][0] > b[key][1]:
                raise ValueError("conditional separated interval witness differs")
    trace = sha(json.dumps(records, sort_keys=True, allow_nan=False).encode())
    if trace != TRACE_SHA:
        raise ValueError("reviewed synthetic compensation trace differs")
    return dict(
        paper_doi=DOI,
        paper_source=PAPER,
        vendor_source=VENDOR,
        vendor_detail=VENDOR_DETAIL,
        source_status="indexed primary online full text, no local original PDF bytes",
        source_transcription_sha256=src["source_sha256"],
        model_description_sha256=document_hash(m.description),
        synthetic_trace_sha256=trace,
        table_paper_k1_Nm_per_arcsec=list(map(float, PAPER_K1)),
        table_paper_k2_Nm_per_arcsec=list(map(float, PAPER_K2)),
        vendor_outer_reference_Nm_per_arcsec=float(CAT_K),
        vendor_rated_Nm=float(RATED),
        apparent_outer_reference_ratio=float(PAPER_K1[0] / CAT_K),
        conditional_reconciliation_excess_subtracted_compliance_arcsec_per_Nm=float(required_over),
        conditional_artifact_stiffness_Nm_per_arcsec=float(1 / required_over),
        scenarios=cases,
        intervals=intervals,
        compiled_cases=len(records),
        compiled_max_abs_error_arcsec=maxerr,
        closed_loop_admission=False,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
        scope="Static reversible synthetic compensation/uncertainty witness. "
              "No actual curve, no hysteresis or dynamic plant, no author neural calibration, "
              "no measured uncertainty.",
    )


def publish(output, *, verify_only=False):
    out = Path(os.path.abspath(output))
    if out.parent.resolve() != out.parent or not out.parent.is_dir() or out.is_symlink():
        raise ValueError("linked or invalid output location")
    if verify_only:
        if not out.is_file() or out.resolve() != out:
            raise ValueError("existing regular result required")
    elif out.exists():
        raise ValueError("fresh output required")
    raw = canonical(run())
    if verify_only:
        if out.resolve() != out or out.read_bytes() != raw:
            raise ValueError("fresh metrology results differ")
    else:
        with out.open("xb") as stream:
            stream.write(raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        publish(args.out, verify_only=args.verify_only)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
