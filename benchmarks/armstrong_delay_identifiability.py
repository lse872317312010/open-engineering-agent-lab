"""Armstrong positive-sliding Eq5/7: conditional delay/force resolution and confounding."""

# ruff: noqa: E501  # exact digest pins and scoped text.
import argparse
import hashlib
import json
import os
import secrets
import stat
from pathlib import Path

from benchmarks import classic_armstrong_delay as prior
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1016/0005-1098(94)90209-7"
PDF_HISTORICAL_SHA = "b132990f09161b9caa83f6066db9834ff670de3232b7027c015d6f5c12b86105"
HISTORICAL_RECEIPT = "6a4ccb29ab7043b79415be739d9c8597a2dbf0ee15f60998a5981ee231f581df"
PINS = {
    "benchmarks/classic_armstrong_delay.py": "d6c437d9c0dbb5d5bdcc1d65b82eb19a10db1c1576c477b37e7117e358c3099c",
    "examples/paper/classic_armstrong_delay.md": "90b6e1d30db50e9116a289c934e2d4009fbe14c9745e5423b203cc782c93fa89",
    "examples/paper/classic_armstrong_delay.json": "4f64c9f6e621a6762cc4f4b29ad6ca4f833b4a84c76676bbc5e7843e759d0030",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",
}
DT = 0.001
LAGS = prior.LAGS
TRUE_LAG = 5
SLOPES = (0.0, 0.5, -0.5, 2.0, -2.0)
APERTURES = (0.01, 0.05)
CURRENT = 0.05
FC, FS, VS, FV = 3.0, 8.0, 0.06, 2.0
TICK = 20


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def gate():
    for rel, digest in PINS.items():
        p = ROOT / rel
        if p.resolve() != p or not p.is_file() or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed Armstrong dependency differs")


def history(slope, lag):
    if slope not in SLOPES or lag not in LAGS:
        raise ValueError("outside declared conditional ramps")
    return [(k, CURRENT + slope * (k - TICK) * DT) for k in range(TICK - lag, TICK + 1)]


def rational(v, fc, fs):
    return fc + (fs - fc) * VS**2 / (VS**2 + v * v) + FV * v


def witness(model, slope, lag, shift=0.0):
    h = history(slope, lag)
    out = prior.project(
        model,
        history=h,
        tick=TICK,
        delay_ticks=lag,
        period_s=DT,
        fc=FC + shift,
        fs=FS + shift,
        vs=VS,
        fv=FV,
    )
    expected = rational(h[0][1], FC + shift, FS + shift)
    instant = rational(CURRENT, FC + shift, FS + shift)
    err = max(
        abs(expected - out["delayed_force"]),
        abs(instant - out["instant_force"]),
        abs(expected * CURRENT - out["friction_power"]),
        abs(expected - instant - out["lag_difference"]),
    )
    if err > 1e-12 or out["friction_power"] <= 0:
        raise ValueError("conditional positive sliding reference differs")
    return out["delayed_force"], err


def negative_guards(model):
    base = dict(
        history=history(0.5, 5), tick=TICK, delay_ticks=5, period_s=DT, fc=FC, fs=FS, vs=VS, fv=FV
    )
    bad = {
        "wrong_clock": dict(period_s=0.002),
        "missing_epoch": dict(history=base["history"][1:]),
        "future_epoch": dict(history=[*base["history"][:-1], (TICK + 1, CURRENT)]),
        "zero_velocity": dict(history=[(TICK - 5, 0.0), *base["history"][1:]]),
        "negative_velocity": dict(history=[(TICK - 5, -0.001), *base["history"][1:]]),
        "fractional_delay": dict(delay_ticks=5.5),
        "wrong_force_order": dict(fc=FS, fs=FC),
    }
    for reason, change in bad.items():
        try:
            prior.project(model, **(base | change))
        except ValueError:
            continue
        raise ValueError("negative guard unexpectedly passed: " + reason)
    return list(bad)


