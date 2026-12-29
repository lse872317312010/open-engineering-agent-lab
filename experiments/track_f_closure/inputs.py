"""Offline source checks. Never execute a notebook or redistribute source observations."""

import hashlib
import json
from pathlib import Path

import numpy as np

from benchmarks import f_tnn_real_data as real
from experiments.track_f.thermal import check_sources

PARENT = Path(__file__).resolve().parents[1] / "track_f"
EXCERPT = json.loads((PARENT / "thermal/input.json").read_bytes())["feature_excerpt"]
SAMPLE = json.loads((PARENT / "sheng/input.json").read_bytes())["rounded_author_excerpt"]
DISPLAY_SHA = "94429c9d91981e125c16335b7f8b5aa6f545a4b725d212613c90ddf867266c62"
NOTICE = (
    "Electric Motor Temperature, W. Kirchgässner, O. Wallscheid and J. Böcker, 2021. "
    "https://doi.org/10.34740/KAGGLE/DSV/2161054. Derived checks, transformed from "
    "the indicated source, CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/."
)


def anchors(data):
    """Compare recorded temperature precision on both ends. Never return source rows."""
    cols = [real.HEADER.index(k) for k in ("profile_id", *real.NAMES, *real.BOUNDARY)]
    selected = np.vstack((data[:10, cols], data[-10:, cols]))
    rows = []
    for i, x in zip(EXCERPT["indices"], selected, strict=True):
        fmt = ".6f" if i < 10 else ".6e"
        rows.append([i, *(float(format(v, fmt)) for v in x)])
    actual = check_sources.rows_digest(rows)
    return {"projected_sha256": actual, "matches_display": actual == DISPLAY_SHA}


def excerpt(path):
    """Author's printed first and last ten rows, including torque. Keep two disjoint blocks."""
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXCERPT["source_sha256"]:
        raise ValueError("author notebook SHA-256 mismatch")
    display = "".join(json.loads(raw)["cells"][2]["outputs"][0]["data"]["text/plain"])
    if hashlib.sha256(display.encode()).hexdigest() != EXCERPT["cell_2_plain_text_sha256"]:
        raise ValueError("author notebook display digest")
    rows = check_sources.parse_display(display, real.HEADER)
    if [r[0] for r in rows] != EXCERPT["indices"]:
        raise ValueError("author notebook row IDs")
    for ref, names in ((EXCERPT, check_sources.RAW), (SAMPLE, SAMPLE["columns"][1:])):
        sel = [real.HEADER.index(k) + 1 for k in names]
        view = [[r[0], *(r[j] for j in sel)] for r in rows if r[0] in ref["indices"]]
        if check_sources.rows_digest(view) != ref["rows_sha256_float_json"]:
            raise ValueError("rounded source record digest")
    x = np.array(rows)[:, 1:]
    if (x.shape != (20, 13) or not np.isfinite(x).all()
            or not np.array_equal(x[:, -1], np.repeat([17, 71], 10))):
        raise ValueError("author notebook excerpt")
    if not anchors(x)["matches_display"]:
        raise ValueError("temperature anchor mismatch")
    return x


def load(*, notebook=None, dataset=None):
    """Explicit mutually exclusive inputs. Never degrade a failed check to fixture-only."""
    if notebook is not None and dataset is not None:
        raise ValueError("choose a single observation source")
    if dataset is not None:
        data = real.read_source(dataset)
        return data, {
            "mode": "csv", "sha256": real.DATA_SHA256, "rows": 1_330_816,
            "temperature_anchors": anchors(data),
            "doi": real.DATA_DOI, "notice": NOTICE, "full_csv_verified": True,
        }
    if notebook is not None:
        data = excerpt(notebook)
        return data, {
            "mode": "display", "sha256": EXCERPT["source_sha256"], "rows": 20,
            "temperature_anchors": anchors(data),
            "doi": real.DATA_DOI, "source": EXCERPT["source"], "notice": NOTICE,
            "full_csv_verified": False, "printed_only": True, "block_ids": [17, 71],
            "original_row_ranges_inclusive": [[0, 9], [1330806, 1330815]],
        }
    return None, {"mode": "none", "rows": 0, "full_csv_verified": False}
