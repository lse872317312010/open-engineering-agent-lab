import importlib.util
import math
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks.choi_source_display import _fit, load_assets, run, score_arithmetic

SOURCE = os.environ.get("OEAL_CHOI_FIGURES")
HAS_SOURCE_DEPS = all(importlib.util.find_spec(name) is not None for name in ("PIL", "scipy"))


class ChoiSourceDisplayTest(unittest.TestCase):
    def test_printed_average_arithmetic_not_rms(self):
        r = score_arithmetic()
        self.assertTrue(r["all_average_labels_agree"])
        self.assertAlmostEqual(r["proposed_vs_fl_reduction_percent"], 39.5209580838)
        self.assertFalse(r["measured_rms_from_figure7"])
        self.assertEqual(r["units_if_time_seconds"], "A sqrt(s); not RMS A")

    def test_fit_recovers_known_sinusoid_without_author_claim(self):
        # Synthetic known visible points: no source data.
        x = np.arange(60, 498)
        t = 0.2 + 0.02 * (x - 54) / 162
        signal = 15 + 10 * np.sin(math.tau * 20 * t + 0.3)
        y = 634 - signal * (634 - 118) / 25
        fit = _fit((x, y, np.full(len(x), 2.0)), 20, (54, 216, 502), (0, 0, 0, 0))
        self.assertAlmostEqual(fit["amplitude"], 10)
        self.assertAlmostEqual(fit["phase"], 0.3)
        self.assertGreater(fit["phase_radius"], 0)
        # Insufficient amplitude given ink ambiguity must fail, not output invented phase.
        with self.assertRaises(ValueError):
            _fit(
                (x, np.full(len(x), 300.0), np.full(len(x), 2.0)), 20, (54, 216, 502), (0, 0, 0, 0)
            )

    @unittest.skipUnless(
        SOURCE and HAS_SOURCE_DEPS, "exact local figures plus optional dependencies"
    )
    def test_actual_source_and_conditional_native(self):
        r = run(Path(SOURCE))
        self.assertFalse(r["exact_pdf_verified"])
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertNotEqual(
            r["figure3_speed_identity"]["caption_rpm"], r["figure3_speed_identity"]["legend_rpm"]
        )
        for f, branch in r["figure5_sinusoidal_display"].items():
            self.assertTrue(branch["proposed"]["native_gain_inside_display_envelope"])
            self.assertTrue(branch["proposed"]["native_lag_inside_display_envelope"])
            self.assertFalse(branch["fl"]["native_lag_inside_display_envelope"])
            self.assertEqual(r["conditional_native"][f]["printed_negative"]["status"], "norm_stop")
        self.assertFalse(
            r["figure5_sinusoidal_display"]["20"]["fl"]["native_gain_inside_display_envelope"]
        )
        for ctl in ("proposed", "fl"):
            self.assertFalse(
                r["figure6_regulation_display"][ctl]["native_peak_to_peak_inside_display_envelope"]
            )
        lo, hi = r["figure6_regulation_display"]["fl_to_proposed_visible_peak_to_peak_ratio"]
        self.assertGreater(lo, 3.0)
        self.assertLess(hi, 3.4)

    @unittest.skipUnless(
        SOURCE and HAS_SOURCE_DEPS, "exact local figures plus optional dependencies"
    )
    def test_same_size_tamper_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "source"
            shutil.copytree(SOURCE, root)
            path = root / "fig5.png"
            raw = bytearray(path.read_bytes())
            raw[len(raw) // 2] ^= 1
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "identity differs"):
                load_assets(root)
            path.unlink()
            path.symlink_to(Path(SOURCE) / "fig5.png")
            with self.assertRaisesRegex(ValueError, "aliased"):
                load_assets(root)
