"""Sun VSINC: conditional held-voltage compensation with matched ESO baseline."""

from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import secrets
import stat
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import ab8_sun_native_conditional as prior
from benchmarks.qu_source_feedforward import _same_parent, output_directory
from oeal.foc import average_svpwm
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.transforms import inverse_clarke, inverse_park

ROOT = Path(__file__).resolve().parents[1]
PDF_SHA = prior.PDF
PDF_BYTES = 6566355
PINS = prior.PINS | {
    "benchmarks/ab8_sun_native_conditional.py": "9ba4ec38a59d618bdcb443e84fc1a27758b852fd8a3a13641f2639a5891d025d",  # noqa: E501
    "benchmarks/ab8_sun_source_math.py": prior.PRIMARY_SHA,
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",  # noqa: E501
    "examples/paper/sun_scoped_math.md": prior.CANDIDATE_PINS["Sun-candidate-note.md"],
}
T = prior.H
R, L, PSI, P, J, DC = prior.R, prior.L, prior.PSI, prior.POLE, prior.J, prior.DC
WE = 400 * math.tau / 60 * P
MOTOR = MotorParameters(R, L, L, PSI, P, J)
WARM = 750
WINDOW = 1500
SUB = 8
I_LIMIT = 15.0
V_CAP = DC / math.sqrt(3.0)
V_EST_LIMIT = 2.0
THETA0 = math.pi / 6


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check_source(pdf):
    p = Path(pdf).absolute()
    if (
        p.resolve() != p
        or not p.is_file()
        or p.stat().st_size != PDF_BYTES
        or sha(p.read_bytes()) != PDF_SHA
    ):
        raise ValueError("exact unlinked authorized Sun PDF required")
    for name, digest in PINS.items():
        q = ROOT / name
        if q.resolve() != q or sha(q.read_bytes()) != digest:
            raise ValueError("reviewed implementation differs: " + name)
    if Path(prior.__file__).resolve() != ROOT / "benchmarks/ab8_sun_native_conditional.py":
        raise ValueError("reviewed model loader import differs")
    if Path(state_derivative.__code__.co_filename).resolve() != ROOT / "src/oeal/models/pmsm.py":
        raise ValueError("native plant import differs")
    prior.verify_inputs(p)
    return p


def basis(model, theta, i):
    abc = inverse_clarke(*inverse_park(i.real, i.imag, theta))
    ang = theta + np.array([0.0, -math.tau / 3, math.tau / 3])
    c, s = np.cos(ang), np.sin(ang)
    signs = np.where(np.asarray(abc) >= 0, 1.0, -1.0)
    args = dict(
        zip(
            ("ca", "cb", "cc", "ta", "tb", "tc", "sa", "sb", "sc"),
            map(float, [*c, *s, *signs]),
            strict=True,
        )
    )
    q = model.step(args)["outputs"]
    w = complex(q["wd"], q["wq"])
    ref = complex(2 * np.dot(c, signs), -2 * np.dot(s, signs))
    return w, abs(w - ref)


def hold(i, theta, active):
    # Constant stationary αβ command plus distortion over one accepted hold,
    # rotating dq RHS from existing native PMSM, rotor speed is an oracle.
    z = i
    h = T / SUB

    def rhs(q, t):
        voltage = active * cmath.exp(-1j * (theta + WE * t))
        d = state_derivative(
            PMSMState(q.real, q.imag, WE / P, (theta + WE * t) / P),
            PMSMInput(voltage.real, voltage.imag, 0.0),
            MOTOR,
        )
        return complex(d.id_a, d.iq_a)

    for n in range(SUB):
        at = n * h
        a = rhs(z, at)
        b = rhs(z + h * a / 2, at + h / 2)
        c = rhs(z + h * b / 2, at + h / 2)
        d = rhs(z + h * c, at + h)
        z += h * (a + 2 * b + 2 * c + d) / 6
    lam = -R / L - 1j * WE
    ex = cmath.exp(lam * T)
    # Independent exact stationary hold, not held-dq approximation.
    exact = ex * i + active * cmath.exp(-1j * theta) / L * (cmath.exp(-1j * WE * T) - ex) / (
        -1j * WE - lam
    )
    exact -= 1j * WE * PSI / L * (ex - 1) / lam
    return z, abs(z - exact)


def limit(raw):
    a, b, duty = average_svpwm(raw.real, raw.imag, DC)
    return complex(a, b), int(abs(raw) > V_CAP + 1e-10), tuple(duty)


