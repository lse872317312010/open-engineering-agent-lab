"""OpenBLDCData notebook identity and constant-speed PG quantization counterexample."""

import argparse
import hashlib
import json
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path
from statistics import mean, pstdev

COMMIT = "7fc10ff89a80528f9084145ec8ba7052defe2fdf"
REPO = "https://github.com/Atikas/OpenBLDCData"
RAW = f"https://raw.githubusercontent.com/Atikas/OpenBLDCData/{COMMIT}/data/"
RAW_NAME = "analize_healthy10_1000rpm_64mA_bat.csv"
PINS = {
    "RPM_calculation.ipynb": (
        83161,
        "0c9a3ec68015d5236435ce65bb61af15e0fc9a56c82076fea24d29719a826272",
        "3921ff9539b63a1fb1f1ac58aa781e4a8b10684f",
    ),
    "README.md": (
        33912,
        "71171183648c9da09b5427482c2e0bb94fdc9b7b22f71a8fc614ee3f39ebc1c7",
        "c3e439a6c0c23d00fb07b27d3f55282a95f89239",
    ),
    "LICENSE": (
        727,
        "bed931840bb6891861aeab0ecb3d7a3a35d4000ffdaa617abdf3aca7f8c4e74b",
        "e16a8194ab8149713da027a88c82c0cbf0083f13",
    ),
}
RPM = Fraction(10041, 10)
EDGES = 53348
PPR = 6
TS = Fraction(1, 1000)


def hashed(raw):
    return hashlib.sha256(raw).hexdigest()


def source_identity(root):
    root = Path(root).absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError("exact unlinked source root required")
    data = {}
    for name, (size, sha, blob) in PINS.items():
        p = root / name
        if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
            raise ValueError("exact source file size or path differs")
        raw = p.read_bytes()
        if hashed(raw) != sha or hashlib.sha1(f"blob {size}\0".encode() + raw).hexdigest() != blob:
            raise ValueError("exact source byte or computed Git blob differs")
        data[name] = raw
    return data


def notebook_record(data):
    """Parse saved printed outputs only; never execute notebook or render images."""
    cells = json.loads(data["RPM_calculation.ipynb"])["cells"]
    if len(cells) != 11:
        raise ValueError("unexpected notebook cell count")
    for i, tokens in {
        3: (RAW_NAME, "'t_us'", "1e-6"),
        5: ("PULSES_PER_REV = 6", ".shift(1) == 0", "== 1"),
        7: ("pulse_times[PULSES_PER_REV:]", "pulse_times[:-PULSES_PER_REV]", ".std()"),
    }.items():
        s = "".join(cells[i]["source"])
        if any(t not in s for t in tokens):
            raise ValueError("source notebook method differs")
    expected = {
        3: "Samples: 531304\nDuration: 531.30 s\n",
        5: "Total pulses detected: 53348\nTotal revolutions: 8891.3\n",
        7: "Mean RPM : 1004.1\nStd  RPM : 7.3\nMin  RPM : 999.4\nMax  RPM : 1017.6\n",
    }
    for i, value in expected.items():
        actual = "".join("".join(o.get("text", [])) for o in cells[i]["outputs"])
        if actual != value:
            raise ValueError("saved source notebook output differs")
    readme = data["README.md"].decode()
    if not all(
        t in readme
        for t in (
            "healthy10",
            "1 kHz timer tick",
            "2 mΩ",
            "placed before the BLDC motor driver",
            "CC BY 4.0",
        )
    ):
        raise ValueError("source firmware/current or rights metadata differs")
    if "CC-BY-4.0" not in data["LICENSE"].decode():
        raise ValueError("source rights text differs")
    return dict(
        source_recorded_rows=531304,
        source_duration_label_s=531.30,
        rising_edges=EDGES,
        overlapping_six_edge_estimates=EDGES - PPR,
        saved_mean_rpm=1004.1,
        saved_population_std_rpm=7.3,
        saved_min_rpm=999.4,
        saved_max_rpm=1017.6,
        saved_reported_sigma_rpm=11.7,
        saved_reported_bound_rpm=16.5,
    )


