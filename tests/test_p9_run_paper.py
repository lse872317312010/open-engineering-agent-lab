import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_run_paper as runner  # noqa: E402

CASES = json.loads(runner.CATALOG.read_bytes())["cases"]
REF, SECOND = CASES


@pytest.mark.parametrize(
    "value, kind",
    [
        (REF["doi"].lower(), "doi"),
        ("https://doi.org/" + REF["doi"], "doi_url"),
        (REF["urls"][0], "source_url"),
        (REF["urls"][1], "source_url"),
        (SECOND["doi"], "doi"),
        (SECOND["urls"][0], "source_url"),
    ],
)
def test_registered_identifiers(value, kind):
    assert runner.identify(value, CASES)[1]["kind"] == kind


def test_local_pdf_edition_and_unknown_paper(tmp_path):
    pdf = tmp_path / "input.pdf"
    pdf.write_bytes(b"test edition")
    reference = {**REF, "pdf_sha256": runner.digest(pdf)}
    assert runner.identify(str(pdf), [reference])[1]["sha256"] == reference["pdf_sha256"]
    for value in [str(pdf), "https://unrelated.example/" + REF["doi"], "10.1000/unregistered"]:
        with pytest.raises(ValueError, match="Unregistered"):
            runner.identify(value, CASES)


def test_preserves_existing_evidence(tmp_path):
    existing = tmp_path / "evidence"
    existing.mkdir()
    sentinel = existing / "keep"
    sentinel.write_text("old")
    with pytest.raises(SystemExit) as exc:
        runner.main([REF["doi"], "--output", str(existing)])
    assert exc.value.code == 2
    assert sentinel.read_text() == "old"


def test_control_transfer_requires_the_matching_controller_paper(tmp_path, capsys):
    target = tmp_path / "target"
    with pytest.raises(SystemExit):
        runner.main([REF["doi"], "--target-spmsm", "--output", str(target)])
    assert "ECCE 2022 DOI" in capsys.readouterr().err
    assert not target.exists()


def test_target_table_override_is_specific_to_transfer_mode(tmp_path, capsys):
    target = tmp_path / "target"
    with pytest.raises(SystemExit):
        runner.main([SECOND["doi"], "--table", "field.json", "--output", str(target)])
    assert "--table applies to --target-spmsm" in capsys.readouterr().err
    assert not target.exists()
