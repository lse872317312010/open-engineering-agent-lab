"""Laksar source current harmonic signature: time-separated conditional map test."""

from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks import frontier_laksar_fivephase as base
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_laksar_fivephase.py": "4c44d96fdd7ba1f5d5006f886dee6261695bc14d43b807551d30e251d07f034a",  # noqa: E501
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",  # noqa: E501
}
GRID_PIN = "ec66f023f7a0908b8f70aa687b28ee5eeac1b6ab2cba74fffd590ae489d07c70"
GRID_BLOB = "abcf8a408b5950b7b5c4d821407db78ae9b31c04"
DT = 2e-7
N = 1500000
SPLIT = N // 2
P = 8
AMBIGUITY_A = 0.1
TIE_A = 1e-10
MIN_HARMONIC_A = 1e-9


def sha(x):
    return hashlib.sha256(x).hexdigest()


def check_source(source):
    source = Path(source).absolute()
    if not source.is_dir() or source.resolve() != source:
        raise ValueError("exact unlinked source root required")
    for rel, digest in PINS.items():
        q = ROOT / rel
        if q.resolve() != q or sha(q.read_bytes()) != digest:
            raise ValueError("reviewed dependency differs")
    if Path(base.__file__).resolve() != ROOT / "benchmarks/frontier_laksar_fivephase.py":
        raise ValueError("reviewed prior decoder import differs")
    if Path(output_directory.__wrapped__.__code__.co_filename).resolve() != ROOT / (
        "benchmarks/qu_source_feedforward.py"
    ):
        raise ValueError("reviewed output helper import differs")
    base.source_identity(source)
    q = source / "grid_calc.m"
    if q.resolve() != q or not q.is_file() or q.stat().st_size != 1945:
        raise ValueError("exact grid speed source required")
    raw = q.read_bytes()
    if sha(raw) != GRID_PIN or hashlib.sha1(b"blob 1945\0" + raw).hexdigest() != GRID_BLOB:
        raise ValueError("exact grid speed source differs")
    # Explicit source conversion c_mech_speed = 30 / (pi*pp), used to
    # convert mechanical rpm into grid electrical rad/s; no script executes.
    if b"grid.c_mech_speed = 30/(pi*IPM.pp);" not in raw:
        raise ValueError("grid speed unit identity differs")
    return source


def source_data(source):
    from scipy.io import loadmat

    src = check_source(source)
    channels = []
    for ch, unit in ((7, "V"), (8, "A")):
        x = loadmat(src / f"Tek000_ch{ch}.mat", squeeze_me=True)
        t = np.asarray(x["time"], dtype=float)
        y = np.asarray(x["data"], dtype=float)
        if (
            x["waveformSource"] != f"CH{ch}"
            or x["verticalUnits"] != unit
            or x["horizontalUnits"] != "s"
            or x["sampleInterval"] != DT
            or t.shape != (N,)
            or y.shape != t.shape
            or not np.isfinite(y).all()
            or not np.isfinite(t).all()
            or not np.allclose(np.diff(t), DT, atol=1e-14, rtol=0)
        ):
            raise ValueError("exact scope sample identity differs")
        channels.append((t, y))
    if not np.array_equal(channels[0][0], channels[1][0]):
        raise ValueError("paired timebase differs")
    t = channels[1][0] - channels[1][0][0]
    y = channels[1][1]
    mat = loadmat(
        src / base.MAP,
        squeeze_me=True,
        struct_as_record=False,
        variable_names=["IPM", "grid", "calc_opt"],
    )
    motor, g = mat["IPM"], mat["grid"]
    vals = np.stack([getattr(g, n) for n in base.NAMES], axis=-1)
    valid = np.isfinite(g.clr)
    if (
        motor.m != 5
        or motor.pp != P
        or motor.Imax != 30
        or motor.Umax != 13
        or mat["calc_opt"].Vnonrot != 1
        or valid.shape != (850, 804)
        or int(valid.sum()) != 616088
        or not np.array_equal(valid, np.isfinite(vals).all(2))
        or len(g.om_vec) != 804
        or len(g.T) != 850
        or np.any(np.diff(g.om_vec) <= 0)
        or np.any(np.diff(g.T) <= 0)
        or not np.allclose(motor.b, [-0.005, 0.122, 0, 0.003])
    ):
        raise ValueError("source Machine2 map identity differs")
    return t, y, np.asarray(g.om_vec), np.asarray(g.T), vals, valid


