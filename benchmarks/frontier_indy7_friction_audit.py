"""Tadese Indy7 exact source table and conditional bristle hold audit."""

import argparse
import hashlib
import json
import math
import re
import subprocess
from decimal import Decimal
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.3390/s22249708"
PAPER = "https://www.mdpi.com/1424-8220/22/24/9708"
PDF = (
    "https://mdpi-res.com/d_attachment/sensors/sensors-22-09708/article_deploy/sensors-22-09708.pdf"
)
PDF_SHA = "5ef1c473926367a753b0c381c8a22fb392dc570d21c8675c17b68e742c23468b"
SOURCE_SHA = "c9f3b4f6abb2dbcb98076fe9b90f3751778a1aed0ff25d717d7aa1e03e23eeb1"
RATIO_SHA = "504e036b28788703bd766799a2c45c7c034d8b239aa0a31b53d5d165197ce3f7"
BRISTLE_SHA = "a04c0b6dbc9ccef97bea1e409cb3648a720e9e119d5ff2a1f916ddb8b94f0c4c"
SIGMA0 = (16804, 12930, 1820, 1649, 1106, 985)
SIGMA1 = (270, 233, 105, 81, 72, 68)
DT = 0.00025
TEXT = (
    "Indy7 paper Eq12: bristle derivative is velocity minus sigma0 times absolute "
    "velocity divided by g times deflection. Eq13/16 friction is sigma0*z plus "
    "sigma1*z_dot plus velocity-temperature viscous term. Eq14 as printed is even "
    "in velocity; Eq19 fits magnitude. Appendix A2 relative change uses cold "
    "minus hot divided by cold times 100 percent. Tables3/4 relative improvement "
    "uses conventional error minus proposed error divided by conventional error."
)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def canonical(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def extract(path):
    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != 2136116:
        raise ValueError("linked, missing or incorrect Indy7 PDF")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("Indy7 original PDF digest differs")
    # stdin pins extraction to verified bytes, without a second file read.
    text = subprocess.run(
        ["pdftotext", "-layout", "-", "-"],
        input=raw,
        capture_output=True,
        check=True,
        timeout=20,
    ).stdout.decode("utf-8")
    pages = text.split("\f")
    if len(pages) != 22 or "10.3390/s22249708" not in text:
        raise ValueError("Indy7 extracted source identity differs")
    return pages


def number_interval(token):
    x = Decimal(token)
    if token == "1e-6":
        # Displayed symbolic equality only, not an inferred precision interval.
        return x, x
    half = Decimal(5).scaleb(x.as_tuple().exponent - 1)
    return x - half, x + half


def ratio_interval(cold, hot, magnitude):
    c0, c1 = number_interval(cold)
    h0, h1 = number_interval(hot)
    if c0 <= 0 <= c1:
        raise ValueError("rounding interval crosses zero denominator")
    candidates = [100 * (c - h) / c for c in (c0, c1) for h in (h0, h1)]
    lo, hi = min(candidates), max(candidates)
    if magnitude:
        lo, hi = (Decimal(0) if lo <= 0 <= hi else min(abs(lo), abs(hi))), max(abs(lo), abs(hi))
    return float(lo), float(hi)


def parse_a2(pages):
    pattern = re.compile(
        r"^\s*ΦB(\d+)\s+(-?\d+\.\d+|1e-6)\s+(-?\d+\.\d+|1e-6)\s+"
        r"([↑↓→])(?:\s+(\d+(?:\.\d+)?)%)?\s+"
        r"(-?\d+\.\d+|1e-6)\s+(-?\d+\.\d+|1e-6)\s+"
        r"([↑↓→])(?:\s+(\d+(?:\.\d+)?)%)?\s*$",
        re.MULTILINE,
    )
    text = (pages[18] + pages[19]).replace("−", "-").replace("1 × 10-6", "1e-6")
    records = []
    for m in pattern.finditer(text):
        i, c, h, d, p, pc, ph, pd, pp = m.groups()
        records.append((int(i), (c, h, d, p), (pc, ph, pd, pp)))
    if [x[0] for x in records] != list(range(1, 59)):
        raise ValueError("Indy7 Appendix A2 source row inventory differs")
    return records


def parse_rmse(pages):
    lines = pages[15].splitlines()
    records = []
    label = None
    for line in lines:
        if "Table 3. RMSE" in line:
            label = "cold"
        elif "Table 4. RMSE" in line:
            label = "hot"
        elif label and re.match(r"^\s*[1-6]\s+\d+\.\d+", line):
            tok = line.split()
            if len(tok) != 10 or not all(tok[i].endswith("%") for i in (3, 6, 9)):
                raise ValueError("Indy7 RMSE source columns differ")
            for j in range(3):
                a, b, c = tok[1 + 3 * j : 4 + 3 * j]
                records.append((label, int(tok[0]), "ABC"[j], a, b, c[:-1]))
    if len(records) != 36:
        raise ValueError("Indy7 Table3/4 inventory differs")
    return records


def models():
    h = sha(TEXT.encode())
    s = verify_source(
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

    def compile(id_, inputs, expr):
        eq = [dict(name=k, expr=v, unit="1", anchor=anchor) for k, v in expr.items()]
        return compile_model(
            dict(
                schema="oeal.algorithm-spec/1",
                id=id_,
                source_sha256=h,
                period_s=DT,
                assumptions=[
                    "Arithmetic source formula audit; numerical SI coordinates.",
                    "Static table rows are enumeration not time.",
                    "Bristle component holds velocity and synthetic positive g.",
                    "Exponential and absolute values supplied as external primitives.",
                ],
                inputs={n: "1" for n in inputs},
                parameters={},
                states={},
                updates={},
                equations=eq,
                outputs={e["name"]: e["name"] for e in eq},
            ),
            s,
        )

    ratio = compile("indy7-relative-change", ["cold", "hot"], {"ratio": "100*(cold-hot)/cold"})
    bristle = compile(
        "indy7-bristle-hold",
        ["s0", "s1", "v", "rate", "z", "eqz", "decay", "fvisc"],
        {
            "znext": "eqz+(z-eqz)*decay",
            "dotz": "v-rate*z",
            "torque": "s0*z+s1*dotz+fvisc",
        },
    )
    if (
        h != SOURCE_SHA
        or document_hash(ratio.description) != RATIO_SHA
        or document_hash(bristle.description) != BRISTLE_SHA
    ):
        raise ValueError("Indy7 source or model identity differs")
    return ratio, bristle, s


def ratio_audit(m, records):
    summaries = []
    anomalies = []
    dir_fail = []
    floor = []
    maxerr = 0.0
    for method, idx in (("conventional", 1), ("proposed", 2)):
        magnitudes = []
        definitely_large = 0
        possibly_large = 0
        printable_large = 0
        compatible = 0
        for row in records:
            i = row[0]
            c, h, d, p = row[idx]
            cv, hv = Decimal(c), Decimal(h)
            exact = 100 * (cv - hv) / cv
            native = m.step({"cold": float(cv), "hot": float(hv)}, {})["outputs"]["ratio"]
            maxerr = max(maxerr, abs(native - float(exact)))
            mag = abs(float(exact))
            magnitudes.append(mag)
            if c == h == "1e-6":
                floor.append((method, i))
                continue
            lo, hi = ratio_interval(c, h, True)
            definitely_large += lo > 20
            possibly_large += hi > 20
            v = Decimal(p or "0")
            plo, phi = number_interval(p or "0")
            printable_large += v > 20
            if d == "→":
                pc, pch = number_interval(c), number_interval(h)
                fits = pc[0] <= pch[1] and pch[0] <= pc[1]
            else:
                fits = float(plo) <= hi and float(phi) >= lo
            if fits:
                compatible += 1
            else:
                anomalies.append(
                    dict(
                        method=method,
                        row=i,
                        display_percent=float(v),
                        recomputed_abs_percent=mag,
                        rounding_interval=[lo, hi],
                    )
                )
            c_lo, c_hi = number_interval(c)
            h_lo, h_hi = number_interval(h)
            if (d == "↑" and h_hi < c_lo) or (d == "↓" and h_lo > c_hi):
                dir_fail.append(dict(method=method, row=i, source_arrow=d))
        summaries.append(
            dict(
                method=method,
                displayed_pair_count=58,
                central_over20=sum(v > 20 for v in magnitudes),
                printed_over20=printable_large,
                definite_over20=definitely_large,
                possible_over20=possibly_large,
                percentage_rounding_compatible_nonfloor=compatible,
                median_abs_percent=float(np.median(magnitudes)),
            )
        )
    return dict(
        methods=summaries,
        rounding_incompatible=anomalies,
        direction_incompatible=dir_fail,
        displayed_symbolic_equal_pairs=floor,
        native_table_reference_max_pp=maxerr,
    )


def rmse_audit(m, records):
    out = []
    maxerr = 0.0
    for label in ("cold", "hot"):
        vals = []
        printed = []
        incompatible = []
        for temp, j, tr, c, h, p in records:
            if temp != label:
                continue
            exact = 100 * (Decimal(c) - Decimal(h)) / Decimal(c)
            got = m.step({"cold": float(c), "hot": float(h)}, {})["outputs"]["ratio"]
            maxerr = max(maxerr, abs(got - float(exact)))
            lo, hi = ratio_interval(c, h, False)
            plo, phi = number_interval(p)
            if float(plo) > hi or float(phi) < lo:
                incompatible.append(
                    dict(
                        joint=j,
                        trajectory=tr,
                        printed=float(p),
                        recomputed=float(exact),
                        rounding_interval=[lo, hi],
                    )
                )
            vals.append(float(exact))
            printed.append(float(p))
        out.append(
            dict(
                temperature=label,
                cases=len(vals),
                all_improved=min(vals) > 0,
                recomputed_min_percent=min(vals),
                recomputed_max_percent=max(vals),
                printed_max_percent=max(printed),
                rounding_incompatible=incompatible,
            )
        )
    return out, maxerr


def bristle_audit(m):
    count = 0
    referr = 0.0
    tauerr = 0.0
    unstable = []
    direction = []
    for j, (s0, s1) in enumerate(zip(SIGMA0, SIGMA1, strict=True), 1):
        for g in (1.0, 5.0, 10.0):
            for v in (-2.0, -1.0, -0.2, 0.2, 1.0, 2.0):
                rate = s0 * abs(v) / g
                decay = math.exp(-rate * DT)
                eqz = math.copysign(g / s0, v)
                z = 0.0
                for k in range(50):
                    got = m.step(
                        dict(
                            s0=float(s0),
                            s1=float(s1),
                            v=v,
                            rate=rate,
                            z=z,
                            eqz=eqz,
                            decay=decay,
                            fvisc=0.0,
                        ),
                        {},
                    )["outputs"]
                    ref = eqz * (-math.expm1(-rate * DT * (k + 1)))
                    refz = eqz * (-math.expm1(-rate * DT * k))
                    tr = s0 * refz + s1 * v * math.exp(-rate * DT * k)
                    referr = max(referr, abs(got["znext"] - ref))
                    tauerr = max(tauerr, abs(got["torque"] - tr))
                    z = got["znext"]
                    count += 1
                if abs(1 - rate * DT) > 1:
                    unstable.append(dict(joint=j, g_Nm=g, speed_rad_s=v, euler_pole=1 - rate * DT))
                # Synthetic g and positive viscous magnitude; compare literal and odd extension.
                fvisc = g * 2
                lit = (
                    m.step(
                        dict(
                            s0=float(s0),
                            s1=float(s1),
                            v=v,
                            rate=rate,
                            z=eqz,
                            eqz=eqz,
                            decay=decay,
                            fvisc=fvisc,
                        ),
                        {},
                    )["outputs"]["torque"]
                    * v
                )
                odd = (
                    m.step(
                        dict(
                            s0=float(s0),
                            s1=float(s1),
                            v=v,
                            rate=rate,
                            z=eqz,
                            eqz=eqz,
                            decay=decay,
                            fvisc=math.copysign(fvisc, v),
                        ),
                        {},
                    )["outputs"]["torque"]
                    * v
                )
                direction.append((lit, odd))
    if referr > 1e-12 or tauerr > 1e-10 or min(x[1] for x in direction) < 0:
        raise ValueError("Indy7 bristle independent reference differs")
    return dict(
        native_bristle_hold_ticks=count,
        native_direction_evaluations=2 * len(direction),
        independent_z_max_rad=referr,
        independent_bristle_torque_max_Nm=tauerr,
        euler_unstable_conditional_cases=len(unstable),
        euler_max_absolute_pole=max(abs(x["euler_pole"]) for x in unstable),
        literal_negative_power_cases=sum(x[0] < 0 for x in direction),
        odd_extension_negative_power_cases=sum(x[1] < 0 for x in direction),
        literal_min_synthetic_power_W=min(x[0] for x in direction),
    )


def run(pages):
    a2 = parse_a2(pages)
    rmse = parse_rmse(pages)
    page9 = pages[8]
    if not re.search(r"σ0\s+16,804\s+12,930\s+1820\s+1649\s+1106\s+985", page9):
        raise ValueError("Indy7 Table2 stiffness differs")
    if not re.search(r"σ1\s+270\s+233\s+105\s+81\s+72\s+68", page9):
        raise ValueError("Indy7 Table2 damping differs")
    m, b, s = models()
    audit = ratio_audit(m, a2)
    rmse_a, rmseerr = rmse_audit(m, rmse)
    hold = bristle_audit(b)
    return dict(
        paper_doi=DOI,
        publisher_url=PAPER,
        source_pdf_url=PDF,
        source_pdf_sha256=PDF_SHA,
        source_transcription_sha256=s["source_sha256"],
        source_pages=21,
        source_a2_rows=len(a2),
        source_rmse_cases=len(rmse),
        native_ratio_evaluations=2 * len(a2) + len(rmse),
        ratio_model_sha256=document_hash(m.description),
        bristle_model_sha256=document_hash(b.description),
        source_table_a2_audit=audit,
        source_table34_audit=rmse_a,
        native_rmse_reference_max_pp=rmseerr,
        source_sigma0=list(SIGMA0),
        source_sigma1=list(SIGMA1),
        source_sample_period_s=DT,
        conditional_bristle=hold,
        source_raw_measurement_rows=0,
        source_temperature_viscous_coefficients_complete=False,
        source_full_dynamics_rerun=False,
        full_paper_acceptance=False,
        hardware_acceptance=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    raw = canonical(run(extract(a.source_pdf)))
    if a.verify_only:
        if a.out.read_bytes() != raw:
            raise ValueError("Indy7 result replay differs")
    else:
        with a.out.open("xb") as f:
            f.write(raw)
    print(sha(raw))


if __name__ == "__main__":
    main()