def report():
    gate()
    model = prior.load()
    rows = []
    err = 0.0
    count = 0
    all_forces = {}
    for s in SLOPES:
        values = {}
        for lag in LAGS:
            f, e = witness(model, s, lag)
            values[lag] = f
            err = max(err, e)
            count += 1
        all_forces[s] = values
        # Synthetic interval per exact candidate; compare pairwise overlap around
        # the reference case, not true instrument confidence or inversion.
        near = {
            str(eps): [lag for lag in LAGS if abs(values[lag] - values[TRUE_LAG]) <= 2 * eps]
            for eps in APERTURES
        }
        rows.append(
            dict(
                slope_m_s2=s,
                force_N=[values[k] for k in LAGS],
                reference_force_N=values[TRUE_LAG],
                minimum_adjacent_nonzero_lag_spacing_N=min(
                    abs(values[k + 1] - values[k]) for k in range(3, 9)
                ),
                reference_overlap_delay_ticks=near,
            )
        )
    # Calibrate ONLY one training point (.5m/s²) by common offset to fc and fs.
    # This is an explicit nonuniqueness witness, not coefficient identification.
    offsets = []
    for lag in LAGS:
        delta = all_forces[0.5][TRUE_LAG] - all_forces[0.5][lag]
        f, e = witness(model, 0.5, lag, delta)
        count += 1
        err = max(err, e)
        train = f - all_forces[0.5][TRUE_LAG]
        if abs(train) > 1e-12:
            raise ValueError("training confound did not close")
        held = []
        for s in (-0.5, 2.0):
            f, e = witness(model, s, lag, delta)
            count += 1
            err = max(err, e)
            held.append(
                dict(
                    slope_m_s2=s,
                    shifted_force_N=f,
                    reference_force_N=all_forces[s][TRUE_LAG],
                    shifted_minus_reference_N=f - all_forces[s][TRUE_LAG],
                )
            )
        offsets.append(
            dict(
                delay_ticks=lag,
                common_fc_fs_offset_N=delta,
                training_residual_N=train,
                held_distinct_ramps=held,
            )
        )
    return dict(
        doi=DOI,
        source_kind="historically reviewed equation transcription",
        historical_pdf_sha256=PDF_HISTORICAL_SHA,
        historical_pdf_reverified=False,
        historical_receipt_fingerprint=HISTORICAL_RECEIPT,
        historical_receipt_loaded=False,
        historical_native_steps_reported=43200,
        historical_arithmetic_samples_reported=17920,
        runner_sha256=sha(Path(__file__).read_bytes()),
        code_pins=PINS,
        delay_ticks=list(LAGS),
        fixture_clock_s=DT,
        reference_delay_ticks=TRUE_LAG,
        current_velocity_m_s=CURRENT,
        coefficients_SI=dict(fc_N=FC, fs_N=FS, vs_m_s=VS, fv_N_s_m=FV),
        apertures_N=list(APERTURES),
        cases=rows,
        training_slope_m_s2=0.5,
        coefficient_offset_nonuniqueness=offsets,
        compiled_static_projections=count,
        independent_rational_max_difference=err,
        negative_guards=negative_guards(model),
        original_scientific_acceptance=False,
        hardware_acceptance=False,
        native_dynamic_replay=False,
        scope="Known positive affine velocity snapshot, synthetic coefficients/ramp and force aperture. "
        "0 tick is zero-delay comparator; 3..9 ticks at synthetic 1ms. "
        "Pairwise overlap of ±aperture force intervals, not estimated actual lag/noise. "
        "Common fc/fs offset calibrates one sample, separate held slopes preserve disagreement. "
        "N, m/s, Ns/m, W physical numeric ports use unity dimension scales. Resisting magnitude only. "
        "Negative/zero-speed history rejected; no extrapolation, reversal, presliding, DDE or hardware. "
        "Historical native receipt/PDF not loaded or rerun; old source identity historical only.",
        execution_trust_scope="Trusted pinned nonconcurrently modified checkout.",
    )


def publish(out, verify_only=False):
    with output_directory(out) as (p, fd):
        try:
            existing = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if verify_only:
            if (
                existing is None
                or not stat.S_ISREG(existing.st_mode)
                or existing.st_size > 1024 * 1024
            ):
                raise ValueError("bounded regular existing result required")
        elif existing is not None:
            raise FileExistsError("output already exists")
        raw = (json.dumps(report(), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        _same_parent(p, fd)
        if verify_only:
            rfd = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(rfd, "rb") as stream:
                actual = os.fstat(stream.fileno())
                if not (
                    stat.S_ISREG(actual.st_mode)
                    and actual.st_size == len(raw)
                    and (actual.st_dev, actual.st_ino) == (existing.st_dev, existing.st_ino)
                    and stream.read(len(raw) + 1) == raw
                ):
                    raise ValueError("result differs")
            _same_parent(p, fd)
            return
        tmp = ".armstrong-delay-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                if stream.write(raw) != len(raw):
                    raise OSError("short write")
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--verify-only", action="store_true")
    a = ap.parse_args()
    publish(a.output, a.verify_only)


if __name__ == "__main__":
    main()
