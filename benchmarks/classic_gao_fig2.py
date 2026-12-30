"""Independent positive/negative Fig.2 plot split; not independent acquisition."""

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

PDF_SHA = "bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313"
PRINTED = [58.47, 288.28, 90.17]


def experiment(pdf):
    if (
        pdf.is_symlink()
        or not pdf.is_file()
        or hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_SHA
    ):
        raise ValueError("exact source PDF required")
    try:
        from PIL import Image
        from scipy.optimize import least_squares
    except ImportError as exc:
        raise ValueError("optional Pillow and SciPy required for exact source replay") from exc
    with tempfile.TemporaryDirectory() as tmp:
        prefix = Path(tmp) / "page"
        subprocess.run(
            ["pdftoppm", "-r", "320", "-f", "3", "-l", "3", "-png", str(pdf), str(prefix)],
            check=True,
            capture_output=True,
            timeout=60,
        )
        im = np.array(Image.open(Path(tmp) / "page-3.png").convert("RGB"))
    red, green, blue = im[:, :, 0], im[:, :, 1], im[:, :, 2]
    mask = (blue > 150) & (red < 80) & (green < 80)
    marks = {}
    rejected = {}
    for sign in (1, -1):
        m = mask.copy()
        m[:272] = False
        m[878:] = False
        m[:, :1530] = False
        m[:, 2370:] = False
        if sign == 1:
            m[574:] = False
            m[:340, :1790] = False
        else:
            m[:576] = False
        ys, xs = np.where(m)
        unique = np.unique(xs)
        rows = []
        rejected[sign] = 0
        for group in np.split(unique, np.where(np.diff(unique) > 4)[0] + 1):
            sel = np.isin(xs, group)
            x, y = xs[sel], ys[sel]
            if len(x) > 8 and np.ptp(x) <= 10:
                v = abs((x.mean() - 1529.5) / 837 * 200 - 100)
                torque = abs(250 - (y.mean() - 279) / 592.5 * 500)
                rows.append((v, torque))
            else:
                rejected[sign] += 1
        marks[sign] = np.array(rows)
    if [len(marks[s]) for s in (1, -1)] != [16, 15]:
        raise ValueError("unreviewed raster segmentation")
    v, t = marks[1].T
    vh, th = marks[-1].T

    def curve(p, x):
        return p[0] + p[1] * (-np.expm1(-x / p[2]))

    fit = least_squares(
        lambda p: curve(p, v) - t, PRINTED, bounds=([0, 0, 1], [1000, 2000, 1000])
    ).x
    lin = np.linalg.lstsq(np.c_[np.ones_like(v), v], t, rcond=None)[0]
    # ±4 pixel mark center plus ±1 pixel axis registration at either end.
    # These conservatively span ±5.1px equivalent coordinate uncertainty.
    dv, dt = 5.1 * 200 / 837, 5.1 * 500 / 592.5

    def score(predict):
        pred = predict(vh)
        low = predict(vh - dv)
        high = predict(vh + dv)
        obslo, obshi = th - dt, th + dt
        e0 = np.maximum.reduce([np.zeros_like(th), low - obshi, obslo - high])
        e1 = np.maximum(abs(high - obslo), abs(low - obshi))
        return dict(
            rmspe=float(np.sqrt(np.mean(((pred - th) / th) ** 2))),
            rmse_permille=float(np.sqrt(np.mean((pred - th) ** 2))),
            rmspe_interval=[
                float(np.sqrt(np.mean((e0 / obshi) ** 2))),
                float(np.sqrt(np.mean((e1 / obslo) ** 2))),
            ],
        )

    scores = {
        "printed_eq8": score(lambda x: curve(PRINTED, x)),
        "positive_only_eq8": score(lambda x: curve(fit, x)),
        "positive_only_linear_control": score(lambda x: lin[0] + lin[1] * x),
    }
    return dict(
        source_sha256=PDF_SHA,
        source_page=3,
        source_figure=2,
        dpi=320,
        calibration_pixels=dict(x=[1529.5, 2366.5], y=[279, 871.5]),
        positive_marks=len(v),
        negative_marks=len(vh),
        rejected_groups=rejected,
        fit_positive_parameters=fit.tolist(),
        linear_positive_parameters=lin.tolist(),
        printed_parameters=PRINTED,
        scores=scores,
        printed_reported_rmspe_ceiling=0.02319,
        uncertainty="Fixed fitted coefficients; held plot center/axis box only, not "
        "training coefficient confidence or raw instrument uncertainty.",
        scope="Positive plotted marks calibrate, negative plotted marks score in same "
        "published experiment. They may be paired; not independent acquisition or "
        "original Fig2 all-data RMSPE. No raw points redistributed.",
        scientific_acceptance="not_evaluated",
        hardware_acceptance=False,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.out.exists() or args.out.is_symlink():
        raise ValueError("output must be fresh")
    result = experiment(args.source_pdf)
    args.out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
