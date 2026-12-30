"""Sun original printed metrics and duplicated source-display geometry audit."""

import argparse
import hashlib
import json
import os
import tempfile
from decimal import Decimal
from pathlib import Path

import numpy as np

DOI = "10.1109/TIE.2025.3552258"
PDF_SHA = "9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17"
PDF_BYTES = 6566355
METHODS = ("MPCC", "MFPCC", "MFPCC-ESO", "VSINC-MFPCC-ESO")
# Original p9871-9873 graphic labels (fundamental printed scalar, THD %,
# fifth and seventh Mag). The vector figure labels are manual readback.
NORMAL = (
    ("41.69", "16.72", ".5896", ".3803"),
    ("41.67", "16.95", ".5087", ".2985"),
    ("41.68", "8.81", ".5838", ".2189"),
    ("41.67", "8.43", ".3289", ".1739"),
)
LABELS = {
    7: NORMAL,
    8: NORMAL,
    10: (
        ("41.87", "12.11", ".5602", ".7626"),
        ("41.9", "11.95", ".8591", ".5559"),
        ("41.83", "10.42", ".7998", ".4187"),
        ("41.86", "10.39", ".6175", ".4874"),
    ),
    11: (
        ("41.59", "20.75", ".6221", ".2975"),
        ("41.7", "20.33", ".5067", ".3071"),
        ("41.68", "9.74", ".4154", ".2765"),
        ("41.69", "9.13", ".2006", ".2878"),
    ),
    12: (
        ("41.69", "11.86", ".9745", ".5832"),
        ("41.71", "12.35", ".6947", ".4294"),
        ("41.64", "9.01", ".3299", ".3873"),
        ("41.68", "8.30", ".2978", ".4721"),
    ),
}
TABLE3 = {
    200: (
        ("5.5013", "2.5165", ".1091", ".1179"),
        ("5.4073", "2.6233", ".1297", ".6535"),
        ("2.9374", "2.3451", ".0188", ".0961"),
        ("2.5929", "2.3016", ".0129", ".0638"),
    ),
    50: (
        ("3.0470", "3.6381", ".1164", "1.2833"),
        ("3.1331", "3.3926", ".1328", ".9098"),
        ("3.0260", "2.6928", ".0546", ".4206"),
        ("2.5787", "2.9318", ".0251", ".4297"),
    ),
}
CPU_TIMES = ("32.7", "38.5", "34.2", "34.4")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(path):
    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked user-authorized Sun source required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("Sun source bytes differ")
    return raw


def verify_tables(doc):
    # Ordinary text is machine-extracted, checked against the visually reviewed tables.
    text = doc[6].get_text().split("TABLE II\n", 1)[1].split("Fig. 11.", 1)[0]
    for v in CPU_TIMES:
        if v + " ls" not in text:
            raise ValueError("Sun Table II printed values differ")
    text = doc[7].get_text()
    tab = text.split("TABLE III\n", 1)[1]
    for ratio, rows in TABLE3.items():
        chunk = tab.split(f"Ldq ¼ {ratio}%\n", 1)[1]
        if ratio == 200:
            chunk = chunk.split("Ldq ¼ 50%\n", 1)[0]
        for label, row in zip(METHODS, rows, strict=True):
            token = label.replace("VSINC-", "VSINC-\n")
            # Table leading zero on fractional values is retained in actual text.
            vals = [("0" + v if v.startswith(".") else v) for v in row]
            if token + "\n" + "\n".join(vals) + "\n" not in chunk:
                raise ValueError("Sun Table III printed rows differ")
    if (
        "iq Error are 0.0179 A, 0.6535 A, 0.0961 A," not in text
        or "show the simulation results of the four methods" not in text
        or "Experimental results of phase current" not in text
    ):
        raise ValueError("Sun printed narrative/caption scope differs")


def _curve(d):
    pts = [d["items"][0][1]] + [v[2] for v in d["items"]]
    if any(v[0] != "l" for v in d["items"]):
        raise ValueError("unrecognized Sun phase path segment")
    a = np.array([[float(v.x), float(v.y)] for v in pts])
    if np.any(np.diff(a[:, 0]) < 0):
        raise ValueError("Sun displayed path nonmonotone")
    return a


def _pair(a, b):
    # Translate each visible vector path by its first point; no fit to shape.
    u = a - a[0]
    v = b - b[0]
    omission = None
    collinear_gap = None
    if len(u) == len(v):
        err = float(np.max(np.abs(u - v)))
    elif len(u) == len(v) + 1:
        # Find single omitted vertex via prefix/suffix max residual. Require
        # independently that the omitted point lies on its adjacent segment.
        pre = np.max(np.abs(u[:-1] - v), axis=1)
        post = np.max(np.abs(u[1:] - v), axis=1)
        m = np.maximum(
            np.r_[0, np.maximum.accumulate(pre)], np.r_[np.maximum.accumulate(post[::-1])[::-1], 0]
        )
        omission = int(np.argmin(m))
        if not 0 < omission < len(u) - 1:
            raise ValueError("Sun omitted vertex outside interior")
        err = float(m[omission])
        x, y, z = u[omission - 1 : omission + 2]
        line = z - x
        t = float(np.dot(y - x, line) / np.dot(line, line))
        collinear_gap = float(np.linalg.norm(y - (x + t * line)))
        if not 0 <= t <= 1 or collinear_gap > 0.002:
            raise ValueError("Sun omitted point not collinear")
    else:
        raise ValueError("Sun source pair vertex counts differ")
    return dict(
        fig7_vertices=len(a),
        fig8_vertices=len(b),
        translation_pt=(b[0] - a[0]).tolist(),
        omitted_fig7_vertex=omission,
        omitted_vertex_distance_to_line_pt=collinear_gap,
        max_coordinate_gap_pt=err,
        within_0p002_pt=err <= 0.002,
    )


