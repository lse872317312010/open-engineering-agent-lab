"""Exact Wang Fig14/15 source-conditioned 2DOF biased-design native current-loop replay."""

import argparse
import cmath
import hashlib
import io
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import wang_rst_binding as w
from oeal.foc import average_svpwm

DOI = w.DOI
PDF_SHA = "97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d"
PDF_BYTES = 1354191
ROOT = Path(__file__).resolve().parents[1]
H = w.H
W = math.tau * 200
BUS = 360.0  # Existing conditional benchmark, not an author DC-bus value.
TICKS = 1000
STEPS = (100, 350, 600, 850)  # Fig14/15 graphical time scale, not raw event timestamps.
CORE = {
    "benchmarks/wang_rst_binding.py": (
        "84d2804ff4cc1c7cebc2f4bae1685ec1139af1cb327a3cfacd5776c849a95d01"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "examples/paper/wang_rst_binding.md": (
        "299724e044c8a89aa08adbde5737d8d903d652f5026b043bcd12242287f0a33a"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
}
COLS = (
    "k",
    "t_s",
    "ref_q_a",
    "id_a",
    "iq_a",
    "ia_a",
    "raw_d_v",
    "raw_q_v",
    "ff_d_v",
    "ff_q_v",
    "loaded_alpha_v",
    "loaded_beta_v",
    "staged_alpha_v",
    "staged_beta_v",
    "next_id_a",
    "next_iq_a",
    "analytic_id_a",
    "analytic_iq_a",
    "local_error_a",
    "full_flow_error_a",
    "ir_error_v",
    "clip",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def verify_source(pdf):
    if pdf.is_symlink() or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("Wang source PDF identity/size differs")
    if sha(pdf.read_bytes()) != PDF_SHA:
        raise ValueError("Wang source PDF SHA differs")
    for f, h in CORE.items():
        if sha((ROOT / f).read_bytes()) != h:
            raise ValueError("Wang native core pin differs")


def figure_apertures(pdf):
    """Source display ink, not raw experiment signals or timing."""
    from PIL import Image

    verify_source(pdf)
    raw = subprocess.run(
        ["pdftoppm", "-f", "11", "-l", "11", "-r", "300", "-png", "-singlefile", str(pdf)],
        capture_output=True,
        check=True,
    ).stdout
    im = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB")).astype(np.int16)
    if im.shape != (3509, 2481, 3):
        raise ValueError("unexpected Fig14/15 source rendering size")
    # Chart x left, 10ms division px, q and phase ink y-bands;
    # q 12A marker and phase 24A marker height, read from source arrows.
    descriptors = {
        "14b": (384, 65.0, (1144, 1273), (1287, 1448), 92, 134),
        "14c": (387, 64.7, (1680, 1806), (1813, 1953), 92, 119),
        "15a": (1387, 64.4, (1330, 1455), (1457, 1610), 91, 129),
        "15b": (1382, 64.2, (1850, 1977), (1990, 2129), 91, 114),
    }
    result = {}
    wide = {}
    for name, (left, div, qy, cy, qs, cs) in descriptors.items():
        versions = {3: [], 5: []}
        for threshold in (20, 30, 45):
            for shift in (-2, 0, 2):

                def band(window, ys, blue, left=left, div=div, shift=shift, threshold=threshold):
                    xa = int(left + div * window[0] / 10) + shift
                    xb = int(left + div * window[1] / 10) + shift
                    a = im[ys[0] : ys[1], xa:xb]
                    if blue:
                        mask = (a[:, :, 2] - a[:, :, 0] > threshold) & (
                            a[:, :, 2] - a[:, :, 1] > 10
                        )
                    else:
                        mask = (a[:, :, 1] - a[:, :, 0] > threshold) & (
                            a[:, :, 2] - a[:, :, 0] > threshold
                        )
                    yy, xx = np.nonzero(mask)
                    if len(set(xx)) < 0.85 * (xb - xa):
                        raise ValueError("unreadable source ink")
                    return yy + ys[0]

                zero = float(np.median(band((2, 7), qy, True)))
                first = float(np.median(band((15, 25), qy, True)))
                late = float(np.median(band((25, 32), qy, True)))
                second = float(np.median(band((40, 55), qy, True)))
                a = band((15, 30), cy, False)
                b = band((40, 55), cy, False)

                # Median ink center q change / whole cyan extent, perturbed
                # independently for both endpoints and scale marker.
                for pad in (3, 5):

                    def qv(y, zero=zero, qs=qs, pad=pad):
                        return [
                            (zero - y - 2 * pad) * 12 / (qs + pad),
                            (zero - y + 2 * pad) * 12 / (qs - pad),
                        ]

                    def av(v, cs=cs, pad=pad):
                        return [
                            max(0.0, float(v.max() - v.min()) - 2 * pad) * 24 / (cs + pad),
                            (float(v.max() - v.min()) + 2 * pad) * 24 / (cs - pad),
                        ]

                    versions[pad].append([qv(first), qv(late), qv(second), av(a), av(b)])
        for pad, store in ((3, result), (5, wide)):
            store[name] = {
                label: [min(v[j][0] for v in versions[pad]), max(v[j][1] for v in versions[pad])]
                for j, label in enumerate(
                    (
                        "q_first_delta_a",
                        "q_late_delta_a",
                        "q_12_delta_a",
                        "phase_first_pp_a",
                        "phase_12_pp_a",
                    )
                )
            }
            store[name]["variants"] = len(versions[pad])
    return {
        "source_render_sha256": sha(raw),
        "source_render_px": [2481, 3509],
        "display_only": True,
        "panels": result,
        "wide_panels": wide,
    }


def flow(r, inductance):
    a = cmath.exp(complex(-r / inductance, -W) * H)
    b = -math.expm1(-r / inductance * H) / r * cmath.exp(-2j * W * H)
    c = -1j * W * w.PSI * (1 - a) / (r + 1j * W * inductance)
    return a, b, c


def coeff(design, biased):
    if design not in (1, 2) or type(biased) is not bool:
        raise ValueError("unknown RST design")
    a, b, c = flow(w.RS * (0.7 if biased else 1), w.L * (1.3 if biased else 1))
    t = a if design == 1 else abs(a)
    p = w.P
    # Reuse Eq18 polynomial match, independent low/high-order expression.
    s1 = a - t - 3 * p
    s3 = -t * p**3 / a
    s2 = -1 - s1 - s3
    S = (1, s1, s2, s3)
    R = ((3 * p * (t + p) - s2 + a * s1) / b, (-p * p * (3 * t + p) - s3 + a * s2) / b)
    T = ((1 - p) ** 3 / b, -t * (1 - p) ** 3 / b)
    target = np.polynomial.polynomial.polymul([1, -t], [1, -3 * p, 3 * p * p, -(p**3)])
    den = np.polynomial.polynomial.polymul([1, -a], S)
    den[2:4] += b * np.array(R)
    if max(abs(den - target)) > 1e-12:
        raise ValueError("RST Eq18 polynomial mismatch")
    if not biased:
        old = w.coefficients(200, design)
        if (
            max(
                abs(u - v)
                for x, y in ((S, old[4]), (R, old[5]), (T, old[6]))
                for u, v in zip(x, y, strict=True)
            )
            > 1e-9
        ):
            raise ValueError("nominal source compiler regression")
    return a, b, c, t, S, R, T


def compiled(design, biased):
    src = w.ingest_source(
        w.SOURCE, citation=w.DOI + " reviewed transcription", source_kind="transcription"
    )
    spec = w.specification(src, 200, design)
    _, _, _, _, S, R, T = coeff(design, biased)
    for prefix, values, start in (("S", S[1:], 1), ("R", R, 0), ("T", T, 0)):
        for k, v in enumerate(values, start):
            for axis, n in (("d", v.real), ("q", v.imag)):
                spec["parameters"][f"{prefix}{k}{axis}"]["value"] = n
    spec["id"] += "-biased" if biased else "-nominal"
    return w.compile_model(spec, src)


def ref(k):
    return 1j * sum(v for step, v in zip(STEPS, (6, 6, -6, -6), strict=True) if k >= step)


def rational(design, biased):
    """Independent unsaturated full, not reduced, source mismatch transfer."""
    a, b, _ = flow(w.RS, w.L)
    _, _, _, _, S, R, T = coeff(design, biased)
    den = np.polynomial.polynomial.polymul([1, -a], S)
    den[2:4] += b * np.array(R)
    num = (0j, 0j, b * T[0], b * T[1])
    y = []
    for k in range(TICKS):
        v = sum(num[j] * ref(k - j) for j in range(len(num)) if k >= j)
        v -= sum(den[j] * y[k - j] for j in range(1, min(k + 1, len(den))))
        y.append(complex(v))
    return np.asarray(y), float(max(abs(np.roots(den))))


def run_case(design, biased, bus=BUS, preload=True):
    if bus not in (360.0, 235.0) or type(preload) is not bool:
        raise ValueError("unknown bus/prehistory branch")
    aa, bb, cc = flow(w.RS, w.L)
    ah, bh, ch, t, S, R, T = coeff(design, biased)
    ff = -ch / bh
    actual_eq = -cc / bb
    # Controller history assumes zero held reference/current equilibrium before Fig14/15.
    # Alternative zero-memory branch deliberately violates this assumption.
    v0 = actual_eq - ff if preload else 0j
    initial = actual_eq if preload else ff
    model = compiled(design, biased)
    state = model.initial_state.copy()
    for j in (1, 2, 3):
        state[f"u{j}d"] = v0.real
        state[f"u{j}q"] = v0.imag
    old_i = old_r = 0j
    recalled = [v0] * 3
    rawold = v0
    residuals = [0j] * 3
    N = (S[1] + t, S[2], S[3])
    held = initial * cmath.exp(-1j * W * H)
    previous = initial
    x = np.zeros(2)
    z = 0j
    independent, radius = rational(design, biased)
    case = w.Case(w.RS, w.L, 200, H, 1, 0)
    rows = []
    max_local = max_global = max_ir = 0.0
    clipcount = 0
    for k in range(TICKS):
        i = complex(*x)
        r = ref(k)
        step = model.step({"rd": r.real, "rq": r.imag, "id": i.real, "iq": i.imag}, state)
        c = step["outputs"]
        raw = complex(c["cmdd"], c["cmdq"]) - complex(np.dot(N, residuals))
        direct = (
            T[0] * r + T[1] * old_r - R[0] * i - R[1] * old_i + t * rawold - np.dot(N, recalled)
        )
        ire = abs(raw - direct)
        max_ir = max(max_ir, ire)
        # Eq21 Fig8 limits and recalls the modulated voltage with FF removed.
        total = raw + ff
        stage = total * cmath.exp(1j * W * H * k)
        staged = complex(*average_svpwm(stage.real, stage.imag, bus)[:2])
        limited = staged * cmath.exp(-1j * W * H * k)
        vs = limited - ff
        clip = abs(total - limited) > 1e-9
        clipcount += int(clip)
        xn = w.advance_electrical(case, w.MOTOR, x, k * H, held.real, held.imag, 16)
        local = abs(complex(*xn) - (aa * i + bb * previous + cc))
        z = aa * z + bb * previous + cc
        globalgap = abs(complex(*xn) - z)
        max_local = max(max_local, local)
        max_global = max(max_global, globalgap)
        rows.append(
            [
                k,
                k * H,
                r.imag,
                i.real,
                i.imag,
                (i * cmath.exp(1j * W * H * k)).real,
                raw.real,
                raw.imag,
                ff.real,
                ff.imag,
                held.real,
                held.imag,
                staged.real,
                staged.imag,
                float(xn[0]),
                float(xn[1]),
                z.real,
                z.imag,
                local,
                globalgap,
                ire,
                int(clip),
            ]
        )
        state = step["state"] | {"u1d": float(raw.real), "u1q": float(raw.imag)}
        residuals = [vs - raw, *residuals[:2]]
        recalled = [vs, *recalled[:2]]
        old_i, old_r, rawold, previous, held, x = i, r, raw, limited, staged, xn
    a = np.asarray(rows)
    if max_local > 1e-7 or max_global > 1e-7 or max_ir > 1e-8:
        raise ValueError("native/independent flow or compiled Fig8 realization mismatch")
    ratgap = (
        float(np.max(abs((a[:, 3] + 1j * a[:, 4]) - independent)))
        if clipcount == 0 and preload
        else None
    )
    if ratgap is not None and ratgap > 1e-7:
        raise ValueError("unsaturated rational transfer mismatch")
    reduced, _ = rational(design, False)
    other = (
        float(np.max(abs((a[:, 3] + 1j * a[:, 4]) - reduced)))
        if clipcount == 0 and preload
        else None
    )
    y0 = float(np.median(a[20:70, 4]))
    metrics = {}
    for key, (begin, end) in {
        "q_first_delta_a": (150, 250),
        "q_late_delta_a": (250, 320),
        "q_12_delta_a": (400, 550),
        "phase_first_pp_a": (150, 300),
        "phase_12_pp_a": (400, 550),
    }.items():
        q = a[begin:end, 4]
        ph = a[begin:end, 5]
        metrics[key] = float(np.median(q) - y0 if key.startswith("q") else np.ptp(ph))
    return {
        "design": design,
        "biased_controller": biased,
        "bus_v": bus,
        "equilibrium_preload": preload,
        "ticks": TICKS,
        "clips": clipcount,
        "pole_radius_biased_actual": radius,
        "max_local_flow_error_a": max_local,
        "max_global_flow_error_a": max_global,
        "max_ir_fig8_realization_error_v": max_ir,
        "full_rational_error_a": ratgap,
        "matched_reduced_negative_error_a": other,
        "max_abs_id_a": float(max(abs(a[:, 3]))),
        "full_sampled_id_pp_a": float(np.ptp(a[:, 3])),
        "source_table2_window_unknown": True,
        "vector_rms_tracking_error_a": float(
            np.sqrt(np.mean(a[:, 3] ** 2 + (a[:, 4] - a[:, 2]) ** 2))
        ),
        "source_window_metrics": metrics,
        "trace": {"columns": COLS, "samples": rows},
    }


def run(pdf, out):
    verify_source(pdf)
    figures = figure_apertures(pdf)
    if out.exists() or not out.parent.is_dir():
        raise ValueError("output must be fresh")
    settings = [(d, b, 360.0, True) for d in (1, 2) for b in (False, True)]
    settings += [(d, True, 235.0, True) for d in (1, 2)]
    settings += [(d, True, 360.0, False) for d in (1, 2)]
    result = {
        "doi": DOI,
        "pdf_sha256": PDF_SHA,
        "pdf_bytes": PDF_BYTES,
        "clock_s": H,
        "source_figures": figures,
        "source_step_epochs_ticks": STEPS,
        "source_table2_id_pp_a": {"3000": [2.36, 2.16, 1.92], "12000": [2.44, 2.39, 1.87]},
        "source_biased_controller_ratios": [0.7, 1.3],
        "core_sha256": CORE,
        "full_scientific_acceptance": False,
        "hardware_acceptance": False,
        "runs": [],
    }
    for s in settings:
        a = run_case(*s)
        if a["bus_v"] == BUS and a["equilibrium_preload"]:
            panel = ("15" if a["biased_controller"] else "14") + (
                "ab"[a["design"] - 1] if a["biased_controller"] else "bc"[a["design"] - 1]
            )
            a["source_panel"] = panel
            guards = figures["panels"][panel]
            a["source_display_guard_comparison"] = {
                k: guards[k][0] <= v <= guards[k][1] for k, v in a["source_window_metrics"].items()
            }
            wide = figures["wide_panels"][panel]
            a["wide_display_guard_comparison"] = {
                k: wide[k][0] <= v <= wide[k][1] for k, v in a["source_window_metrics"].items()
            }
        result["runs"].append(a)
    raw = encode(result)
    with tempfile.TemporaryDirectory(dir=out.parent) as t:
        stage = Path(t) / "stage"
        stage.mkdir()
        (stage / "result.json").write_bytes(raw)
        (stage / "receipt.json").write_bytes(
            encode({"pdf_sha256": PDF_SHA, "result_sha256": sha(raw), "bytes": len(raw)})
        )
        stage.rename(out)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.source_pdf, args.out)
    print(
        json.dumps([{k: v for k, v in r.items() if k != "trace"} for r in result["runs"]], indent=2)
    )


if __name__ == "__main__":
    main()
