import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.classic_colgate_unilateral import case, run


class ColgateUnilateralNativeTest(unittest.TestCase):
    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong source"):
                run(p)

    def test_source_quantizer_and_filter(self):
        lo = case(0.001, 8000, False, True)
        hi = case(0.001, 900000, False, True)
        clipped = case(0.001, 900000, False, True, "compressive")
        self.assertAlmostEqual(lo["source_one_count_velocity_increment_rad_s"], math.pi / 4)
        self.assertGreater(lo["tail_angle_pp_rad"], 50 * hi["tail_angle_pp_rad"])
        self.assertGreater(hi["positive_torque"], 0)
        self.assertEqual(clipped["positive_torque"], 0)
        self.assertLess(max(lo["same_input_position_speed_max"]), 1e-9)

    def test_slow_clock_negative(self):
        trial = case(0.01, 8000, False, False)
        self.assertIsNotNone(trial["terminated_scope_exceeded"])
        self.assertIsNone(trial["tail_angle_pp_rad"])
        self.assertGreater(trial["max_port_energy_excess_after_physical_dissipation_j"], 10)

    @unittest.skipUnless(os.getenv("OEAL_COLGATE_PDF"), "authorized exact source required")
    def test_source_full_matrix(self):
        result = run(os.environ["OEAL_COLGATE_PDF"])
        rows = result["cases"]
        self.assertEqual(len(rows), 21)
        self.assertEqual(sum(c["native_steps"] for c in rows), 436288)
        self.assertEqual(sum(c["control_ticks"] for c in rows), 25068)
        self.assertFalse(result["hardware_acceptance"])
        self.assertFalse(result["original_scientific_acceptance"])
        self.assertEqual(sum(c["terminated_scope_exceeded"] is not None for c in rows), 4)
        self.assertLess(abs(rows[9]["tail_angle_pp_rad"] - rows[-1]["tail_angle_pp_rad"]), 1e-6)
        self.assertLess(
            rows[-1]["max_energy_balance_error_j"], rows[9]["max_energy_balance_error_j"]
        )
        self.assertGreater(rows[2]["max_port_energy_excess_after_physical_dissipation_j"], 0.05)
        self.assertGreater(rows[9]["max_port_energy_excess_after_physical_dissipation_j"], 0.5)
        for c in rows:
            self.assertLess(c["model_compiled_eq2_max_nm"], 1e-10)
            self.assertLess(c["same_input_position_speed_max"][0], 1e-6)
            self.assertLess(c["same_input_position_speed_max"][1], 1e-4)
