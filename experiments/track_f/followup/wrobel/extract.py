"""Optional re-extraction. Requires Pillow and the exact Fig. 4 rendering in input.json."""

import argparse
import json
from pathlib import Path

import numpy as np

from experiments.track_f.audit import bound_inputs, sha

HERE = Path(__file__).resolve().parent


def component(mask):
    """Largest 8-connected component. Do not fill gaps or use the equations to select points."""
    todo = set(zip(*np.where(mask), strict=True))
    best = set()
    while todo:
        stack = [todo.pop()]
        seen = set(stack)
        while stack:
            y, x = stack.pop()
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    pos = (y+i, x+j)
                    if pos in todo:
                        seen.add(pos)
                        stack.append(pos)
                        todo.remove(pos)
        if len(seen) > len(best):
            best = seen
    return best


def extract(path, chart, paper):
    from PIL import Image

    source = paper["test1"]["fig4_reading"]
    if sha(path) != source["rendered_sha256"]:
        raise ValueError("Fig. 4 rendered checksum")
    with Image.open(path) as im:
        if list(im.size) != source["rendered_size_px"]:
            raise ValueError("Fig. 4 geometry")
        pixels = np.array(im.convert("RGB"), dtype=int)
    mask = np.minimum(pixels[:, :, 0], pixels[:, :, 2])-pixels[:, :, 1] > chart["threshold"]
    counts, rows, ends = [], [], []
    for x0 in chart["left_px"]:
        traces = []
        for y0 in chart["top_px"]:
            y = y0-chart["crop_pad_px"]
            pts = component(mask[y:y0+chart["height_px"]+chart["crop_pad_px"]+1,
                                 x0:x0+chart["width_px"]+1])
            by_col = [[] for _ in range(chart["width_px"]+1)]
            for row, col in pts:
                by_col[col].append(int(y+row))
            if y0 == chart["top_px"][-1]:
                ends.append([[min(v), max(v)] for v in (by_col[0], by_col[-1])])
            cols = by_col[1:-1]
            if not all(cols):
                raise ValueError("interior column without magenta ink")
            counts.append(len(pts))
            traces.append([[min(v), max(v)] for v in cols])
        rows.append([[z for pair in c for z in pair] for c in zip(*traces, strict=True)])
    return {"rendered_sha256": sha(path), "pixel_count_test_major": counts,
            "drive_endpoints_px": ends, "tests": rows}


def encode(data):
    """One row per interior pixel column for review."""
    keys = ("rendered_sha256", "pixel_count_test_major", "drive_endpoints_px")
    header = ",\n".join('  "' + k + '": ' + json.dumps(data[k]) for k in keys)
    body = ",\n".join("    [\n"+",\n".join("      "+json.dumps(r) for r in test)+"\n    ]"
                       for test in data["tests"])
    return "{\n"+header+',\n  "tests": [\n'+body+"\n  ]\n}\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    _, _, original = bound_inputs("wrobel")
    config = json.loads((HERE/"input.json").read_text())["chart"]
    if encode(extract(args.image, config, original)) != (HERE/"fig4.json").read_text():
        raise ValueError("the extracted ranges do not match")
    print("Verified all 2880 Fig. 4 interior column ranges.")
