"""Actual optional exact-source replay and split/guard regression."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

AVAILABLE = importlib.util.find_spec("numpy") is not None
SOURCE = os.getenv("OEAL_MAI_SOURCE_ROOT")


@unittest.skipUnless(AVAILABLE, "optional NumPy unavailable")
class MaiCurrentAngleHoldoutTests(unittest.TestCase):
    def test_split_and_guard(self):
        from benchmarks import mai_current_angle_holdout as m

        self.assertEqual(len(m.G) * len(m.R) * len(m.H), 9180)
        self.assertTrue(all(i % 2 for i in (*m.G, *m.R, *m.H)))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            with self.assertRaises(ValueError):
                m.publish(p, p / "bad.json")
            with self.assertRaises(ValueError):
                m.publish(p, p.parent / "nonexistent-mai-check.json", verify_only=True)

    @unittest.skipUnless(
        SOURCE and importlib.util.find_spec("scipy"), "optional exact source and SciPy required"
    )
    def test_actual_source_and_replay(self):
        from benchmarks import mai_current_angle_holdout as m

        result = m.report(SOURCE)
        self.assertEqual(result["split"]["held_count"], 9180)
        self.assertEqual(result["split"]["seam_adjacent_APs"], 34)
        self.assertEqual(result["split"]["seam_excluded_APs"], 272)
        self.assertLess(result["scalar_coefficient_parity"], 1e-10)
        self.assertLess(result["native_voltage"]["max_parity_V"], 1e-10)
        self.assertEqual(result["native_voltage"]["conditional_bus_330V_circle_violations"], 0)
        for field, expected, worse in (
            ("Psid_mat", 0.00025889344, 19),
            ("Psiq_mat", 0.00037854041, 36),
            ("Torque_mat", 2.11105955, 94),
        ):
            r = result["fit"][field]
            self.assertAlmostEqual(r["harmonic_all"]["rmse"], expected, places=8)
            self.assertEqual(r["harmonic_worse_APs"] + r["exact_tie_APs"], worse)
            self.assertLess(r["harmonic_common_29"]["rmse"], r["linear_common_29"]["rmse"])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "result.json"
            m.publish(SOURCE, p)
            before = p.read_bytes()
            m.publish(SOURCE, p, verify_only=True)
            self.assertEqual(before, p.read_bytes())
            with self.assertRaises(FileExistsError):
                m.publish(SOURCE, p)
            p.write_bytes(before + b" ")
            with self.assertRaises(ValueError):
                m.publish(SOURCE, p, verify_only=True)
            self.assertEqual(p.read_bytes(), before + b" ")
