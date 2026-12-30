"""He Fig6 source simulation voltage levels and identifiable compensation coefficient."""
# ruff: noqa: E501

import argparse
import hashlib
import itertools
import math
from pathlib import Path
from types import SimpleNamespace

DOI = "10.3390/s26031072"
PDF_SHA = "f0116f04b08066bb0f9ff0f844ec847cb3f33cb7b68a8c79c46ee2d2f843591e"
PDF_BYTES = 3526564
IMAGE_SHA = "b0531b742acb6d3c4897d428dd8f787e7759f67ad1b6a14cc4909d6a9ab42058"
RGB_SHA = "97dd5905dc993fe1994796f92ab30de60dd44953d6eecdf6e038a21fa86786c2"
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/reproduce_hu_fscd.py": "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "benchmarks/he_table4_excitation.py": "4a5a83c3bfe2245b9b4ff9bf90d547eb33027257fc225d5677a1ca9102d5584a",
    "benchmarks/he_source_sweep.py": "be05b3225b17e0b2b90cf88d0d8168ae8707a9600492b1c56376329ca4003c34",
    "benchmarks/he_zoh_binding.py": "a911c551fe9660881d342d1ccdbcab28b5d887a49d85d2467bbd30aa0c5b3727",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "benchmarks/li_acsmdo_mismatch_completion.py": "5e66c867a9eb381ba11fd81b9ba73db95ae281b4c27bce547457aae869f098db",
}
SECTORS = tuple(s for s in itertools.product((-1, 1), repeat=3) if abs(sum(s)) != 3)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check(pdf):
    p = Path(pdf).absolute()
    if (
        p.resolve() != p
        or not p.is_file()
        or p.stat().st_size != PDF_BYTES
        or sha(p.read_bytes()) != PDF_SHA
    ):
        raise ValueError("exact local He VOR required")
    for name, h in PINS.items():
        q = ROOT / name
        if q.resolve() != q or sha(q.read_bytes()) != h:
            raise ValueError("reviewed He core differs")
    from benchmarks.he_source_sweep import extract

    text = extract(p)
    if not all(v in text[8] for v in ("1 × 10−7", "1 × 10−4", "Figure 6")):
        raise ValueError("He source Fig6 timing transcription differs")
    return p