def design(t, f):
    q = math.tau * f * t
    return np.column_stack((np.ones(len(t)), np.cos(q), np.sin(q), np.cos(3 * q), np.sin(3 * q)))


def fit_frequency(t, y):
    """Train-only deterministic spectrum seed and scalar frequency search."""
    from scipy.optimize import minimize_scalar

    tt = t[::100]
    yy = y[::100]
    spec = np.abs(np.fft.rfft((yy - yy.mean()) * np.hanning(len(yy))))
    freqs = np.fft.rfftfreq(len(tt), DT * 100)
    permitted = np.flatnonzero((freqs >= 50.0) & (freqs <= 300.0))
    k = int(permitted[np.argmax(spec[permitted])])
    f0 = float(freqs[k])
    df = float(freqs[1])

    def loss(f):
        d = design(tt, f)
        c = np.linalg.lstsq(d, yy, rcond=None)[0]
        return float(np.mean((d @ c - yy) ** 2))

    opt = minimize_scalar(
        loss, bounds=(f0 - df, f0 + df), method="bounded", options={"xatol": 1e-9}
    )
    if not opt.success or not f0 - df < opt.x < f0 + df:
        raise ValueError("train frequency minimization did not converge")
    return float(opt.x), f0, df


def phasors(coeff):
    # i=Re(C1 e^{jθ}+C3 e^{j3θ})+DC. Source map i=d cos−q sin.
    return complex(coeff[1], -coeff[2]), complex(coeff[3], -coeff[4])


def signature(c1, c3):
    if abs(c1) <= MIN_HARMONIC_A or abs(c3) <= MIN_HARMONIC_A:
        return dict(first_peak_A=abs(c1), third_peak_A=abs(c3), ratio=None, invariant_rad=None)
    invariant = cmath.phase((c3 / abs(c3)) * (c1.conjugate() / abs(c1)) ** 3)
    return dict(
        first_peak_A=abs(c1), third_peak_A=abs(c3), ratio=abs(c3) / abs(c1), invariant_rad=invariant
    )


def stats(t, y, f):
    d = design(t, f)
    gram = d.T @ d
    rhs = d.T @ y
    coef = np.linalg.lstsq(d, y, rcond=None)[0]
    alternate = np.linalg.solve(gram, rhs)
    if np.max(abs(coef - alternate)) > 1e-10:
        raise ValueError("independent least squares differs")
    residual = float(np.sqrt(np.mean((d @ coef - y) ** 2)))
    return (
        coef,
        gram,
        rhs,
        float(y @ y),
        dict(
            samples=len(y),
            mean_A=float(y.mean()),
            rms_A=float(np.sqrt(np.mean(y * y))),
            fit_DC_A=float(coef[0]),
            residual_rms_A=residual,
            fit_condition=float(np.linalg.cond(gram)),
            independent_fit_max_A=float(np.max(abs(coef - alternate))),
            **signature(*phasors(coef)),
        ),
    )


def rms_prediction(coef, gram, rhs, yty, n):
    e = yty - 2 * coef @ rhs + coef @ gram @ coef
    if e < -1e-6:
        raise ValueError("negative residual energy")
    return math.sqrt(max(0.0, float(e)) / n)


