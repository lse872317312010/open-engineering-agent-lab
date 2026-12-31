"""Tadese Indy7 Fig4–5 source-scoped friction-temperature differential gate."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
import secrets
import stat
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import frontier_indy7_friction_audit as prior
from benchmarks.qu_source_feedforward import _same_parent, output_directory
from benchmarks.track_e.joint import ideal_joint
from oeal.algorithm_model import compile_model
from oeal.multiphysics import joint_rhs, rk4

ROOT = Path(__file__).resolve().parents[1]
TEMPS = (23, 27, 34, 38, 42, 48, 51)
SPEEDS = (-2.0, -1.0, -0.5, 0.5, 1.0, 2.0)
# Fig4: fit path, first marker, T30/T50 ticks, low/high y ticks, low/high value.
AXES4 = [
    (31, 24, 7, 9, 15, 18, 20.0, 80.0),
    (64, 57, 42, 44, 50, 52, 0.0, 2.0),
    (99, 92, 75, 77, 83, 86, 0.6, 1.2),
]
# Fig5: positive/negative colored model-fit paths, separately identified by legend hue.
CURVES5 = [
    (88, 138, 836),
    (204, 270, 838),
    (336, 402, 840),
    (468, 534, 842),
    (584, 634, 844),
    (684, 734, 846),
    (784, 834, 848),
]
PINS = {
    "benchmarks/frontier_indy7_friction_audit.py": (
        "258e4bab60c6fdb51cf4f1201a05d456e22d66a9b84c0d50d0d55d4f1e0f6984"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "benchmarks/frontier_qu_double_position.py": (
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917"
    ),
    "benchmarks/track_e/joint.py": (
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
    "src/oeal/multiphysics.py": (
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
    ),
    "src/oeal/studies.py": ("c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414"),
    "src/oeal/models/__init__.py": (
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d"
    ),
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
}
TEXT = (
    "Tadese Eq14: fvisc(T,v)=sigma2(T)*(1-exp(-abs(sigma3(T)*v)**sigma4(T))). "
    "Eq15 coefficients affine in Celsius; torque in Nm, speed rad/s; dimensional "
    "interpretation sigma2 Nm, sigma3 s/rad, sigma4 dimensionless. Eq19 is magnitude; "
    "compare literal even continuation and conditional signed odd extension."
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def validate(pdf):
    prior.extract(pdf)
    for name, digest in PINS.items():
        path = ROOT / name
        if path.resolve() != path or not path.is_file() or sha(path.read_bytes()) != digest:
            raise ValueError("Indy7 pin differs: " + name)


def line_y(path, x):
    points = []
    for item in path["items"]:
        tag, a, b = item
        if tag != "l":
            raise ValueError("nonlinear vector path segment")
        if min(a.x, b.x) <= x <= max(a.x, b.x) and a.x != b.x:
            points.append(a.y + (x - a.x) * (b.y - a.y) / (b.x - a.x))
    if not points or max(points) - min(points) > 1e-3:
        raise ValueError("ambiguous source vector section")
    return math.fsum(points) / len(points)


def raster_interval(img, x, y0, y1, color, convert):
    # 300dpi independent Poppler raster: sample narrow x strip and exact hue tolerance.
    scale = 300 / 72
    xs = max(0, math.ceil((x - 0.5) * scale - 0.5))
    xe = min(img.shape[1], math.floor((x + 0.5) * scale - 0.5) + 1)
    ys = max(0, math.ceil(y0 * scale - 0.5))
    ye = min(img.shape[0], math.floor(y1 * scale - 0.5) + 1)
    a = img[ys:ye, xs:xe, :].astype(float)
    color = np.array(color) * 255
    distance = np.max(abs(a - color), axis=2)
    hit = distance <= 2
    broad_y, _ = np.nonzero(distance <= 15)
    # The wider hue mask can find separated curves/antialiasing; do not bind them.
    broad_unique = np.unique(broad_y)
    ambiguous = bool(len(broad_unique) > 1 and max(np.diff(broad_unique)) > 3)
    yy, _ = np.nonzero(hit)
    if not len(yy):
        return dict(strict=None, wider_mask_disjoint=ambiguous)
    unique = np.unique(yy)
    if len(unique) > 1 and max(np.diff(unique)) > 3:
        return dict(strict=None, wider_mask_disjoint=True)
    v = convert((yy + ys + 0.5) / scale)
    return dict(strict=[float(min(v)), float(max(v))], wider_mask_disjoint=ambiguous)


def source_geometry(pdf):
    import fitz
    from PIL import Image

    with fitz.open(str(pdf)) as d, tempfile.TemporaryDirectory() as tmp:
        p4, p5 = d[7], d[8]
        a, b = p4.get_drawings(), p5.get_drawings()
        if len(a) != 105 or len(b) != 855:
            raise ValueError("Indy7 vector drawing identity differs")
        prefix = str(Path(tmp) / "p")
        subprocess.run(
            ["pdftoppm", "-f", "8", "-l", "9", "-r", "300", "-png", str(pdf), prefix],
            check=True,
            capture_output=True,
            timeout=30,
        )
        r4 = np.array(Image.open(prefix + "-08.png").convert("RGB"))
        r5 = np.array(Image.open(prefix + "-09.png").convert("RGB"))
        fit4 = []
        mark4 = []
        boxes4 = []
        geom4 = []
        for curve, first, tx30, tx50, tylo, tyhi, lo, hi in AXES4:
            p = a[curve]
            if p["type"] != "s" or p["color"] != (0.0, 0.0, 1.0) or len(p["items"]) != 887:
                raise ValueError("Fig4 fit path differs")
            x30, x50 = a[tx30]["rect"].x0, a[tx50]["rect"].x0
            y0, y1 = a[tylo]["rect"].y0, a[tyhi]["rect"].y0
            sy = (hi - lo) / (y1 - y0)

            def conv(y, lo=lo, y0=y0, sy=sy):
                return lo + (y - y0) * sy

            ys = []
            markers = []
            raster = []
            marker_ts = []
            for k, t in enumerate(TEMPS):
                x = x30 + (t - 30) * (x50 - x30) / 20
                v = conv(line_y(p, x))
                marker = a[first + k]
                if (
                    marker["type"] != "f"
                    or marker["fill"] != (1.0, 0.0, 0.0)
                    or len(marker["items"]) != 8
                ):
                    raise ValueError("Fig4 marker differs")
                rect = marker["rect"]
                tm = 30 + ((rect.x0 + rect.x1) / 2 - x30) * 20 / (x50 - x30)
                if abs(tm - t) > 0.01:
                    raise ValueError("Fig4 marker temperature differs")
                marker_ts.append(tm)
                markers.append(conv((rect.y0 + rect.y1) / 2))
                ys.append(v)
                raster.append(
                    raster_interval(r4, x, p["rect"].y0 - 1, p["rect"].y1 + 1, p["color"], conv)
                )
            fit4.append(ys)
            mark4.append(markers)
            boxes4.append([0.5 * abs(sy), 1.0 * abs(sy)])
            geom4.append(dict(raster_ranges=raster, marker_temperatures_C=marker_ts))
        x0, x1 = b[8]["rect"].x0, b[9]["rect"].x0
        y0, y1 = b[13]["rect"].y0, b[14]["rect"].y0
        sy = 50 / (y1 - y0)

        def conv5(y):
            return (y - y0) * sy

        source5 = []
        ras5 = []
        labels = {
            span["text"].strip(): span["bbox"]
            for block in p5.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
            if span["text"].strip().startswith("T=")
        }
        for t, (pos, neg, legend) in zip(TEMPS, CURVES5, strict=True):
            r = b[legend]["rect"]
            tx0, ty0, _, ty1 = labels[f"T={t}"]
            if not (0 < tx0 - r.x1 < 4 and ty0 < r.y0 < ty1):
                raise ValueError("Fig5 legend label position differs")
            row = []
            raster = []
            color = b[legend]["color"]
            if b[pos]["color"] != color or b[neg]["color"] != color:
                raise ValueError("Fig5 model/legend binding differs")
            if len(b[pos]["items"]) not in (48, 64) or len(b[neg]["items"]) != len(b[pos]["items"]):
                raise ValueError("Fig5 colored model path differs")
            for v in SPEEDS:
                x = x0 + v * (x1 - x0)
                row.append(conv5(line_y(b[pos if v > 0 else neg], x)))
                raster.append(raster_interval(r5, x, 141.2, 265.92, color, conv5))
            source5.append(row)
            ras5.append(raster)
        return dict(
            fit4=fit4,
            mark4=mark4,
            axis4_uncertainty=boxes4,
            geom4=geom4,
            source5=source5,
            raster5=ras5,
            axis5_uncertainty=[0.5 * abs(sy), abs(sy)],
        )


def magnitude(a, v):
    if len(a) != 3 or any(not math.isfinite(x) or x <= 0 for x in a) or not math.isfinite(v):
        raise ValueError("positive coefficient and finite velocity domain")
    return a[0] * (-math.expm1(-(abs(a[1] * v) ** a[2])))


def coefficient(t, endpoints):
    if not math.isfinite(t) or not TEMPS[0] <= t <= TEMPS[-1]:
        raise ValueError("temperature outside source interval")
    w = (t - TEMPS[0]) / (TEMPS[-1] - TEMPS[0])
    return [(1 - w) * row[0] + w * row[1] for row in endpoints]


def compile_visc():
    h = sha(TEXT.encode())
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=h)
    source = dict(
        schema="oeal.paper-source/1",
        citation=prior.DOI,
        source_kind="transcription",
        source_sha256=h,
        extractor="utf8",
        pages=[dict(page=1, text=TEXT, sha256=h)],
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="indy7-viscous-held-magnitude",
            period_s=prior.DT,
            source_sha256=h,
            assumptions=[
                "Normalized Celsius affine coefficient interpolation; external nonlinear factor.",
                "Torque A*V*s equals Nm in SI; conditional sign supplied as input.",
            ],
            inputs={"lo": "A*V*s", "hi": "A*V*s", "w": "1", "factor": "1", "sign": "1"},
            parameters={},
            states={},
            equations=[
                dict(name="sigma2", expr="lo+(hi-lo)*w", unit="A*V*s", anchor=anchor),
                dict(name="tau", expr="sigma2*factor*sign", unit="A*V*s", anchor=anchor),
            ],
            outputs={"tau": "tau"},
            updates={},
        ),
        source,
    )


def conservative_magnitude(a, b, v):
    """Positive independent coefficient interval; rectangle extrema of base/exponent."""
    if any(x <= 0 or not math.isfinite(x) for x in (*a, *b)) or any(
        x > y for x, y in zip(a, b, strict=True)
    ):
        raise ValueError("positive coefficient interval required")
    powers = [abs(s * v) ** q for s in (a[1], b[1]) for q in (a[2], b[2])]
    return [a[0] * (-math.expm1(-min(powers))), b[0] * (-math.expm1(-max(powers)))]


def differential(g):
    fit = np.array(g["fit4"])
    mark = np.array(g["mark4"])
    source = np.array(g["source5"])
    endpoint = fit[:, [0, -1]]
    rows = []
    marker_rows = []
    for k, t in enumerate(TEMPS):
        a = coefficient(t, endpoint)
        marker_rows.append(
            dict(
                T_C=t,
                line_minus_marker_by_coefficient=list(fit[:, k] - mark[:, k]),
                line_endpoint_prediction=a,
                source_fit_centers=list(fit[:, k]),
                marker_centers=list(mark[:, k]),
                affine_minus_line_by_coefficient=list(np.array(a) - fit[:, k]),
            )
        )
        if k == 0:
            continue
        for j, v in enumerate(SPEEDS):
            source_delta = float(source[k, j] - source[0, j])
            odd = math.copysign(1.0, v)
            literal = magnitude(a, v) - magnitude(endpoint[:, 0], v)
            marker = odd * (magnitude(mark[:, k], v) - magnitude(mark[:, 0], v))
            bounds = []
            for width, tol5 in zip(
                np.array(g["axis4_uncertainty"]).T, g["axis5_uncertainty"], strict=True
            ):
                candidates = []
                for sign in itertools.product((-1, 1), repeat=6):
                    e = endpoint + np.array(sign).reshape(3, 2) * width[:, None]
                    candidates.append(
                        odd * (magnitude(coefficient(t, e), v) - magnitude(e[:, 0], v))
                    )
                corner_box = [min(candidates), max(candidates)]
                hot = conservative_magnitude(np.array(a) - width, np.array(a) + width, v)
                cold = conservative_magnitude(endpoint[:, 0] - width, endpoint[:, 0] + width, v)
                diff = [hot[0] - cold[1], hot[1] - cold[0]]
                modelbox = diff if odd > 0 else [-diff[1], -diff[0]]
                # Independent raster sensitivity (model-colored stroke only): preserve absence.
                cold = g["raster5"][0][j]["strict"]
                hot = g["raster5"][k][j]["strict"]
                sourcebox = [source_delta - 2 * tol5, source_delta + 2 * tol5]
                if cold is not None and hot is not None:
                    sourcebox = [
                        min(sourcebox[0], hot[0] - cold[1]),
                        max(sourcebox[1], hot[1] - cold[0]),
                    ]
                bounds.append(
                    dict(
                        model_conservative=modelbox,
                        shared_endpoint_sampled_corners=corner_box,
                        source=sourcebox,
                        overlaps=bool(
                            max(modelbox[0], sourcebox[0]) <= min(modelbox[1], sourcebox[1])
                        ),
                    )
                )
            rows.append(
                dict(
                    T_C=t,
                    v_rad_s=v,
                    source_delta_Nm=source_delta,
                    literal_delta_Nm=literal,
                    odd_delta_Nm=odd * literal,
                    marker_odd_delta_Nm=marker,
                    uncertainty_boxes=bounds,
                    source_model_fit_residual_g_Nm=float(odd * source[k, j] - magnitude(a, v)),
                )
            )
    return rows, marker_rows


def native(geometry):
    # Hold prescribed speed in existing compiled bristle; project resulting torque
    # to a separately integrated normalized mechanical port, never feed it back as measured speed.
    _, bristle, _ = prior.models()
    visc = compile_visc()
    endpoint = np.array(geometry["fit4"])[:, [0, -1]]
    motor, joint = ideal_joint(1.0, 1.0, 1.0)
    dt = prior.DT
    n = 50
    g = 10.0
    results = {}
    max_t = 0.0
    max_z = 0.0
    max_plant = 0.0
    negative = dict(literal=0, odd=0)
    for mode in ("literal", "odd"):
        for t in TEMPS:
            a = coefficient(t, endpoint)
            for v in SPEEDS:
                sign = 1.0 if mode == "literal" else math.copysign(1.0, v)
                factor = -math.expm1(-(abs(a[1] * v) ** a[2]))
                f = visc.step(
                    dict(
                        lo=float(endpoint[0, 0]),
                        hi=float(endpoint[0, 1]),
                        w=(t - 23) / 28,
                        factor=factor,
                        sign=sign,
                    )
                )["outputs"]["tau"]
                expected = sign * magnitude(a, v)
                max_t = max(max_t, abs(f - expected))
                negative[mode] += int((math.copysign(g, v) + f) * v < 0)
                s0, s1 = prior.SIGMA0[0], prior.SIGMA1[0]
                rate = s0 * abs(v) / g
                decay = math.exp(-rate * dt)
                eqz = math.copysign(g / s0, v)
                z = 0.0
                x = np.array([0.0, v, 0.0, v])
                for k in range(n):
                    got = bristle.step(
                        dict(
                            s0=float(s0),
                            s1=float(s1),
                            v=v,
                            rate=rate,
                            z=z,
                            eqz=eqz,
                            decay=decay,
                            fvisc=f,
                        )
                    )["outputs"]
                    time = k * dt
                    refz = eqz * (-math.expm1(-rate * time))
                    rt = s0 * refz + s1 * v * math.exp(-rate * time) + f
                    max_t = max(max_t, abs(got["torque"] - rt))
                    z = got["znext"]
                    max_z = max(max_z, abs(z - eqz * (-math.expm1(-rate * (k + 1) * dt))))
                    tau = got["torque"]
                    x = rk4(lambda _, x, tau=tau: joint_rhs(x, motor, joint, 0.0, tau), 0.0, x, dt)
                results[(mode, t, v)] = (x, f)
    for (mode, _t, v), (x, f) in results.items():
        ref, fc = results[(mode, 23, v)]
        delta = f - fc
        time = n * dt
        freq = math.sqrt(2)
        vm = -delta * (time / 2 - math.sin(freq * time) / (2 * freq))
        vl = -delta * (time / 2 + math.sin(freq * time) / (2 * freq))
        max_plant = max(max_plant, abs((x[1] - ref[1]) - vm), abs((x[3] - ref[3]) - vl))
    return dict(
        cases=len(results),
        native_bristle_ticks=len(results) * n,
        native_rk4_steps=len(results) * n,
        independent_torque_max_Nm=max_t,
        independent_z_max_rad=max_z,
        independent_temperature_delta_speed_max_rad_s=max_plant,
        negative_steady_power_cases=negative,
        plant_scope="Jm=Jl=1 kgm2,K=1 Nm/rad, "
        "torque port; prescribed bristle velocity not plant feedback; synthetic g=10 Nm shared; "
        "temperature differential exact linear response at same initial state. Not Indy7 inertia.",
    )


def summary(g, comparisons):
    f4 = [
        (v, m)
        for z, r in zip(g["fit4"], g["geom4"], strict=True)
        for v, m in zip(z, r["raster_ranges"], strict=True)
    ]
    f5 = [
        (v, m)
        for z, r in zip(g["source5"], g["raster5"], strict=True)
        for v, m in zip(z, r, strict=True)
    ]

    def stats(rows):
        return dict(
            count=len(rows),
            strict_found=sum(m["strict"] is not None for _, m in rows),
            centers_inside_strict=sum(
                m["strict"][0] <= v <= m["strict"][1] for v, m in rows if m["strict"] is not None
            ),
            wider_mask_disjoint=sum(m["wider_mask_disjoint"] for _, m in rows),
        )

    endpoint = np.array(g["fit4"])[:, [0, -1]]
    gs = [
        math.copysign(1.0, v) * g["source5"][i][j] - magnitude(coefficient(t, endpoint), v)
        for i, t in enumerate(TEMPS)
        for j, v in enumerate(SPEEDS)
    ]
    return dict(
        raster4=stats(f4),
        raster5=stats(f5),
        coefficient_units=["Nm", "s/rad", "dimensionless"],
        source_fit_odd_symmetry_max_Nm=max(
            abs(row[i] + row[-i - 1]) for row in g["source5"] for i in range(3)
        ),
        differential_cases=len(comparisons),
        differential_rmse_Nm={
            k: math.sqrt(
                math.fsum((r[k + "_delta_Nm"] - r["source_delta_Nm"]) ** 2 for r in comparisons)
                / len(comparisons)
            )
            for k in ("literal", "odd", "marker_odd")
        },
        overlap_count=[
            sum(r["uncertainty_boxes"][k]["overlaps"] for r in comparisons) for k in (0, 1)
        ],
        conditional_residual_g_negative=int(sum(v < 0 for v in gs)),
        conditional_residual_g_range_Nm=[min(gs), max(gs)],
    )


def report(pdf):
    import fitz
    from PIL import __version__ as pillow_version

    validate(pdf)
    geometry = source_geometry(pdf)
    comparisons, coeffs = differential(geometry)
    poppler = subprocess.run(["pdftoppm", "-v"], capture_output=True, check=True, timeout=5)
    return dict(
        doi=prior.DOI,
        source_sha256=prior.PDF_SHA,
        source_size_bytes=2136116,
        runner_sha256=sha(Path(__file__).read_bytes()),
        dependencies=PINS,
        runtime=dict(
            numpy=np.__version__,
            pymupdf=fitz.__version__,
            pillow=pillow_version,
            pdftoppm=poppler.stderr.decode().splitlines()[0],
        ),
        coefficients=coeffs,
        source_display_sensitivity=geometry,
        differential=comparisons,
        summary=summary(geometry, comparisons),
        native=native(geometry),
        scope="Fig4 line endpoints 23/51C, held marker/interior fit centers; Fig5 seven "
        "temperature model-fit colored paths, not black measured markers. Eq19 common temperature-"
        "independent Stribeck g cancels for same signed-speed difference. "
        "No Fc/Fs/vs identified. "
        "Vector point center and 300dpi RGB ±2 strict strip (±15 ambiguity flagged); "
        "+/-0.5 or 1pt deterministic y "
        "envelopes; conservative independent-coefficient bounds and "
        "shared endpoint sampled corners. "
        "No statistical tolerance or raw curve/measurement. "
        "Literal even vs signed conditional odd; no claim about author's implementation.",
        execution_trust_scope="Trusted interpreter and pinned clean checkout; "
        "no concurrent mutation.",
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def publish(pdf, out, *, verify_only=False):
    source = Path(pdf).absolute()
    if source.resolve() != source or not source.is_file():
        raise ValueError("canonical Indy7 source required")
    with output_directory(out) as (p, fd):
        if p.is_relative_to(source.parent):
            raise ValueError("output outside source-local directory required")
        try:
            existing = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if verify_only:
            if (
                existing is None
                or not stat.S_ISREG(existing.st_mode)
                or existing.st_size > 1024 * 1024
            ):
                raise ValueError("verify-only requires bounded regular result")
        elif existing is not None:
            raise FileExistsError("output exists")
        raw = (
            json.dumps(report(source), sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode()
        _same_parent(p, fd)
        if verify_only:
            f = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                st = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(st.st_mode)
                    or st.st_size != len(raw)
                    or (st.st_ino, st.st_dev) != (existing.st_ino, existing.st_dev)
                    or stream.read(len(raw) + 1) != raw
                ):
                    raise ValueError("replay differs")
            _same_parent(p, fd)
            return
        tmp = ".indy7-stage-" + secrets.token_hex(16)
        fd2 = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(fd2, "wb") as stream:
                if stream.write(raw) != len(raw):
                    raise OSError("short write")
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.pdf, a.output, verify_only=a.verify_only)


if __name__ == "__main__":
    main()