def intervals_from_image(pdf):
    p = check(pdf)
    import fitz
    import numpy as np

    with fitz.open(str(p)) as doc:
        if len(doc) != 23 or 47 not in [x[0] for x in doc[9].get_images()]:
            raise ValueError("exact Fig6 page/image differs")
        image = doc.extract_image(47)["image"]
        pix = fitz.Pixmap(doc, 47)
        if (
            sha(image) != IMAGE_SHA
            or (pix.width, pix.height, pix.n) != (869, 720, 3)
            or sha(pix.samples) != RGB_SHA
        ):
            raise ValueError("exact Fig6 RGB differs")
        a = np.frombuffer(pix.samples, np.uint8).reshape(720, 869, 3).astype(int)
    r, g, b = a.transpose(2, 0, 1)
    masks = {
        "fine_1e-7": (r > 130) & (b > 130) & (g < 100),
        "coarse_1e-4": (r < 55) & (g < 55) & (b < 55),
    }
    rows = []
    for kind, mask in masks.items():
        crop = mask.copy()
        crop[:44] = False
        crop[308:] = False
        crop[:, :88] = False
        crop[:, 849:] = False
        crop[:52, 530:] = False
        ys = np.flatnonzero(crop.sum(axis=1) > 45)
        groups = np.split(ys, np.flatnonzero(np.diff(ys) > 1) + 1)
        if len(groups) != 4 or any(len(q) != 3 for q in groups):
            raise ValueError("source phase voltage four-level ink differs")
        for guard in (2.0, 4.0):
            for group, ratio in zip(groups, (4 / 3, 2 / 3, 2 / 3, 4 / 3), strict=True):
                center = (float(group[0]) + float(group[-1])) / 2
                # Tick calibration 0 @167 and +10 @47; expand independent axis and ink endpoints.
                samples = [
                    10 * (z - y) / (z - top)
                    for z in (167 - guard, 167 + guard)
                    for top in (47 - guard, 47 + guard)
                    for y in (group[0] - guard, group[-1] + guard)
                ]
                lo, hi = min(samples), max(samples)
                if lo * hi <= 0:
                    raise ValueError("unexpected sign-ambiguous plateau")
                mag = sorted((abs(lo) / ratio, abs(hi) / ratio))
                rows.append(
                    dict(
                        trace=kind,
                        guard_pixels=guard,
                        ink_range_px=list(map(int, (group[0], group[-1]))),
                        center_v=10 * (167 - center) / 120,
                        voltage_interval_v=[lo, hi],
                        K_magnitude_interval_v=mag,
                    )
                )
    overlaps = []
    for guard in (2.0, 4.0):
        group = [row["K_magnitude_interval_v"] for row in rows if row["guard_pixels"] == guard]
        lo, hi = max(q[0] for q in group), min(q[1] for q in group)
        if lo > hi:
            raise ValueError("Fig6 level ratios incompatible with one K")
        overlaps.append(dict(guard_pixels=guard, K_magnitude_overlap_v=[lo, hi]))
    # Bottom coarse d-axis line visible step boundaries. Confirm horizontal segment
    # support by dark-ink test; absolute clock origin unspecified and not same as upper panel.
    dark = masks["coarse_1e-4"]
    xs = (117, 183, 250, 317, 384, 450, 517, 584, 650, 717, 784)
    ys = (484, 536, 586, 426, 476, 527, 578, 625, 467, 518)
    intervals = []
    for left, right, y in zip(xs[:-1], xs[1:], ys, strict=True):
        interior = dark[y - 2 : y + 3, left + 3 : right - 3].any(axis=0)
        if interior.mean() < 0.84:
            raise ValueError("source lower staircase support differs")
        # 0.01 s/grid, bottom grid spacing ~33.4 px; allow ±2 px per endpoint/grid.
        intervals.append(
            [(right - left - 4) * 0.01 / (33.4 + 4), (right - left + 4) * 0.01 / (33.4 - 4)]
        )
    return dict(
        rows=rows,
        overlaps=overlaps,
        coarse_d_axis_visible_step_intervals_s=intervals,
        lower_grid_px=33.4,
        upper_grid_px=76.8,
        source_simulation_steps_s=[1e-7, 1e-4],
        display_only=True,
        source_pwm_period_figure_known=False,
    )


def coefficient(vdc, T, a, b, D):
    if (
        not all(math.isfinite(v) for v in (vdc, T, a, b, D))
        or min(vdc, T, a, b, D) <= 0
        or max(a, b) >= T / 2
    ):
        raise ValueError("conditional compensation parameter domain")
    return vdc * (b - a) / (2 * T) - D / 2


def projected(sign, vdc, T, a, b, D, half):
    if sign not in SECTORS or half not in (0, 1):
        raise ValueError("strict nonzero balanced sign sector and half required")
    coefficient(vdc, T, a, b, D)
    g = [(-a if s > 0 else -b) if half == 0 else (b if s > 0 else a) for s in sign]
    return [
        vdc / (3 * T) * (3 * x - sum(g)) - D / 6 * (3 * s - sum(sign))
        for x, s in zip(g, sign, strict=True)
    ]


