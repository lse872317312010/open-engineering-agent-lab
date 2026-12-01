"""Index a local paper PDF and write an editable motor-drive experiment draft."""

import argparse
import json
import re
import sys
from pathlib import Path

from p9_run_paper import CATALOG, digest

# Figure/table captions can be printed after the article bibliography. Search identifiers on
# every physical page, but stop collecting candidate paper DOIs at a References heading.
DOI = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)
REFERENCES = re.compile(
    r"^(?:(?:[IVXLCDM]+|\d+)[.)]?\s+)?(?:references|bibliography|参考文献)\s*[:：]?\s*$", re.I
)
IDENTIFIER = r"(?:[A-Z]?\d+(?:\.\d+)*|[IVXLCDM]+)"
ANCHOR = re.compile(
    rf"(?:\b(fig(?:ure)?|table|algorithm)\.?\s*|(图|表|算法)\s*)({IDENTIFIER})(?![\w])", re.I
)
TARGET = re.compile(rf"({IDENTIFIER})(?:\(([a-z])\))?", re.I)
KIND = {
    "fig": "figure",
    "figure": "figure",
    "图": "figure",
    "table": "table",
    "表": "table",
    "algorithm": "algorithm",
    "算法": "algorithm",
}


def identifiers(lines, physical_page, anchors):
    for index, line in enumerate(lines):
        for hit in ANCHOR.finditer(line):
            kind = KIND[(hit[1] or hit[2]).casefold()]
            key = hit[3].upper()
            row = anchors[kind].setdefault(
                key, {"id": key, "caption_pages": [], "mention_pages": []}
            )
            if physical_page not in row["mention_pages"]:
                row["mention_pages"].append(physical_page)
            before, after = line[: hit.start()].strip(), line[hit.end() :].strip()
            caption = index == 0 and not before and (not after or after[0] in ".:：、—–-")
            if caption and physical_page not in row["caption_pages"]:
                row["caption_pages"].append(physical_page)


def doi_candidates(lines, page, dois):
    for line in lines:
        if REFERENCES.fullmatch(line.strip()):
            return page
        for match in DOI.finditer(line):
            value = match[0].rstrip(".,;:")
            while value.endswith(")") and value.count(")") > value.count("("):
                value = value[:-1]
            row = dois.setdefault(value.casefold(), {"doi": value, "pages": []})
            if page not in row["pages"]:
                row["pages"].append(page)
    return None


def specification():
    return {
        "objective": None,
        "algorithm": {"name": None, "equations_or_pseudocode": None, "source_page": None},
        "coordinates": {
            "frame": None,
            "dq_transform_and_scaling": None,
            "electrical_angle_and_signs": None,
            "per_unit_bases": None,
        },
        "controller": {"structure": None, "update_order": None, "limits_and_antiwindup": None},
        "plant": {
            "machine_type": None,
            "electromagnetic_model": None,
            "mechanical_model": None,
            "inverter_and_dc_link": None,
            "initial_conditions": None,
        },
        "parameters": [
            {
                "component": None,
                "symbol": None,
                "value": None,
                "unit": None,
                "source_page": None,
                "source_table_or_equation": None,
            }
        ],
        "timing": {
            "controller_period_s": None,
            "pwm_period_s": None,
            "sample_phase": None,
            "compute_delay_s": None,
            "solver_and_step": None,
            "clock_alignment": None,
        },
        "stimulus": {
            "time_profile_and_units": None,
            "load_and_disturbance": None,
            "source_page": None,
        },
        "reference": {
            "panel_and_signal": None,
            "experiment_or_simulation": None,
            "artifact_or_identifier": None,
            "sampling_and_uncertainty": None,
        },
        "baseline": {"implementation_and_version": None, "parameter_differences": None},
        "metrics": [
            {
                "name": None,
                "channel_and_units": None,
                "time_grid_and_window": None,
                "residual_sign": None,
                "acceptance_criterion": None,
            }
        ],
    }


def prepare(pdf, figure=None):
    try:
        import pymupdf
    except ImportError as exc:
        raise ValueError("PDF intake requires PyMuPDF: python -m pip install PyMuPDF") from exc
    if figure is not None and not TARGET.fullmatch(figure):
        raise ValueError("expected a figure identifier such as 4, 4(b), S2, or 2.1")
    sha = digest(pdf)
    cases = json.loads(CATALOG.read_bytes())["cases"]
    known = next((case for case in cases if case["pdf_sha256"] == sha), None)
    anchors = {key: {} for key in ("figure", "table", "algorithm")}
    dois, text_pages, references_start = {}, [], None
    with pymupdf.open(pdf) as doc:
        if not doc.is_pdf or doc.needs_pass or len(doc) == 0:
            raise ValueError("supply a readable, unlocked PDF with at least one page")
        pages = len(doc)
        for n, page in enumerate(doc, 1):
            blocks = [b[4].splitlines() for b in page.get_text("blocks") if b[6] == 0]
            if any(line.strip() for lines in blocks for line in lines):
                text_pages.append(n)
            for lines in blocks:
                identifiers(lines, n, anchors)
                if references_start is None:
                    references_start = doi_candidates(lines, n, dois)
    # A DOI string may point to another article. Only an exact catalog hash identifies a case.
    selection = figure if figure is not None else str(known["figure"]) if known else None
    parsed = TARGET.fullmatch(selection) if selection else None
    number = parsed[1].upper() if parsed else None
    panel = parsed[2].lower() if parsed and parsed[2] else None
    captions = anchors["figure"].get(number, {}).get("caption_pages", [])
    return {
        "schema": "oeal.p9.paper-draft.v1",
        "status": "draft",
        "source": {
            "filename": pdf.name,
            "sha256": sha,
            "pages": pages,
            "text_pages": text_pages,
            "references_start_page": references_start,
            "doi_candidates": list(dois.values()),
        },
        "registered_case": {k: known[k] for k in ("id", "doi", "figure")} if known else None,
        "anchors": {kind: list(rows.values()) for kind, rows in anchors.items()},
        "target": {
            "figure": number,
            "panel": panel,
            "caption_pages": captions,
            "catalog_target": bool(known and str(known["figure"]) == number and not panel),
        },
        "specification": specification(),
    }


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf", type=Path, metavar="INPUT.pdf")
    cli.add_argument("--figure", help="optional target figure, e.g. 4 or '4(b)'")
    cli.add_argument("--output", required=True, type=Path, help="path for a new draft JSON")
    args = cli.parse_args(argv)
    try:
        draft = prepare(args.pdf, args.figure)
        serialized = json.dumps(draft, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as out:
            out.write(serialized)
    except (OSError, ValueError, RuntimeError) as exc:
        cli.error(str(exc))
    print(f"Editable experiment draft: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
