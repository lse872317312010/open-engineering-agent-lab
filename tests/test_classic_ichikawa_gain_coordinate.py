import os
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.classic_ichikawa_gain_coordinate import ramp, run, source_verify


class GainCoordinate(unittest.TestCase):
    def test_domain(self):
        with self.assertRaises(ValueError):
            ramp(-500.,500.,1.)
        with self.assertRaises(ValueError):
            source_verify(Path("/missing"))

    def test_source_priority(self):
        with patch("benchmarks.classic_ichikawa_gain_coordinate.ramp") as native:
            with self.assertRaises(ValueError):
                run(Path("/missing"))
            native.assert_not_called()

    @unittest.skipUnless(os.environ.get("OEAL_ICHIKAWA_PDF"),"exact authorized source")
    def test_actual(self):
        r=run(Path(os.environ["OEAL_ICHIKAWA_PDF"]))
        self.assertEqual(len(r["cases"]),12)
        for c in r["cases"]:
            self.assertGreater(c["literal_gain_coordinate_error_per_HA_rad_s"],.01)
            self.assertLess(c["chain_rule_coordinate_error_per_HA_rad_s"],1e-10)
            self.assertLess(c["native_reference_error_normalized_rad_s"],1e-6)
            self.assertLess(c["literal_scalar_difference_parity_rad_s"],1e-6)
            self.assertGreater(c["direct_EEMF_amplitude_lag_per_Wb_rad_s"],0.)
            self.assertEqual(c["sample_update_with_remap_jump_per_HA_rad_s"],0.)
        self.assertLess(r["constant_speed_negative"]["literal_gain_coordinate_error_per_HA_rad_s"],
                        1e-10)
        self.assertEqual(sum(x["strict_damping"] for x in r["frozen_pole_guards"]),3)