def native_families(K):
    import numpy as np

    from benchmarks.he_table4_excitation import prediction
    from benchmarks.he_zoh_binding import MOTOR
    from benchmarks.reproduce_hu_fscd import advance_electrical
    from oeal.transforms import clarke

    # Only K is inferred in magnitude. Select K<0 under explicitly conditional
    # timing and forward-drop convention. All Vdc,T,delay split,drop split unknown.
    if not 0 < K < 20:
        raise ValueError("positive finite bounded K magnitude required")
    T, h = 250e-6, 100e-6
    variants = []
    for vdc, b, D in ((300.0, 0.5e-6, 2.0), (540.0, 1e-6, 4.0), (600.0, 1.5e-6, 6.0)):
        a = b + (2 * K - D) * T / vdc
        if not a > b > 0:
            raise ValueError("incompatible conditional delay family")
        variants.append(dict(vdc=vdc, T=T, a=a, b=b, D=D))
    rows = []
    design = []
    for rpm, sign, half in itertools.product((500, 2000), SECTORS, (0, 1)):
        w = 4 * rpm * math.tau / 60
        # A conditional balanced current state safely away from zero; not author waveform.
        current = [2 * s if sum(sign) == s else 4 * s for s in sign]
        i = complex(*clarke(*current)[:2])
        c0 = np.array(sign) - sum(sign) / 3
        analytic = -K * c0
        expected = complex(analytic[0], (analytic[1] - analytic[2]) / math.sqrt(3))
        native = []
        for v in variants:
            volt = projected(sign, **v, half=half)
            if max(abs(np.asarray(volt) - analytic)) > 1e-11:
                raise ValueError("independent neutral-projection parity")
            stat = complex(*clarke(*volt)[:2])
            out = advance_electrical(
                SimpleNamespace(w=w, h=h),
                MOTOR,
                np.array([i.real, i.imag]),
                0.0,
                stat.real,
                stat.imag,
                16,
            )
            ref = prediction(i, expected, w, h)
            native.append(
                dict(
                    phase_voltage_v=volt,
                    endpoint_dq_a=list(map(float, out)),
                    native_error_a=abs(complex(*out) - ref),
                )
            )
        # Deliberate mixed-aperture sign error, flips one majority phase;
        # no claim of actual source crossing or hardware sample time.
        q = list(sign)
        j = next(k for k, s in enumerate(sign) if s == sum(sign))
        q[j] *= -1
        wrong = tuple(q)
        wrong_v = projected(wrong, **variants[0], half=half)
        wrong_stat = complex(*clarke(*wrong_v)[:2])
        bad = advance_electrical(
            SimpleNamespace(w=w, h=h),
            MOTOR,
            np.array([i.real, i.imag]),
            0.0,
            wrong_stat.real,
            wrong_stat.imag,
            16,
        )
        ref_bad = prediction(i, wrong_stat, w, h)
        if abs(complex(*bad) - ref_bad) > 1e-8 or max(n["native_error_a"] for n in native) > 1e-8:
            raise ValueError("native fixed-speed reference differs")
        rows.append(
            dict(
                rpm=rpm,
                sign=list(sign),
                half=half,
                native_max_family_delta_a=max(
                    abs(complex(*x["endpoint_dq_a"]) - complex(*native[0]["endpoint_dq_a"]))
                    for x in native
                ),
                native_max_reference_error_a=max(n["native_error_a"] for n in native),
                wrong_aperture_voltage_delta_v=abs(wrong_stat - expected),
                wrong_aperture_current_delta_a=abs(
                    complex(*bad) - complex(*native[0]["endpoint_dq_a"])
                ),
                wrong_native_reference_error_a=abs(complex(*bad) - ref_bad),
            )
        )
        design.extend([[-0.5 * x, -0.5 * x] for x in c0])
    singular = np.linalg.svd(np.asarray(design), compute_uv=False)
    return dict(
        conditional_signed_K_v=-K,
        conditional_H_s=h,
        conditional_T_s=T,
        parameter_families=variants,
        rows=rows,
        native_family_holds=3 * len(rows),
        negative_holds=len(rows),
        normalized_two_composite_parameter_singular_values=list(map(float, singular)),
        rank=int(sum(singular > singular[0] * 1e-8)),
        source_actual_inverter_parameters_known=False,
    )


def run(pdf):
    fig = intervals_from_image(pdf)
    K = sum(fig["overlaps"][0]["K_magnitude_overlap_v"]) / 2
    return dict(
        schema="oeal.he-fig6-compensation/1",
        doi=DOI,
        source_sha256=PDF_SHA,
        image_sha256=IMAGE_SHA,
        rgb_sha256=RGB_SHA,
        core_sha256=PINS,
        code_sha256=sha(Path(__file__).read_bytes()),
        source_fig6=fig,
        conditional_native=native_families(K),
        full_acceptance=False,
        independent_hardware=False,
    )


def main():
    from benchmarks.li_acsmdo_mismatch_completion import publish

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    publish(a, lambda: run(a.pdf))


if __name__ == "__main__":
    main()
