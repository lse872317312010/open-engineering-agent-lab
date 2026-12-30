"""Kircanski Fig11 measured stiffness to distinct Fig12 held display: scoped audit."""

import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import kircanski_law_features, load

SHA = "8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6"
# Source 120dpi original Fig11 manual visible measured cross centers, not dashed fit.
MARKS = (
    (208, 504),
    (276, 486),
    (335, 478),
    (402, 450),
    (477, 372),
    (545, 321),
    (682, 211),
    (763, 129),
)
# Fig12 held columns, manually selected source-ink y windows. Avoid vertical grid.
WINDOWS = (
    (277, 460, 505),
    (334, 405, 458),
    (412, 348, 408),
    (566, 245, 305),
    (644, 195, 255),
    (702, 150, 205),
)


def read_source(pdf):
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        prefix = Path(d) / "page"
        subprocess.run(
            ["pdftoppm", "-f", "14", "-l", "15", "-r", "120", "-png", str(pdf), str(prefix)],
            check=True,
            capture_output=True,
        )
        a, b = [np.asarray(Image.open(f"{prefix}-{i}.png").convert("L")) < 140 for i in (14, 15)]
    if a.shape != (1290, 960) or b.shape != a.shape:
        raise ValueError("source raster dimensions differ")
    # Fig11 sloped axes (0,18)=(208,543), (8,18)=(791,539), (0,36)=(205,120).
    A = np.column_stack(
        ((np.array([791.0, 539]) - [208, 543]) / 8, (np.array([205.0, 120]) - [208, 543]) / 18)
    )
    rows = []
    for x, y in MARKS:
        if a[y - 5 : y + 6, x - 5 : x + 6].sum() < 6:
            raise ValueError("measured mark not visible")
        T, k = np.linalg.solve(A, np.array([x - 208.0, y - 543.0]))
        # First cross adjacent axis: use zero nominal abscissa (explicit conditional anchor).
        if not rows:
            T = 0.0
        rows.append(
            dict(
                torque_Nm=float(T),
                stiffness_Nm_deg=float(k + 18),
                torque_graphical_halfwidth_Nm=0.08,
                stiffness_graphical_halfwidth_Nm_deg=0.35,
            )
        )
    # Fig12 affine using lower-left (−15,−5) and lower-right (15,−5), upper-left (−15,5).
    B = np.column_stack(
        ((np.array([783.0, 541]) - [201, 540]) / 30, (np.array([201.0, 117]) - [201, 540]) / 10)
    )
    held = []
    for x, low_y, high_y in WINDOWS:
        ys = [
            y
            for y in range(low_y, high_y)
            if b[y, x - 2 : x + 3].sum() >= 3 and b[y, 215:775].sum() < 90
        ]
        if len(ys) < 2:
            raise ValueError("held source trace missing")
        # Entire local visible envelope, not separately identified branches. 4px pad.
        angle, _ = np.linalg.solve(B, [x - 201.0, 329 - 540.0])
        values = [
            np.linalg.solve(B, [x - 201.0, y - 540.0])[1] - 5 for y in (min(ys) - 4, max(ys) + 4)
        ]
        held.append(
            dict(rotor_angle_deg=float(angle - 15), source_torque_box_Nm=sorted(map(float, values)))
        )
    return rows, held


def audit(pdf):
    if hashlib.sha256(Path(pdf).read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong original PDF")
    from scipy.integrate import quad
    from scipy.optimize import brentq

    rows, held = read_source(pdf)
    T = np.array([a["torque_Nm"] for a in rows])
    K = np.array([a["stiffness_Nm_deg"] for a in rows])
    if np.any(np.diff(T) <= 0) or np.any(np.diff(K) <= 0) or np.any(K <= 0.35):
        raise ValueError("source interpolation invalid")

    # Conditional *tangent* reinterpretation of measured finite amplitude stiffness.
    # Analytic piecewise reciprocal affine integral in Nm and N m/degree -> degrees.
    def angle(t, knots=T, stiffness=K):
        value = 0.0
        for lo, hi, k0, k1 in zip(
            knots[:-1], knots[1:], stiffness[:-1], stiffness[1:], strict=True
        ):
            width = min(t, hi) - lo
            if width <= 0:
                break
            slope = (k1 - k0) / (hi - lo)
            value += width / k0 if abs(slope) < 1e-12 else math.log1p(slope * width / k0) / slope
        return value

    def independent(t):
        return quad(
            lambda torque: 1 / np.interp(torque, T, K),
            0,
            t,
            points=[x for x in T if 0 < x < t],
            epsabs=1e-12,
        )[0]

    law = load("kircanski_literal", "kircanski")
    ref = 0.0
    compiler = 0.0
    for a in held:
        rotor = a["rotor_angle_deg"]
        qdeg = rotor / 50
        qrad = math.radians(qdeg)
        t = math.copysign(brentq(lambda torque, q=qdeg: angle(torque) - abs(q), 0, T[-1]), qdeg)
        ref = max(ref, abs(independent(abs(t)) - abs(qdeg)))
        # Monotone piecewise-linear graphic envelope: all interior abscissas shifted
        # jointly to earliest/latest feasible positions; all stiffness ordinates shifted.
        # Initial nominal anchor fixed at 0. Held angle uses ±4 pixel local horizontal pad.
        extrema = []
        for direction in (-1, 1):
            knots = T.copy()
            knots[1:] -= direction * 0.08
            stiffness = K + direction * 0.35
            q_abs = (abs(rotor) + direction * (4 * 30 / 582)) / 50
            extrema.append(
                brentq(
                    lambda torque, x=knots, y=stiffness, q=q_abs: angle(torque, x, y) - q,
                    0,
                    knots[-1],
                )
            )
        elastic_box = sorted(math.copysign(v, qdeg) for v in extrema)
        proxy_box = [elastic_box[0] - 0.4, elastic_box[1] + 0.4]
        candidates = []
        literal = []
        for s in (-1, 1):
            got = law.step(kircanski_law_features(qrad, s * 0.1), {})["outputs"]["torque"]
            expected = (
                qrad * (6.61 * qrad * qrad + 5.27 - 7.8 * math.exp(-25 * qrad * qrad)) + 0.4 * s
            )
            compiler = max(compiler, abs(got - expected))
            candidates.append(t + 0.4 * s)
            literal.append(got)
        lo, hi = a["source_torque_box_Nm"]
        a.update(
            tangent_proxy_elastic_Nm=t,
            tangent_proxy_directional_Nm=candidates,
            tangent_proxy_graphical_envelope_Nm=proxy_box,
            tangent_proxy_graphical_overlap=proxy_box[0] <= hi and proxy_box[1] >= lo,
            literal_compiled_SI_Nm=literal,
            tangent_proxy_both_inside=all(lo <= v <= hi for v in candidates),
            tangent_proxy_envelope_overlap=min(candidates) <= hi and max(candidates) >= lo,
            literal_envelope_overlap=min(literal) <= hi and max(literal) >= lo,
        )
    return dict(
        doi="10.1177/027836499701600207",
        source_sha256=SHA,
        source="Fig11 measured stiffness and Fig12 held hysteresis display; Eq11-13, sec5.3",
        stiffness_rows=rows,
        held_rows=held,
        compiled_literal_checks=2 * len(held),
        max_compiler_torque_error_Nm=compiler,
        max_independent_inverse_error_deg=ref,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    args.output.write_text(
        json.dumps(audit(args.pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
