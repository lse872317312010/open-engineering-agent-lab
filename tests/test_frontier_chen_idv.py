import importlib.util
import math
import os
import unittest
from pathlib import Path

from benchmarks import frontier_chen_idv as c


class ChenIDVTest(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaisesRegex(ValueError,"exact unlinked"):
            c.source(Path(__file__))

    def test_geometry_and_domain(self):
        r=c.geometry(c.model())
        self.assertEqual(r["cases"],2880)
        self.assertEqual(r["literal_atan_wrong_sector"],1440)
        self.assertEqual(r["mean_error_worse_than_best_single"],156)
        self.assertEqual(r["source_duty_suboptimal_same_pair"],2880)
        self.assertEqual(sum(x["worse_than_single"] for x in r["by_radius"]
                            if x["radius_v"]<=c.VDC/math.sqrt(3)),54)
        self.assertGreater(r["within_linear_circle_witness"]["excess_v2"],1.)
        self.assertLess(r["source_surrogate_reference_max"],1e-12)
        self.assertLess(r["actual_cross_term_reconstruction_max_v2"],1e-12)
        self.assertEqual(sum(r["physical_segment_count_histogram"].values()),2880)
        self.assertEqual(r["physical_segment_count_histogram"],{"3":2880})
        self.assertEqual(sum(r["coalesced_segment_count_histogram"].values()),2880)
        for z in (0j,complex(math.inf,1.)):
            with self.assertRaises(ValueError):
                c.sector(z)
        with self.assertRaises(ValueError):
            c.sector(1j,literal=True)
        with self.assertRaises(ValueError):
            c.expansion(2,-.1)

    def test_incremental_speed_term(self):
        r=c.incremental(c.model())
        self.assertLess(r[0]["prediction_error_v"],1e-12)
        self.assertGreater(r[2]["prediction_error_v"],.079)
        self.assertTrue(all(x["corrected_identity_error_v"]<1e-12 for x in r))

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"native PMSM requires NumPy")
    def test_native_segmented_holds(self):
        r=c.native(c.model())
        self.assertEqual(r["native_periods"],144)
        self.assertEqual(r["physical_segments"],432)
        self.assertEqual(r["native_substeps"],3456)
        self.assertAlmostEqual(r["source_iq_equilibrium_a"],9.070294784580499)
        self.assertTrue(all(x["physical_segments"]==3 for x in r["rows"]))
        self.assertLess(max(x["independently_checked_hold_error_a"] for x in r["rows"]),4e-12)
        self.assertLess(max(x["voltage_mean_identity_v"] for x in r["rows"]),1e-12)
        self.assertGreater(max(x["forward_reverse_terminal_gap_a"] for x in r["rows"]),.03)

    @unittest.skipUnless(os.environ.get("OEAL_CHEN_IDV_PDF"),"operator-local exact PDF required")
    def test_exact_source_tables(self):
        r=c.source(os.environ["OEAL_CHEN_IDV_PDF"])
        self.assertEqual(r["source_period_us"],66.67)
        self.assertEqual(r["table4_experimental"][-1],[3,"IDV-IMPVC-AFFRLS",.04,9.15,.3])
        self.assertEqual(r["table3_simulation"][0],[.04,.75,7.08,.08])
        self.assertAlmostEqual(r["nominal_torque_reduction_percent"],60)
        self.assertEqual(r["sector_zeros"],list(c.ZEROS))


if __name__=="__main__":
    unittest.main()
