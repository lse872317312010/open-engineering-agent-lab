"""Optional offline verification of author notebook outputs and Fig. 10 pixels.

Hash all files and interpret only PNG, JSON and literal data. No notebook is run.
"""

import ast
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np


def figure(path):
    from PIL import Image

    with Image.open(path) as im:
        if im.size != (1000, 537) or im.mode != "RGBA":
            raise ValueError("wrong Fig. 10 raster")
        r, g, b, _ = np.asarray(im, dtype=np.int32).transpose(2, 0, 1)

    def strips(signal, centers, radius):
        return [[x - radius, signal[x - radius : x + radius + 1].tolist()] for x in centers]

    # Zero-based coordinates. Integration stops above both dashed envelopes.
    windows = [(136, 147), (164, 176), (175, 187), (187, 197), (197, 209), (214, 226)]
    columns = []
    for lo, hi in windows:
        diff = (g - b)[26:330, lo:hi]
        columns.append(
            [lo, np.maximum(diff, 0).sum(0).tolist(), np.maximum(-diff, 0).sum(0).tolist()]
        )
    # Exclude the red symbol in the legend, and retain the red ring in the plot.
    y, x = np.nonzero((r > g + 90) & (r > b + 80))
    keep = (x > 610) & (y > 306)
    return {
        "x_tick_ink": strips(255 - r[452], [249, 609, 967], 3),
        "y_tick_ink": strips(255 - r[:, 84], [400, 305, 210, 115, 20], 4),
        "columns_green_blue": columns,
        "red_count_sumx_sumy": [int(keep.sum()), int(x[keep].sum()), int(y[keep].sum())],
    }


def saved_outputs(directory):
    def cells(filename):
        return json.loads((directory / filename).read_bytes())["cells"]

    def text(cell):
        return "".join(
            "".join(o.get("text", o.get("data", {}).get("text/plain", []))) for o in cell["outputs"]
        )

    counts = []
    names = dict(
        zip(
            ("pm", "stator_yoke", "stator_tooth", "stator_winding", "ambient", "coolant"),
            ("PM", "SY", "ST", "SW", "A", "C"),
            strict=True,
        )
    )
    masks = []
    for filename in ("ThermalNeuralNetworks.ipynb", "ThermalNeuralNetworks_tf2.ipynb"):
        demo = cells(filename)
        if "5 input features" not in text(demo[5]) or "'drop_g': None" not in "".join(
            demo[7]["source"]
        ):
            raise ValueError("unexpected historical demo settings")
        tree = ast.parse("".join(demo[7]["source"]))
        assignment = next(
            v
            for v in tree.body
            if isinstance(v, ast.Assign) and getattr(v.targets[0], "id", None) == "drop_g_tags"
        )
        masks.append([names[a] + "-" + names[b] for a, b in ast.literal_eval(assignment.value)])
        counts.append([int(n) for n in re.findall(r"Trainable params: (\d+)", text(demo[11]))])
    props = cells("7.1-diss_tnn_therm_props.ipynb")
    if "best_expid = 85223" not in "".join(props[3]["source"]) or (
        "therm_props_per_model_l[7]" not in "".join(props[8]["source"])
    ):
        raise ValueError("unexpected model or seed")
    return {
        "demo_trainable_counts": counts,
        "optional_drop_masks": masks,
        "order": ast.literal_eval(text(props[2])),
        "medians": ast.literal_eval(text(props[10]))["cond"],
        "figure10": figure(directory / "pareto.png"),
    }


def verify(directory):
    cfg = json.loads(Path(__file__).with_name("input.json").read_bytes())
    digests = {}
    for name, spec in cfg["sources"].items():
        digest = hashlib.sha256((directory / name).read_bytes()).hexdigest()
        if digest != spec["sha256"]:
            raise ValueError(f"SHA-256 mismatch in {name}")
        digests[name] = digest
    if saved_outputs(directory) != cfg["observations"]:
        raise ValueError("saved notebook output or figure measurements differ")
    return {"doi": cfg["doi"], "sha256": digests, "observations_equal": True}


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), indent=2))
