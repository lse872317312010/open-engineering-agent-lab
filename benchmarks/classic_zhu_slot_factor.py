"""Zhu/Howe classic4.4 Fig3/5 slot/pole factor and held graphical peaks."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

SHA = "0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db"
DOI = "10.1109/60.900501"
ROOT = Path(__file__).resolve().parents[1]
CORE_PINS = (
    (
        "examples/paper/classic_zhu_cogging.json",
        "b06852b87bd18c15289e61cba9da94a4dd0ac5c88faefc8ed7e630f8ff3e73b9",
    ),
    (
        "examples/paper/classic_zhu_cogging.md",
        "1da5c009588e416d9cec227f2f4685107b070a7febff4f56b771f503731180cf",
    ),
    (
        "src/oeal/algorithm_model.py",
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    ),
    (
        "benchmarks/classic_paper_components.py",
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa",
    ),
)


def verify_core(root=ROOT):
    root = Path(root).absolute()
    for name, digest in CORE_PINS:
        p = root / name
        if p.resolve() != p or not p.is_file():
            raise ValueError(f"unlinked reviewed core required: {name}")
        if hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            raise ValueError(f"reviewed core differs: {name}")


# Visible marker centers manually fixed on exact 120dpi raster, excluding
# Fig3 first and last pair on axis borders; Fig5 3..15 interior markers.
FIG3 = (
    ("nonoverlap", 2, 639, 313),
    ("nonoverlap", 3, 705, 295),
    ("nonoverlap", 4, 770, 275),
    ("nonoverlap", 5, 836, 256),
    ("overlap", 2, 639, 277),
    ("overlap", 3, 705, 240),
    ("overlap", 4, 770, 202),
    ("overlap", 5, 836, 165),
)
FIG5 = (
    (3, 157, 278),
    (4, 180, 188),
    (5, 204, 277),
    (6, 227, 185),
    (7, 251, 277),
    (8, 274, 185),
    (9, 297, 276),
    (10, 320, 183),
    (11, 344, 275),
    (12, 367, 183),
    (13, 390, 275),
    (14, 414, 183),
    (15, 438, 275),
)


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 314784:
        raise ValueError("wrong Zhu/Howe PDF")
    if hashlib.sha256(p.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong Zhu/Howe PDF")


def factor(q, poles):
    n = math.lcm(q, poles)
    return n, q * poles // n


def row(im, x, y, q, poles, group, top, bottom, magnitude):
    ink = sum(im.getpixel((a, b)) < 150 for a in range(x - 4, x + 5) for b in range(y - 4, y + 5))
    if ink < 3:
        raise ValueError("reviewed source marker invisible")
    n, c = factor(q, poles)
    box = [magnitude * (bottom - y - d) / (bottom - top) for d in (4, -4)]
    return dict(
        group=group,
        slots=q,
        poles=poles,
        Nc=n,
        CT=c,
        peak=(box[0] + box[1]) / 2,
        peak_box=box,
        ink=ink,
    )


def source(pdf):
    guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        out = str(Path(td) / "fig")
        subprocess.run(
            ["pdftoppm", "-f", "3", "-l", "4", "-r", "120", "-png", str(pdf), out],
            check=True,
            capture_output=True,
        )
        a = Image.open(out + "-3.png").convert("L")
        b = Image.open(out + "-4.png").convert("L")
        r = [
            row(a, x, y, k * (3 if g == "nonoverlap" else 6), 2 * k, g, 113, 349, 8)
            for g, k, x, y in FIG3
        ]
        s = [row(b, x, y, q, 2, "brushed", 140, 370, 1.5) for q, x, y in FIG5]
        return r, s


def table_factors():
    # Source Table I and II printed values: independently transcribed counts only.
    rows = []
    for multiple in range(1, 7):
        for base_q, ct in ((3, multiple), (6, 2 * multiple)):
            rows.append((base_q * multiple, 2 * multiple, 6 * multiple, ct))
    for q in range(3, 16):
        rows.append((q, 2, 2 * q if q % 2 else q, 1 if q % 2 else 2))
    for q, poles, nc, ct in rows:
        if factor(q, poles) != (nc, ct) or ct != math.gcd(q, poles):
            raise ValueError("source Table I/II factor mismatch")
    return len(rows)


def report(pdf):
    verify_core()
    # Load only after checking the reviewed local component/implementation files.
    from benchmarks.classic_paper_components import load

    r, s = source(pdf)
    compiler = load("zhu_cogging")
    max_error = 0.0
    ticks = 0
    for rows in (r, s):
        train = rows[0]
        coeff = train["peak"] / train["CT"]
        lo, hi = [v / train["CT"] for v in train["peak_box"]]
        for i, a in enumerate(rows):
            a["train"] = i == 0
            a["predicted_peak"] = coeff * a["CT"]
            a["propagated_peak_box"] = [lo * a["CT"], hi * a["CT"]]
            a["center_inside"] = a["peak_box"][0] <= a["predicted_peak"] <= a["peak_box"][1]
            a["box_overlap"] = max(a["peak_box"][0], lo * a["CT"]) <= min(
                a["peak_box"][1], hi * a["CT"]
            )
            # Incorrect use of LCM directly as amplitude scale.
            wrong = train["peak"] / train["Nc"] * a["Nc"]
            a["wrong_lcm_peak"] = wrong
            a["wrong_lcm_center_inside"] = a["peak_box"][0] <= wrong <= a["peak_box"][1]
            for k in range(100):
                theta = math.tau * k / (100 * a["Nc"])
                sinus = math.sin(a["Nc"] * theta)
                pred = compiler.step(
                    dict(k1=a["predicted_peak"] / 0.02, k2=0.0, k3=0.0, s1=sinus, s2=0.0, s3=0.0),
                    {},
                )["outputs"]["torque_norm"]
                max_error = max(max_error, abs(pred - a["predicted_peak"] * sinus))
                ticks += 1
    return dict(
        doi=DOI,
        source_sha256=SHA,
        source_fig3=r,
        source_fig5=s,
        compiler_ticks=ticks,
        source_table_factor_checks=table_factors(),
        compiler_max_difference=max_error,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def publish(pdf, output):
    output = Path(output).absolute()
    if output.resolve() != output or output.exists() or output.is_symlink():
        raise FileExistsError("fresh unlinked output required")
    if not output.parent.is_dir():
        raise ValueError("output directory must exist")
    data = json.dumps(report(pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    # Stage on the destination filesystem and link exclusively after complete
    # write. A concurrent destination or alias is rejected, never replaced.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=output.parent,
            prefix=".zhu-slot-",
            delete=False,
        ) as f:
            temporary = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.link(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    publish(a.pdf, a.output)


if __name__ == "__main__":
    main()
