import importlib.util
import math
import os
import unittest
from pathlib import Path

from benchmarks import classic_haddadin_fig6_momentum as m


class Contract(unittest.TestCase):
    def test_constant_ramp(self):
        self.assertAlmostEqual(m.advance(0.0, 10.0, 10.0, 0.01, 150.0), 10 * (1 - math.exp(-1.5)))
        # Initial state already follows a stationary affine ramp with constant lag.
        self.assertAlmostEqual(m.advance(1.0, 2.0, 5.0, 0.02, 150.0), 4.0)
        with self.assertRaises(ValueError):
            m.advance(0.0, 0.0, 1.0, 0.0, 150.0)

    def test_missing(self):
        with self.assertRaises(ValueError):
            m.exact(Path("/missing"), m.ARCHIVE)

    @unittest.skipUnless(
        importlib.util.find_spec("fitz") and os.getenv("OEAL_HADDADIN_ARCHIVE"),
        "exact private source and optional vector decoder required",
    )
    def test_actual(self):
        r = m.replay(Path(os.environ["OEAL_HADDADIN_ARCHIVE"]))
        self.assertEqual(r["comparisons"], 34)
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["actual_robot_dynamics_known"])
        good = r["outcomes"]["source_gain_150"]
        self.assertLess(good["max_native_reference_error_Nm"], 1e-8)
        self.assertEqual(good["overlap_count"], 34)
        self.assertEqual(
            [
                r["outcomes"][k]["overlap_count"]
                for k in (
                    "wrong_gain_15",
                    "wrong_sign",
                    "two_ms_late_input",
                    "conditional_disturbance_half_Nm",
                )
            ],
            [4, 10, 16, 2],
        )
