"""Jansen/Lorenz Fig8 locked-rotor loading and impedance phase ambiguity."""

import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import jansen_hfi_features, load

ROOT = Path(__file__).resolve().parents[1]
PDF_SHA = "a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34"
PDF_BYTES = 806131
DOI = "10.1109/28.370269"
CORE = {
    "benchmarks/classic_paper_components.py": (
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa"
    ),
    "examples/paper/classic_jansen.json": (
        "31bf6d56117250ce69c6e6bfba6bc7693b28adc761ec0c3b26d96ea8b165938f"
    ),
    "examples/paper/classic_jansen.md": (
        "d6550154093a13cfbeba3f9eef653448b1795189937ecd6907f9d21ad4b92a95"
    ),
}
# Crop 130:950,140:1400, exact page6 3px/point; source markers at
# 60/140/240/320 electrical degrees. Only selected extrema neighborhood,
# not all original rotor positions. Filled versus hollow squares inspected.
MARKS = {
    "mod1_light": ((243, 244), (301, 132), (373, 245), (430, 132)),
    "mod1_heavy": ((243, 254), (301, 248), (373, 255), (430, 248)),
    "mod2_light": ((553, 134), (611, 110), (683, 135), (741, 109)),
    "mod2_heavy": ((553, 126), (611, 105), (683, 125), (741, 102)),
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load_raster(path):
    import fitz

    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Jansen source PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA or not raw.startswith(b"%PDF-"):
        raise ValueError("Jansen original PDF identity differs")
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 8:
            raise ValueError("source edition differs")
        pix = doc[5].get_pixmap(matrix=fitz.Matrix(3, 3), colorspace=fitz.csGRAY)
        raster = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    if raster.shape != (2381, 1841):
        raise ValueError("source raster differs")
    return raster[140:1400, 130:950].copy()


def mean_box(a, b):
    return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]


def impedance_ratio_box(low, high):
    if min(*low, *high) <= 0 or low[0] > low[1] or high[0] > high[1]:
        raise ValueError("nonphysical or reversed impedance interval")
    # Preserve zero lower bound when display uncertainty cannot resolve modulation.
    return [
        max(0.0, (high[0] - low[1]) / (high[0] + low[1])),
        max(0.0, (high[1] - low[0]) / (high[1] + low[0])),
    ]


def complex_ratio(low, high, phase_low, phase_high):
    if not all(math.isfinite(v) for v in (low, high, phase_low, phase_high)) or not 0 < low <= high:
        raise ValueError("invalid axis magnitudes")
    if not 0 <= phase_low < math.pi / 2 or not 0 <= phase_high < math.pi / 2:
        raise ValueError("requires passive inductive phasor witnesses")
    zl = cmath.rect(low, phase_low)
    zh = cmath.rect(high, phase_high)
    # Independently transform diagonal complex admittance to circular basis.
    ratio = (1 / zl - 1 / zh) / (1 / zl + 1 / zh)
    alternate = (zh - zl) / (zh + zl)
    if abs(ratio - alternate) > 1e-12:
        raise ValueError("tensor ratio identity differs")
    return dict(
        ratio_magnitude=abs(ratio),
        ratio_phase_deg=math.degrees(cmath.phase(ratio)),
        impedance_magnitudes_ohm=[abs(zl), abs(zh)],
        resistance_ohm=[zl.real, zh.real],
        reactance_ohm=[zl.imag, zh.imag],
    )


def evaluate_case(low, high, model):
    zlow = sum(low) / 2
    zhigh = sum(high) / 2
    if zhigh < zlow:
        raise ValueError("reviewed angular extrema reversed")
    scalar = (zhigh - zlow) / (zhigh + zlow)
    # Normalized 500Hz ideal fixture retains only the scalar axis magnitude ratio.
    # Actual source is 60Hz and cannot enter this guarded HFI adapter.
    norm_l, norm_h = zlow / (math.tau * 500), zhigh / (math.tau * 500)
    out = model.step(jansen_hfi_features(1.0, norm_l, norm_h, 500.0, 0.0, 0.0, 0.0, 0.0, 0), {})[
        "outputs"
    ]
    ideal = out["i1"] / out["i0"]
    same = complex_ratio(zlow, zhigh, math.radians(45), math.radians(45))
    different = complex_ratio(zlow, zhigh, math.radians(30), math.radians(60))
    if max(abs(ideal - scalar), abs(same["ratio_magnitude"] - scalar)) > 1e-12:
        raise ValueError("normalized-model ratio differs")
    return dict(
        scalar_center_ratio=scalar,
        ideal_normalization_ratio=ideal,
        normalized_carrier_hz=500,
        actual_source_frequency_hz=60,
        same_phase_witness=same,
        different_phase_witness=different,
    )


def build(path):
    pic = load_raster(path)
    for name, d in CORE.items():
        if sha((ROOT / name).read_bytes()) != d:
            raise ValueError("reviewed generated model differs")
    model = load("jansen")
    cases = {}
    for k, marks in MARKS.items():
        ymax = 6.0 if k.startswith("mod1") else 2.0
        # Both panels have y≈97 at top; lower axes differ by 1 px.
        bot = 324.0 if k.startswith("mod1") else 325.0
        top = 97.0
        bands = []
        for x, y in marks:
            if np.count_nonzero(pic[y - 5 : y + 6, x - 5 : x + 6] < 100) < 8:
                raise ValueError("reviewed source marker lacks visible ink")
            # ±5 px includes marker size/selection/calibration; not measurement CI.
            bands.append([(bot - y - 5) * ymax / (bot - top), (bot - y + 5) * ymax / (bot - top)])
        low = mean_box(bands[0], bands[2])
        high = mean_box(bands[1], bands[3])
        cases[k] = dict(
            current_rms_a=1 if k.endswith("light") else 14,
            source_frequency_hz=60,
            low_angles_electrical_deg=[60, 240],
            high_angles_electrical_deg=[140, 320],
            low_angle_pair_ohm=low,
            high_angle_pair_ohm=high,
            angular_modulation_index=impedance_ratio_box(low, high),
            **evaluate_case(low, high, model),
        )
    contrasts = {}
    for m in ("mod1", "mod2"):
        light = cases[f"{m}_light"]["angular_modulation_index"]
        heavy = cases[f"{m}_heavy"]["angular_modulation_index"]
        contrasts[m] = dict(
            light=light,
            heavy=heavy,
            heavy_over_light_interval=[heavy[0] / light[1], heavy[1] / light[0]]
            if light[0] > 0
            else None,
            intervals_overlap=max(light[0], heavy[0]) <= min(light[1], heavy[1]),
        )
    return dict(
        schema="oeal.classic-jansen-fig8-loading/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        component_hashes=CORE,
        cases=cases,
        contrasts=contrasts,
        scope=(
            "measured locked rotor 60Hz source image selected angle pairs; "
            "normalized lossless 500Hz ratio and hypothetical passive phases only"
        ),
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    data = json.dumps(build(a.source_pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    with a.out.open("x", encoding="utf8") as f:
        f.write(data)


if __name__ == "__main__":
    main()
