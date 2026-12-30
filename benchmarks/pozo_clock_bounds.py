# ruff: noqa: E501
"""Pozo v1 conditional normalized clock bounds; not full controller evidence."""

from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import oeal
from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source

DOI = "10.48550/arxiv.2608.14937"
PDF_SHA = "8cfb2a42c12de3a10067362ebde682303c2d70fdda4bd017b518d968f7e2de09"
PDF_SIZE = 2073024
TEXT_SHA = "7660d633efe28386a6a0c766367bd73f541bf6b6f69c2c582bd70fd18178f581"
ROOT = Path(oeal.__file__).resolve().parents[2]
PINS = {
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "benchmarks/frontier_delay_audit.py": "309644694cb3b93d4db2cfa4f0e5b48ac1b521fb379ffe4ab11cf641bc2a4f95",
}
MOTORS = ((0.1265, 0.0000321, 2, 924, 294), (0.0755, 0.0000595, 10, 717, 1140))
BANDWIDTHS = (100, 200, 400, 800)
RIPPLES = (0.01, 0.02, 0.04, 0.08)
NOTE = "Independent real-axis recurrence derived from v1 Eq26, not the plant.\nnext_y = recent - gain * previous + gain * demand\nnext_previous = recent\n"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_pdf(path):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_SIZE:
        raise ValueError("exact unlinked v1 PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("exact v1 PDF digest differs")
    txt = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", "-", "-"],
        input=raw,
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    if len(txt) != 83807 or sha(txt) != TEXT_SHA:
        raise ValueError("reviewed v1 text extraction differs")
    tokens = " ".join(txt.decode().split())
    if not all(
        x in tokens
        for x in (
            "12.65e-2 7.55e-2",
            "3.21e-5 5.95e-5",
            "924 717",
            "294e0 1.14e3",
            "158e-3 320",
            "fs > 2 (fc + fe )",
            "fs ≥ ωbw = 12fbw",
        )
    ):
        raise ValueError("reviewed v1 source tokens differ")
    return raw


def check_runtime():
    for name, digest in PINS.items():
        p = ROOT / name
        if p.resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed OEAL dependency differs")


def gain_at(omega):
    if not math.isfinite(omega) or not 0 < omega <= math.pi / 4:
        raise ValueError("bounded normalized bandwidth required")
    a = math.cos(2 * omega) - math.cos(omega)
    b = math.sin(2 * omega) - math.sin(omega)
    return a + math.sqrt(2 * a * a + b * b)


def frequency(omega):
    k = gain_at(omega)
    z = cmath.exp(1j * omega)
    den = z * z - z + k
    h = k / den
    literal = None if abs(den.real) < 1e-14 else math.atan(den.imag / den.real)
    phase = cmath.phase(h)
    poles = ((1 + cmath.sqrt(1 - 4 * k)) / 2, (1 - cmath.sqrt(1 - 4 * k)) / 2)
    c = math.cos(omega)
    mag2 = k * k / (2 + k * k - 2 * (1 + k) * c + 4 * k * c * c - 2 * k)
    return dict(
        omega=omega,
        gain=k,
        gain_bound_monotonic=k <= 0.25,
        gain_bound_no_resonance=k <= 1 / 3,
        phase_deg=math.degrees(phase),
        literal_eq30_phase_deg=None if literal is None else math.degrees(literal),
        delay_ts=(-math.pi / 4 - phase) / omega,
        literal_eq30_delay_ts=None if literal is None else (-math.pi / 4 - literal) / omega,
        magnitude_squared=abs(h) ** 2,
        independent_magnitude_squared=mag2,
        pole_radius=max(abs(p) for p in poles),
        phase_boundary_rhs=-math.pi / 4 - 2 * omega,
        eq38=4 * (c - 1) * (math.sin(omega) - math.sin(1.5 * omega) ** 2),
    )


def normalized_model():
    # Derived ASCII anchors are not paper glyphs. Exact PDF is locked separately.
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "derived.txt"
        p.write_text(NOTE, encoding="utf-8")
        source = ingest_source(
            p,
            citation=DOI + " v1 Eq26 independent recurrence; PDF locked separately",
            source_kind="transcription",
        )
    text = source["pages"][0]["text"]
    equations = []
    for line in NOTE.splitlines()[1:]:
        start = text.index(line)
        name, expr = line.split(" = ")
        equations.append(
            dict(
                name=name,
                unit="1",
                expr=expr,
                anchor=dict(page=1, start=start, end=start + len(line), sha256=sha(line.encode())),
            )
        )
    spec = dict(
        schema="oeal.algorithm-spec/1",
        id="pozo-eq26-normalized",
        source_sha256=source["source_sha256"],
        period_s=1.0,
        assumptions=["One normalized sample; physical clock selected separately."],
        inputs=dict(demand="1", gain="1"),
        states={x: dict(unit="1", initial=0.0) for x in ("recent", "previous")},
        parameters={},
        equations=equations,
        outputs={"y": "next_y"},
        updates={"recent": "next_y", "previous": "next_previous"},
    )
    return compile_model(spec, source)


def compiled_check(rows):
    model = normalized_model()
    mx = 0.0
    count = 0
    for row in rows:
        o, k = row["omega"], row["gain"]
        h = k / (cmath.exp(2j * o) - cmath.exp(1j * o) + k)
        for component in ("real", "imag"):

            def val(n, h=h, o=o, component=component):
                return getattr(h * cmath.exp(1j * o * n), component)

            state = dict(previous=val(0), recent=val(1))
            for n in range(32):
                u = getattr(cmath.exp(1j * o * n), component)
                s = model.step(dict(demand=u, gain=k), state)
                mx = max(mx, abs(s["outputs"]["y"] - val(n + 2)))
                state = s["state"]
                count += 1
    if mx > 1e-12:
        raise ValueError("normalized recurrence comparison failed")
    return dict(compiled_ticks=count, max_phasor_error=mx, derived_note_sha=sha(NOTE.encode()))


def gate(motor, f_bw, fraction, gamma):
    if (
        not all(math.isfinite(x) for x in (f_bw, fraction, gamma))
        or f_bw <= 0
        or not 0 <= fraction <= 1
        or not 0 < gamma < 0.5
    ):
        raise ValueError("out of reviewed clock domain")
    r, inductance, poles, speed, _ = motor
    we = poles * speed * fraction
    fe = we / (2 * math.pi)
    acquisition = 2 * (max(r / (2 * math.pi * inductance), f_bw) + fe)
    park = we / (2 * math.acos(1 - 2 * gamma))
    bandwidth = 12 * f_bw
    lower = max(acquisition, park, bandwidth)
    integer = math.floor(lower) + 1
    return dict(
        acquisition_hz=acquisition,
        park_hz=park,
        bandwidth_hz=bandwidth,
        eq41_lower_bound_hz=lower,
        equality_admitted_by_individual_inequalities=lower > acquisition
        and lower > park
        and lower >= bandwidth,
        conservative_integer_hz=integer,
    )


def graphics(raw):
    # Native vector inspection only; no raster access, no rendering.
    import fitz

    with fitz.open(stream=raw, filetype="pdf") as pdf:
        if len(pdf) != 9 or len(pdf[3].get_images()) != 1 or pdf[4].get_images():
            raise ValueError("reviewed Figure layout differs")
        ds = pdf[4].get_drawings()
    if len(ds) != 737:
        raise ValueError("reviewed Figure3 vector inventory differs")
    if [len(ds[i]["items"]) for i in range(226, 248)] != [
        25,
        9,
        25,
        13,
        25,
        9,
        25,
        38,
        25,
        9,
        25,
        50,
        25,
        9,
        13,
        25,
        9,
        38,
        25,
        9,
        50,
        13,
    ]:
        raise ValueError("reviewed horizontal tick outlines differ")
    rows = []
    calibrations = []
    for m, offset, black in ((0, 0, 59), (1, 285, 344)):
        motor = MOTORS[m]
        x0, x1 = ds[black]["rect"].x0, ds[black]["rect"].x1
        y0 = ds[250 + 301 * m]["rect"].y0
        y2 = ds[256 + 301 * m]["rect"].y0
        if not (275.5 < y0 < 275.7 and 106.6 < y2 < 106.8):
            raise ValueError("reviewed ordinate ticks differ")
        per_decade = (y0 - y2) / 2
        calibrations.append(dict(motor=m + 1, x_at_001=x0, x_at_1=x1, y_at_100=y0, y_at_10000=y2))

        def from_y(y, y0=y0, per_decade=per_decade):
            return 100 * 10 ** ((y0 - y) / per_decade)

        def expected(kind, idx, s, motor=motor):
            r, inductance, _, _, _ = motor
            if kind == "rl":
                return r / (math.pi * inductance)
            if kind == "bandwidth":
                return 12 * BANDWIDTHS[idx]
            if kind == "acquisition":
                return gate(motor, BANDWIDTHS[idx], s, 0.01)["acquisition_hz"]
            return gate(motor, 100, s, RIPPLES[idx])["park_hz"]

        for kind, color, indices in (
            ("rl", (0.0, 0.0, 0.0), [black]),
            ("bandwidth", (0.0, 0.0, 1.0), range(60 + offset, 64 + offset)),
            ("acquisition", (0.0, 1.0, 0.0), range(64 + offset, 68 + offset)),
            ("park", (1.0, 0.0, 0.0), range(68 + offset, 72 + offset)),
        ):
            for idx, i in enumerate(indices):
                d = ds[i]
                if d["color"] != color or any(t[0] != "l" for t in d["items"]):
                    raise ValueError("reviewed vector path differs")
                for f in (0.25, 0.5, 1.0):
                    x = x0 + (x1 - x0) * (math.log10(f) + 2) / 2
                    ys = []
                    slopes = []
                    for _, p, q in d["items"]:
                        if min(p.x, q.x) - 1e-4 <= x <= max(p.x, q.x) + 1e-4 and p.x != q.x:
                            slope = (q.y - p.y) / (q.x - p.x)
                            slopes.append(abs(slope))
                            ys.append(p.y + slope * (x - p.x))
                    if not ys or max(ys) - min(ys) > 0.02 or max(slopes) > 1.0:
                        raise ValueError("vector crossing ambiguous")
                    yc = sum(ys) / len(ys)
                    width = float(d["width"]) + 0.5
                    low, high = from_y(yc + width), from_y(yc - width)
                    exp = expected(kind, idx, f)
                    rows.append(
                        dict(
                            motor=m + 1,
                            kind=kind,
                            branch=idx + 1,
                            fraction=f,
                            path_index=i,
                            x_pt=x,
                            center_y_pt=yc,
                            uncertainty_y_pt=width,
                            center_hz=from_y(yc),
                            low_hz=low,
                            high_hz=high,
                            equation_hz=exp,
                            overlap=low <= exp <= high,
                        )
                    )
    return dict(
        source="Fig3 vector center intervals, not measured data",
        rows=rows,
        calibration=calibrations,
        figure2_raster_not_read=True,
        source_figure_reconstructed=False,
    )


def encode(doc):
    return (json.dumps(doc, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def run(pdf):
    raw = exact_pdf(pdf)
    check_runtime()
    freqs = [frequency(math.pi * d) for d in (1 / 24, 1 / 12, 1 / 8, 1 / 6, 1 / 5, 1 / 4)]
    monotonic_omega = math.acos((2.5 - math.sqrt(0.5)) / 2)
    table = []
    for idx, m in enumerate(MOTORS):
        for bw in BANDWIDTHS:
            for g in RIPPLES:
                table.append(
                    dict(motor=idx + 1, target_bandwidth_hz=bw, gamma=g, **gate(m, bw, 1.0, g))
                )
    return dict(
        schema="oeal.pozo-v1-clock-bound/1",
        doi=DOI,
        version="v1",
        source_sha=PDF_SHA,
        source_bytes=PDF_SIZE,
        source_text_sha=TEXT_SHA,
        runner_sha=sha(Path(__file__).read_bytes()),
        runtime_pins=PINS,
        rights="arXiv nonexclusive distribution license to arXiv; local source only",
        source_url="https://arxiv.org/pdf/2608.14937v1",
        frequency=freqs,
        monotonic_clock_ratio=2 * math.pi / monotonic_omega,
        monotonic_gain_check=gain_at(monotonic_omega),
        normalized_compiler=compiled_check(freqs),
        table=table,
        fig3=graphics(raw),
        prior_dynamic_replayed=False,
        actual_spectral_support_known=False,
        actual_torque_ripple_verified=False,
        author_closed_loop_verified=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--out", type=Path)
    group.add_argument("--verify-only", type=Path)
    a = p.parse_args()
    raw = encode(run(a.pdf))
    if a.verify_only:
        if a.verify_only.read_bytes() != raw:
            raise ValueError("reviewed result differs")
    else:
        with tempfile.NamedTemporaryFile(dir=a.out.parent, delete=False) as f:
            f.write(raw)
            tmp = f.name
        try:
            os.link(tmp, a.out)
        finally:
            os.unlink(tmp)


if __name__ == "__main__":
    main()
