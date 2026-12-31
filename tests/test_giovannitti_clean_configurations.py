import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import giovannitti_clean_configurations as m

SOURCE = os.getenv("OEAL_GIOV_CLEAN_SOURCE")


class GiovCleanTest(unittest.TestCase):
    def test_invariance_and_guard(self):
        t = np.arange(2400)
        r = np.r_[np.cos(2 * np.pi * 12 * t / 2400), 0.0]
        q = np.r_[np.roll(r[:2400], 17) * 2.3, 0.0]
        self.assertLess(np.linalg.norm(m.unit_fft(r)[0] - m.unit_fft(q)[0]), 1e-12)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out.json"
            with self.assertRaises(ValueError):
                m.main([tmp, "--output", str(path)])
            self.assertFalse(path.exists())

    @unittest.skipUnless(SOURCE, "exact source workbook subset")
    def test_actual_source_and_atomic(self):
        r = m.run(SOURCE)
        self.assertEqual(r["workbook_count"], 11)
        self.assertEqual(r["new_workbooks"], 10)
        self.assertFalse(r["workbook_label_to_paper_backlash_confirmed"])
        self.assertFalse(r["any_exact_amplitude_match"])
        self.assertFalse(r["original_optimizer_replayed"])
        self.assertEqual(r["new_native_dynamic_steps"], 0)
        for row in r["rows"]:
            x = row["lag_rms_rps"]
            self.assertLess(x["notebook_repeat"], x["paper_repeat"])
            self.assertLess(x["notebook_antirepeat"], x["paper_antirepeat"])
            self.assertLess(row["lag_scalar_reference_max_error_rps"], 1e-12)
            self.assertLess(row["fft_parseval_abs_error"], 1e-10)
            self.assertLess(row["fft_direct_two_bins_max_abs_error"], 1e-10)
            if row["workbook_id"] != 12:
                self.assertGreater(row["phase_invariant_fft_unit_magnitude_l2_distance"], 0.02)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out.json"
            m.main([SOURCE, "--output", str(path)])
            before = path.read_bytes()
            m.main([SOURCE, "--output", str(path), "--verify-only"])
            self.assertEqual(path.read_bytes(), before)
            with self.assertRaises(ValueError):
                m.main([SOURCE, "--output", str(path)])

    @unittest.skipUnless(SOURCE and importlib.util.find_spec("openpyxl"), "prior workbook decoder")
    def test_prior_anchor_decoder_parity(self):
        from benchmarks import frontier_giovannitti_backlash as old

        blob = m.pinned(SOURCE)["Speeddata12.xlsx"]
        a, b = m.read_workbook(blob, 12)
        c, d = old.load_speed(blob)
        self.assertTrue(np.array_equal(a, c))
        self.assertTrue(np.array_equal(b, d))
