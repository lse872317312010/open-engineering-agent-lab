"""Optional pixel audit against exact rendered copies. Replay uses input.json only."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import find_objects, label


def _masks(path, spec):
    if hashlib.sha256(path.read_bytes()).hexdigest() != spec["sha256"]:
        raise ValueError(f"different rendering of {path}")
    with Image.open(path) as image:
        if list(image.size) != spec["size_px"]:
            raise ValueError("incorrect axes for this rendering")
        r, g, b = np.asarray(image.convert("RGB"), dtype=int).transpose(2, 0, 1)
    return (
        np.maximum.reduce((r, g, b)) < 115,
        b - np.maximum(g, r) > 60,
        r - np.maximum(g, b) > 60,
        g - np.maximum(r, b) > 60,
    )


def _centers(mask, green):
    if green:
        # Upper arc away from the green arrow and caption.
        mask[:170] = mask[365:] = False
        mask[:, :300] = mask[:, 900:] = False
    else:
        # Exclude labels. Later size test excludes the blue arrow.
        mask[:228] = mask[560:] = False
        mask[:, :715] = mask[:, 962:] = False
        mask[370:, :802] = False
    centers = []
    for y, x in find_objects(label(mask, np.ones((3, 3)))[0]):
        width, height = x.stop - x.start, y.stop - y.start
        if (green and 8 <= width <= 16) or (not green and 5 <= width <= 12 and 7 <= height <= 15):
            centers.append([(x.start + x.stop - 1) / 2, (y.start + y.stop - 1) / 2])
    return centers


def _torques(masks, spec):
    left, right, bottom, top = spec["frame_px"]
    # Remove boxed legends using measured corners in input.json.
    x0, x1, y0, y1 = spec["legend_px"]
    for mask in masks:
        mask[y0:y1, x0:x1] = False
    pixels = []
    for lo, hi in zip(range(10), range(1, 11), strict=True):
        mid = left + (right - left) * (lo + hi) / 20
        columns = [
            x for x in range(left + 3, right - 2) if lo <= (x - left) * 10 / (right - left) < hi
        ]
        for x in sorted(columns, key=lambda x: abs(x - mid)):
            rows = [np.flatnonzero(mask[top + 3 : bottom - 2, x]) + top + 3 for mask in masks]
            if all(len(r) and np.ptp(r) <= 4 for r in rows):
                pixels.append([x, *(float(np.median(r)) for r in rows)])
                break
    return pixels


def read(directory, specs):
    observations = {}
    for panel, spec in specs.items():
        masks = _masks(directory / f"f{panel[:2]}.png", spec)
        if panel == "14":
            observations[panel] = [_centers(mask, i == 3) for i, mask in enumerate(masks)]
        else:
            observations[panel] = _torques(masks[:3], spec)
    return observations


if __name__ == "__main__":
    data = json.loads(Path(__file__).with_name("input.json").read_text(encoding="utf8"))
    if read(Path(sys.argv[1]), data["figures"]) != data["pixels"]:
        raise ValueError("published coordinates differ")
    print("Matched all four rendered figures.")