def geometry(doc):
    page = doc[5]
    paths = [
        _curve(d)
        for d in page.get_drawings()
        if d["color"] == (0.0, 0.0, 1.0) and len(d["items"]) > 100
    ]
    # Source contains four left paths, four visible right paths, and duplicated
    # internal right objects. Title/caption position verified in page render.
    if len(paths) != 12 or not all(
        np.array_equal(a, b) for a, b in zip(paths[4:8], paths[8:], strict=True)
    ):
        raise ValueError("Sun page6 repeated right path inventory differs")
    if not all(a[0, 0] < 300 < b[0, 0] for a, b in zip(paths[:4], paths[4:8], strict=True)):
        raise ValueError("Sun Fig7/8 placement differs")
    rows = [
        dict(method=label, **_pair(a, b))
        for label, a, b in zip(METHODS, paths[:4], paths[4:8], strict=True)
    ]
    if [v["fig7_vertices"] for v in rows] != [8016, 8060, 8056, 7869] or not all(
        v["within_0p002_pt"] for v in rows
    ):
        raise ValueError("Sun translated visible path identity differs")
    return rows


def arithmetic():
    spectral = []
    for fig, rows in LABELS.items():
        f = 266.67 if fig == 10 else 106.67
        for label, row in zip(METHODS, rows, strict=True):
            spectral.append(
                dict(
                    figure=fig,
                    method=label,
                    frequency_hz_printed=f,
                    fundamental_label=row[0],
                    source_thd_percent=row[1],
                    source_h5_mag=row[2],
                    source_h7_mag=row[3],
                )
            )
    contrast = []
    for fig, rows in LABELS.items():
        baseline = tuple(map(Decimal, rows[2][1:]))
        proposed = tuple(map(Decimal, rows[3][1:]))
        contrast.append(
            dict(
                figure=fig,
                proposed_minus_eso=[float(a - b) for a, b in zip(proposed, baseline, strict=True)],
            )
        )
    mismatches = []
    for ratio, rows in TABLE3.items():
        baseline = tuple(map(Decimal, rows[2]))
        proposed = tuple(map(Decimal, rows[3]))
        mismatches.append(
            dict(
                inductance_controller_percent=ratio,
                rows=[
                    dict(method=label, source_metric_strings=list(row))
                    for label, row in zip(METHODS, rows, strict=True)
                ],
                proposed_minus_eso_A=[
                    float(a - b) for a, b in zip(proposed, baseline, strict=True)
                ],
            )
        )
    return dict(
        source_harmonic_labels=spectral,
        source_proposed_minus_eso_thd_pp_h5_h7_mag=contrast,
        source_table3=mismatches,
        source_table3_prose_mpcc_200_iq_error_A=0.0179,
        source_table3_printed_mpcc_200_iq_error_A=0.1179,
        source_table2_compute_us_strings=list(CPU_TIMES),
        source_control_period_us=100,
        source_compute_share_percent=[float(Decimal(v)) for v in CPU_TIMES],
        source_load_step_fig8_minus_fig7_thd_pp=[0.0] * 4,
        source_fig7_fig8_all_fft_labels_equal=LABELS[7] == LABELS[8],
    )


def audit(path):
    import fitz

    doc = fitz.open(stream=source(path), filetype="pdf")
    if len(doc) != 10:
        raise ValueError("Sun source page count differs")
    verify_tables(doc)
    rows = geometry(doc)
    return dict(
        paper_doi=DOI,
        source_pdf_sha256=PDF_SHA,
        source_pages=10,
        source_edition="exact_user_uploaded_final_issue_pdf",
        source_figure_labels_manual_visual=True,
        source_fig7_fig8_phase_path_pairs=rows,
        source_fig8_internal_repeat_paths=4,
        source_fig7_fig8_source_conditions_distinct=True,
        source_fig11_12_caption_experiment_prose_simulation=True,
        source_fig7_fig8_independent_acquisitions_established=False,
        source_fft_aperture_known=False,
        source_harmonic_mag_units_known=False,
        source_raw_measurement_rows=0,
        full_paper_acceptance=False,
        hardware_acceptance=False,
        author_fft_replay=False,
        **arithmetic(),
    )


def canonical(r):
    return (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def publish(path, raw, verify):
    p = Path(path).absolute()
    if not p.parent.is_dir() or p.parent.resolve() != p.parent or p.is_symlink():
        raise ValueError("unlinked existing output parent required")
    if verify:
        if not p.is_file() or p.stat().st_size != len(raw) or p.read_bytes() != raw:
            raise ValueError("Sun reviewed aggregate differs")
        return
    if p.exists():
        raise ValueError("output already exists")
    fd, name = tempfile.mkstemp(dir=p.parent, prefix=".sun-source-", suffix=".tmp")
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, p)
    finally:
        tmp.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.out, canonical(audit(a.source_pdf)), a.verify_only)


if __name__ == "__main__":
    main()
