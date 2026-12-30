"""Sun source-scoped HFI carrier timing and conditional native phase tracking."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import secrets
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

DOI = "10.3390/electronics15163526"
PDF_SHA = "5e167706a23a14ea97c965e34aa5ce8447611bbd4ac535d12975c4d2ac87165a"
PDF_BYTES = 6149940
CORE = {
    "benchmarks/frontier_sun_presync.py": (
        "3e0314d8ff38fa95e5166e1e585ebfa8a7aa66ea837c95aa9e6fe8eb520aec50"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
R, LD, LQ, PSI, P, TS = 3.69, 0.009141, 0.013742, 0.034, 5, 1e-4
BUS, INJ = 70.0, 20.0
SLOPE = INJ * TS * (1 / LD - 1 / LQ)
N = 2500
BW = math.tau * 100
KP, KI = 80.0, 1000.0
# RPM, initial error degrees, detector sign scheme, post-demod LPF Hz,
# actual (not merely estimated) source saliency and assumed bus/injection.
CASES = (
    (60, 15.0, "aligned", 300.0, True, 70.0, 20.0),
    (60, -15.0, "aligned", 300.0, True, 70.0, 20.0),
    (120, 15.0, "aligned", 300.0, True, 70.0, 20.0),
    (-60, 15.0, "aligned", 300.0, True, 70.0, 20.0),
    (60, 15.0, "next_sign", 300.0, True, 70.0, 20.0),
    (60, 15.0, "opposed_loop", 300.0, True, 70.0, 20.0),
    (60, 15.0, "aligned", 0.0, True, 70.0, 20.0),
    (60, 15.0, "aligned", 50.0, True, 70.0, 20.0),
    (60, 179.0, "aligned", 300.0, True, 70.0, 20.0),
    (60, 90.0, "aligned", 300.0, True, 70.0, 20.0),
    (60, 15.0, "aligned", 300.0, False, 70.0, 20.0),
    (60, 15.0, "aligned", 300.0, True, 12.0, 20.0),
    (60, 15.0, "aligned", 300.0, True, 70.0, 0.0),
)
TEXT = (
    "Sun Eqs 10-12: consecutive extracted high-frequency current increment, "
    "compensate using injected voltage polarity, and project into phase-error "
    "signal with sine and cosine of estimated position. Source carrier-based "
    "separator has no cutoff; a two-sample average/difference is a declared "
    "conditional interpretation, not author software."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_core(pdf):
    p = Path(pdf).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Sun presync PDF required")
    if sha(p.read_bytes()) != PDF_SHA:
        raise ValueError("Sun HFI source identity differs")
    root = Path(__file__).resolve().parents[1]
    for name, digest in CORE.items():
        q = root / name
        if q.resolve() != q or sha(q.read_bytes()) != digest:
            raise ValueError("Sun HFI core identity differs")


def wrap(x):
    return (x + math.pi) % math.tau - math.pi


def detector_compiler():
    from oeal.algorithm_model import compile_model
    from oeal.paper_source import verify_source

    h = sha(TEXT.encode())
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            extractor="utf8",
            source_sha256=h,
            pages=[dict(page=1, text=TEXT, sha256=h)],
        )
    )
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=h)
    exp = {
        "hfa": "(ia-pa)/2",
        "hfb": "(ib-pb)/2",
        "lfa": "(ia+pa)/2",
        "lfb": "(ib+pb)/2",
        "dca": "sgn*(hfa-ha)",
        "dcb": "sgn*(hfb-hb)",
        "eps": "sn*dca-cs*dcb",
    }
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="sun-hfi-carrier-candidate",
            source_sha256=h,
            period_s=TS,
            assumptions=[
                "Source does not specify exact carrier separation.",
                "Conditional centered average, alternating component and previous held polarity.",
            ],
            inputs={k: "A" for k in ("ia", "ib", "pa", "pb", "ha", "hb")}
            | {"sgn": "1", "sn": "1", "cs": "1"},
            parameters={},
            states={},
            updates={},
            equations=[dict(name=n, expr=e, unit="A", anchor=anchor) for n, e in exp.items()],
            outputs={n: n for n in exp},
        ),
        src,
    )


def ideal_detector(theta, error, ld=LD, lq=LQ, inj=INJ):
    """Eq8 ideal frozen-angle HFI increment; independent rotating matrix expression."""
    import numpy as np

    c, s = math.cos(theta), math.sin(theta)
    rot = np.array([[c, -s], [s, c]])
    hat = theta + error
    pulse = np.array([math.cos(hat), math.sin(hat)])
    vec = inj * TS * rot @ np.diag([1 / ld, 1 / lq]) @ rot.T @ pulse
    eps = float(np.dot([math.sin(hat), -math.cos(hat)], vec))
    expected = 0.5 * inj * TS * (1 / ld - 1 / lq) * math.sin(2 * error)
    return eps, expected


def static_audit():
    errors = []
    for k in range(361):
        for theta in (0.0, 0.53, 1.51):
            a, b = ideal_detector(theta, math.radians(k - 180))
            errors.append(abs(a - b))
    return dict(
        conditions=len(errors),
        max_independent_A=max(errors),
        slope_A_per_rad=SLOPE,
        aligned_A=ideal_detector(0.53, 0.0)[0],
        anti_aligned_A=ideal_detector(0.53, math.pi)[0],
        quadrature_A=ideal_detector(0.53, math.pi / 2)[0],
        nonsalient_A=ideal_detector(0.53, 0.31, LD, LD)[0],
    )


def exact_hold(x, voltage, t, w, ld, lq):
    """Independent augmented rotating-frame matrix exponential, no native RHS."""
    import numpy as np

    a, b = voltage
    m = (
        np.array(
            [
                [-R / ld, w * lq / ld, a / ld, b / ld, 0.0],
                [-w * ld / lq, -R / lq, b / lq, -a / lq, -w * PSI / lq],
                [0.0, 0.0, 0.0, -w, 0.0],
                [0.0, 0.0, w, 0.0, 0.0],
                [0.0, 0.0, 0.0, 0.0, 0.0],
            ]
        )
        * TS
    )
    n = max(0, math.ceil(math.log2(max(1.0, np.linalg.norm(m, ord=np.inf)))))
    m /= 2**n
    result = term = np.eye(5)
    for k in range(1, 25):
        term = term @ m / k
        result = result + term
    for _ in range(n):
        result = result @ result
    return (result @ np.array([*x, math.cos(w * t), math.sin(w * t), 1.0]))[:2]


def run_case(case, count=N):
    import numpy as np

    from benchmarks.reproduce_hu_fscd import advance_electrical
    from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
    from oeal.models.pmsm import MotorParameters
    from oeal.transforms import inverse_park, park

    rpm, initial, branch, fc, salient, bus, inj = case
    if case not in CASES or count < 10:
        raise ValueError("outside declared HFI case")
    identity = dict(
        rpm=rpm,
        initial_error_deg=initial,
        branch=branch,
        demod_lpf_Hz=fc,
        source_saliency=salient,
        bus_V=bus,
        injection_V=inj,
    )
    ld, lq = LD, LQ if salient else LD
    if not salient:
        return identity | dict(completed=0, rejected="nonsalient ideal model: zero HFI angle slope")
    if inj <= 0:
        return identity | dict(completed=0, rejected="zero injected voltage: angle unobservable")
    limit = bus / math.sqrt(3) - inj
    if limit <= 0:
        return identity | dict(
            completed=0, rejected="injection alone outside circular voltage headroom"
        )
    w = rpm * math.tau * P / 60
    motor = MotorParameters(R, ld, lq, PSI, P, 0.001)
    pi = CurrentPIParameters(LD * BW, R * BW, LQ * BW, R * BW, limit, 4.0, BW)
    state = CurrentPIState()
    compiled = detector_compiler()
    current = np.array([0.0, 1.0])
    exact = current.copy()
    hat = math.radians(initial)
    correction_speed = 0.0
    last_ab = np.array([0.0, 1.0])
    last_hf = np.zeros(2)
    mean = last_ab.copy()
    demod = np.zeros(2)
    alpha = -math.expm1(-math.tau * fc * TS) if fc else 1.0
    native_error = compile_error = mean_voltage_max = 0.0
    data = []
    tracking = []
    dets = []
    clips = guards = 0
    rejected = None
    previous_hat = hat
    for k in range(count):
        t = k * TS
        theta = w * t
        # Conditional midpoint fundamental-current pair average, source carrier
        # separation actual algebra unspecified; estimator angle midpoint proxy.
        hmid = hat + wrap(previous_hat - hat) / 2
        md, mq = park(*mean, hmid)
        target_q = 1.0 if k < count // 2 else 2.0
        out = current_control_step(
            pi,
            state,
            reference_d_a=0.0,
            reference_q_a=target_q,
            measured_d_a=md,
            measured_q_a=mq,
            period_s=TS,
            feedforward_d_v=-w * LQ * mq,
            feedforward_q_v=w * (LD * md + PSI),
        )
        state = out.next_state
        clips += int(out.voltage_limited)
        fundamental = np.array(inverse_park(out.vd_v, out.vq_v, hat))
        sign = 1.0 if k % 2 == 0 else -1.0
        # Source amplitude preserved by separate fundamental headroom reserve.
        v = fundamental + sign * inj * np.array([math.cos(hat), math.sin(hat)])
        mean_voltage_max = max(mean_voltage_max, float(np.linalg.norm(v)))
        if mean_voltage_max > bus / math.sqrt(3) + 1e-10:
            rejected = "physical voltage headroom guard"
            break
        current = advance_electrical(SimpleNamespace(w=w, h=TS), motor, current, t, *v, 4)
        exact = exact_hold(exact, v, t, w, ld, lq)
        native_error = max(native_error, float(np.max(np.abs(current - exact))))
        ab = np.array(inverse_park(*current, theta + w * TS))
        # Step complete: this sample belongs to *held* polarity sign, not next.
        # Use a causal known-speed predictor to label the next sample angle.
        predicted = hat + (w + correction_speed) * TS
        sync_sign = -sign if branch == "next_sign" else sign
        out = compiled.step(
            dict(
                ia=float(ab[0]),
                ib=float(ab[1]),
                pa=float(last_ab[0]),
                pb=float(last_ab[1]),
                ha=float(last_hf[0]),
                hb=float(last_hf[1]),
                sgn=sync_sign,
                sn=math.sin(predicted),
                cs=math.cos(predicted),
            )
        )["outputs"]
        hf_ref = (ab - last_ab) / 2
        mean_ref = (ab + last_ab) / 2
        dc = sync_sign * (hf_ref - last_hf)
        hf = np.array([out["hfa"], out["hfb"]])
        mean = np.array([out["lfa"], out["lfb"]])
        comp = np.array([out["dca"], out["dcb"]])
        compile_error = max(
            compile_error,
            float(np.max(np.abs(comp - dc))),
            float(np.max(np.abs(hf - hf_ref))),
            float(np.max(np.abs(mean - mean_ref))),
            abs(out["eps"] - float(np.dot([math.sin(predicted), -math.cos(predicted)], dc))),
        )
        last_hf = hf
        last_ab = ab
        demod += alpha * (comp - demod)
        eps = float(np.dot([math.sin(predicted), -math.cos(predicted)], demod))
        previous_hat = hat
        # Known-speed feedforward plus conditional local source-sign feedback.
        # First Eq10 increment needs two extracted HF samples, so skip k=0.
        if k:
            norm = eps / SLOPE
            loop_sign = 1.0 if branch == "opposed_loop" else -1.0
            correction_speed += loop_sign * KI * TS * norm
            bounded = max(-100.0, min(100.0, correction_speed))
            guards += int(bounded != correction_speed)
            correction_speed = bounded
            hat = predicted + loop_sign * KP * TS * norm
        else:
            hat = predicted
        error = wrap(hat - (theta + w * TS))
        data.append(error)
        dets.append(eps)
        mean_dq = park(*mean, theta + w * TS / 2)
        tracking.append([mean_dq[0], mean_dq[1] - target_q])
        if not np.all(np.isfinite(current)) or np.linalg.norm(current) > 12.0:
            rejected = "conditional overcurrent/divergence guard"
            break
    tail = np.array(data[-min(500, len(data)) :])
    track = np.array(tracking[-len(tail) :]) if len(tail) else []

    def rms(v):
        return float(np.sqrt(np.mean(np.square(v)))) if len(v) else None

    return identity | dict(
        completed=len(data),
        rejected=rejected,
        tracking_tail_count=len(tail),
        tail_angle_RMS_deg=math.degrees(rms(tail)) if len(tail) else None,
        tail_signed_mean_deg=math.degrees(float(np.mean(tail))) if len(tail) else None,
        tail_angle_max_deg=math.degrees(float(max(abs(tail)))) if len(tail) else None,
        tail_dq_mean_tracking_RMS_A=[rms(track[:, j]) for j in range(2)] if len(tail) else None,
        tail_detector_RMS_A=rms(dets[-len(tail) :]) if len(tail) else None,
        fundamental_voltage_clips=clips,
        conditional_integrator_clips=guards,
        max_native_exact_A=native_error,
        max_compiled_detector_A=compile_error,
        max_total_voltage_V=mean_voltage_max,
        actual_rk4_substeps=len(data) * 4,
    )


def run(pdf):
    source_core(pdf)
    return dict(
        schema="oeal.source-scoped-sun-hfi/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        source_pdf_bytes=PDF_BYTES,
        core_sha256=CORE,
        code_sha256=sha(Path(__file__).read_bytes()),
        source=dict(
            R_ohm=R,
            Ld_H=LD,
            Lq_H=LQ,
            flux_Wb=PSI,
            pole_pairs=P,
            bus_V=BUS,
            period_s=TS,
            hfi_frequency_Hz=5000,
            injection_V=INJ,
            low_speed_rpm=60,
            HFI_position_error_reported_max_deg=3.0,
            source_normalized_PI=[60, 2000],
            carrier_separator_no_cutoff=True,
        ),
        assumptions=dict(
            current_loop_bandwidth_rad_s=BW,
            angle_kp_per_s=KP,
            angle_ki_per_s2=KI,
            conditional_q_ref_A=[1.0, 2.0],
            known_fixed_speed=True,
            conditional_carrier_algebra=True,
            source_normalized_PI_not_converted=True,
            source_exact_carrier_algebra_unknown=True,
            source_demod_lpf_cutoff_unknown=True,
            source_actual_adc_pwm_epoch_unknown=True,
            source_raw_unavailable=True,
            conditional_angle_integrator_clip_rad_s=100.0,
            circular_headroom_reserve=True,
        ),
        static=static_audit(),
        cases=[run_case(c) for c in CASES],
        scientific_acceptance=False,
        independent_hardware=False,
    )


@contextmanager
def output_directory(path):
    p = Path(path).absolute()
    if ".." in p.parts or not p.name:
        raise ValueError("fresh normalized output required")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(p.anchor, flags)
    try:
        for part in p.parent.parts[1:]:
            nxt = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = nxt
        yield p, fd
    finally:
        os.close(fd)


def publish(pdf, output):
    with output_directory(output) as (p, fd):
        try:
            os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError("output already exists")
        raw = (json.dumps(run(pdf), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        tmp = ".sun-hfi-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            with output_directory(p) as (_, check):
                a, b = os.fstat(fd), os.fstat(check)
                if (a.st_dev, a.st_ino) != (b.st_dev, b.st_ino):
                    raise ValueError("output parent changed")
                os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    publish(args.pdf, args.output)


if __name__ == "__main__":
    main()
