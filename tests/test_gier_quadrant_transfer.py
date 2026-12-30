"""Exact actual Gier reflection source witness, no raw data committed."""
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import gier_quadrant_transfer as m

LOCAL = all(os.getenv(k) for k in ("OEAL_GIER_PDF", "OEAL_GIER_EXPERIMENT", "OEAL_GIER_FEM"))


class TransferTests(unittest.TestCase):
    def test_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d).resolve()/"result"
            m.publish(p,b"reviewed",False)
            m.publish(p,b"reviewed",True)
            with self.assertRaises(ValueError):
                m.publish(p,b"alter",False)
            with self.assertRaises(ValueError):
                m.publish(p,b"alter",True)
            with self.assertRaises(ValueError):
                m.exact(p,8,"0"*64)
            link = p.with_name("link")
            link.symlink_to(p)
            with self.assertRaises(ValueError):
                m.exact(link,8,m.sha(b"reviewed"))

    @unittest.skipUnless(LOCAL,"exact local source assets absent")
    def test_actual_measured_transfer(self):
        r = m.analyze(os.environ["OEAL_GIER_PDF"],os.environ["OEAL_GIER_EXPERIMENT"],
                      os.environ["OEAL_GIER_FEM"])
        self.assertEqual(r["source_measurement_rows"],2084)
        for p, expected in zip(r["conditional_pairs"],(1.8363814208582867,4.05956553626547),
                               strict=True):
            self.assertEqual(p["paired_count"],495)
            self.assertEqual(p["target_actual_outside_250A_count"],5)
            self.assertEqual(p["target_nominal_outside_250A_count"],5)
            self.assertEqual(p["target_both_inside_250A_count"],490)
            self.assertLess(p["native_independent_FEM_max_gap_Wb"],1e-12)
            modes = p["modes"]
            self.assertAlmostEqual(modes["reflection"]["torque_vs_target_measured_Nm"]["rms"],
                                   expected)
            self.assertGreater(modes["wrong_q_parity"]["torque_vs_target_measured_Nm"]["rms"],160)
            self.assertGreater(modes["reflection_train_no_R"]["torque_vs_target_measured_Nm"]
                               ["rms"],60)
            self.assertLess(modes["target_full_FEM"]["torque_vs_target_measured_Nm"]["rms"],
                            expected)
        for k in ("target_flux_is_direct_measured_truth",
                  "reflection_is_author_identification_procedure",
                  "author_dynamic_voltage_or_speed_trajectory_recovered","physical_cause_identified",
                  "full_paper_acceptance","hardware_acceptance"):
            self.assertFalse(r[k])
