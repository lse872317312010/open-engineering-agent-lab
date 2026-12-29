"""Re-extract the numeric marks from three publisher renderings and a saved notebook plot."""

import base64
import csv
import io
import json
from hashlib import sha256
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
PROBE_HEADER = "variant,panel,segment,percent,fig12_y,y60,y62,y74".split(",")
PAIR_HEADER = "panel,x12,green_y,blue_y,x13,red_top,red_bottom".split(",")


def _rgb(data, digest):
    from PIL import Image

    with Image.open(io.BytesIO(data)) as image:
        pixels = np.asarray(image)
    if pixels.dtype != np.uint8 or pixels.ndim != 3 or pixels.shape[2] not in (3, 4):
        raise ValueError("expected 8-bit RGB or RGBA")
    if pixels.shape[2] == 4 and not (pixels[:, :, 3] == 255).all():
        raise ValueError("unexpected transparency")
    rgb = pixels[:, :, :3]
    if sha256(rgb.tobytes()).hexdigest() != digest:
        raise ValueError("RGB source SHA-256 mismatch")
    return rgb.astype(np.int16).transpose(2, 0, 1)


def _include(mask, crop):
    for x0, x1, y0, y1 in crop["exclude"]:
        mask[y0:y1, x0:x1] = False
    return mask


def _green(rgb, crop, threshold):
    r, g, b = rgb
    return _include((g - r >= threshold) & (g - b >= threshold), crop)


def _anchor(mask, span, rows, pct, halfwidth):
    # Exact integer boundaries, a fraction of the local segment, no pixel rescaling.
    lo, hi = rows
    start, stop = span
    left = start + ((10 * pct - halfwidth) * (stop - start) + 999) // 1000
    right = start + ((10 * pct + halfwidth) * (stop - start)) // 1000
    y = np.where(mask[lo:hi, left:right + 1])[0]
    return float(np.median(y) + lo) if len(y) else None


def _probes(c, fig, notebook):
    yield PROBE_HEADER
    s, t = c["fig12"], c["tnn"]
    for v, (threshold, radius) in enumerate(c["green_threshold_and_halfwidth_per_mille"]):
        a = _green(fig, s, threshold)
        b = _green(notebook, t, threshold)
        for p, edges in enumerate(s["segments_x"]):
            for pct in range(5, 100, 5):
                ref = [_anchor(b, t["segments_x"][p], rows, pct, radius) for rows in t["rows"]]
                for j in range(3):
                    y = _anchor(a, edges[j:j + 2], s["rows"][p], pct, radius)
                    if y is not None and None not in ref:
                        yield [v, p, j, pct, y, *ref]


def _isolated(mask, x, lo, hi):
    local = mask[lo:hi, x - 1:x + 2]
    if not local.any(axis=0).all() or np.ptp(np.where(local)[0]) > 5:
        return None
    y = lo + np.where(local[:, 1])[0]
    return y if np.ptp(y) <= 4 else None


def _pairs(c, fig, red):
    yield PAIR_HEADER
    s, e = c["fig12"], c["fig13"]
    r, g, b = fig
    green = _green(fig, s, 12)
    blue = _include((b - g >= 10) & (b - r >= 20), s)
    for p, (start, cut1, cut2, end) in enumerate(s["segments_x"]):
        lo, hi = s["rows"][p]
        _, _, bottom, top = e["rectangles"][p]
        sx, tx = s["ticks_x_0_60000"][p]
        rx, ex = e["ticks_x_0_60000"][p]
        for x in range(start + 4, end - 3):
            if min(abs(x - cut1), abs(x - cut2)) <= 3:
                continue
            u, v = (_isolated(m, x, lo, hi) for m in (green, blue))
            if u is None or v is None or max(u.min() - v.max(), v.min() - u.max()) < 2:
                continue
            xr = round(rx + (x - sx) * (ex - rx) / (tx - sx))
            y = np.where(red[bottom:top, xr - 2:xr + 3])[0] + bottom
            if len(y):
                yield [p, x, np.median(u), np.median(v), xr, y.min(), y.max()]


def _csv(rows):
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\n").writerows(rows)
    return buffer.getvalue().encode("ascii")


def _check_width(c, fig5):
    r, g, b = _rgb(fig5, c["rgb8_sha256"]["5"])[:, 48:248, 266:454]
    red = np.where((r - g > 90) & (r - b > 80))[1] + 266
    blue = np.unique(np.where((b - r > 48) & (g - r > 20))[1]) + 266
    groups = np.split(blue, np.where(np.diff(blue) > 1)[0] + 1)
    if ([red.min(), red.max()] != c["fig5"]["red_x"]
            or [[g.min(), g.max()] for g in groups] != c["fig5"]["blue_x"]):
        raise ValueError("hidden-width coordinates differ")


def extract(c, fig5, fig12, fig13, notebook):
    hashes = c["rgb8_sha256"]
    if sha256(notebook).hexdigest() != c["notebook_sha256"]:
        raise ValueError("notebook SHA-256 mismatch")
    _check_width(c, fig5)
    i, j = c["notebook_plot_cell_output"]
    image = json.loads(notebook)["cells"][i]["outputs"][j]["data"]["image/png"]
    tnn = _rgb(base64.b64decode("".join(image)), hashes["notebook"])
    fig = _rgb(fig12, hashes["12"])
    r, g, b = _rgb(fig13, hashes["13"])
    limits = c["fig13"]
    masks, peaks = [], []
    for threshold in limits["red_thresholds"]:
        mask = _include((r - g > threshold) & (r - b > threshold), limits)
        masks.append(mask)
        peaks.append([int(np.where(mask[y0:y1, x0:x1])[0].min() + y0)
                      for x0, x1, y0, y1 in limits["rectangles"]])
    if peaks != limits["top_y_by_threshold"]:
        raise ValueError(f"red peak coordinates differ: {peaks}")
    return {"anchors.csv": _csv(_probes(c, fig, tnn)), "pairs.csv": _csv(_pairs(c, fig, masks[1]))}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("figure5", "figure12", "figure13", "notebook"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    cfg = json.loads((HERE / "input.json").read_bytes())
    for name, data in extract(cfg, *(file.read_bytes() for file in vars(args).values())).items():
        if data != (HERE / name).read_bytes() or sha256(data).hexdigest() != (
            cfg["extraction_sha256"][name]
        ):
            raise ValueError(f"{name} differs from source")
        print(name, data.count(b"\n") - 1, sha256(data).hexdigest())
