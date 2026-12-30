"""BAM paper-era parameter/actual-log reproduction regression."""

import os
import unittest
from pathlib import Path

from benchmarks import frontier_bam_erob as b


class BAMUnitTests(unittest.TestCase):
    def test_source_required(self):
        with self.assertRaisesRegex(ValueError, "wrong source identity"):
            b.run(Path("missing-bam-source").absolute())

    def test_algorithm1_both_epochs(self):
        m = b.compile_kinematics()
        r = m.step(dict(tm=4.0, te=-2.0, tf=-1.0, j=2.0, q=0.1, v=0.2), m.initial_state)["outputs"]
        self.assertAlmostEqual(r["acc"], 0.5)
        self.assertAlmostEqual(r["vn"], 0.2005)
        self.assertAlmostEqual(r["qp"], 0.1 + 0.2 * b.DT + 0.25 * b.DT * b.DT)
        self.assertAlmostEqual(r["qc"] - r["qp"], 0.5 * b.DT * b.DT)

    def test_friction_negative_budget_and_gate(self):
        import numpy as np

        p = dict(friction_base=1.0, friction_viscous=2.0)
        v = np.array([-1.0, 1.0])
        zero = np.zeros(2)
        self.assertEqual(b.friction_budget(p, 1, zero, zero, v).tolist(), [3.0, 3.0])
        self.assertEqual(
            b.friction_budget(p, 1, zero, zero, v, signed_viscous=True).tolist(), [-1.0, 3.0]
        )


@unittest.skipUnless(os.getenv("OEAL_BAM_EROB_SOURCE"), "actual original source files required")
class BAMActualTests(unittest.TestCase):
    def test_full_original_log_archive(self):
        r = b.run(Path(os.environ["OEAL_BAM_EROB_SOURCE"]).resolve())
        self.assertEqual(r["actual_logs"], 60)
        self.assertEqual(r["samples"], 360060)
        self.assertEqual(r["mass_counts"]["14.92"], 4)
        self.assertEqual(r["disabled_samples"], 47989)
        self.assertGreater(r["measured_current_max_A"], 13.6)
        self.assertFalse(r["original_split_recovered"])
        self.assertTrue(r["fitted_R_absent"])
        o = r["results"]
        self.assertEqual(sum(x["ticks"] for x in o), 3240000)
        self.assertAlmostEqual(o[0]["mae_rad"], 0.0193021114993)
        self.assertAlmostEqual(o[5]["mae_rad"], 0.00841825513704)
        self.assertGreater(o[6]["mae_rad"], o[5]["mae_rad"])
        self.assertGreater(o[7]["mae_rad"], 0.043)
        self.assertGreater(o[8]["mae_rad"], 0.042)
        self.assertGreater(o[5]["signed_viscous_negative_budget_ticks"], 50000)
        self.assertGreater(o[5]["quadratic_gate_max_Nm"], 4)
        self.assertGreater(o[5]["instantaneous_positive_friction_power_ticks"], 34000)
        self.assertLess(max(x["discrete_free_speed_excess_rad_s"] for x in o), 1e-12)
        self.assertEqual(o[5]["compiler_probes"], 1000)
        self.assertLess(o[5]["compiler_max_abs"], 1e-12)
        self.assertGreater(o[5]["epoch_position_max_rad"], 5e-5)
        self.assertFalse(r["independent_hardware_acceptance"])