def align(c1, c3, measured1, dc):
    if abs(c1) <= MIN_HARMONIC_A or abs(measured1) <= MIN_HARMONIC_A:
        raise ValueError("fundamental alignment undefined")
    u = (measured1 / abs(measured1)) * (c1.conjugate() / abs(c1))
    q1, q3 = c1 * u, c3 * u**3
    return np.array([dc, q1.real, -q1.imag, q3.real, -q3.imag])


def choose_rows(speed, w, torque, vals, valid, target, *, swapped=False):
    if not math.isfinite(speed) or not w[0] <= speed <= w[-1]:
        return dict(status="out_of_domain", requested_omega_rad_s=float(speed))
    j = int(np.argmin(abs(w - speed)))
    rows = np.flatnonzero(valid[:, j])
    if len(rows) == 0:
        return dict(status="no_valid_rows", requested_omega_rad_s=float(speed))
    x = vals[rows, j]
    amp = np.hypot(x[:, 0], x[:, 1])
    if swapped:
        # Deliberately false harmonic identity: choose by treating source h3 as h1.
        amp = np.hypot(x[:, 2], x[:, 3])
    err = abs(amp - target)
    best = float(err.min())
    ties = rows[err <= best + TIE_A]
    near = rows[err <= best + AMBIGUITY_A]
    # Never select by held-out data; exact tie keeps all candidates.
    return dict(
        status="conditional",
        requested_omega_rad_s=float(speed),
        nearest_omega_rad_s=float(w[j]),
        column=j,
        valid_rows=len(rows),
        best_training_error_A=best,
        tie_rows=ties.tolist(),
        near_rows=near.tolist(),
        near_torque_range_Nm=[float(torque[near[0]]), float(torque[near[-1]])],
    )


def evaluate(
    selection, vals, torque, train_coef, held_signature, gram, rhs, yty, t, y, f, *, swap=False
):
    if selection["status"] != "conditional":
        return selection
    j = selection["column"]
    q1, _ = phasors(train_coef)
    rows = []
    for index in selection["near_rows"]:
        d, q, d3, q3 = map(float, vals[index, j])
        c1, c3 = complex(d, q), complex(d3, q3)
        if swap:
            c1, c3 = c3, c1
        sig = signature(c1, c3)
        out = dict(
            torque_Nm=float(torque[index]),
            map_signature=sig,
            tied_best=index in selection["tie_rows"],
            fundamental_training_difference_A=abs(abs(c1) - abs(q1)),
        )
        if sig["invariant_rad"] is None:
            out["status"] = "unresolved_zero_harmonic"
        else:
            pred = align(c1, c3, q1, train_coef[0])
            rms = rms_prediction(pred, gram, rhs, yty, len(y))
            direct = (
                float(np.sqrt(np.mean((design(t, f) @ pred - y) ** 2)))
                if out["tied_best"]
                else None
            )
            if direct is not None and abs(rms - direct) > 1e-9:
                raise ValueError("independent held-out prediction RMS differs")
            out.update(
                status="conditional",
                held_prediction_rms_A=rms,
                held_direct_rms_A=direct,
                held_fundamental_error_A=abs(sig["first_peak_A"] - held_signature["first_peak_A"]),
                held_third_error_A=abs(sig["third_peak_A"] - held_signature["third_peak_A"]),
                held_invariant_error_rad=abs(
                    cmath.phase(
                        cmath.exp(1j * (sig["invariant_rad"] - held_signature["invariant_rad"]))
                    )
                ),
            )
        rows.append(out)
    # Do not reveal raw map coefficient vectors or actual source waveform samples.
    return {k: v for k, v in selection.items() if k not in ("tie_rows", "near_rows")} | dict(
        tied_best_count=len(selection["tie_rows"]), near_count=len(rows), candidates=rows
    )


