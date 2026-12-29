"""Kahsay Figs. 9-10. Calibration uses only 9b. Axis and color coordinates in pixels."""

import hashlib

import numpy as np
from benchmarks.track_e import kahsay as k
from PIL import Image
from scipy.spatial import cKDTree

RENDERS = {
    9: "3ecff6752925b9cf5845707804f7092c2b03ea941780589f13b083792ba96e9a",
    10: "d269e2db2f9ad43b8c93c539a91b4f0f8581f1a8b41c533d8006e19b182e2d2e",
}
# Numbering of the four measurements follows Tables 2-4. y increases downward.
# (column, zero abscissa, px/s, zero ordinate, px/p.u.). Never score 9b.
AXES = {
    "9a": (0, 71.5, 100., 278., 437.),
    "10a": (3, 54.5, 105., 246., 195.5/3),
    "10b": (2, 528.5, 105., 278.5, 76.),
    "9c": (0, 71.5, 100., 608.5, 437.),
    "9d": (1, 545.5, 100., 608.5, 437.),
    "10c": (3, 70.5, 100., 608.5, 227/2.5),
    "10d": (2, 544.5, 100., 608.5, 227/2.5),
    "9e": (0, 88.5, 283/3, 848., 227/.1),
    "9f": (1, 562.5, 283/3, 841.5, 162/.1),
    "10e": (3, 76.5, 293/3, 798., 141.5),
    "10f": (2, 550.5, 293/3, 825.5, 114.),
}
# Crops are [x0,x1) by [y0,y1). Avoid labels, tick marks and axes.
DIRECT = {
    "motor_min_pu": ("9a", (222, 237, 51, 84)),
    "start_peak_pu": ("10a", (57, 73, 53, 189)),
    "loaded_peak_pu": ("10a", (212, 250, 170, 248)),
    "start_shaft_pu": ("10b", (534, 544, 58, 258)),
    "loaded_shaft_pu": ("10b", (687, 722, 178, 233)),
}
OPT = {name: (panel, crop) for name, (panel, crop, _) in k.PIXELS.items()}
DIFFERENCES = {
    "9e": ((93, 102, 714, 916), (102, 119, 752, 916), (230, 252, 801, 891)),
    "9f": ((567, 582, 720, 931), (582, 608, 763, 919), (712, 730, 784, 909)),
    "10e": ((81, 111, 710, 920), (222, 246, 745, 876)),
    "10f": ((555, 571, 716, 927), (698, 720, 761, 884)),
}


def read_images(old):
    images = {}
    for n, digest in RENDERS.items():
        path = old/"renders"/f"kahsay-{n:03}.png"
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"unexpected Fig. {n} rendition")
        with Image.open(path) as im:
            images[n] = np.asarray(im.convert("RGB"))
    k.check_renders(images[9], images[10])
    return images


def ink(image, crop, index):
    x0, x1, y0, y1 = crop
    r, g, b = image[y0:y1, x0:x1].astype(int).transpose(2, 0, 1)
    mask = [(b > 130) & (b-np.maximum(g, r) > 90),
            np.maximum.reduce([r, g, b]) < 65,
            (r > 130) & (r-np.maximum(g, b) > 90)][index]
    y, x = np.where(mask)
    if not len(x):
        raise ValueError(f"missing color {index} in {crop}")
    return np.column_stack((x+x0, y+y0))


def calibration(fig9):
    """Use only red 9b, loaded part excluded. Fixed-axis, no alignment search."""
    crops = [[546, 561, 45, 279], [561, 695, 45, 180]]
    points = np.vstack([ink(fig9, box, 2) for box in crops])
    x = np.arange(546, 695)
    rows = []
    for i in x:
        y = points[points[:, 0] == i, 1]
        if not y.size or np.max(np.diff(y), initial=0) > 3:
            raise ValueError("missing or ambiguous 9b column")
        rows.append([int(i), int(y.min()), float(y.mean()), int(y.max()), int(len(y))])
    t = np.r_[0., (x-545.5)/100., 1.5]
    z = (np.array(rows)[:, 1:4] - 59.5) / (278.-59.5)
    # Endpoints: at rest at 0, assume steady immediately before the load.
    deficit = np.vstack((np.ones(3), z, np.zeros(3)))
    area = np.trapezoid(deficit, t, axis=0)
    tau = float(np.round(area[1]/.02)*.02)
    if not 0 < tau < k.EVENT*k.DT:
        raise ValueError("invalid area")
    return dict(
        panel="9b", color="red", crops=crops, x_zero=545.5, px_per_s=100,
        y_zero=278., y_half=59.5, columns=["x", "top", "mean", "bottom", "count"], rows=rows,
        t_endpoints_s=[0., 1.5], endpoint_deficit=[1., 0.], area_top_center_bottom_s=area.tolist(),
        time_rounding_s=.02, tau_hypothesis_s=tau,
        caveat="Finite area of normalized speed deficit. Endpoint storage terms unknown. "
               "One-pole command is a conditional hypothesis and not identifiable from area.",
    )


def edges(images, branch, j, values):
    """Compare vertical extrema. No timing adjustment. j = 0, 1 or 2."""
    result = {}
    for metric, (panel, crop) in (DIRECT if branch == "direct" else OPT).items():
        col, x0, sx, y0, sy = AXES[panel]
        dots = ink(images[int(panel[:-1])], crop, j)
        window = slice(0, k.EVENT) if metric.startswith("start") else slice(k.EVENT, None)
        first = window.start
        arg = np.argmin if col < 2 else np.argmax
        i = first + int(arg(values[window, col]))
        y = int(dots[:, 1].max() if col < 2 else dots[:, 1].min())
        x = dots[dots[:, 1] == y, 0]
        observed = (y0-y)/sy
        delta = float(values[i, col]-observed)
        result[metric] = dict(
            panel=panel, crop=crop, edge_y=y, edge_x=x.tolist(), approximate_pu=observed,
            native_pu=float(values[i, col]), native_s=i*k.DT, vertical_delta_px=delta*sy,
            within_2px=abs(delta*sy) <= 2, within_3px=abs(delta*sy) <= 3,
            horizontal_delta_px=x0+sx*i*k.DT-float(x.mean()),
        )
    return result


def signed(images, j, difference):
    """Visible ink to nearest trace point for each sign. No overlay alignment."""
    result = {}
    for panel, crops in DIFFERENCES.items():
        col, x0, sx, y0, sy = AXES[panel]
        x = x0+sx*k.DT*np.arange(len(difference))
        dots = np.vstack([ink(images[int(panel[:-1])], crop, j) for crop in crops])
        stats = {}
        for name, sign in (("direct_minus_f7", 1), ("f7_minus_direct", -1)):
            ys = y0-sy*sign*difference[:, col]
            distances = cKDTree(np.column_stack((x, ys))).query(dots)[0]
            stats[name] = dict(n=len(dots), median_px=float(np.median(distances)),
                               p95_px=float(np.quantile(distances, .95)),
                               within_3px=int((distances <= 3).sum()))
        result[panel] = stats
    return result
