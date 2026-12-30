"""Wang IASMO/FPS-PLL source-conditioned sampled angle-feedback diagnostic."""

from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import secrets
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

DOI = "10.3390/act15030134"
PDF_SHA = "736c153e733cd3aabc18a2a4c90ea56bda00f38cc88a62ea2855152f73d929bb"
PDF_BYTES = 2430142
CORE = {
    "benchmarks/frontier_wang_fps.py": (
        "c007c842753bcb03d02e040823d1fa4a8d5eca56dcb0c044ab30578e90a1eaa8"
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
R, L, PSI, TS = 0.27, 0.00068, 0.012475, 0.00025
CHI = R / (2 * L)
LAM, ETA, A = 0.5, 1.0, 2.0
BUS, BW = 48.0, math.tau * 200
N, WARM = 600, 100
GAINS = {
    "normal": (2.5, 0.135, 1500.0),
    "weak": (0.27, 0.135, 1000.0),
    "fast": (1.5, 0.75, 4000.0),
    "too_high_z": (3.0, 1.5, 2000.0),
    "too_high_k": (0.27, 0.135, 5000.0),
}
CASES = (
    (1200, 4, "oracle", "normal", 1000.0, False, False),
    (1200, 4, "fixed", "normal", 1000.0, False, False),
    (1400, 4, "fixed", "normal", 1000.0, False, False),
    (1600, 4, "oracle", "normal", 1000.0, False, False),
    (1600, 4, "fixed", "normal", 1000.0, False, False),
    (1600, 2, "fixed", "normal", 1000.0, False, False),
    (1600, 4, "fixed", "normal", 200.0, False, False),
    (1600, 4, "fixed", "normal", 0.0, False, False),
    (1600, 4, "literal_mutating_base", "normal", 1000.0, False, False),
    (1600, 4, "fixed", "weak", 1000.0, False, False),
    (1600, 4, "fixed", "fast", 1000.0, False, False),
    (1600, 4, "fixed", "normal", 1000.0, True, False),
    (1600, 4, "fixed", "normal", 1000.0, False, True),
    (1600, 4, "fixed", "too_high_z", 1000.0, False, False),
    (1600, 4, "fixed", "too_high_k", 1000.0, False, False),
    (-1200, 4, "fixed", "normal", 1000.0, False, False),
    (-1200, 4, "signed", "normal", 1000.0, False, False),
    (0, 4, "fixed", "normal", 1000.0, False, False),
)
TEXT = (
    "Wang IASMO Eqs 3, 6-9: observer current derivative uses stationary voltage, "
    "estimated current and reaching voltage; integral sliding surface from current "
    "error plus integral term; exponential and adaptive reaching voltage. "
    "Explicit sampled Euler is an independent conditional realization, not author firmware."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_core(pdf):
    p = Path(pdf).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Wang FPS PDF required")
    if sha(p.read_bytes()) != PDF_SHA:
        raise ValueError("wrong Wang FPS PDF identity")
    root = Path(__file__).resolve().parents[1]
    for name, digest in CORE.items():
        q = root / name
        if q.resolve() != q or sha(q.read_bytes()) != digest:
            raise ValueError("Wang IASMO core identity differs")
    from benchmarks.frontier_wang_fps import source

    return source(p)


def observer_compiler():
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
    expr = {
        "err": ("ihat-i", "A"),
        "surface": ("err+chi*integ", "A"),
        "reach": ("aone*surface+atwo*hs", "V"),
        "emf": ("reach+adapt", "V"),
        "adot": ("gain*(1+lam-exps)/lam*surface", "V/s"),
        "idot": ("(u-r*ihat-emf)/l", "A/s"),
        "nexti": ("ihat+ts*idot", "A"),
        "nextz": ("integ+ts*err", "A*s"),
        "nextk": ("adapt+ts*adot", "V"),
    }
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="wang-iasmo-sampled-candidate",
            source_sha256=h,
            period_s=TS,
            assumptions=[
                "Externally computed tanh and exponential at old surface.",
                "Explicit simultaneous Euler at the start of the applied voltage hold.",
            ],
            inputs={
                "ihat": "A",
                "i": "A",
                "chi": "1/s",
                "integ": "A*s",
                "aone": "V/A",
                "atwo": "V",
                "hs": "1",
                "adapt": "V",
                "gain": "V/(A*s)",
                "lam": "1",
                "exps": "1",
                "u": "V",
                "r": "V/A",
                "l": "V*s/A",
                "ts": "s",
            },
            parameters={},
            states={},
            updates={},
            equations=[dict(name=n, expr=e, unit=u, anchor=anchor) for n, (e, u) in expr.items()],
            outputs={n: n for n in expr},
        ),
        src,
    )


def linear_guard(gains, r=R, ell=L):
    import numpy as np

    a1, a2, k = gains
    g = a1 + a2 * A
    if not (0 < CHI < r / ell and min(gains) > 0 and 0 < LAM < 1 and ETA > 0):
        raise ValueError("IASMO source coefficient domain")
    mat = np.array([[-(r + g) / ell, -g * CHI / ell, -1 / ell], [1.0, 0.0, 0.0], [k, k * CHI, 0.0]])
    poles = np.linalg.eigvals(mat)
    ref = np.roots([1.0, (r + g) / ell, (g * CHI + k) / ell, k * CHI / ell])
    residual = max(min(abs(p - q) for q in ref) for p in poles)
    rad = float(max(abs(1 + TS * poles)))
    return dict(
        continuous_max_real_per_s=float(max(poles.real)),
        explicit_euler_radius=rad,
        independent_root_difference_per_s=float(residual),
        admitted=bool(rad < 1.0),
    )


def stationary_hold(i, u, t, w):
    """Independent exact stationary SPMSM response, one completed hold."""
    a = R / L
    e = math.exp(-a * TS)
    e0 = 1j * w * PSI * cmath.exp(1j * w * t)
    return e * i + (1 - e) * u / R - e0 * (cmath.exp(1j * w * TS) - e) / (L * (a + 1j * w))


def observer_axis(model, x, current, u, gains, r, ell):
    a1, a2, k = gains
    ih, z, ad = x
    err = ih - current
    s = err + CHI * z
    hs = math.tanh(A * s)
    exps = math.exp(-ETA * abs(s))
    out = model.step(
        dict(
            ihat=float(ih),
            i=float(current),
            chi=CHI,
            integ=float(z),
            aone=a1,
            atwo=a2,
            hs=hs,
            adapt=float(ad),
            gain=k,
            lam=LAM,
            exps=exps,
            u=float(u),
            r=r,
            l=ell,
            ts=TS,
        )
    )["outputs"]
    reach = a1 * s + a2 * hs
    adapt = ad + TS * k * ((1 + LAM - exps) / LAM) * s
    reference = (ih + TS * (u - r * ih - reach - ad) / ell, z + TS * err, adapt)
    next_state = (out["nexti"], out["nextz"], out["nextk"])
    gaps = [abs(a - b) for a, b in zip(reference, next_state, strict=True)]
    return next_state, float(out["emf"]), gaps


def run_case(case, count=N, warm=WARM):
    import numpy as np

    from benchmarks import frontier_wang_fps as fps
    from benchmarks.reproduce_hu_fscd import advance_electrical
    from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
    from oeal.models.pmsm import MotorParameters
    from oeal.transforms import inverse_park, park

    rpm, poles, branch, gain_label, fc, stale, mismatch = case
    if case not in CASES or count <= warm or warm < 1:
        raise ValueError("case outside declared scope")
    r, ell = (1.5 * R, 0.7 * L) if mismatch else (R, L)
    gains = GAINS[gain_label]
    stability = linear_guard(gains, r, ell)
    identity = dict(
        rpm=rpm,
        pole_pairs=poles,
        branch=branch,
        gain_label=gain_label,
        emf_lpf_Hz=fc,
        stale_voltage=stale,
        observer_model_mismatch=mismatch,
        linearization=stability,
    )
    if not stability["admitted"]:
        return identity | dict(completed=0, rejected="local sampled zero-surface pole guard")
    if rpm == 0:
        return identity | dict(completed=0, rejected="no rotating PM EMF, angle unobservable")
    w = rpm * math.tau * poles / 60
    if abs(w) * PSI >= BUS / math.sqrt(3):
        return identity | dict(completed=0, rejected="EMF outside circular voltage limit")
    motor = MotorParameters(R, L, L, PSI, poles, 0.001)
    pi = CurrentPIParameters(L * BW, R * BW, L * BW, R * BW, BUS / math.sqrt(3), 6.0, BW)
    state = CurrentPIState()
    native = np.array([0.0, 2.0])
    ref_i = 2j
    obs = [(0.0, 0.0, 0.0), (2.0, 0.0, 0.0)]
    lpf = 0j
    old_u = 1j * (R * 2 + w * PSI) - w * L * 2
    observer_model = observer_compiler()
    cost_model = fps.compiler()
    alpha = -math.expm1(-math.tau * fc * TS) if fc else 1.0
    angles = []
    current_errors = []
    emf_errors = []
    track = []
    speed_errors = []
    clips = 0
    rejected = None
    last_angle = None
    n = 0
    max_native = max_cost = max_emf_projection = 0.0
    max_errors = np.zeros(3)
    for k in range(count):
        t = k * TS
        theta = w * t
        cur = complex(*inverse_park(*native, theta))
        old_obs = complex(obs[0][0], obs[1][0])
        surface = old_obs - cur + CHI * complex(obs[0][1], obs[1][1])
        ehat = gains[0] * surface + gains[1] * complex(
            math.tanh(A * surface.real), math.tanh(A * surface.imag)
        )
        ehat += complex(obs[0][2], obs[1][2])
        lpf += alpha * (ehat - lpf)
        if k < warm or branch == "oracle":
            angle = theta
        else:
            if abs(lpf) < 0.02:
                rejected = "EMF magnitude below conditional angle guard"
                break
            signed = -lpf if branch == "signed" and w < 0 else lpf
            angle, _, gap = fps.search(
                cost_model,
                signed.real,
                signed.imag,
                branch="literal_mutating_base" if branch == "literal_mutating_base" else "fixed",
            )
            max_cost = max(max_cost, gap)
        d, q = park(cur.real, cur.imag, angle)
        iq = 2.0 if k < count // 2 else 3.0
        out = current_control_step(
            pi,
            state,
            reference_d_a=0.0,
            reference_q_a=iq,
            measured_d_a=d,
            measured_q_a=q,
            period_s=TS,
            feedforward_d_v=-w * L * q,
            feedforward_q_v=w * (L * d + PSI),
        )
        state = out.next_state
        clips += int(out.voltage_limited)
        u = complex(*inverse_park(out.vd_v, out.vq_v, angle))
        obs_u = old_u if stale else u
        old_u = u
        for axis in range(2):
            val, emf, gaps = observer_axis(
                observer_model,
                obs[axis],
                (cur.real, cur.imag)[axis],
                (obs_u.real, obs_u.imag)[axis],
                gains,
                r,
                ell,
            )
            max_errors = np.maximum(max_errors, gaps)
            max_emf_projection = max(max_emf_projection, abs(emf - (ehat.real, ehat.imag)[axis]))
            obs[axis] = val
        if k >= warm:
            angles.append(fps.wrap(angle - theta))
            current_errors.append(abs(old_obs - cur))
            emf_errors.append(abs(lpf - 1j * w * PSI * cmath.exp(1j * theta)))
            if last_angle is not None:
                speed_errors.append(
                    (fps.wrap(angle - last_angle) / TS - w) * 60 / (math.tau * poles)
                )
            last_angle = angle
        native = advance_electrical(
            SimpleNamespace(w=w, h=TS), motor, native, t, u.real, u.imag, 16
        )
        ref_i = stationary_hold(ref_i, u, t, w)
        post = complex(*inverse_park(*native, w * (t + TS)))
        max_native = max(max_native, abs(post - ref_i))
        n += 1
        if k >= warm:
            track.append([float(native[0]), float(native[1] - iq)])
        if (
            not np.all(np.isfinite(native))
            or np.linalg.norm(native) > 18.0
            or max(abs(z) for x in obs for z in x) > 1000.0
        ):
            rejected = "conditional current/observer divergence guard"
            break

    def rms(values):
        return float(np.sqrt(np.mean(np.square(values)))) if len(values) else None

    return identity | dict(
        completed=n,
        rejected=rejected,
        feedback_ticks=len(track),
        pi_clips=clips,
        angle_rms_rad=rms(angles),
        signed_angle_mean_rad=float(np.mean(angles)) if angles else None,
        max_angle_abs_rad=max(map(abs, angles), default=None),
        raw_speed_error_rms_rpm=rms(speed_errors),
        filtered_emf_error_rms_V=rms(emf_errors),
        observer_current_error_rms_A=rms(current_errors),
        true_dq_tracking_rms_A=[rms(np.array(track)[:, j]) for j in range(2)] if track else None,
        max_native_exact_A=max_native,
        max_compiled_observer_current_A=float(max_errors[0]),
        max_compiled_observer_integral_As=float(max_errors[1]),
        max_compiled_observer_adapt_V=float(max_errors[2]),
        max_compiled_emf_V=max_emf_projection,
        max_compiled_search_cost_V=max_cost,
        actual_rk4_substeps=n * 16,
    )


def run(pdf):
    source = source_core(pdf)
    return dict(
        schema="oeal.source-scoped-wang-iasmo/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        source_pdf_bytes=PDF_BYTES,
        source_table1=source,
        core_sha256=CORE,
        code_sha256=sha(Path(__file__).read_bytes()),
        source_parameters=dict(R=R, L=L, flux_Wb=PSI, period_s=TS),
        assumptions=dict(
            bus_V=BUS,
            conditional_pi_bandwidth_rad_s=BW,
            conditional_gains=GAINS,
            chi_per_s=CHI,
            lambda_=LAM,
            eta_per_A=ETA,
            tanh_per_A=A,
            warmup_ticks=WARM,
            fixed_known_speed=True,
            source_observer_gains_unknown=True,
            source_pole_pairs_unknown=True,
            source_bus_unknown=True,
            source_filter_unknown=True,
            source_raw_unknown=True,
            known_angle_warmup_not_source_startup=True,
            observer_explicit_euler_conditional=True,
        ),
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
        tmp = ".wang-iasmo-stage-" + secrets.token_hex(16)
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
