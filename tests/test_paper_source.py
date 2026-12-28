"""Intake and provenance controls with disposable local sources."""

import copy
import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_source import ingest_source, read_json, validate_anchor, verify_source


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def pdf_fixture(texts):
    """Minimal, self-authored text-bearing PDF; None means an empty page."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(texts)))
    objects.append(f"<< /Type /Pages /Count {len(texts)} /Kids [{kids}] >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i, text in enumerate(texts):
        objects.append(
            (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2*i} 0 R >>"
            ).encode()
        )
        stream = f"BT /F1 12 Tf 30 120 Td ({text}) Tj ET".encode() if text else b""
        objects.append(
            f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream"
        )
    data = b"%PDF-1.4\n"
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(data))
        data += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(data)
    data += f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()
    for offset in offsets[1:]:
        data += f"{offset:010d} 00000 n \n".encode()
    return data + (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()


class PaperSourceTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def test_utf8_and_exact_anchor(self):
        path = self.root / "source.md"
        text = "控制方程\r\ne = r - i\n电流 µs🚀\n"
        path.write_bytes(text.encode("utf-8"))
        source = ingest_source(path, citation="Synthetic source", source_kind="transcription")
        self.assertEqual(source["source_sha256"], digest(text))
        self.assertEqual(source["pages"][0]["text"], text)
        self.assertIs(verify_source(source, path), source)
        excerpt = "电流 µs🚀"
        start = text.index(excerpt)
        anchor = {"page": 1, "start": start, "end": start + len(excerpt),
                  "sha256": digest(excerpt)}
        self.assertEqual(validate_anchor(source, anchor), excerpt)
        for update in (
            {"page": 2}, {"page": True}, {"start": -1}, {"end": start},
            {"sha256": "0" * 64}, {"unexpected": 1},
        ):
            with self.subTest(update=update), self.assertRaises(ValueError):
                validate_anchor(source, {**anchor, **update})
        path.write_text("changed", encoding="utf-8")
        with self.assertRaises(ValueError):
            verify_source(source, path)

    def test_manifest_tampering_and_duplicates(self):
        path = self.root / "source.txt"
        path.write_text("x = 1", encoding="utf-8")
        source = ingest_source(path, citation="Synthetic")
        for updates in ({"source_sha256": "0" * 64}, {"extra": True}, {"extractor": "unknown"}):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                verify_source({**source, **updates})
        for key, value in (("page", True), ("text", "malicious"), ("sha256", "0" * 64)):
            forged = copy.deepcopy(source)
            forged["pages"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_source(forged)
        with self.assertRaises(ValueError):
            verify_source({**source, "pages": source["pages"] * 2})

    def test_invalid_or_oversized_inputs(self):
        for name, contents in (
            ("empty.txt", b""), ("blank.txt", b" \n"), ("bad.txt", b"\x80"),
            ("bad.md", b"text\x00"), ("wrong.doc", b"abc"), ("bad.pdf", b"not a PDF"),
        ):
            path = self.root / name
            path.write_bytes(contents)
            with self.subTest(name=name), self.assertRaises(ValueError):
                ingest_source(path, citation="Synthetic")
        path = self.root / "large.txt"
        path.write_bytes(b"123456")
        with patch("oeal.paper_source.MAX_SOURCE_BYTES", 5), self.assertRaises(ValueError):
            ingest_source(path, citation="Synthetic")
        with patch("oeal.paper_source.MAX_TEXT_BYTES", 5), self.assertRaises(ValueError):
            ingest_source(path, citation="Synthetic")
        with self.assertRaises(ValueError):
            ingest_source(path, citation="")

    def test_strict_json(self):
        path = self.root / "source.json"
        path.write_text('{"x": 1, "y": {"z": 2}}', encoding="utf-8")
        self.assertEqual(read_json(path), {"x": 1, "y": {"z": 2}})
        for bad in ('{"x": 1, "x": 2}', '{"a": {"x": 0,"x": 1}}',
                    '{"x": NaN}', '{"x": Infinity}', '{"x": -1e99999}'):
            path.write_text(bad, encoding="utf-8")
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                read_json(path)

    @unittest.skipUnless(shutil.which("pdftotext"), "optional Poppler extractor unavailable")
    def test_actual_pdf_and_blank_page(self):
        path = self.root / "source.pdf"
        path.write_bytes(pdf_fixture(["First equation", "Second equation"]))
        source = ingest_source(path, citation="Self-authored fixture")
        self.assertEqual(len(source["pages"]), 2)
        self.assertTrue(source["extractor"].startswith("pdftotext:"))
        self.assertIn("First equation", source["pages"][0]["text"])
        self.assertIn("Second equation", source["pages"][1]["text"])
        self.assertIs(verify_source(source, path), source)
        path.write_bytes(pdf_fixture(["First equation", None]))
        with self.assertRaises(ValueError):
            ingest_source(path, citation="Synthetic mixed blank page")
        with patch("oeal.paper_source.shutil.which", return_value=None):
            with self.assertRaises(ValueError):
                ingest_source(path, citation="Synthetic no extractor")

    @unittest.skipUnless(shutil.which("pdftotext"), "optional Poppler extractor unavailable")
    def test_malformed_pdf(self):
        path = self.root / "bad.pdf"
        path.write_bytes(b"%PDF-1.4\nmalformed")
        with self.assertRaises(ValueError):
            ingest_source(path, citation="Synthetic")


if __name__ == "__main__":
    unittest.main()
