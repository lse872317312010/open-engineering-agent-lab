"""Exact-source Motor1 Fig8/9 standstill conditional identification with native current PI."""

import argparse
import hashlib
import io
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4
from oeal.transforms import inverse_clarke

DOI = "10.3390/electronics13040699"
PDF_SHA = "bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b"
PDF_BYTES = 2373937
DT = 0.0001
BUS = 40.0
VDEAD = 0.454
LD_ID = 0.02624
R_ID = 0.84
LD_NOM = 0.0241
R_NOM = 0.78
LQ, PSI, POLES = 0.0471, 0.424, 3
TICKS = 150000
BW = math.tau * 500
ROOT = Path(__file__).resolve().parents[1]
CORE = {
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
COLS = (
    "k",
    "t_s",
    "ref_d_a",
    "id_a",
    "iq_a",
    "requested_d_v",
    "loaded_d_v",
    "dd",
    "terminal_d_v",
    "next_id_a",
    "exact_next_id_a",
    "clipped",
    "pi_gap_v",
)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def encode(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def verify_source(pdf):
    if pdf.is_symlink() or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("source PDF identity/size differs")
    if sha(pdf.read_bytes()) != PDF_SHA:
        raise ValueError("source PDF SHA differs")
    for f, h in CORE.items():
        if sha((ROOT / f).read_bytes()) != h:
            raise ValueError("native core SHA differs")


def ink_voltage(pdf):
    """Pin source before rendering; conservative plateau intervals, not author raw samples."""
    from PIL import Image

    verify_source(pdf)
    raw = subprocess.run(
        ["pdftoppm", "-f", "9", "-l", "9", "-r", "300", "-png", "-singlefile", str(pdf)],
        capture_output=True,
        check=True,
    ).stdout
    im = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB")).astype(np.int16)
    if im.shape != (3300, 2550, 3):
        raise ValueError("source Fig8 aperture size differs")
    # Page9 Fig8(b), reviewed chart x 1402..2204, y 1603..1937, ±40V.
    # Windows at 5–8s, 10–13s, away from legends and step transients.
    result = {}
    for name, xa, xb in (("zero", 1455, 1570), ("minus1", 1669, 1828), ("minus2", 1937, 2096)):
        variants = []
        for threshold in (15, 30, 50):
            a = im[1740:1800, xa:xb]
            mask = (a[:, :, 2] - a[:, :, 0] > threshold) & (a[:, :, 2] - a[:, :, 1] > threshold)
            yy, xx = np.nonzero(mask)
            if len(set(xx)) < 0.95 * (xb - xa):
                raise ValueError("unreadable blue trace plateau")
            # Inclusive ink extrema and ±2 px each ink/axis anchor, conservative.
            vals = [
                40 - 80 * (y - top) / (bottom - top)
                for y in (int(yy.min()) + 1738, int(yy.max()) + 1742)
                for top in (1601, 1605)
                for bottom in (1935, 1939)
            ]
            variants.append((min(vals), max(vals)))
        result[name] = {
            "range_v": [min(x[0] for x in variants), max(x[1] for x in variants)],
            "variants": variants,
        }
    return {
        "source_render_sha256": sha(raw),
        "size_px": [2550, 3300],
        "plateaus": result,
        "display_only": True,
    }


def dd(i):
    # Eq2 theta=0. Symmetric phase zero sign +1 per Eq3; only iq=0 fixture.
    abc = inverse_clarke(i, 0.0)
    sign = [1 if v >= 0 else -1 for v in abc]
    return float(2 * sign[0] - sign[1] - sign[2])


def estimate_steady(i1, u1, i2, u2):
    if not all(map(math.isfinite, (i1, u1, i2, u2))) or abs(i1 - i2) < 0.1:
        raise ValueError("unseparated plateau")
    d1, d2 = dd(i1), dd(i2)
    if d1 != d2 or d1 == 0:
        raise ValueError("opposite/undefined polarity plateaus")
    r = (u1 - u2) / (i1 - i2)
    v = (r * i1 - u1) / d1
    return r, v


def reported_crossing():
    # Exact displayed coordinates, including descending slope; no correction/author error.
    t = 0.0148
    current = 0.0022
    amplitude = 0.4722
    command = -9.598
    d = dd(current)
    omega = math.tau * 100
    assumptions = {
        "literal_source_3p14_mh": 1000 * (command + d * VDEAD) / (-100 * 2 * 3.14 * amplitude),
        "literal_exact_pi_mh": 1000 * (command + d * VDEAD) / (-omega * amplitude),
        "literal_with_resistance_mh": 1000
        * (command + d * VDEAD - R_ID * current)
        / (-omega * amplitude),
        "opposing_signed_mh": 1000 * (command - d * VDEAD - R_ID * current) / (-omega * amplitude),
        "omit_distortion_mh": 1000 * (command - R_ID * current) / (-omega * amplitude),
        "caption_1A_literal_mh": 1000 * (command + d * VDEAD) / (-omega),
    }
    return {
        "t_s": t,
        "measured_id_a": current,
        "measured_amplitude_a": amplitude,
        "command_ud_v": command,
        "dd": d,
        "reported_ld_mh": 26.24,
        "source_text_injection_a": 0.5,
        "source_caption_injection_a": 1.0,
        "branches": assumptions,
    }


def pulse_ref(k):
    if 40000 <= k < 90000:
        return -1.0
    if 90000 <= k < 140000:
        return -2.0
    return 0.0


def motor(kind):
    r, ld = (R_ID, LD_ID) if kind == "identified" else (R_NOM, LD_NOM)
    # Dummy J not used in locked speed electrical projection.
    return MotorParameters(r, ld, LQ, PSI, POLES, 1.0)


def native(m, x, voltage):
    c = PMSMInput(voltage, 0.0)

    def rate(_, i):
        z = state_derivative(PMSMState(float(i[0]), float(i[1]), 0.0, 0.0), c, m)
        return np.array([z.id_a, z.iq_a])

    return rk4(rate, 0.0, x, DT)


def scenario(case, kind, polarity, delay=0, amplitude=0.5):
    if (
        case not in ("pulse", "sine")
        or kind not in ("identified", "nominal")
        or polarity not in (-1, 1)
    ):
        raise ValueError("unknown scenario")
    if delay not in (0, 1) or amplitude not in (0.5, 1.0):
        raise ValueError("unknown source ambiguity fixture")
    m = motor(kind)
    r, ld = m.stator_resistance_ohm, m.d_inductance_h
    p = CurrentPIParameters(
        LD_NOM * BW, R_NOM * BW, LQ * BW, R_NOM * BW, BUS / math.sqrt(3), 12.0, BW
    )
    beta = -math.expm1(-BW * DT)
    flow = math.exp(-r / ld * DT)
    gain = -math.expm1(-r / ld * DT) / r
    x = np.zeros(2)
    state = CurrentPIState()
    prev = 0.0
    history = hashlib.sha256()
    ticks = TICKS if case == "pulse" else 2400
    stored, plateaus = [], [[], []]
    max_native = max_pi = 0.0
    clipped = 0
    for k in range(ticks):
        ref = pulse_ref(k) if case == "pulse" else amplitude * math.sin(math.tau * 100 * k * DT)
        out = current_control_step(
            p,
            state,
            reference_d_a=ref,
            reference_q_a=0.0,
            measured_d_a=float(x[0]),
            measured_q_a=float(x[1]),
            period_s=DT,
        )
        # Independent scalar PI equations plus clip/back-calculation, exact sample/issue port.
        e = ref - x[0]
        z = state.integral_d_v + p.ki_d_v_per_as * DT * e
        raw = z + p.kp_d_v_per_a * e
        command = float(np.clip(raw, -p.voltage_limit_v, p.voltage_limit_v))
        pi_gap = max(
            abs(command - out.vd_v), abs(z + beta * (command - raw) - out.next_state.integral_d_v)
        )
        max_pi = max(max_pi, pi_gap)
        if abs(out.vq_v) > 1e-12:
            raise ValueError("unexpected q voltage")
        loaded = prev if delay else out.vd_v
        d = dd(float(x[0]))
        voltage = loaded + polarity * VDEAD * d
        xn = native(m, x, voltage)
        exact = flow * x[0] + gain * voltage
        max_native = max(max_native, abs(xn[0] - exact), abs(xn[1]))
        clipped += int(out.voltage_limited)
        row = [
            k,
            k * DT,
            ref,
            *x.tolist(),
            out.vd_v,
            loaded,
            d,
            voltage,
            float(xn[0]),
            float(exact),
            int(out.voltage_limited),
            float(pi_gap),
        ]
        history.update(np.asarray(row, dtype="<f8").tobytes())
        if case == "pulse":
            for j, (start, end) in enumerate(((80000, 89000), (130000, 139000))):
                if start <= k < end:
                    plateaus[j].append([float(x[0]), loaded])
            if (
                k % 1000 == 0
                or any(abs(k - j) <= 20 for j in (40000, 90000, 140000))
                or k == ticks - 1
            ):
                stored.append(row)
        elif k >= 2000:
            stored.append(row)
        x, state, prev = xn, out.next_state, out.vd_v
    if max_native > 1e-9 or max_pi > 1e-9:
        raise ValueError("native/independent flow or PI parity failed")
    base = {
        "case": case,
        "plant": kind,
        "polarity": polarity,
        "command_delay_ticks": delay,
        "amplitude_a": amplitude,
        "ticks": ticks,
        "retained_rows": len(stored),
        "full_rows_f64le_sha256": history.hexdigest(),
        "max_native_exact_local_a": max_native,
        "max_independent_pi_v": max_pi,
        "clip_ticks": clipped,
        "trace": {"columns": COLS, "samples": stored},
    }
    if case == "pulse":
        (i1, u1), (i2, u2) = [np.mean(np.asarray(a), axis=0) for a in plateaus]
        er, ev = estimate_steady(float(i1), float(u1), float(i2), float(u2))
        base.update(
            plateau_id_a=[float(i1), float(i2)],
            plateau_command_v=[float(u1), float(u2)],
            estimated_r_ohm=er,
            estimated_signed_vdead_v=ev,
        )
    else:
        a = np.asarray(stored)
        theta = math.tau * 100 * a[:, 1]
        X = np.column_stack((np.sin(theta), np.cos(theta), np.ones(len(a))))
        current = np.linalg.lstsq(X, a[:, 3], rcond=None)[0]
        residual = a[:, 3] - X @ current
        mag = float(np.hypot(*current[:2]))
        deriv = X[:, 1] * current[0] * math.tau * 100 - X[:, 0] * current[1] * math.tau * 100
        # Separate source zero-point estimator (nearest measured downward zero every cycle).
        picks = []
        for i in range(1, len(a)):
            if a[i - 1, 3] > 0 and a[i, 3] <= 0:
                j = i - 1 if abs(a[i - 1, 3]) <= abs(a[i, 3]) else i
                den = -math.tau * 100 * mag
                cmd, loaded, d, iv = a[j, [5, 6, 7, 3]]
                picks.append(
                    {
                        "t_s": float(a[j, 1]),
                        "id_a": float(iv),
                        "dd": float(d),
                        "literal_command_mh": float(1000 * (cmd + d * VDEAD) / den),
                        "signed_loaded_corrected_mh": float(
                            1000 * (loaded + polarity * d * VDEAD - r * iv) / deriv[j]
                        ),
                        "finite_difference_mh": float(
                            1000 * (loaded + polarity * d * VDEAD - r * iv) / ((a[j, 9] - iv) / DT)
                        ),
                        "wrong_dd_mh": float(
                            1000 * (loaded - polarity * d * VDEAD - r * iv) / deriv[j]
                        ),
                    }
                )
        # Independent exact integral regression using measured endpoint and terminal hold.
        if len(picks) != 4:
            raise ValueError("expected four measured descending-zero windows")
        x0 = a[:, 3]
        x1 = a[:, 9]
        u = a[:, 8]
        # Derive L from exact scalar affine balance at known winding R; no source fit.
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = (x1 - u / r) / (x0 - u / r)
        good = np.isfinite(ratio) & (ratio > 0) & (abs(x0 - u / r) > 1e-4) & (ratio < 1)
        if int(good.sum()) < 390:
            raise ValueError("insufficient exact scalar hold rows")
        lhold = -r * DT / np.log(ratio[good])
        base.update(
            measured_fundamental_a=mag,
            harmonic_fit_residual_rms_a=float(np.sqrt(np.mean(residual**2))),
            source_downward_zero_windows=picks,
            integral_hold_ld_mh=float(1000 * np.median(lhold)),
            integral_hold_ld_max_error_mh=float(1000 * np.max(abs(lhold - ld))),
            integral_hold_valid_rows=int(good.sum()),
        )
    return base


def run(pdf, out):
    verify_source(pdf)
    source_ink = ink_voltage(pdf)
    if out.exists() or not out.parent.is_dir():
        raise ValueError("output path must be fresh under existing parent")
    # All full Fig8 histories, source-conditioned rather than independently identified.
    settings = [
        ("pulse", "identified", 1, 0, 0.5),
        ("pulse", "identified", -1, 0, 0.5),
        ("pulse", "nominal", -1, 0, 0.5),
        ("sine", "identified", 1, 0, 0.5),
        ("sine", "identified", -1, 0, 0.5),
        ("sine", "identified", -1, 1, 0.5),
        ("sine", "identified", -1, 0, 1.0),
        ("sine", "nominal", -1, 0, 0.5),
    ]
    result = {
        "doi": DOI,
        "pdf_sha256": PDF_SHA,
        "pdf_bytes": PDF_BYTES,
        "source_ink": source_ink,
        "reported_crossing": reported_crossing(),
        "clock_s": DT,
        "bus_v": BUS,
        "engineering_pi_bandwidth_rad_s": BW,
        "core_sha256": CORE,
        "scientific_acceptance": False,
        "hardware_acceptance": False,
        "runs": [],
    }
    for setting in settings:
        a = scenario(*setting)
        if a["case"] == "pulse":
            a["source_voltage_plateau_in_guard"] = [
                lo <= v <= hi
                for (lo, hi), v in zip(
                    [source_ink["plateaus"][x]["range_v"] for x in ("minus1", "minus2")],
                    a["plateau_command_v"],
                    strict=True,
                )
            ]
        result["runs"].append(a)
    raw = encode(result)
    with tempfile.TemporaryDirectory(dir=out.parent) as t:
        stage = Path(t) / "stage"
        stage.mkdir()
        (stage / "result.json").write_bytes(raw)
        (stage / "receipt.json").write_bytes(
            encode({"pdf_sha256": PDF_SHA, "result_sha256": sha(raw), "bytes": len(raw)})
        )
        stage.rename(out)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.source_pdf, args.out)
    print(
        json.dumps([{k: v for k, v in r.items() if k != "trace"} for r in result["runs"]], indent=2)
    )


if __name__ == "__main__":
    main()