def grid_observations(rpm, events, phase):
    if not isinstance(rpm, Fraction) or rpm <= 0 or type(events) is not int or events <= PPR:
        raise ValueError("positive rational speed and sufficient edge count required")
    if not isinstance(phase, Fraction) or not 0 <= phase < 1:
        raise ValueError("grid phase must be an exact fraction in [0,1)")
    period = Fraction(60) / (rpm * PPR * TS)
    if period <= 1:
        raise ValueError("synthetic edge separation must exceed one sample")
    # Exact integer ceiling; no float edge-boundary ambiguity.
    den = math.lcm(period.denominator, phase.denominator)
    p = period.numerator * (den // period.denominator)
    q = phase.numerator * (den // phase.denominator)
    obs = [(q + n * p + den - 1) // den for n in range(events)]
    return obs, period


def synthetic_phase(phase):
    ticks, edge_period = grid_observations(RPM, EDGES, phase)
    edge_dt = [b - a for a, b in zip(ticks, ticks[1:], strict=False)]
    rev_dt = [b - a for a, b in zip(ticks, ticks[PPR:], strict=False)]
    rev_period = edge_period * PPR
    if not all(abs(Fraction(d) - rev_period) < 1 for d in rev_dt):
        raise ValueError("edge observation bracket continuity differs")
    speeds = [60000 / d for d in rev_dt]
    raw_speed = [10000 / d for d in edge_dt]
    # Independent ideal grid phase distribution for a one-revolution period.
    lo = math.floor(rev_period)
    frac = rev_period - lo
    hi = lo + 1
    mean_ideal = float((1 - frac) * Fraction(60000, lo) + frac * Fraction(60000, hi))
    variance_ideal = float(frac * (1 - frac)) * ((60000 / lo) - (60000 / hi)) ** 2
    span = ticks[-1] - ticks[0]
    return dict(
        phase_ticks=str(phase),
        observed_edge_tick_counts=dict(sorted(Counter(edge_dt).items())),
        observed_revolution_tick_counts=dict(sorted(Counter(rev_dt).items())),
        mean_rpm=mean(speeds),
        population_std_rpm=pstdev(speeds),
        min_rpm=min(speeds),
        max_rpm=max(speeds),
        direct_edge_interval_population_std_rpm=pstdev(raw_speed),
        independent_ideal_uniform_phase_mean_rpm=mean_ideal,
        independent_ideal_uniform_phase_std_rpm=math.sqrt(variance_ideal),
        conditional_constant_speed_per_rev_bracket_rpm=[
            60000 / (min(rev_dt) + 1),
            60000 / (max(rev_dt) - 1),
        ],
        conditional_end_to_end_bracket_rpm=[
            60000 * (EDGES - 1) / PPR / (span + 1),
            60000 * (EDGES - 1) / PPR / (span - 1),
        ],
    )


def run(root):
    source = notebook_record(source_identity(root))
    phases = [synthetic_phase(Fraction(i, 4)) for i in range(4)]
    period = Fraction(60) / RPM
    slope = float(RPM * RPM * TS / 60)
    return dict(
        schema="oeal.openbldc-pg-monitoring-diagnostic/1",
        source=dict(
            author="Robertas Ūselis",
            year=2026,
            repository=REPO,
            revision=COMMIT,
            rights="CC BY 4.0",
            notebook_byte_identity_checked=True,
            notebook_static_only=True,
            raw_filename=RAW_NAME,
            raw_url=RAW + RAW_NAME,
            raw_access="GitHub contents API and exact raw HTTPS both HTTP 404",
            raw_csv_acquired=False,
            raw_csv_replayed=False,
            computed_local_git_blob_id_not_independent_remote_tree_attestation=True,
            notebook_sha256=PINS["RPM_calculation.ipynb"][1],
            readme_sha256=PINS["README.md"][1],
            license_sha256=PINS["LICENSE"][1],
        ),
        notebook_saved_record=source,
        synthetic_only=dict(
            true_constant_rpm=float(RPM),
            ticks_per_second=1000,
            detected_rises=EDGES,
            ppr=PPR,
            true_edge_period_ms=float(period * 1000 / PPR),
            true_revolution_period_ms=float(period * 1000),
            conditional_end_epoch_mean_age_ms=float(period * 500),
            consecutive_window_overlap_fraction=5 / 6,
            nominal_rpm_update_hz=float(RPM * PPR / 60),
            phases=phases,
            quantization_linearized_one_tick_rpm=slope,
            independent_uniform_endpoint_diff_sigma_rpm=slope / math.sqrt(6),
            notebook_style_one_tick_over_sqrt2_sigma_rpm=slope / math.sqrt(2),
            source_min_below_ideal_grid=True,
            source_max_above_ideal_grid=True,
            no_true_speed_ripple_in_fixture=True,
        ),
        limitations=[
            "Clock frequency calibration and actual PG read epoch are not verified.",
            "No dropped-edge, sequence-counter, timestamp jitter or raw CSV audit.",
            "Single unsigned PG pulse channel cannot infer actual rotation direction "
            "or absolute angle.",
            "Firmware v1 timer tick timestamps do not prove simultaneous PG "
            "or accelerometer epochs.",
            "INA226 is upstream DC-driver current, not phase current; no raw current evaluated.",
            "Overlapping revolution averages do not provide 53,342 independent revolutions.",
            "No proof that the notebook dispersion is solely quantization; no hardware acceptance.",
        ],
        paper_count_increment=0,
        hardware_acceptance=False,
        scientific_acceptance="not_evaluated",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    data = (
        json.dumps(run(args.source_root), sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()
    if args.verify_only:
        if args.out.read_bytes() != data:
            raise ValueError("reviewed diagnostic output differs")
    else:
        with args.out.open("xb") as stream:
            stream.write(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
