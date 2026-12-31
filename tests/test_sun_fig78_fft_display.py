"""Exact source phase/time/FFT axis diagnostic, no original FFT reconstruction."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import sun_fig78_fft_display as model


class SunFig78DisplayTests(unittest.TestCase):
    def test_synthetic_arithmetic_and_missing_support(self):
        # Unit test of DFT machinery only; not scientific source evidence.
        t = np.arange(2001) * 0.0001
        y = np.sin(2 * np.pi * 100 * t)
        z = model.window_fft(t, (y, y, y), 0.02, 1000, 0.0001)
        self.assertEqual([a["dominant_bin"] for a in z["branches"]], [10] * 3)
        self.assertTrue(all(a["independent_DFT_relative_error"] < 1e-10 for a in z["branches"]))
        with self.assertRaises(ValueError):
            model.window_fft(t, (y, y, y), 0.15, 1000, 0.0001)

    @unittest.skipUnless(
        os.getenv("OEAL_SUN_PDF") and importlib.util.find_spec("fitz"),
        "private exact PDF and optional PyMuPDF required",
    )
    def test_exact_source(self):
        r = model.run(Path(os.environ["OEAL_SUN_PDF"]).absolute())
        self.assertEqual(r["windows"], 48)
        self.assertEqual(r["secondary_windows"], 24)
        self.assertAlmostEqual(r["implied_fft_samples"], 937.5)
        self.assertEqual(r["harmonic_order_spacing"], 0.1)
        self.assertFalse(r["raw_THD_recovered"])
        self.assertFalse(r["native_closed_loop"])
        self.assertFalse(r["hardware_acceptance"])
        cases = r["cases"]
        self.assertEqual(len(cases), 8)
        for c in cases:
            g = c["harmonic_grid"]
            self.assertEqual(g["bars"], 75)
            self.assertLess(abs(g["fitted_order_per_bar"] - 0.1), 1e-5)
            self.assertLess(g["max_order_grid_error_pt"], 0.01)
            self.assertEqual(
                g["top_clipped_candidates"], [9, 10] if c["method"] == "MFPCC" else [10]
            )
            self.assertEqual(
                g["selected_harmonics"][0]["printed_within"],
                [False, False, True] if c["method"] == "MFPCC" else [True] * 3,
            )
            self.assertEqual(g["selected_harmonics"][1]["printed_within"], [True] * 3)
            if c["figure"] == 8:
                self.assertLess(c["paired_fig7_fig8_bar_height_max_error_pt"], 0.002)
                self.assertEqual(c["repeated_fig8_bar_height_max_error_pt"], 0.0)
            self.assertEqual([w["left_s"] for w in c["fixed_display_windows"]], list(model.WINDOWS))
            for i, w in enumerate(c["fixed_display_windows"]):
                self.assertEqual(
                    [a["dominant_bin"] for a in w["branches"]], [10 if i < 3 else 20] * 3
                )
            for w, k in zip(c["control_windows"], (10, 10, 16), strict=True):
                self.assertEqual([a["dominant_bin"] for a in w["branches"]], [k] * 3)
        # Smoothed crossing counts do not have to be exact cycle counts.
        self.assertEqual(
            cases[2]["fixed_display_windows"][3]["branches"][1][
                "centered_smoothed_sign_changes_31"
            ],
            39,
        )
        self.assertEqual(
            cases[4]["fixed_display_windows"][0]["branches"][1][
                "centered_smoothed_sign_changes_31"
            ],
            19,
        )

    @unittest.skipUnless(
        os.getenv("OEAL_SUN_PDF") and importlib.util.find_spec("fitz"),
        "private exact PDF and optional PyMuPDF required",
    )
    def test_atomic_and_source_tamper(self):
        source = Path(os.environ["OEAL_SUN_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            out = root / "result.json"
            model.publish(source, out)
            raw = out.read_bytes()
            mtime = out.stat().st_mtime_ns
            model.publish(source, out, True)
            self.assertEqual(out.read_bytes(), raw)
            self.assertEqual(out.stat().st_mtime_ns, mtime)
            with self.assertRaises(FileExistsError):
                model.publish(source, out)
            out.write_bytes(raw + b" ")
            with self.assertRaises(ValueError):
                model.publish(source, out, True)
            link = root / "link.pdf"
            link.symlink_to(source)
            with self.assertRaises(ValueError):
                model.run(link)
            bad = root / "bad.pdf"
            bad.write_bytes(source.read_bytes()[:-1] + b"x")
            with self.assertRaises(ValueError):
                model.run(bad)
            with self.assertRaises(ValueError):
                model.publish(source, source.parent / "not-created.json")
            self.assertFalse(any(p.name.startswith(".sun-fft") for p in root.iterdir()))