def spectrum(values, *, coherent):
    x = np.array(values, dtype=float)
    n = len(x)
    f = WE / math.tau
    k = int(round(f * T * n))
    if coherent and (n != WINDOW or abs(f * T * n - k) > 1e-12):
        raise ValueError("exact 1500-sample coherent aperture required")
    if not coherent and n not in (937, 938):
        raise ValueError("declared secondary aperture required")
    fft = np.fft.rfft(x)
    orders = 20 if not coherent else min(46, (n // 2 - 1) // k)
    p = np.array([2 * abs(fft[h * k]) / n for h in range(1, orders + 1)])
    if p[0] < 1e-9:
        raise ValueError("fundamental not identifiable")
    # Independent direct same-bin projection, not author FFT aperture.
    theta = math.tau * k * np.arange(n) / n
    alt = np.array([2 * abs(np.dot(x, np.exp(-1j * h * theta))) / n for h in range(1, orders + 1)])
    return dict(
        samples=n,
        cycles_exact=f * T * n,
        fft_fundamental_bin=k,
        fft_bin_frequency_Hz=k / (T * n),
        coherent=coherent,
        harmonic_max_order=orders,
        first_peak_A=float(p[0]),
        h5_percent=float(100 * p[4] / p[0]),
        h7_percent=float(100 * p[6] / p[0]),
        thd_2_20_percent=float(100 * np.linalg.norm(p[1:20]) / p[0]),
        thd_to_order_limit_percent=float(100 * np.linalg.norm(p[1:]) / p[0]),
        direct_same_bin_max_error_A=float(np.max(abs(p - alt))),
    )


def option(
    label,
    *,
    dead=0.5,
    fc=None,
    guard=0.2,
    mid=False,
    observe="base",
    epoch="sample",
    strict=False,
    oracle=False,
):
    return dict(
        label=label,
        distortion_scalar_V=dead,
        cutoff_Hz=fc,
        guard_wd=guard,
        midpoint_epoch=mid,
        observed_voltage=observe,
        apply_basis_epoch=epoch,
        strict_stop=strict,
        oracle_scalar=oracle,
    )


OPTIONS = (
    option("ESO_start"),
    option("ESO_midpoint", mid=True),
    option("VSINC_50", fc=50),
    option("VSINC_200", fc=200),
    option("VSINC_800", fc=800),
    option("VSINC_50_wide", fc=50, guard=0.8),
    option("VSINC_50_midpoint", fc=50, mid=True),
    option("VSINC_50_issued", fc=50, observe="issued"),
    option("VSINC_50_predicted", fc=50, epoch="predicted"),
    option("VSINC_strict_stop", fc=50, strict=True),
    option("oracle_scalar_sample", oracle=True),
    option("ESO_zero_distortion", dead=0.0),
    option("VSINC_zero_distortion", dead=0.0, fc=50),
)


def experiment(models, load, opt, *, warm=WARM, window=WINDOW):
    qref = load / (1.5 * P * PSI)
    i = complex(0.0, qref)
    v0 = complex(-WE * L * qref, R * qref + WE * PSI)
    if abs(v0) > V_CAP or abs(i) > I_LIMIT:
        return dict(load_Nm=load, options=opt, holds=0, stop="initial infeasible")
    active, _, _ = limit(v0 * cmath.exp(1j * THETA0))
    active_base = active
    z = i
    f = -prior.ALPHA * v0
    lp = v0.real
    last_est = 0.0
    wmodel = models["sun-w-basis-eq26"]
    comp = models["sun-compensation-eq31-eq32-conditional"]
    obs = models["sun-eso-eq14-positive"]
    pred = models["sun-predict-eq19"]
    estimated = []
    samples = []
    counts = dict(
        wd_reject=0,
        estimate_clip=0,
        command_clip=0,
        applied_circle_excess=0,
        next_basis_vector_mismatch_hypothesis=0,
    )
    max_geo = max_ctrl = max_obs_i = max_obs_f = max_comp = max_ref = peak = 0.0
    stop = None
    for k in range(warm + window):
        theta = THETA0 + WE * T * k
        phase = cmath.exp(1j * theta)
        w, err = basis(wmodel, theta, i)
        max_geo = max(max_geo, err)
        # Engineering sign convention: actual voltage = limited issued minus
        # assumed polarity-dependent loss, held from sample to interval end.
        applied = active - w * phase * opt["distortion_scalar_V"]
        volt = active / phase  # available issued voltage; actual plant voltage unavailable to ESO
        next_z = []
        next_f = []
        commands = []
        for old, ff, meas, u, target in zip(
            (z.real, z.imag),
            (f.real, f.imag),
            (i.real, i.imag),
            (volt.real, volt.imag),
            (0.0, qref),
            strict=True,
        ):
            result = obs.step(dict(measured_i=meas, voltage=u), dict(ihat=old, fhat=ff))["outputs"]
            nz, nf = result["i_est_next"], result["f_est_next"]
            e = old - meas
            ez = old + T * (ff + prior.ALPHA * u - prior.B1 * e)
            ef = ff - T * prior.B2 * e
            max_obs_i = max(max_obs_i, abs(nz - ez))
            max_obs_f = max(max_obs_f, abs(nf - ef))
            command = pred.step(dict(i_target=target, i_pred=nz, f_pred=nf))["outputs"]["u"]
            max_ctrl = max(
                max_ctrl, abs(command - (target - nz) / (T * prior.ALPHA) + nf / prior.ALPHA)
            )
            next_z.append(nz)
            next_f.append(nf)
            commands.append(command)
        z, f = complex(*next_z), complex(*next_f)
        nominal = complex(*commands)
        v_est = 0.0
        if opt["oracle_scalar"]:
            v_est = opt["distortion_scalar_V"]
        elif opt["cutoff_Hz"] is not None:
            uobs = (active_base / phase if opt["observed_voltage"] == "base" else volt).real
            a = math.exp(-math.tau * opt["cutoff_Hz"] * T)
            lp = a * lp + (1 - a) * uobs
            if abs(w.real) < opt["guard_wd"]:
                counts["wd_reject"] += 1
                if opt["strict_stop"]:
                    stop = "wd guard prior to new command"
                    break
                v_est = last_est  # causal hold-last guard, engineering not paper implementation
            else:
                q = comp.step(
                    dict(
                        lowpass_d=lp,
                        u_observed_d=uobs,
                        wd=w.real,
                        wq=w.imag,
                        ud_ref=nominal.real,
                        uq_ref=nominal.imag,
                    )
                )["outputs"]
                unc = q["v"]
                ref = (lp - uobs) / w.real
                max_comp = max(
                    max_comp, abs(unc - ref), abs(complex(q["d"], q["q"]) - (nominal + w * ref))
                )
                v_est = max(-V_EST_LIMIT, min(V_EST_LIMIT, unc))
                counts["estimate_clip"] += int(v_est != unc)
                last_est = v_est
        future = theta + WE * T
        w_apply = w
        if opt["apply_basis_epoch"] == "predicted":
            w_apply, err = basis(wmodel, future, z)
            max_geo = max(max_geo, err)
        # Compare computed basis before application against conditional
        # physical next-epoch basis after actual evolution, no future knowledge.
        command = nominal + w_apply * v_est
        act_angle = future + (WE * T / 2 if opt["midpoint_epoch"] else 0.0)
        active_next, clip, _ = limit(command * cmath.exp(1j * act_angle))
        counts["command_clip"] += clip
        base_next = nominal * cmath.exp(1j * act_angle)  # pre-comp, pre-limit host hypothesis
        i_next, err = hold(i, theta, applied)
        counts["applied_circle_excess"] += int(abs(applied) > V_CAP)
        max_ref = max(max_ref, err)
        true_next, _ = basis(wmodel, future, i_next)
        counts["next_basis_vector_mismatch_hypothesis"] += int(
            abs(w_apply * cmath.exp(1j * act_angle) - true_next * cmath.exp(1j * future)) > 1e-8
        )
        # Left-end sample, before any new command takes effect.
        samples.append((i.real, i.imag, (i * phase).real))
        estimated.append(v_est)
        i = i_next
        peak = max(peak, abs(i))
        if not math.isfinite(peak) or abs(i) > I_LIMIT:
            stop = "conditional 15 A current guard after accepted hold"
            break
        active, active_base = active_next, base_next
    report = dict(
        load_Nm=load,
        options=opt,
        iq_reference_A=qref,
        initial_iq_A=qref,
        holds=len(samples),
        stop=stop,
        peak_current_A=peak if samples else None,
        counts=counts,
        native_local_reference_max_A=max_ref if samples else None,
        compiled_basis_reference_max=max_geo,
        compiled_observer_current_reference_max_A=max_obs_i,
        compiled_observer_disturbance_reference_max_A_per_s=max_obs_f,
        compiled_command_reference_max_V=max_ctrl,
        compiled_compensation_reference_max=max_comp,
    )
    if stop is None and len(samples) == warm + window:
        a = np.asarray(samples[-window:])
        v = np.asarray(estimated[-window:])
        report.update(
            primary=dict(
                dq_tracking_rms_A=float(np.sqrt(np.mean(a[:, 0] ** 2 + (a[:, 1] - qref) ** 2))),
                d_peak_to_peak_A=float(np.ptp(a[:, 0])),
                q_peak_to_peak_A=float(np.ptp(a[:, 1])),
                d_mean_A=float(np.mean(a[:, 0])),
                q_mean_A=float(np.mean(a[:, 1])),
                next_command_estimate_mean_V=float(v.mean()),
                next_command_estimate_rms_V=float(np.sqrt(np.mean(v * v))),
                phase_a=spectrum(a[:, 2], coherent=True),
            ),
            secondary=[spectrum(a[:n, 2], coherent=False) for n in (937, 938)],
        )
    return report


def run(pdf):
    p = check_source(pdf)
    with tempfile.TemporaryDirectory(prefix="sun-vsinc-math-") as t:
        # Regenerate existing sealed scalar model contracts only, not prior native trajectories.
        models = prior.load_models(p, Path(t) / "math")
        rows = [experiment(models, 10.0, o) for o in OPTIONS]
        rows.extend(
            experiment(models, 13.0, o)
            for o in OPTIONS
            if o["label"]
            in (
                "ESO_start",
                "ESO_midpoint",
                "VSINC_50",
                "VSINC_200",
                "VSINC_50_midpoint",
                "oracle_scalar_sample",
            )
        )
    return dict(
        doi="10.1109/TIE.2025.3552258",
        source_sha256=PDF_SHA,
        runner_sha256=sha(Path(__file__).read_bytes()),
        dependencies=PINS,
        existing_source_spec_sha256=prior.CANDIDATE_PINS,
        source_conditions=dict(
            rpm=400,
            load_Nm=[10.0, 13.0],
            source_control_hz=10000,
            R_ohm=R,
            L_H=L,
            flux_Wb=PSI,
            pole_pairs=P,
            dc_bus_V=DC,
            inertia_kg_m2=J,
            alpha=prior.ALPHA,
            beta1=prior.B1,
            beta2=prior.B2,
        ),
        conditional_fixed_speed_oracle=True,
        source_lpf_cutoff_known=False,
        source_deadtime_scalar_known=False,
        source_pwm_epoch_known=False,
        source_raw_data_rows=0,
        conditional_voltage_cap_V=V_CAP,
        conditional_current_guard_A=I_LIMIT,
        conditional_scalar_cap_V=V_EST_LIMIT,
        warm_ticks=WARM,
        primary_ticks=WINDOW,
        rows=rows,
        holds=sum(r["holds"] for r in rows),
        substeps=SUB * sum(r["holds"] for r in rows),
        original_numerical_acceptance=False,
        independent_hardware_acceptance=False,
        scope="Source Table I electrical parameters and separate 400rpm 10/13Nm torque-derived "
        "current references, fixed-speed oracle not original mechanical/speed trajectory. "
        "Common positive Eq14 dq ESO, one-sample command queue, hypothetical constant "
        "polarity voltage loss, nominal vs issued LPF input, guarded scalar, source Eq25 "
        "d/q scalar shared hypothesis. No original LPF/PWM/actual voltage or THD definition.",
    )


def publish(pdf, output, *, verify_only=False):
    source = Path(pdf).absolute()
    if source.resolve() != source or not source.is_file():
        raise ValueError("canonical source required")
    with output_directory(output) as (dst, fd):
        if dst.is_relative_to(source.parent):
            raise ValueError("separate derived output required")
        try:
            st = os.stat(dst.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            st = None
        if verify_only:
            if st is None or not stat.S_ISREG(st.st_mode) or st.st_size > 4 * 1024**2:
                raise ValueError("bounded existing result required")
        elif st is not None:
            raise FileExistsError("output already exists")
        raw = (json.dumps(run(source), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        _same_parent(dst, fd)
        if verify_only:
            rfd = os.open(dst.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(rfd, "rb") as f:
                actual = os.fstat(f.fileno())
                if (
                    not stat.S_ISREG(actual.st_mode)
                    or (actual.st_dev, actual.st_ino) != (st.st_dev, st.st_ino)
                    or f.read(len(raw) + 1) != raw
                ):
                    raise ValueError("existing result differs")
            _same_parent(dst, fd)
            return
        name = ".sun-vsinc-" + secrets.token_hex(16)
        stage = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            with os.fdopen(stage, "wb") as f:
                if f.write(raw) != len(raw):
                    raise OSError("short staged write")
                f.flush()
                os.fsync(f.fileno())
            _same_parent(dst, fd)
            os.link(name, dst.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.pdf, a.output, verify_only=a.verify_only)


if __name__ == "__main__":
    main()
