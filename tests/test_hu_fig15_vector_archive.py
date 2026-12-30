"""Archive-only frequency comparison, geometry guard and exact source tests."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import hu_fig15_vector_archive as m


class HuVectorArchive(unittest.TestCase):
    def test_geometry_guard(self):
        points = [(0.0, 5.0), (2.0, 1.0), (4.0, 5.0)]
        self.assertEqual(m.aperture(points, 2.0, 0.0), [1.0, 1.0, 1.0, 1.0])
        self.assertEqual(min(m.aperture(points, 2.0, 0.5)), 1.0)
        self.assertEqual(max(m.aperture(points, 2.0, 0.5)), 2.0)
        self.assertIsNone(m.aperture(points, 0.0, 0.5))
        a = m.interval([2.0], 0.0, 4.0, -10.0, 10.0, 0.5, 0.25)
        self.assertLess(a[0], 0.0)
        self.assertGreater(a[1], 0.0)

    def test_exact_source_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "wrong.pdf"
            p.write_bytes(b"x" * m.PDF[0])
            with self.assertRaisesRegex(ValueError, "digest"):
                m.source(p)
            alias = Path(tmp) / "alias.pdf"
            alias.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "unlinked"):
                m.source(alias)

    @unittest.skipUnless(os.getenv("OEAL_HU_FIG15_ARCHIVE"), "exact historical archive")
    def test_archive_dft_no_native(self):
        r = m.archive(Path(os.environ["OEAL_HU_FIG15_ARCHIVE"]))
        self.assertEqual(len(r), 4)
        for pair in r:
            d, err, ana = m.dft_check(pair)
            self.assertEqual(len(d), 300)
            self.assertLess(err, 1e-12)
            self.assertLess(ana, 1e-10)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            archive = Path(os.environ["OEAL_HU_FIG15_ARCHIVE"])
            (path / m.MANIFEST_NAME).write_bytes((archive / m.MANIFEST_NAME).read_bytes())
            data = bytearray((archive / m.ARCHIVE_NAME).read_bytes())
            data[100] ^= 1
            (path / m.ARCHIVE_NAME).write_bytes(data)
            with self.assertRaisesRegex(ValueError, "digest"):
                m.archive(path)

    @unittest.skipUnless(
        os.getenv("OEAL_HU_FIG15_PDF")
        and os.getenv("OEAL_HU_FIG15_ARCHIVE")
        and os.getenv("OEAL_HU_FIG15_RESULT")
        and importlib.util.find_spec("fitz"),
        "exact private source/archive/result and optional vector dependency",
    )
    def test_actual_source_display(self):
        r = m.run(Path(os.environ["OEAL_HU_FIG15_PDF"]), Path(os.environ["OEAL_HU_FIG15_ARCHIVE"]))
        self.assertEqual(m.encode(r), Path(os.environ["OEAL_HU_FIG15_RESULT"]).read_bytes())
        rows = r["selected_frequency_comparisons"]
        self.assertEqual(len(rows), 48)
        readable = [x for x in rows if x["status"] == "vector_display_interval"]
        self.assertEqual(len(readable), 42)
        self.assertEqual(sum(x["narrow_overlap"] is True for x in readable), 6)
        self.assertEqual(sum(x["wide_overlap"] for x in readable), 19)
        peaks = r["display_peak_comparisons"]
        self.assertEqual(sum(x["archive_peak_amplitude_overlap"] for x in peaks), 3)
        self.assertTrue(all(x["archive_peak_frequency_overlap"] for x in peaks))
        self.assertTrue(
            all(
                x["display_wide_intervals_strict"] and x["archive_peaks_strict"]
                for x in r["peak_rank"].values()
            )
        )
        self.assertFalse(r["old_native_simulation_rerun"])
        self.assertFalse(r["actual_author_spectrum_known"])
        self.assertFalse(r["hardware_acceptance"])
