import os
import unittest

from benchmarks import classic_jansen_pwm_clock as m


class JansenPwmClockTests(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            m.run(__file__)

    @unittest.skipUnless(os.getenv("OEAL_JANSEN_PDF"), "exact source absent")
    def test_source_clocks(self):
        result = m.run(os.environ["OEAL_JANSEN_PDF"])
        a, b, c, d, e, z = result["rows"]
        self.assertEqual(
            result["source_clocks_hz"], dict(injection=500, observer=16000, pwm=3400, IFO=500)
        )
        self.assertEqual(sum(row["observer_samples"] for row in result["rows"]), 19200)
        self.assertLess(max(row["max_native_exact_error_A"] for row in result["rows"]), 1e-10)
        self.assertLess(a["window_max_angle_error_deg"], 1.1)
        self.assertGreater(b["window_max_angle_error_deg"], 6)
        self.assertLess(c["angle_error_deg"] * b["angle_error_deg"], 0)
        self.assertGreater(d["angle_error_deg"], 9)
        self.assertGreater(e["angle_error_deg"], 16)
        self.assertIsNone(z["angle_error_deg"])
        self.assertLess(z["continuous_negative_A"], 1e-15)
        self.assertGreater(z["coherent_negative_A"], 1e-3)
        self.assertGreater(
            min(row["invalid_direct_IFO_decimated_A"] for row in result["rows"]), 0.27
        )
        self.assertFalse(result["hardware_acceptance"])
