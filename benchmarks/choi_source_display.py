"""Choi exact publisher figure check and conditional existing native comparison."""

import argparse
import hashlib
import io
import itertools
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.paper_replay_evidence import reviewed
from oeal.algorithm_model import compile_model

DOI = "10.1038/s41598-024-77701-2"
ROOT = Path(__file__).resolve().parents[1]
ASSETS = {
    3: ("149f17b29cd0651594aceb81c62435d94117586be53b036f1fe37db9d62cbbc6", (1499, 1464)),
    4: ("25dc7590a9501a70623377a8966dcaf46e08dcdc7c3c240aa73f995225a68d8c", (1499, 728)),
    5: ("85f2717a9cbc93d0fa75f55029367e6d7b277133defbbb74c06384e10fcc151f", (1502, 1456)),
    6: ("56a11901dd1737fcd2eceaedd9d6704a3edf575a941768ef2449e84885f29aab", (1499, 787)),
    7: ("445087852acc7429f3eefae6c0203b5ee710c401a7c7d13b966f221c5297eb12", (968, 344)),
}
NATIVE_SHA = "6c9b54894af05c6c965efc6296c253ff6a117648b1bbc3774f4d97b7f1c5daa6"
THRESHOLDS = (100, 130, 160)
# Three x-axis grid calibrations: 0.20s, 0.22s, right panel edge.
AXES = {20: (54, 216, 502), 40: (561, 724, 991), 60: (1047, 1209, 1498)}
# Figure 7 printed integer labels manually checked against exact pinned raster.
SCORES = {
    "proposed": (211, 215, 213, 432, 441, 457, 153, 303),
    "fl": (298, 301, 314, 673, 754, 915, 254, 501),
    "pi": (299, 354, 423, 891, 935, 1238, 341, 640),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_url(n):
    return (
        "https://media.springernature.com/full/springer-static/image/"
        "art%3A10.1038%2Fs41598-024-77701-2/MediaObjects/"
        f"41598_2024_77701_Fig{n}_HTML.png"
    )


def load_assets(root):
    from PIL import Image

    root = Path(root).absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError("unlinked original figure source root required")
    out = {}
    for n, (digest, size) in ASSETS.items():
        path = root / f"fig{n}.png"
        if not path.is_file() or path.resolve() != path or path.stat().st_size > 2_000_000:
            raise ValueError("missing or aliased exact publisher figure")
        raw = path.read_bytes()
        if sha(raw) != digest:
            raise ValueError(f"Choi original Fig{n} identity differs")
        with Image.open(io.BytesIO(raw)) as img:
            if img.format != "PNG" or img.mode != "RGB" or img.size != size:
                raise ValueError("Choi source figure dimensions differ")
            out[n] = np.asarray(img, dtype=np.int16)
    return out


def score_arithmetic():
    """Source integer table consistency, not its unknown integral/window/normalization."""
    means = {name: sum(v[:-1]) / 7 for name, v in SCORES.items()}
    if any(round(means[name]) != v[-1] for name, v in SCORES.items()):
        raise ValueError("Choi displayed average is inconsistent with rounded mean")
    # Conservative source rounding of both underlying displayed average cells.
    a, b = SCORES["proposed"][-1], SCORES["fl"][-1]
    return dict(
        conditions=[
            "pulse500rpm",
            "pulse1000rpm",
            "pulse2000rpm",
            "sin20Hz",
            "sin40Hz",
            "sin60Hz",
            "regulation",
        ],
        averages=means,
        displayed_averages={k: v[-1] for k, v in SCORES.items()},
        proposed_vs_fl_reduction_percent=(1 - a / b) * 100,
        displayed_integer_rounding_reduction_percent=[
            (1 - (a + 0.5) / (b - 0.5)) * 100,
            (1 - (a - 0.5) / (b + 0.5)) * 100,
        ],
        proposed_vs_pi_reduction_percent=(1 - a / SCORES["pi"][-1]) * 100,
        all_average_labels_agree=True,
        pi_scope_conflict=(
            "Prose describes additional PI evaluation at 500 rpm; Fig7 displays seven PI entries."
        ),
        printed_metric="sqrt integrated squared two-axis error, no normalization by duration",
        units_if_time_seconds="A sqrt(s); not RMS A",
        table_units_or_aperture="not stated",
        measured_rms_from_figure7=False,
    )


def color_mask(a, mode, t):
    r, g, b = a.transpose(2, 0, 1)
    if mode == "reference":
        return (b - r > t) & (g - r > 0.5 * t) & (b - g > 20)
    if mode == "proposed":
        return (r - g > t) & (r - b > t)
    if mode == "fl":
        return (b - r > t) & (b - g > t)
    raise ValueError("unknown Choi visible ink color")


def points(img, f, mode, threshold):
    x0, _, x2 = AXES[f]
    # Exclude caption and legend areas; in 20Hz plot black arrows do not match colors.
    top, bottom = 90, 550
    mask = color_mask(img[top:bottom, x0 + 4 : x2 - 3], mode, threshold)
    xs, ys, span = [], [], []
    for i in range(mask.shape[1]):
        ink = np.flatnonzero(mask[:, i])
        if len(ink):
            xs.append(x0 + 4 + i)
            ys.append(np.median(ink) + top)
            # Upper bound from entire selected color span plus 2 px raster allowance.
            span.append(max(ys[-1] - top - ink[0], ink[-1] + top - ys[-1]) + 2)
    if len(xs) < 0.48 * mask.shape[1] or max(span) > 70:
        raise ValueError("Choi visible ink inadequate/ambiguous")
    return np.array(xs), np.array(ys), np.array(span)


def _fit(points_, f, axes, perturb):
    xs, ys, radii = points_
    x0, x1, _ = axes
    dx0, dx1, dy0, dy25 = perturb
    t = 0.2 + 0.02 * (xs - x0 - dx0) / (x1 + dx1 - x0 - dx0)
    scale = 25 / (634 + dy0 - 118 - dy25)
    current = (634 + dy0 - ys) * scale
    design = np.column_stack((np.ones(len(t)), np.sin(math.tau * f * t), np.cos(math.tau * f * t)))
    # Independent normal-equation check avoids relying on one least-squares API.
    pinv = np.linalg.pinv(design)
    coeff = pinv @ current
    reference = np.linalg.solve(design.T @ design, design.T @ current)
    if np.max(np.abs(coeff - reference)) > 1e-9:
        raise ValueError("Choi visible fit linear solve differs")
    amp = float(np.linalg.norm(coeff[1:]))
    # Worst coefficient box under independent selected ink+2px displacements.
    bound = float(np.linalg.norm(np.abs(pinv[1:]) @ (radii * scale)))
    if not 0 < bound < amp:
        raise ValueError("Choi visible sinusoid amplitude not identifiable")
    phase = math.atan2(coeff[2], coeff[1])
    return dict(
        amplitude=amp,
        phase=phase,
        amplitude_radius=bound,
        phase_radius=math.asin(bound / amp),
        count=len(t),
        residual=float(np.sqrt(np.mean((design @ coeff - current) ** 2))),
    )


def sinusoidal_display(img):
    out = {}
    for f, axes in AXES.items():
        variants = {ctl: [] for ctl in ("proposed", "fl")}
        centers = {}
        for threshold in THRESHOLDS:
            data = {
                mode: points(img, f, mode, threshold) for mode in ("reference", "proposed", "fl")
            }
            for q in itertools.product((-1, 0, 1), repeat=4):
                ref = _fit(data["reference"], f, axes, q)
                for ctl in variants:
                    fit = _fit(data[ctl], f, axes, q)
                    amp = fit["amplitude"] / ref["amplitude"]
                    lag = math.remainder(ref["phase"] - fit["phase"], math.tau)
                    lo = (fit["amplitude"] - fit["amplitude_radius"]) / (
                        ref["amplitude"] + ref["amplitude_radius"]
                    )
                    hi = (fit["amplitude"] + fit["amplitude_radius"]) / (
                        ref["amplitude"] - ref["amplitude_radius"]
                    )
                    radius = ref["phase_radius"] + fit["phase_radius"]
                    if abs(lag) + radius >= math.pi:
                        raise ValueError("Choi display phase wrap ambiguous")
                    variants[ctl].append((lo, hi, lag - radius, lag + radius))
                    if threshold == 130 and q == (0, 0, 0, 0):
                        centers[ctl] = dict(
                            gain=amp,
                            lag_rad=lag,
                            reference_columns=ref["count"],
                            curve_columns=fit["count"],
                            reference_fit_rms_a=ref["residual"],
                            curve_fit_rms_a=fit["residual"],
                        )
        for ctl, v in variants.items():
            centers[ctl]["gain_envelope"] = [min(x[0] for x in v), max(x[1] for x in v)]
            centers[ctl]["lag_envelope_rad"] = [min(x[2] for x in v), max(x[3] for x in v)]
        out[str(f)] = centers
    return out


def regulation_display(img):
    from scipy.ndimage import label

    out = {}
    for ctl, xlim in (("proposed", (58, 750)), ("fl", (817, 1495))):
        # Select largest connected color component. Annotation characters are much smaller.
        crop = img[66:600, xlim[0] : xlim[1]]
        estimates = []
        for threshold in THRESHOLDS:
            lab, _ = label(color_mask(crop, ctl, threshold), np.ones((3, 3)))
            counts = np.bincount(lab.ravel())
            counts[0] = 0
            index = int(np.argmax(counts))
            ys, xs = np.where(lab == index)
            if len(ys) < 10000 or len(np.unique(xs)) < 0.95 * crop.shape[1]:
                raise ValueError("Choi regulation trace component ambiguous")
            lo, hi = int(ys.min()) + 66, int(ys.max()) + 66
            for dy18, dy21 in itertools.product((-1, 0, 1), repeat=2):
                scale = 3 / (670 + dy18 - 178 - dy21)
                estimates.append(((hi - lo - 4) * scale, (hi - lo + 4) * scale))
        out[ctl] = dict(
            visible_peak_to_peak_envelope_a=[
                min(v[0] for v in estimates),
                max(v[1] for v in estimates),
            ],
            source_annotation_a=[19.6, 20.4] if ctl == "proposed" else [18.8, 21.3],
        )
    p = out["proposed"]["visible_peak_to_peak_envelope_a"]
    f = out["fl"]["visible_peak_to_peak_envelope_a"]
    out["fl_to_proposed_visible_peak_to_peak_ratio"] = [f[0] / p[1], f[1] / p[0]]
    return out


def _native_one(f, sign):
    from benchmarks import cd_choi as native

    seq, a, r = native.simulate(f, sign)
    src = reviewed(native.TEXT, f"Choi {native.DOI}, PMC HTML Eqs6,8–16,20,22,30–31", native.SHA)
    model = compile_model(native.spec(src, sign, False), src)
    state = model.initial_state
    err = 0.0
    for sample, row in zip(seq, a, strict=True):
        step = model.step(sample, state)
        err = max(
            err,
            abs(step["outputs"]["ud"] - row[9]),
            abs(step["outputs"]["uq"] - row[10]),
            abs(step["outputs"]["nextW"] - row[6]),
            abs(state["zd"] - row[7]),
            abs(state["zq"] - row[8]),
        )
        state = step["state"]
    if not math.isfinite(err) or err > 1e-7 or r["max_plant_error_a"] > 1e-7:
        raise ValueError("Choi existing generated/native independent replay differs")
    result = {
        k: v
        for k, v in r.items()
        if k
        in (
            "status",
            "ticks",
            "limited",
            "rms_a",
            "root_energy_a_sqrt_s",
            "magnitude",
            "lag_rad",
            "max_plant_error_a",
            "max_W",
        )
    }
    result["generated_max_abs_discrepancy"] = err  # mixed V and rad/s numerical terms
    if r["status"] == "complete":
        b = a[len(a) // 2 :]
        # Same signed q visible span comparison; not an author measurement or same interval.
        result["q_peak_to_peak_a"] = float(np.ptp(b[:, 4]))
        result["unweighted_sample_l2_a"] = float(r["root_energy_a_sqrt_s"] / math.sqrt(native.T))
    return result


def run(source_root):
    from benchmarks import cd_choi as native

    p = ROOT / "benchmarks/cd_choi.py"
    if sha(p.read_bytes()) != NATIVE_SHA or sha(native.TEXT.read_bytes()) != native.SHA:
        raise ValueError("Choi previous native and source transcription identity differs")
    images = load_assets(source_root)
    display = sinusoidal_display(images[5])
    regulation = regulation_display(images[6])
    all_runs = {}
    for f in (0, 20, 40, 60):
        branch = {
            name: _native_one(f, sign)
            for name, sign in (("fl", 0), ("proposed", 1), ("printed_negative", -1))
        }
        if branch["printed_negative"]["status"] != "norm_stop" or any(
            branch[k]["status"] != "complete" for k in ("fl", "proposed")
        ):
            raise ValueError("Choi prior sign/conditional native status differs")
        all_runs[str(f)] = branch
        if f:
            for ctl in ("fl", "proposed"):
                row = display[str(f)][ctl]
                val = branch[ctl]
                row["native_gain_inside_display_envelope"] = (
                    row["gain_envelope"][0] <= val["magnitude"] <= row["gain_envelope"][1]
                )
                row["native_lag_inside_display_envelope"] = (
                    row["lag_envelope_rad"][0] <= val["lag_rad"] <= row["lag_envelope_rad"][1]
                )
    for ctl in ("fl", "proposed"):
        lo, hi = regulation[ctl]["visible_peak_to_peak_envelope_a"]
        regulation[ctl]["native_peak_to_peak_inside_display_envelope"] = (
            lo <= all_runs["0"][ctl]["q_peak_to_peak_a"] <= hi
        )
    return dict(
        schema="oeal.choi-source-display/1",
        doi=DOI,
        source_assets=[
            dict(figure=n, sha256=d, size_px=list(size), url=source_url(n))
            for n, (d, size) in ASSETS.items()
        ],
        source_text_url="https://pmc.ncbi.nlm.nih.gov/articles/PMC11584787/",
        exact_pdf_verified=False,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        native_code_sha256=NATIVE_SHA,
        source_transcription_sha256=native.SHA,
        figure3_speed_identity=dict(
            prose_rpm=[500, 1000, 2000],
            caption_rpm=[500, 1000, 1500],
            legend_rpm=[500, 1000, 2000],
            fig4_caption_rpm=2000,
            fig7_columns_rpm=[500, 1000, 2000],
            interpretation="legend and other figures: 2000; caption conflict, actual speed unknown",
        ),
        figure5_sinusoidal_display=display,
        figure6_regulation_display=regulation,
        figure7_arithmetic=score_arithmetic(),
        conditional_native=all_runs,
        scope=dict(
            figure5="visible color fit; not sampled waveform or confidence interval",
            native="existing synthetic native 0.1--0.2 s score, not source window",
            figure6="visible connected color ink extrema; no physical peak or original RMS",
            figure7="integer label arithmetic; unknown normalization/window",
        ),
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    out = args.out.absolute()
    if (
        out.exists()
        or out.is_symlink()
        or not out.parent.is_dir()
        or out.parent.resolve() != out.parent
    ):
        parser.error("fresh output file required")
    try:
        result = run(args.source_root)
        payload = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
        with out.open("x", encoding="utf-8") as stream:
            stream.write(payload)
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