def run(source):
    t, y, w, torque, vals, valid = source_data(source)
    f, seed, df = fit_frequency(t[:SPLIT], y[:SPLIT])
    c, _, _, _, train = stats(t[:SPLIT], y[:SPLIT], f)
    ch, g, h, yy, held = stats(t[SPLIT:], y[SPLIT:], f)
    # Separate diagnostic fit of held-out frequency; never used in selection/prediction.
    hold_f, _, _ = fit_frequency(t[SPLIT:], y[SPLIT:])
    baseline = rms_prediction(c, g, h, yy, len(y) - SPLIT)
    baseline_direct = float(np.sqrt(np.mean((design(t[SPLIT:], f) @ c - y[SPLIT:]) ** 2)))
    if abs(baseline - baseline_direct) > 1e-9:
        raise ValueError("independent baseline RMS differs")
    speed = math.tau * f
    branches = []
    for label, s, swap in (
        ("electrical_nearest", speed, False),
        ("wrong_divide_p", speed / P, False),
        ("wrong_multiply_p", speed * P, False),
        ("swapped_harmonic", speed, True),
    ):
        selection = choose_rows(s, w, torque, vals, valid, train["first_peak_A"], swapped=swap)
        q = evaluate(selection, vals, torque, c, held, g, h, yy, t[SPLIT:], y[SPLIT:], f, swap=swap)
        branches.append(dict(branch=label, **q))
    # Unknown true scope rotor frequency/torque/machine/gain and actual source map binding.
    return dict(
        doi=base.DOI,
        dataset_doi=base.DATASET,
        commit=base.COMMIT,
        original_pdf_sha256=None,
        source_data_license="CC BY 4.0",
        source_software_license_confirmed=False,
        no_author_code_execution=True,
        original_file_sha256={n: x[1] for n, x in base.PINS.items()} | {"grid_calc.m": GRID_PIN},
        dependency_sha256=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        scope_sample_interval_s=DT,
        scope_samples=N,
        paired_timebase_equal=True,
        source_scope_voltage_calibration_known=False,
        current_channel_metadata="CH8 A",
        source_current_channel_gain_calibrated=False,
        source_operating_point_known=False,
        source_scope_machine2_confirmed=False,
        source_map_electrical_rad_s=True,
        source_map_pole_pairs=P,
        source_map_valid_nodes=int(valid.sum()),
        train_slice=[0, SPLIT],
        hold_slice=[SPLIT, N],
        train_frequency_Hz=f,
        train_seed_Hz=seed,
        train_bin_spacing_Hz=df,
        holdout_diagnostic_frequency_Hz=hold_f,
        conditional_mechanical_rpm=60 * f / P,
        train=train,
        held=held,
        held_baseline_train_fit_rms_A=baseline,
        independent_baseline_rms_A=baseline_direct,
        train_only_selection="Nearest electrical speed column; fundamental peak absolute error; "
        "exact tie within 1e-10 A retains all; +0.1A engineering ambiguity band",
        ambiguity_band_A=AMBIGUITY_A,
        branches=branches,
        scope="Same measured CH8 time-separated train and holdout halves, not independent trials. "
        "Unit gain assumed; unknown rotor angle removed by arg(C3)-3arg(C1), "
        "phase orientation assumed, train fundamental phase and DC frozen for waveform RMS. "
        "Conditional Machine2 nearest-grid matching only, not actual source operating point, "
        "current controller, scope voltage, source author map fit, or hardware acceptance.",
        source_closed_loop_admission=False,
        scientific_acceptance=False,
        independent_hardware_acceptance=False,
    )


def publish(source, output, *, verify_only=False):
    src = Path(source).absolute()
    if src.resolve() != src or not src.is_dir():
        raise ValueError("canonical source root required")
    with output_directory(output) as (dst, fd):
        if dst.is_relative_to(src):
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
        raw = (json.dumps(run(src), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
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
        name = ".laksar-holdout-" + secrets.token_hex(16)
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
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.source, a.output, verify_only=a.verify_only)


if __name__ == "__main__":
    main()
