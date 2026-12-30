import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_kircanski_contact_ramps as m

SOURCE = os.environ.get("OEAL_KIRCANSKI_PDF")
HAS_FITZ = importlib.util.find_spec("fitz") is not None


class KircanskiContactRampsTest(unittest.TestCase):
    def test_common_torque_axis_and_distinct_pairs(self):
        # Unit tests for measured-display interval propagation, not source data.
        axes = (315.0, 74.0, 12.0)
        stiff = m.paired_bounds([90.0, 91.0], [207.0, 208.0], axes)
        soft = m.paired_bounds([90.0, 91.0], [130.0, 131.0], axes)
        self.assertFalse(
            m.overlap_all(
                [stiff["output_over_reflected_input"], soft["output_over_reflected_input"]]
            )
        )
        self.assertFalse(
            m.overlap_all(
                [stiff["reflected_input_minus_output_Nm"], soft["reflected_input_minus_output_Nm"]]
            )
        )
        self.assertGreater(stiff["reflected_input_minus_output_Nm"][0], 5.0)
        with self.assertRaises(ValueError):
            m.paired_bounds([400.0], [200.0], axes)

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact local PDF and optional PyMuPDF required")
    def test_source_contrasts(self):
        r = m.build(SOURCE)
        for k in (
            "common_input_selected_output_overlap",
            "common_fixed_gain_overlaps",
            "common_fixed_additive_deficit_overlaps",
            "common_late_output_band_overlap",
            "stiff_slow_fast_plateaus_overlap",
            "scientific_acceptance",
            "hardware_acceptance",
        ):
            self.assertFalse(r[k])
        stiff = r["cases"]["fig6_stiff_slow"]["common_input_candidate"]
        soft = r["cases"]["fig9_soft_fast"]["common_input_candidate"]
        self.assertTrue(m.overlap_all([stiff["input_interval"], soft["input_interval"]]))
        self.assertGreater(soft["output_interval"][0], stiff["output_interval"][1])
        self.assertIsNone(r["cases"]["fig7_stiff_fast"]["paired"])
        self.assertIsNone(r["cases"]["fig7_stiff_fast"]["common_input_candidate"])
        self.assertEqual(r, m.build(SOURCE))

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact local PDF and optional PyMuPDF required")
    def test_source_mutation_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "source.pdf"
            raw = bytearray(Path(SOURCE).read_bytes())
            raw[len(raw) // 2] ^= 1
            p.write_bytes(raw)
            with self.assertRaises(ValueError):
                m.load_pages(p)
            p.unlink()
            p.symlink_to(Path(SOURCE).absolute())
            with self.assertRaises(ValueError):
                m.load_pages(p)
