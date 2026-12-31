"""Bassani processed multiband and source display; no raw trace reconstruction."""

import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import bassani_multiband_scope as m


class BassaniMultibandTests(unittest.TestCase):
    def test_power_units_and_guard(self):
        self.assertAlmostEqual(m.ratio(-20), 0.01)
        self.assertAlmostEqual(math.sqrt(m.ratio(-20)), 0.1)
        comp = m.compiler()
        self.assertAlmostEqual(m.mixture(comp, [0.25, 0.5, 0.25], [0.01, 1, 4]), 1.5025)
        for w, r in (([-1, 1, 1], [1, 1, 1]), ([0.1, 0.1, 0.1], [1, 1, 1]), ([1, 0, 0], [0, 1, 1])):
            with self.assertRaises(ValueError):
                m.mixture(comp, w, r)
        with self.assertRaises(ValueError):
            m.ratio(math.nan)

    def test_pareto_sensitivity(self):
        a = np.array([[-2, -2, -2], [-1, -1, -1], [-1, -3, -1], [-1.75, -1.75, -1.75]])
        self.assertEqual(m.pareto(a), [0, 2])
        self.assertEqual(m.pareto(a, 0.25), [0, 2, 3])

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "source"
            source.mkdir()
            with self.assertRaises(ValueError):
                m.gate(source)
            out = root / "out.json"
            with patch.object(m, "report", return_value={"ok": True}):
                m.publish(source, out)
                m.publish(source, out, verify_only=True)
                with self.assertRaises(FileExistsError):
                    m.publish(source, out)
                with self.assertRaises(ValueError):
                    m.publish(source, source / "new.json")
                with self.assertRaises(ValueError):
                    m.publish(source, source / ".." / "new.json")
                link = root / "link"
                link.symlink_to(out)
                with self.assertRaises(ValueError):
                    m.publish(source, link, verify_only=True)
                with patch.object(m.os, "link", side_effect=OSError("forced")):
                    with self.assertRaises(OSError):
                        m.publish(source, root / "failed.json")
                self.assertFalse((root / "failed.json").exists())
                self.assertFalse(any(p.name.startswith(".bassani-stage-") for p in root.iterdir()))

    @unittest.skipUnless(os.getenv("OEAL_BASSANI_SOURCE"), "exact source workbook absent")
    def test_actual_workbook(self):
        root = Path(os.environ["OEAL_BASSANI_SOURCE"])
        m.gate(root)
        r = m.workbook(root)
        s = m.multiband(r)
        self.assertEqual(s["center_best_record_ids"], [38])
        self.assertEqual(s["equal_baseline_best_record_ids"], [38])
        self.assertEqual(s["minimax_record_ids"], [39])
        self.assertEqual(s["pareto_record_ids"], [48, 38, 39, 55, 44, 45])
        self.assertEqual(s["all_three_strict_reductions"], 9)
        self.assertEqual(s["guaranteed_all_three_with_margin"], 9)
        self.assertEqual(s["possible_worsening_with_margin"], 16)
        self.assertEqual(s["native_static_mixture_evaluations"], 5775)
        self.assertLess(s["independent_power_ratio_error"], 1e-12)

    @unittest.skipUnless(
        os.getenv("OEAL_BASSANI_SOURCE") and importlib.util.find_spec("fitz"),
        "exact PDF and optional PyMuPDF source geometry dependency absent",
    )
    def test_actual_source_figure_and_table(self):
        r = m.report(Path(os.environ["OEAL_BASSANI_SOURCE"]))
        fig = {(a["rpm"], a["order"]): a for a in r["figure11_selected_peak_windows"]}
        a, b = fig[(650, 72)], fig[(800, 72)]
        self.assertAlmostEqual(a["peak_to_peak_delta_db"], -9.927117, places=5)
        self.assertAlmostEqual(a["fixed_off_peak_coordinate_delta_db"], -11.414627, places=5)
        self.assertAlmostEqual(b["peak_to_peak_delta_db"], -28.469823, places=5)
        self.assertEqual(len(r["derived_grid"]), 25)
        self.assertEqual([a["record_id"] for a in r["selected_source_conditions"]], [38, 39])
        t = r["table6"]
        self.assertFalse(t[0]["printed_target_in_peak_delta_display_box"])
        self.assertTrue(t[0]["printed_target_in_fixed_off_peak_sensitivity"])
        self.assertTrue(t[1]["printed_target_in_peak_delta_display_box"])
        self.assertFalse(t[0]["directly_calibrated_peak_or_rms_compatible"])
        self.assertFalse(t[1]["directly_calibrated_peak_or_rms_compatible"])
        self.assertAlmostEqual(
            t[0]["unchanged_remainder_conditional_target_baseline_fraction"], 0.339062385, places=7
        )
        self.assertAlmostEqual(
            t[1]["unchanged_remainder_conditional_target_baseline_fraction"], 0.543596157, places=7
        )
        self.assertFalse(r["source_same_recording_sideband_ids_verified"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_scientific_acceptance"])
