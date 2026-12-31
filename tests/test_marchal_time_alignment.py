"""Marchal clock and preprocessing scopes; native exact-source case optional."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import marchal_time_alignment as m


class MarchalTimeTests(unittest.TestCase):
    def test_paired_ties_and_clocks(self):
        ts = np.array([[0.0, 0.25], [1.0, 1.25], [2.0, 2.25]])
        query = np.array([0.5, 0.625, 1.5, 1.625])
        expect = np.array([0, 1, 1, 2])
        got = m.paired_nearest(ts, query)
        oracle, ties = m.full_nearest(ts, query)
        np.testing.assert_array_equal(got, expect)
        np.testing.assert_array_equal(got, oracle)
        self.assertEqual(ties, 2)
        np.testing.assert_array_equal(m.nearest1(ts[:, 0], query), [1, 1, 2, 2])
        with self.assertRaises(ValueError):
            m.paired_nearest(ts[::-1], query)
        with self.assertRaises(ValueError):
            m.paired_nearest(ts, query[::-1])

    def test_independent_numerical_references(self):
        self.assertEqual(m.WINDOW, 499)
        t = np.array([0.0, 0.07, 0.13, 0.35, 0.8, 1.2])
        y = 2 * t * t + 3 * t + 5
        got = m.gradient_reference(y, t)
        np.testing.assert_allclose(got[1:-1], 4 * t[1:-1] + 3, atol=1e-12)
        np.testing.assert_allclose(got, np.gradient(y, t), atol=1e-12)
        z = np.linspace(-1.0, 1.0, 800)
        poly = 2 * z**3 + 3 * z * z - 4 * z + 5
        np.testing.assert_allclose(m.savgol_reference(poly), poly, atol=2e-12)
        with self.assertRaises(ValueError):
            m.savgol_reference(poly, 500)
        with self.assertRaises(ValueError):
            m.gradient_reference(y, t[::-1])

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "source"
            source.mkdir()
            with self.assertRaises(ValueError):
                m.assets(source)
            result = root / "result.json"
            with patch.object(m, "report", return_value={"ok": True}):
                m.publish(source, result)
                m.publish(source, result, verify_only=True)
                with self.assertRaises(FileExistsError):
                    m.publish(source, result)
                with self.assertRaises(ValueError):
                    m.publish(source, source / "new.json")
                with self.assertRaises(ValueError):
                    m.publish(source, source / ".." / "new.json")
                link = root / "link"
                link.symlink_to(result)
                with self.assertRaises(ValueError):
                    m.publish(source, link, verify_only=True)
                with patch.object(m.os, "link", side_effect=OSError("failure")):
                    with self.assertRaises(OSError):
                        m.publish(source, root / "failed.json")
                self.assertFalse((root / "failed.json").exists())
                self.assertFalse(any(x.name.startswith(".marchal-stage-") for x in root.iterdir()))

    @unittest.skipUnless(
        os.getenv("OEAL_MARCHAL_SOURCE") and importlib.util.find_spec("scipy"),
        "exact author logs and optional scipy required",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_MARCHAL_SOURCE"]))
        s = r["summary"]
        self.assertEqual(r["source_raw_rows"], 152212)
        self.assertEqual(r["paired_grid_count"], 79999)
        self.assertEqual(r["native_load_evaluations"], 464422)
        self.assertEqual(s["paired_L1_exact_tie_queries"], 816)
        self.assertEqual(s["paired_future_joint_queries"], 78686)
        self.assertEqual(s["paired_vs_individual_nearest_different"], 24733)
        self.assertEqual(s["paired_joint_query_count"], 159998)
        self.assertGreater(s["offline_future_half_span_s"][1], 1.94)
        self.assertGreater(s["offline_window_span_s"][1], 3.63)
        self.assertGreater(s["max_by_metric"]["rawload_nearest_pair_minus_cubic_Nm"]["peak"], 8.2)
        self.assertGreater(s["max_by_metric"]["wrong_common_clock_difference_Nm"]["peak"], 5.09)
        self.assertGreater(s["max_by_metric"]["raw_vs_offline_smoothed_load_Nm"]["peak"], 22.7)
        self.assertLess(s["native_reference_max_Nm"], 1e-10)
        self.assertEqual(r["source_simulation_rows"], 0)
        self.assertEqual(r["source_measured_load_torque_rows"], 0)
        self.assertFalse(r["source_analysis_wrapper_verified"])
        self.assertTrue(r["data_license_unconfirmed"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_scientific_acceptance"])
