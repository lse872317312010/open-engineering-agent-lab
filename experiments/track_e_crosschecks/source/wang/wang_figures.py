"""Independent color extents in Wang, Fang, Xu (2025), Figures 7–9, CC BY 4.0.

Labels supply the calibration. Visible color is neither sampled signal data nor
a velocity or torque estimate. Red and blue are assessed separately.
"""

import hashlib
import math
from pathlib import Path

import numpy as np
from PIL import Image

RENDERS = Path(__file__).resolve().parent/"renders"
MDPI = "https://mdpi-res.com/applsci/applsci-15-05476/article_deploy/html/images/"
# (sha256 of saved PNG, width/height, frame left/t/r/b, horizontal tick calibration
# x0,t0,x1,t1, vertical calibration y0,v0,y1,v1, plotted quantity, unit).
FIGURES = {
    7: ("94d6d4bfb0ad74de43da5660b23c4dfe5b98624734411b7cd012a511d3ef58f7",
        (550, 283), (49.5, 2.5, 545.5, 245.), (82.5, 1.9, 535.5, 2.5), (17.5, 10, 228.5, -25),
        "angle error", "arcsec"),
    8: ("5ad689014abe4b32a562320da716e4ecb9259f184c6f82c25ef502eb3bc2b329",
        (550, 283), (51., 2.5, 546.5, 244.5), (54., 3.6, 506., 4.2), (29.5, 15, 225., -20),
        "angle error", "arcsec"),
    9: ("993ee70893314545c34a17c1ceb5222cba3510584fc1d84037a4bb7eb1070071",
        (550, 289), (42.5, 4., 546.5, 251.), (65.5, 6., 524.5, 12.), (27., 6, 241., -2),
        "current fluctuation", "A"),
}


def convert(pixel, ticks):
    p0, v0, p1, v1 = ticks
    return v0+(float(pixel)-p0)*(v1-v0)/(p1-p0)


def calibration(rgb, box, xt, yt):
    """Verify frame lines and tick ink local to the two chosen points on each axis."""
    left, t, r, b = map(round, box)
    gray = rgb.mean(axis=2)
    edges = [gray[t-1:t+2, left:r].min(axis=0), gray[b-1:b+2, left:r].min(axis=0),
             gray[t:b, left-1:left+2].min(axis=1), gray[t:b, r-1:r+2].min(axis=1)]
    if min((e < 210).mean() for e in edges) < .95:
        raise ValueError("plot frame absent")
    for j in (0, 2):
        x, y = round(xt[j]), round(yt[j])
        if (gray[b+1:b+4, x-1:x+2].min() >= 237
                or gray[y-1:y+2, left-3:left].min() >= 237):
            raise ValueError("calibration tick absent")


def color_range(mask, xt, yt):
    y, x = np.where(mask)
    if len(y) < 500 or np.ptp(x) < 100:
        raise ValueError("insufficient colored pixels")
    top, bottom = int(y.min()), int(y.max())
    low, high = convert(bottom, yt), convert(top, yt)
    return dict(
        pixels=len(y), bounds_px=[int(x.min()), top, int(x.max()), bottom],
        time_range_s=[convert(x.min(), xt), convert(x.max(), xt)],
        upper_at_x_px=list(map(int, x[y == top])), lower_at_x_px=list(map(int, x[y == bottom])),
        minimum=low, maximum=high, span=high-low,
    )


def read_figure(number):
    sha, size, frame, xt, yt, quantity, unit = FIGURES[number]
    path = RENDERS/f"fig{number}.png"
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError("render SHA256 mismatch")
    with Image.open(path) as image:
        if image.size != size:
            raise ValueError("render dimensions")
        rgb = np.asarray(image)[:, :, :3].astype(int)
    calibration(rgb, frame, xt, yt)
    red, green, blue = rgb.transpose(2, 0, 1)
    y, x = np.indices(red.shape)
    left, t, r, b = frame
    mask = (x > left+2) & (x < r-2) & (y > t+2) & (y < b-2) & ~((y < 39) & (x >= 480))
    channels = dict(FOC=red-np.maximum(green, blue), ADRC=blue-np.maximum(red, green))
    readings = {}
    for threshold in (20, 30, 40):
        # Figure 9 has a change of trace at 9 s. Report the sensitivity to that boundary.
        for gap in ((0, 4) if number == 9 else (0,)):
            window = mask if gap == 0 else mask & (abs(x-295) > gap)
            values = {k: color_range(window & (v > threshold), xt, yt)
                      for k, v in channels.items()}
            change = 100*(1-values["ADRC"]["span"]/values["FOC"]["span"])
            readings[f"threshold_{threshold}_gap_{gap}"] = dict(
                visible=values, apparent_span_reduction_percent=change)
    return dict(
        source=MDPI+f"applsci-15-05476-g00{number}-550.jpg", file=f"renders/{path.name}",
        display_png_sha256=sha, size_px=list(size), frame_px=list(frame),
        ticks_x_px_s=list(xt), ticks_y_px_value=list(yt), quantity=quantity, unit=unit,
        three_pixel_scale=abs(convert(3, yt)-convert(0, yt)), readings=readings,
    )


def torque_audit():
    """Table 1 and Eqs. 22–23 in an ideal sinusoidal, balanced nonsalient PMSM.

    Peak dq convention, mechanical shaft rad/s, i_d = 0. The table gives neither
    rms line vs phase back EMF nor a mapping from rated current to torque current.
    """
    omega = 1000*math.tau/60
    rated_i, rated_t, emf = 19.4, 3.32, 13.6
    cases = {}
    for label, gain in (("line_rms", math.sqrt(2/3)), ("phase_rms", math.sqrt(2))):
        product = gain*emf/omega
        for scale, factor in (("peak", 1.), ("rms", math.sqrt(2))):
            q = rated_i*factor
            torque = 1.5*product*q
            # Independent three-phase electrical power identity at zero losses.
            voltage = emf if label == "phase_rms" else emf/math.sqrt(3)
            converted = 3*voltage*(q/math.sqrt(2))/omega
            if abs(converted-torque) > 1e-13:
                raise ValueError("back EMF convention conversion")
            cases[f"{label}_current_{scale}"] = dict(
                np_psi_wb=product, torque_constant_nm_per_q_peak_a=1.5*product, iq_peak_a=q,
                predicted_electromagnetic_nm=torque, minus_rated_nm=torque-rated_t,
            )
    return dict(rated_current_a=rated_i, rated_torque_nm=rated_t, emf_vrms_per_krpm=emf,
                ideal_cases=cases, adopted_case=None)


def audit():
    return dict(
        credit="Gang Wang, Shuhua Fang and Qiangren Xu (2025), Applied Sciences 15, 5476, "
               "DOI 10.3390/app15105476. Publisher display renders as PNG, CC BY 4.0.",
        license="https://creativecommons.org/licenses/by/4.0/",
        scope="Graphical color extents only. No time-series recovery or validation of reductions.",
        reports={"7": "100 rpm, speed 60%", "8": "1000 rpm, speed 40%",
                 "9": "torque current 50%"},
        figures={str(n): read_figure(n) for n in FIGURES}, table1_conversion=torque_audit())
