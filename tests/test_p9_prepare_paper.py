import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")
BENCHMARKS = Path(__file__).resolve().parents[1] / "benchmarks"
SCRIPT = BENCHMARKS / "p9_prepare_paper.py"
CATALOG = json.loads((BENCHMARKS / "p9-paper-catalog.json").read_bytes())["cases"]
sys.path.insert(0, str(BENCHMARKS))
import p9_prepare_paper as intake  # noqa: E402


def make_pdf(path, pages):
    with pymupdf.open() as document:
        for lines in pages:
            page = document.new_page()
            if lines is None:
                # A real raster-only page still has visible content.
                with pymupdf.open() as source:
                    sheet = source.new_page()
                    sheet.insert_text((40, 50), "Figure 99. Raster-only caption")
                    page.insert_image(page.rect, pixmap=sheet.get_pixmap())
            else:
                for i, line in enumerate(lines):
                    page.insert_text((40, 50 + 22 * i), line)
        document.save(path)
    return path


def invoke(pdf, output, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(pdf), "--output", str(output), *args],
        capture_output=True,
        text=True,
    )


def load_draft(pdf, output, *args):
    result = invoke(pdf, output, *args)
    assert result.returncode == 0, result.stderr
    return json.loads(output.read_bytes())


def test_mixed_pdf_indices_and_registered_doi_in_different_edition(tmp_path):
    doi = CATALOG[1]["doi"]
    private_prose = "The mock-paper waveform has a distinctive blue notch"
    pdf = make_pdf(
        tmp_path / "mixed.pdf",
        [
            [
                f"DOI: {doi}",
                "Our method appears in Fig. 4 and Table 1. See also\nFig. 7.",
            ],
            None,
            [f"https://doi.org/{doi}", "References", "[1] DOI: 10.1000/cited"],
            [
                f"Fig. 4. {private_prose}.",
                "Table 1. Published parameters.",
                "Algorithm 2. Estimation procedure.",
                "The derivation cites DOI 10.1000/another.",
            ],
        ],
    )
    output = tmp_path / "draft.json"
    draft = load_draft(pdf, output, "--figure", "4(b)")
    assert draft["schema"] == "oeal.p9.paper-draft.v1"
    assert draft["status"] == "draft"
    source = draft["source"]
    assert source["pages"] == 4
    assert source["text_pages"] == [1, 3, 4]
    assert source["references_start_page"] == 3
    assert source["sha256"] == hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert [(c["doi"].lower(), c["pages"]) for c in source["doi_candidates"]] == [
        (doi.lower(), [1, 3])
    ]
    assert draft["registered_case"] is None
    target = draft["target"]
    assert (target["figure"], target["panel"], target["caption_pages"]) == ("4", "b", [4])
    assert target["catalog_target"] is False
    for kind, identifier in [("figure", "4"), ("table", "1"), ("algorithm", "2")]:
        anchor = next(row for row in draft["anchors"][kind] if row["id"] == identifier)
        assert anchor["caption_pages"] == [4]
        if kind != "algorithm":
            assert 1 in anchor["mention_pages"]
    wrapped = next(row for row in draft["anchors"]["figure"] if row["id"] == "7")
    assert wrapped == {"id": "7", "caption_pages": [], "mention_pages": [1]}
    assert draft["specification"]
    assert private_prose not in output.read_text()


def test_raster_only_pdf_and_no_overwrite(tmp_path):
    pdf = make_pdf(tmp_path / "scanned.pdf", [None])
    output = tmp_path / "draft.json"
    draft = load_draft(pdf, output)
    assert draft["source"]["text_pages"] == []
    assert draft["source"]["doi_candidates"] == []
    assert draft["source"]["references_start_page"] is None
    assert all(not rows for rows in draft["anchors"].values())
    original = output.read_bytes()
    assert invoke(pdf, output, "--figure", "99").returncode != 0
    assert output.read_bytes() == original


def test_exact_hash_selects_catalog_figure_unless_overridden(tmp_path, monkeypatch):
    pdf = make_pdf(tmp_path / "registered.pdf", [["Fig. 4. First target.", "Fig. 8. Other."]])
    case = {**CATALOG[1], "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest()}
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps({"cases": [case]}))
    monkeypatch.setattr(intake, "CATALOG", catalog)
    for requested, expected, panel, catalog_target in [
        (None, "4", None, True),
        ("4(b)", "4", "b", False),
        ("8", "8", None, False),
    ]:
        draft = intake.prepare(pdf, requested)
        assert draft["registered_case"] == {key: case[key] for key in ("id", "doi", "figure")}
        assert draft["target"] == {
            "figure": expected,
            "panel": panel,
            "caption_pages": [1],
            "catalog_target": catalog_target,
        }
