"""Explicit derived PDF review view; strict manifest identity must not change."""

import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal import algorithm_model
from oeal import paper_pdf_audit as audit
from oeal import paper_source as source
from oeal.entrypoint import main

CITATION = "10.3390/en13061458"


class PaperPdfAuditTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pdf = self.root / "input.pdf"
        self.pdf.write_bytes(b"%PDF-1.4\nsynthetic byte snapshot")
        self.output = self.root / "audit.json"
        self.pages = ["温度🚀 \\u0001 literal \\ path\x01 next\n", "x\t\r\n=\x1f y\n"]

    def fixture(self):
        return patch.object(source, "_extract_pdf", return_value=("pdftotext:25.06", self.pages))

    def test_roundtrip_offsets_and_not_manifest(self):
        with self.fixture():
            with self.assertRaisesRegex(ValueError, "invalid page text"):
                source.ingest_source(self.pdf, citation=CITATION)
            result = audit.audit_pdf(self.pdf, citation=CITATION)
        raw = ("\f".join(self.pages) + "\f").encode()
        self.assertEqual(result["extraction_utf8_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["extraction_utf8_bytes"], len(raw))
        self.assertEqual(
            result["source_pdf_sha256"], hashlib.sha256(self.pdf.read_bytes()).hexdigest()
        )
        self.assertEqual(result["control_count"], 2)
        for page, original in zip(result["pages"], self.pages, strict=True):
            self.assertEqual(audit.recover_page(page["escaped_text"]), original)
            self.assertEqual(page["raw_utf8_sha256"], hashlib.sha256(original.encode()).hexdigest())
            for e in page["controls"]:
                pos = e["page_codepoint_offset"]
                self.assertEqual(e["page_utf8_byte_offset"], len(original[:pos].encode()))
                self.assertEqual(raw[e["extraction_utf8_byte_offset"]], ord(original[pos]))
                off = e["escaped_codepoint_offset"]
                self.assertEqual(page["escaped_text"][off : off + 6], e["escaped_token"])
        self.assertIn(r"\\u0001 literal", result["pages"][0]["escaped_text"])
        self.assertFalse(result["source_manifest"])
        self.assertEqual(result["scientific_acceptance"], "not_evaluated")
        with self.assertRaises(ValueError):
            source.verify_source(result)
        with self.assertRaises(ValueError):
            algorithm_model.compile_model({}, result)

    def test_clean_blank_control_limit_and_invalid_escapes(self):
        for pages in (
            ["normal text"],
            ["text\x01", ""],
            ["text\x01", "\x02"],
            ["text\x01\f embedded separator"],
        ):
            with (
                self.subTest(pages=pages),
                patch.object(source, "_extract_pdf", return_value=("pdftotext:25.06", pages)),
                self.assertRaises(ValueError),
            ):
                audit.audit_pdf(self.pdf, citation=CITATION)
        with (
            self.fixture(),
            patch.object(audit, "MAX_CONTROLS", 1),
            self.assertRaisesRegex(ValueError, "limit"),
        ):
            audit.audit_pdf(self.pdf, citation=CITATION)
        for invalid in (r"\q", r"\u0009", r"\u000C", r"\u001f", "\x01"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                audit.recover_page(invalid)

    def test_verify_preflights_wrong_source_and_citation_before_poppler(self):
        with self.fixture():
            audit.audit_file(self.pdf, self.output, citation=CITATION)
        wrong = self.root / "wrong.pdf"
        wrong.write_bytes(self.pdf.read_bytes() + b"changed")
        with patch.object(source, "_extract_pdf", side_effect=AssertionError("not allowed")):
            with self.assertRaisesRegex(ValueError, "does not match"):
                audit.audit_file(wrong, self.output, citation=CITATION, verify_only=True)
            with self.assertRaisesRegex(ValueError, "does not match"):
                audit.audit_file(self.pdf, self.output, citation="other", verify_only=True)

    def test_cli_preserves_original_and_rejects_tamper(self):
        original = self.pdf.read_bytes()
        args = [
            "paper-pdf-audit",
            str(self.pdf),
            "--citation",
            CITATION,
            "--output",
            str(self.output),
        ]
        with self.fixture():
            self.assertEqual(main(args), 0)
            first = self.output.read_bytes()
            self.assertEqual(main(args + ["--verify-only"]), 0)
            self.assertEqual(first, self.output.read_bytes())
            with self.assertRaises(SystemExit):
                main(args)
            # Ordinary paper-ingest still refuses this same control-bearing source.
            with self.assertRaises(ValueError):
                main(
                    [
                        "paper-ingest",
                        str(self.pdf),
                        "--citation",
                        CITATION,
                        "--output",
                        str(self.root / "strict.json"),
                    ]
                )
            self.assertFalse((self.root / "strict.json").exists())
            tampered = json.loads(first)
            tampered["pages"][0]["controls"][0]["page_utf8_byte_offset"] += 1
            self.output.write_text(json.dumps(tampered))
            with self.assertRaisesRegex(ValueError, "differs"):
                audit.audit_file(self.pdf, self.output, citation=CITATION, verify_only=True)
        self.assertEqual(self.pdf.read_bytes(), original)

    def test_wrong_file_signature_and_raw_limit_before_extraction(self):
        invalid = self.root / "bad.pdf"
        invalid.write_bytes(b"not PDF")
        txt = self.root / "text.txt"
        txt.write_bytes(self.pdf.read_bytes())
        with patch.object(source, "_extract_pdf", side_effect=AssertionError("not allowed")):
            for path in (invalid, txt):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    audit.audit_pdf(path, citation=CITATION)
            with patch.object(source, "MAX_SOURCE_BYTES", 5), self.assertRaises(ValueError):
                audit.audit_pdf(self.pdf, citation=CITATION)
        with self.fixture(), patch.object(source, "MAX_TEXT_BYTES", 5):
            with self.assertRaises(ValueError):
                audit.audit_pdf(self.pdf, citation=CITATION)

    def test_actual_zhang_original_if_available(self):
        folder = os.getenv("OEAL_ZHANG_FLYWHEEL_SOURCE")
        if not folder:
            self.skipTest("Operator-supplied exact Zhang PDF not configured")
        pdf = Path(folder) / "source.pdf"
        data = pdf.read_bytes()
        self.assertEqual(
            hashlib.sha256(data).hexdigest(),
            "17a7e9c617c7c28e1fd070e8bc7ddbdc456bf00ef556a3689c4129e10c50907e",
        )
        with self.assertRaisesRegex(ValueError, "invalid page text"):
            source.ingest_source(pdf, citation=CITATION)
        result = audit.audit_file(pdf, self.output, citation=CITATION)
        raw = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", "-", "-"],
            input=data,
            capture_output=True,
            check=True,
            timeout=30,
        )
        self.assertEqual(raw.stderr, b"")
        self.assertEqual(result["extraction_utf8_sha256"], hashlib.sha256(raw.stdout).hexdigest())
        rebuilt = "\f".join(audit.recover_page(p["escaped_text"]) for p in result["pages"]) + "\f"
        self.assertEqual(rebuilt.encode(), raw.stdout)
        self.assertEqual(len(result["pages"]), 17)
        self.assertEqual(result["control_count"], 33)
        self.assertEqual(
            {p["page"]: p["control_count"] for p in result["pages"] if p["control_count"]},
            {1: 17, 4: 2, 7: 14},
        )
        self.assertEqual(
            audit.audit_file(pdf, self.output, citation=CITATION, verify_only=True), result
        )


if __name__ == "__main__":
    unittest.main()
