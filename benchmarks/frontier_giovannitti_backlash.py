"""Giovannitti published simulation/workbook optimizer-receipt replay, not hardware."""

import argparse
import hashlib
import io
import json
import math
import re
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1007/s10845-022-01934-z"
PAPER = (
    "https://iris.polito.it/retrieve/e384c434-6cb3-d4b2-e053-9f05fe0a1d67/"
    "Giovannitti_et_al-2022-Journal_of_Intelligent_Manufacturing.pdf"
)
REPO = "https://github.com/ElianaGiovannitti/Backlash-estimation"
BOOK = "Speeddata12.xlsx"
NB = "Backlash_fit_30experiments_300_200.ipynb"
BOOK_SHA = "fc6dd8de7a125e48964b5a280a4af143845fd0212ca1988218822ff9d96d855c"
NB_SHA = "de0330e9b73fcf69dd40bccb564a5fbd115f8bc5a9909fdc126153260b02489d"
TRANS_SHA = "6a2e799783ebde0df27a6303c62897030caa2293eee1b78d39cf34ce8a68ed9c"
MODEL_SHA = "8162aebcd243fa502019f89bbf91fcaf8963a6655e26c17253bb82d4a5b63537"
TEXT = (
    "Reviewed equation 7: sum paired alternating damped pulses, then offset "
    "to commanded speed per equation 11. The author notebook uses 12 pairs, "
    "strict open gate and fixed delays 0.2 and 0.4 seconds. Equation 10 "
    "cubic calibration uses the printed coefficients; source amplitude unit "
    "mapping tested explicitly."
)
THEORY = (0.2769, 0.4159, 0.5245, 0.6263, 0.7246, 0.8162, 0.8976, 0.9757, 1.0639, 1.1385)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def source_inputs(root):
    data = {}
    for name, size, digest in ((BOOK, 48583, BOOK_SHA), (NB, 2032000, NB_SHA)):
        path = root / name
        if not path.is_file() or path.resolve() != path or path.stat().st_size != size:
            raise ValueError("missing, linked or wrong-size source asset")
        raw = path.read_bytes()
        if sha(raw) != digest:
            raise ValueError("source asset identity differs")
        data[name] = raw
    return data


def load_speed(raw):
    if sha(raw) != BOOK_SHA:
        raise ValueError("workbook identity differs")
    from openpyxl import load_workbook

    w = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        if w.sheetnames != ["Speed_data_12"]:
            raise ValueError("workbook sheet differs")
        rows = list(w.active.values)
    finally:
        w.close()
    if len(rows) != 2402 or rows[0] != (None, None):
        raise ValueError("source workbook shape differs")
    time, speed = np.asarray(rows[1:], dtype=float).T
    if (
        not np.isfinite(speed).all()
        or not np.isfinite(time).all()
        or not np.allclose(time, np.arange(2401) * 0.002, rtol=0.0, atol=1e-12)
    ):
        raise ValueError("source time grid differs")
    return time, speed


def parse_notebook(raw):
    if sha(raw) != NB_SHA:
        raise ValueError("notebook identity differs")
    nb = json.loads(raw)
    text = "".join(
        "".join(o.get("text", [])) for cell in nb["cells"] for o in cell.get("outputs", [])
    )
    # Read saved printed values; never execute notebook cells or embedded outputs.
    return parse_stdout(text)


def parse_stdout(text):
    matches = re.findall(
        r"out = \[A, t0, tau, omega, c, t1, t2, T\] =\s*=\s*"
        r"\[([^\]]+)\]\s*error = ([^\n]+)",
        text,
    )
    if len(matches) != 30:
        raise ValueError("optimizer receipt count differs")
    receipts = []
    for p, e in matches:
        p = tuple(map(float, p.split()))
        e = float(e)
        if (
            len(p) != 9
            or not all(math.isfinite(v) for v in (*p, e))
            or e <= 0
            or p[-2:] != (0.2, 0.4)
        ):
            raise ValueError("printed receipt or notebook period differs")
        receipts.append((p, e))
    return receipts


def model():
    h = sha(TEXT.encode())
    if h != TRANS_SHA:
        raise ValueError("reviewed equation transcription differs")
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=h,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=h)],
        )
    )
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=h)
    equations = (
        ("predicted", "offset+amplitude*pair_sum"),
        ("gap", "1e-6*(-0.0018*amp_cal**3+0.4323*amp_cal**2+9.2524*amp_cal+34.0313)"),
    )
    m = compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="giovannitti-backlash-signature",
            source_sha256=h,
            period_s=0.002,
            assumptions=[
                "Source time grid; static evaluation, not a joint dynamics solver.",
                "External gated exponential/sine pulse features joined by native arithmetic.",
                "Numeric coordinates normalized to rps, second and rad; scale conversion tested.",
                "Notebook parameter receipt rounded; equation 10 cubic tested separately.",
            ],
            inputs={n: "1" for n in ("offset", "amplitude", "pair_sum", "amp_cal")},
            parameters={},
            states={},
            updates={},
            outputs={n: n for n, _ in equations},
            equations=[dict(name=n, expr=e, unit="1", anchor=anchor) for n, e in equations],
        ),
        source,
    )
    if document_hash(m.description) != MODEL_SHA:
        raise ValueError("reviewed model identity differs")
    return m, source


def scalar_feature(t, p, *, paper_clock=False):
    _, t0, tau, omega, _, upper, lower, T, TT = p
    if paper_clock:
        T, TT = 0.204, 0.408

    def pulse(start):
        elapsed = t - start
        if not lower < elapsed < upper:
            return 0.0
        return math.exp(-(elapsed - lower) * tau) * math.sin(omega * elapsed)

    return math.fsum(pulse(t0 + i * TT) - pulse(t0 + i * TT + T) for i in range(12))


