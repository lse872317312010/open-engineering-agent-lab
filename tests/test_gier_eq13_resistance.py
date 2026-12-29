"""Exact-source Gier Eq13 optional local benchmark contract."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import gier_eq13_resistance as b


class TestGierEq13Resistance(unittest.TestCase):
    def test_wrong_pdf_before_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fake = root / "fake.pdf"
            fake.write_bytes(b"x")
            with self.assertRaisesRegex(ValueError, "source PDF"):
                b.run(fake, fake, root / "out")
            self.assertFalse((root / "out").exists())

    def test_wrong_supplement_before_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fake = root / "fake"
            fake.write_bytes(b"x")
            with (
                patch.object(b, "PDF_SIZE", fake.stat().st_size),
                patch.object(b, "PDF_SHA", b.digest(fake)),
            ):
                with self.assertRaisesRegex(ValueError, "supplementary ZIP"):
                    b.run(fake, fake, root / "out")
            self.assertFalse((root / "out").exists())

    def test_expected_files_and_historical_hashes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "Missing or unexpected"):
                b.verify_output(root)
            for name in b.SEALED_OUTPUTS:
                (root / name).write_text("fake", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Historical sealed"):
                b.verify_output(root)
            (root / "manifest.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Missing or unexpected"):
                b.verify_output(root)

    def test_source_nonregular_and_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fake = root / "fake"
            fake.write_bytes(b"x")
            link = root / "link"
            link.symlink_to(fake)
            for pdf, archive, expected in (
                (link, fake, "source PDF"),
                (root, fake, "source PDF"),
                (fake, link, "supplementary ZIP"),
                (fake, root, "supplementary ZIP"),
            ):
                with self.subTest(pdf=pdf, archive=archive):
                    with self.assertRaisesRegex(ValueError, expected):
                        b.run(pdf, archive, root / "out")
                    self.assertFalse((root / "out").exists())

    def test_failed_staging_does_not_publish(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(b, "verify_inputs"):
            root = Path(temp)
            out = root / "out"

            def partial(_pdf, _archive, stage):
                self.assertEqual(stage.parent.parent, root)
                self.assertFalse(out.exists())
                stage.mkdir()
                (stage / "result.json").write_text("partial", encoding="utf-8")
                raise RuntimeError("injected failed render")

            with patch.object(b, "_render", side_effect=partial):
                with self.assertRaisesRegex(RuntimeError, "injected failed render"):
                    b.run(root / "pdf", root / "zip", out)
            self.assertEqual(list(root.iterdir()), [])

            def wrong_hashes(_pdf, _archive, stage):
                self.assertFalse(out.exists())
                stage.mkdir()
                for name in b.SEALED_OUTPUTS:
                    (stage / name).write_text("wrong", encoding="utf-8")

            with patch.object(b, "_render", side_effect=wrong_hashes):
                with self.assertRaisesRegex(ValueError, "Historical sealed"):
                    b.run(root / "pdf", root / "zip", out)
            self.assertEqual(list(root.iterdir()), [])

    def test_freshness_rechecked_before_publish(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(b, "verify_inputs"):
            root = Path(temp)
            out = root / "out"

            def render(_pdf, _archive, stage):
                self.assertFalse(out.exists())
                stage.mkdir()
                # Simulate an intervening destination creation to test final check.
                out.mkdir()
                (out / "marker").write_text("preserve", encoding="utf-8")

            with patch.object(b, "_render", side_effect=render), patch.object(b, "verify_output"):
                with self.assertRaisesRegex(FileExistsError, "remain fresh"):
                    b.run(root / "pdf", root / "zip", out)
            self.assertEqual(list(root.iterdir()), [out])
            self.assertEqual((out / "marker").read_text(encoding="utf-8"), "preserve")

    @unittest.skipUnless(
        os.environ.get("OEAL_GIER_EQ13_PDF") and os.environ.get("OEAL_GIER_EQ13_SUPPLEMENT"),
        "exact local source and official supplement paths supplied explicitly",
    )
    def test_actual_source_replay_and_mutation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "out"
            pdf = Path(os.environ["OEAL_GIER_EQ13_PDF"])
            archive = Path(os.environ["OEAL_GIER_EQ13_SUPPLEMENT"])
            b.run(pdf, archive, root)
            before = {p.name: (b.digest(p), p.stat().st_mtime_ns) for p in root.iterdir()}
            b.run(pdf, archive, root, verify_only=True)
            self.assertEqual(
                before, {p.name: (b.digest(p), p.stat().st_mtime_ns) for p in root.iterdir()}
            )
            with self.assertRaises(FileExistsError):
                b.run(pdf, archive, root)
            (root / "result.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Historical sealed"):
                b.run(pdf, archive, root, verify_only=True)
