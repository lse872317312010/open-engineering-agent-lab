"""Bassani measured processed multiband tradeoff and Fig11/Table6 source scope."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import secrets
import stat
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np

from benchmarks import frontier_bassani_avc as prior
from benchmarks.qu_source_feedforward import _same_parent, output_directory
from oeal.algorithm_model import compile_model

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_bassani_avc.py": (
        "87c9f6528968d72a1964501503535eca7ae1655e4d52ba519e1ae7e5cc1a5db6"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "benchmarks/frontier_qu_double_position.py": (
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
}
DB_MARGIN = 0.25
FIG_MARGIN_PT = 0.5
BAND_HALF_ROTOR = 0.4
TEXT = (
    "Conditional nonnegative baseline power-share mixture, R=sum(w_i*10^(D_i/10)), "
    "sum(w_i)=1; amplitude ratio 10^(D/20). Analysis diagnostic, not an author's "
    "multi-tone cancellation algorithm or acceleration waveform."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def gate(root):
    root = Path(root).absolute()
    prior.verify_inputs(root)
    for name, digest in PINS.items():
        p = ROOT / name
        if p.resolve() != p or not p.is_file() or sha(p.read_bytes()) != digest:
            raise ValueError("Bassani core pin differs")


def workbook(root):
    # Reuse existing source labels, center table and ID verification, then read numeric cells
    # without executing formulas. Side blocks paired by identical grid location, not raw timestamps.
    prior.workbook_metrics(root)
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(Path(root) / "Data_analysis_650-rpm.xlsx") as z:
        cells = {}
        for e in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).findall(".//m:c", ns):
            v = e.find("m:v", ns)
            if v is not None and e.get("t") != "s":
                if e.find("m:f", ns) is not None:
                    raise ValueError("source contains formula")
                cells[e.attrib["r"]] = float(v.text)
    out = []
    for i, k in enumerate(prior.K):
        for j, phase in enumerate(prior.PHASE):
            bands = [cells[f"{'DEFGH'[j]}{top + i}"] for top in (4, 12, 20)]
            record = int(cells[f"{'JKLMN'[j]}{4 + i}"])
            out.append(dict(record_id=record, k=k, phase_rad=phase, displayed_db=bands))
    if sorted(r["record_id"] for r in out) != list(range(36, 61)):
        raise ValueError("source record IDs differ")
    return out


def ratio(db):
    if not math.isfinite(db):
        raise ValueError("finite dB required")
    return 10 ** (db / 10)


def compiler():
    h = sha(TEXT.encode())
    a = dict(page=1, start=0, end=len(TEXT), sha256=h)
    src = dict(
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
            id="bassani-conditional-band-mixture",
            period_s=1.0,
            source_sha256=h,
            assumptions=[
                "Static enumeration, no plant/control sampling. Ratios and nonnegative shares "
                "must be externally validated. Source sideband grid is processed summaries."
            ],
            inputs=dict.fromkeys(["w0", "w1", "w2", "r0", "r1", "r2"], "1"),
            parameters={},
            states={},
            equations=[dict(name="mixture", expr="w0*r0+w1*r1+w2*r2", unit="1", anchor=a)],
            outputs={"mixture": "mixture"},
            updates={},
        ),
        src,
    )


def mixture(comp, w, r):
    if (
        len(w) != 3
        or len(r) != 3
        or any(not math.isfinite(x) or x < 0 for x in w)
        or any(not math.isfinite(x) or x <= 0 for x in r)
        or abs(math.fsum(w) - 1) > 1e-12
    ):
        raise ValueError("positive ratios and unit nonnegative shares required")
    return comp.step(
        {
            **{f"w{i}": float(x) for i, x in enumerate(w)},
            **{f"r{i}": float(x) for i, x in enumerate(r)},
        }
    )["outputs"]["mixture"]


def pareto(values, margin=0.0):
    out = []
    for i, a in enumerate(values):
        if not any(
            j != i and np.all(b + margin <= a - margin) and np.any(b + margin < a - margin)
            for j, b in enumerate(values)
        ):
            out.append(i)
    return out


def multiband(records):
    db = np.array([r["displayed_db"] for r in records])
    if db.shape != (25, 3):
        raise ValueError("expected 25 paired workbook conditions")
    power = 10 ** (db / 10)
    worst = np.max(db, axis=1)
    mean = np.mean(power, axis=1)
    comp = compiler()
    counts = np.zeros(25, dtype=int)
    max_error = 0.0
    evals = 0
    # Declared simplex lattice, not distribution/probability. Extrema at vertices exact.
    for i in range(21):
        for j in range(21 - i):
            w = (i / 20, j / 20, (20 - i - j) / 20)
            result = []
            for r in power:
                got = mixture(comp, w, r)
                ref = math.fsum(float(a * b) for a, b in zip(w, r, strict=True))
                max_error = max(max_error, abs(got - ref))
                evals += 1
                result.append(got)
            best = min(result)
            counts += np.array([abs(v - best) < 1e-12 for v in result], int)
    if max_error > 1e-12:
        raise ValueError("independent static power mixture differs")
    for i, a in enumerate(records):
        a.update(
            power_ratio=power[i].tolist(),
            amplitude_ratio=(10 ** (db[i] / 20)).tolist(),
            worst_db=float(worst[i]),
            equal_baseline_power_db=float(10 * math.log10(mean[i])),
            guaranteed_strict_reduction_with_margin=bool(worst[i] + DB_MARGIN < 0),
            hypothetical_simplex_winner_count=int(counts[i]),
        )
    return dict(
        pareto_record_ids=[records[i]["record_id"] for i in pareto(db)],
        not_definitely_dominated_with_margin_record_ids=[
            records[i]["record_id"] for i in pareto(db, DB_MARGIN)
        ],
        center_best_record_ids=[
            r["record_id"] for i, r in enumerate(records) if db[i, 1] == min(db[:, 1])
        ],
        minimax_record_ids=[
            r["record_id"] for i, r in enumerate(records) if worst[i] == min(worst)
        ],
        equal_baseline_best_record_ids=[
            r["record_id"] for i, r in enumerate(records) if abs(mean[i] - min(mean)) < 1e-12
        ],
        all_three_strict_reductions=int(np.sum(worst < 0)),
        guaranteed_all_three_with_margin=int(np.sum(worst + DB_MARGIN < 0)),
        possible_worsening_with_margin=int(np.sum(worst + DB_MARGIN > 0)),
        native_static_mixture_evaluations=evals,
        weight_lattice_points=evals // 25,
        independent_power_ratio_error=max_error,
    )


def segments(drawing):
    if drawing["type"] != "s" or drawing["color"] != (0.0, 0.0, 0.0):
        raise ValueError("unexpected Fig11 stroke")
    out = []
    for tag, a, b in drawing["items"]:
        if tag != "l" or a.x == b.x:
            raise ValueError("unreviewed spectrum segment")
        out.append((float(a.x), float(a.y), float(b.x), float(b.y)))
    return out


def line_y(a, x):
    hit = [y + (x - u) * (z - y) / (v - u) for u, y, v, z in a if min(u, v) <= x <= max(u, v)]
    if not hit or max(hit) - min(hit) > 1e-3:
        raise ValueError("ambiguous selected graph coordinate")
    return math.fsum(hit) / len(hit)


def peak(a, xlo, xhi):
    candidates = []
    for u, y, v, z in a:
        for x in (u, v, xlo, xhi):
            if xlo <= x <= xhi and min(u, v) <= x <= max(u, v):
                candidates.append((y + (x - u) * (z - y) / (v - u), x))
    if not candidates:
        raise ValueError("missing selected spectral window")
    return min(candidates)


def figure(pdf):
    import fitz

    with fitz.open(str(pdf)) as doc:
        d = doc[12].get_drawings()
        if len(d) != 649:
            raise ValueError("Bassani page drawing inventory differs")
        configs = [
            (650, 480, 720, 820, 531, 536, 555, 556, 137, 559, 561),
            (800, 586, 900, 1000, 611, 616, 635, 636, 138, 639, 641),
        ]
        result = []
        for rpm, tick, f0, f1, y0, y1, off, on, n, leg0, leg1 in configs:
            if len(d[off]["items"]) != n or len(d[on]["items"]) != n:
                raise ValueError("Fig11 stroke count differs")
            if d[off]["dashes"] != d[leg0]["dashes"] or d[on]["dashes"] != d[leg1]["dashes"]:
                raise ValueError("Fig11 legend style differs")
            if d[off]["dashes"] == d[on]["dashes"]:
                raise ValueError("solid and dotted binding ambiguous")
            xs = np.array([d[i]["rect"].x0 for i in range(tick, tick + 6)])
            fs = np.linspace(f0, f1, 6)
            x0, x1 = xs[[0, -1]]

            def xlog(f, fs=fs, x0=x0, x1=x1):
                return x0 + math.log(f / fs[0]) / math.log(fs[-1] / fs[0]) * (x1 - x0)

            def flog(x, fs=fs, x0=x0, x1=x1):
                return fs[0] * math.exp((x - x0) / (x1 - x0) * math.log(fs[-1] / fs[0]))

            logerr = max(abs(np.array([xlog(f) for f in fs]) - xs))
            if logerr > 0.01:
                raise ValueError("source axes not verified as logarithmic")
            low, high = d[y0]["rect"].y0, d[y1]["rect"].y0
            sy = 100 / (high - low)

            def level(y, low=low, sy=sy):
                return 40 + (y - low) * sy

            paths = {"off": segments(d[off]), "on": segments(d[on])}
            for order in (71, 72, 73):
                target = rpm * order / 60
                half = BAND_HALF_ROTOR * rpm / 60
                lo, hi = xlog(target - half), xlog(target + half)
                # Piecewise linear tick mapping as independent display sensitivity.
                linlo, linhi = np.interp([target - half, target + half], fs, xs)
                peaks = {}
                xspeak = {}
                for state, seg in paths.items():
                    y, x = peak(seg, lo, hi)
                    yl, _ = peak(seg, linlo, linhi)
                    ywide, _ = peak(
                        seg, min(lo, linlo) - FIG_MARGIN_PT, max(hi, linhi) + FIG_MARGIN_PT
                    )
                    ynarrow, _ = peak(
                        seg, max(lo, linlo) + FIG_MARGIN_PT, min(hi, linhi) - FIG_MARGIN_PT
                    )
                    margin = abs(sy) * FIG_MARGIN_PT
                    bounds = [level(ynarrow) - margin, level(ywide) + margin]
                    peaks[state] = dict(
                        level_db=level(y),
                        frequency_Hz=flog(x),
                        linear_tick_peak_db=level(yl),
                        peak_display_box_db=bounds,
                    )
                    xspeak[state] = x
                diff = peaks["on"]["level_db"] - peaks["off"]["level_db"]
                box = [
                    peaks["on"]["peak_display_box_db"][0] - peaks["off"]["peak_display_box_db"][1],
                    peaks["on"]["peak_display_box_db"][1] - peaks["off"]["peak_display_box_db"][0],
                ]

                def delta_at(x, paths=paths, level=level):
                    return level(line_y(paths["on"], x)) - level(line_y(paths["off"], x))

                def delta_range(left, right, paths=paths, delta_at=delta_at):
                    points = {left, right}
                    for seg in paths.values():
                        points.update(x for u, _, v, _ in seg for x in (u, v) if left <= x <= right)
                    values = [delta_at(x) for x in sorted(points)]
                    return [min(values), max(values)]

                same_frequency_range = delta_range(lo, hi)
                delta_box = delta_range(
                    xspeak["off"] - FIG_MARGIN_PT, xspeak["off"] + FIG_MARGIN_PT
                )
                delta_box = [
                    delta_box[0] - 2 * abs(sy) * FIG_MARGIN_PT,
                    delta_box[1] + 2 * abs(sy) * FIG_MARGIN_PT,
                ]
                row = dict(
                    rpm=rpm,
                    order=order,
                    nominal_Hz=target,
                    window_Hz=[target - half, target + half],
                    log_tick_max_error_pt=float(logerr),
                    off=peaks["off"],
                    on=peaks["on"],
                    peak_to_peak_delta_db=diff,
                    peak_delta_display_box_db=box,
                    fixed_nominal_coordinate_delta_db=delta_at(xlog(target)),
                    fixed_off_peak_coordinate_delta_db=delta_at(xspeak["off"]),
                    fixed_off_peak_display_sensitivity_db=delta_box,
                    within_window_same_frequency_delta_range_db=same_frequency_range,
                )
                if rpm == 650:
                    workbook_f = (771, 782, 793)[order - 71]
                    row["workbook_coordinate_Hz"] = workbook_f
                    row["fixed_workbook_coordinate_delta_db"] = delta_at(xlog(workbook_f))
                result.append(row)
    return result


def table6(pdf, spectra):
    # Exact printed source values validated against page14 text (no raw FFT).
    text = subprocess.run(
        ["pdftotext", "-f", "14", "-l", "14", "-layout", str(pdf), "-"],
        check=True,
        capture_output=True,
        timeout=20,
    ).stdout.decode()
    table = []
    for rpm, off, on, target in ((650, 77.2, 75.5, -13.5), (800, 76.3, 72.9, -29.0)):
        for state, v in (("OFF", off), ("ON", on)):
            if not re.search(rf"(?m)^\s*{rpm}\s+{state}\s+{v:.1f}\s*$", text):
                raise ValueError("source Table6 row differs")
        total = ratio(on - off)
        rt = ratio(target)
        f = (1 - total) / (1 - rt)
        targetrow = next(r for r in spectra if r["rpm"] == rpm and r["order"] == 72)
        # If plotted peak were a calibrated sinusoidal amplitude, its RMS cannot exceed total.
        # Therefore report necessary amplitude-scale upper bound, not inferred normalization.
        scale = {}
        for state, totaldb in (("off", off), ("on", on)):
            lev = targetrow[state]["level_db"]
            a = 10 ** ((totaldb - lev) / 20)
            conservative = 10 ** (
                (totaldb + 0.05 - targetrow[state]["peak_display_box_db"][0]) / 20
            )
            scale[state] = dict(
                if_spectrum_rms_max_common_scale=a,
                if_spectrum_peak_max_common_scale=math.sqrt(2) * a,
                if_spectrum_rms_conservative_max_scale=conservative,
                if_spectrum_peak_conservative_max_scale=math.sqrt(2) * conservative,
            )
        table.append(
            dict(
                rpm=rpm,
                overall_off_db=off,
                overall_on_db=on,
                overall_delta_db=on - off,
                printed_target_delta_db=target,
                overall_power_ratio=total,
                overall_RMS_ratio=math.sqrt(total),
                target_power_ratio=rt,
                target_amplitude_ratio=math.sqrt(rt),
                unchanged_remainder_conditional_target_baseline_fraction=f,
                wrong_amplitude_as_power_fraction=(1 - math.sqrt(total)) / (1 - math.sqrt(rt)),
                alternative_remainder_power_ratios=[
                    dict(target_baseline_fraction=x, remainder_ratio=(total - rt * x) / (1 - x))
                    for x in (0.0, 0.25, 0.5, 0.75)
                ],
                conditional_scale_bound=scale,
                directly_calibrated_peak_or_rms_compatible=all(
                    a["if_spectrum_peak_conservative_max_scale"] >= 1 for a in scale.values()
                ),
                printed_target_in_peak_delta_display_box=(
                    targetrow["peak_delta_display_box_db"][0]
                    <= target
                    <= targetrow["peak_delta_display_box_db"][1]
                ),
                printed_target_in_fixed_off_peak_sensitivity=(
                    targetrow["fixed_off_peak_display_sensitivity_db"][0]
                    <= target
                    <= targetrow["fixed_off_peak_display_sensitivity_db"][1]
                ),
                source_FFT_resolution_Hz=48000 / (2**16),
            )
        )
    # Same-source optimum three band, unchanged other power conditional fraction lower bound.
    return table


def report(root):
    import fitz

    gate(root)
    records = workbook(root)
    selection = multiband(records)
    spectra = figure(Path(root) / "paper.pdf")
    table = table6(Path(root) / "paper.pdf", spectra)
    center = next(r for r in records if r["record_id"] == selection["center_best_record_ids"][0])
    total = table[0]["overall_power_ratio"]
    ratios = center["power_ratio"]
    # Retain derived grid metrics and two selected source comparisons, not the full source cells.
    selected_ids = set(
        selection["center_best_record_ids"]
        + selection["minimax_record_ids"]
        + selection["equal_baseline_best_record_ids"]
    )
    selected = [r for r in records if r["record_id"] in selected_ids]
    grid = [
        {
            k: r[k]
            for k in (
                "record_id",
                "k",
                "phase_rad",
                "worst_db",
                "equal_baseline_power_db",
                "guaranteed_strict_reduction_with_margin",
                "hypothetical_simplex_winner_count",
            )
        }
        for r in records
    ]
    return dict(
        doi=prior.DOI,
        source_asset_sha256={n: v[1] for n, v in prior.PINS.items()},
        code_dependencies=PINS,
        source_spectrum_reference_acceleration_m_s2=1e-6,
        table6_level_display_margin_db=0.05,
        source_FFT_window="Hann 2^16 samples, 75% overlap, 48kHz",
        runner_sha256=sha(Path(__file__).read_bytes()),
        runtime=dict(numpy=np.__version__, pymupdf=fitz.__version__),
        workbook_band_labels_Hz=[771, 782, 793],
        nominal_band_Hz=[650 * o / 60 for o in (71, 72, 73)],
        workbook_axis_label="Vd",
        source_same_recording_sideband_ids_verified=False,
        workbook_measured_processed_cells=75,
        paired_grid_conditions=25,
        display_margin_db=DB_MARGIN,
        multiband_selection=selection,
        derived_grid=grid,
        selected_source_conditions=selected,
        figure11_selected_peak_windows=spectra,
        table6=table,
        center_optimum_unchanged_remainder_min_three_band_baseline_fraction=(1 - total)
        / (1 - min(ratios)),
        scope="Original processed 650rpm workbook triples paired by parameter-grid position; "
        "center block recording IDs only, sideband IDs and common raw baseline unverified. "
        "Power mixture assumes compatible disjoint band ratios and nonnegative baseline shares; "
        "±0.25dB display sensitivity, not confidence or measured tolerance. Pareto/minimax and "
        "equal baseline weights are conditional. Fig11 vector solid/dotted selected windows "
        "±0.4 rotor-frequency, calibrated log axes, alternate tick-linear and ±0.5pt bounds; "
        "separate maxima differ from same-frequency delta, no full spectrum or raw FFT recovered. "
        "Table6 overall RMS vs target ratio conditional energy accounting; absolute plot scaling "
        "unidentified; scale bound conditional on same amplitude convention/reference, "
        "Table6 includes the displayed harmonic. No author error or actual "
        "target fraction inferred. "
        "No 800rpm workbook, "
        "raw WAV, source mechanical transfer, full motor/controller or hardware.",
        original_scientific_acceptance=False,
        hardware_acceptance=False,
        execution_trust_scope="Trusted interpreter, exact source/core and no concurrent mutation.",
    )


def publish(root, out, *, verify_only=False):
    source = Path(root).absolute()
    if source.resolve() != source or not source.is_dir():
        raise ValueError("canonical Bassani source root required")
    with output_directory(out) as (p, fd):
        if p.is_relative_to(source):
            raise ValueError("output outside source root required")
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
            rfd = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(rfd, "rb") as stream:
                st = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(st.st_mode)
                    or st.st_size != len(raw)
                    or (st.st_ino, st.st_dev) != (existing.st_ino, existing.st_dev)
                    or stream.read(len(raw) + 1) != raw
                ):
                    raise ValueError("result replay differs")
            _same_parent(p, fd)
            return
        tmp = ".bassani-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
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
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.source_root, a.output, verify_only=a.verify_only)


if __name__ == "__main__":
    main()