def vector_reference(t, p):
    amp, t0, tau, omega, c, upper, lower, T, TT = p

    def pulse(start):
        d = t - start
        return amp * (d > lower) * (d < upper) * np.exp(-(d - lower) * tau) * np.sin(omega * d)

    output = np.full(t.shape, c)
    for i in range(12):
        output += pulse(t0 + i * TT) - pulse(t0 + i * TT + T)
    return output


def rmse(x, y):
    return float(np.sqrt(np.mean((x - y) ** 2)))


def run(speed_bytes, receipts):
    t, v = load_speed(speed_bytes)
    m, s = model()
    if len(receipts) != 30:
        raise ValueError("30 source optimization receipts required")
    results = []
    trace = []
    peak_to_peak = float(np.ptp(v))
    for i, (p, logged_error) in enumerate(receipts, 1):
        amp, _, _, _, c, *_ = p
        got = []
        wrong = []
        for ts in t:
            got.append(
                m.step(
                    dict(
                        offset=c,
                        amplitude=amp,
                        pair_sum=scalar_feature(float(ts), p),
                        amp_cal=abs(amp),
                    ),
                    {},
                )["outputs"]["predicted"]
            )
            wrong.append(c + amp * scalar_feature(float(ts), p, paper_clock=True))
        ref = vector_reference(t, p)
        discrepancy = float(np.max(np.abs(np.asarray(got) - ref)))
        error = rmse(v, np.asarray(got))
        if discrepancy > 1e-10 or abs(error - logged_error) > 1e-6:
            raise ValueError("author receipt replay mismatch")
        results.append(
            dict(
                run=i,
                abs_fitted_A_rps=abs(amp),
                logged_rmse_rps=logged_error,
                replay_rmse_rps=error,
                native_vs_vector_max_rps=discrepancy,
                paper_clock_replay_rmse_rps=rmse(v, np.asarray(wrong)),
                outside_paper_A_bound=abs(amp) > peak_to_peak / 2,
            )
        )
        trace.append([i, error, discrepancy])
    calibration = []
    for i, a in enumerate(THEORY):
        expected = (3 + 2 * i) * 1e-4
        pair = []
        for scale in (1, 60):
            q = a * scale
            gap = m.step(dict(offset=0.0, amplitude=0.0, pair_sum=0.0, amp_cal=q), {})["outputs"][
                "gap"
            ]
            reference = 1e-6 * (((0.4323 - 0.0018 * q) * q + 9.2524) * q + 34.0313)
            if abs(gap - reference) > 1e-14:
                raise ValueError("cubic reference differs")
            pair.append(gap)
        calibration.append(
            dict(
                theory_A_rps=a,
                source_delta_rad=expected,
                literal_rps_rad=pair[0],
                rpm_conversion_rad=pair[1],
            )
        )
    nonzero = max(abs(x["literal_rps_rad"] - x["source_delta_rad"]) for x in calibration)
    converted = max(abs(x["rpm_conversion_rad"] - x["source_delta_rad"]) for x in calibration)
    if not converted < nonzero / 50:
        raise ValueError("expected scale discrepancy not retained")
    groups = dict(
        best=sum(x["replay_rmse_rps"] < 0.06 for x in results),
        intermediate=sum(0.06 <= x["replay_rmse_rps"] < 0.14 for x in results),
        higher=sum(x["replay_rmse_rps"] >= 0.14 for x in results),
    )
    return dict(
        paper_doi=DOI,
        paper_source=PAPER,
        author_repository=REPO,
        source_license="EUPL-1.2 author repository, no source files redistributed",
        workbook_sha256=BOOK_SHA,
        notebook_sha256=NB_SHA,
        source_transcription_sha256=s["source_sha256"],
        model_description_sha256=document_hash(m.description),
        replay_trace_sha256=sha(canonical(trace)),
        source_rows=len(t),
        native_evaluations=len(t) * 30,
        source_data_kind=("author original simulated encoder speed, "
                          "not independent measured hardware"),
        speed_range_rps=[float(v.min()), float(v.max())],
        time_range_s=[float(t.min()), float(t.max())],
        sample_period_s=0.002,
        optimizer_receipt_count=30,
        max_abs_rmse_replay_difference=max(
            abs(x["replay_rmse_rps"] - x["logged_rmse_rps"]) for x in results
        ),
        max_native_vector_difference=max(x["native_vs_vector_max_rps"] for x in results),
        optimizer_receipt_groups=groups,
        optimizer_rerun=False,
        notebook_clock_s=[0.2, 0.4],
        paper_table_clock_s=[0.204, 0.408],
        notebook_A_bound_multiplier=1.3,
        paper_A_bound_multiplier=1.0,
        runs=results,
        cubic_calibration=calibration,
        max_literal_cubic_error_rad=nonzero,
        max_rpm_converted_cubic_error_rad=converted,
        source_printed_cubic_RMSE_rad=8.6983e-10,
        original_Fig12_fit_reproduced=False,
        source_table3_physical_A_known_rps=[0.6263, 0.6755, 0.7246],
        source_table3_physical_A_mean_rps=[0.5704, 0.6678, 0.7615],
        source_table4_Robot_A_B_mean_rps=[0.0204, 0.2194],
        source_table4_actual_gap_measured=False,
        measured_hardware_rows=0,
        full_paper_acceptance=False,
        hardware_acceptance=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    assets = source_inputs(a.source_root.absolute())
    value = canonical(run(assets[BOOK], parse_notebook(assets[NB])))
    if a.verify_only:
        if a.out.read_bytes() != value:
            raise ValueError("result replay differs")
    else:
        with a.out.open("xb") as f:
            f.write(value)
    print(sha(value))


if __name__ == "__main__":
    main()
