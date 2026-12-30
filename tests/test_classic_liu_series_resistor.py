import os
import unittest

from benchmarks import classic_liu_series_resistor as m


class LiuSeriesResistorTests(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaises((OSError, ValueError)):
            m.run(__file__)

    @unittest.skipUnless(os.getenv("OEAL_LIU_PDF"), "exact manuscript required")
    def test_source_step(self):
        result = m.run(os.environ["OEAL_LIU_PDF"])
        a, b, c = result["rows"]
        self.assertEqual(sum(x["native_ticks"] for x in (a, b, c)), 5472)
        self.assertEqual(result["series_vs_winding_terminal_max"], 0.0)
        self.assertAlmostEqual(
            b["terminal_fit"]["a10_R"] - b["motor_fit"]["a10_R"], 0.414, places=12
        )
        self.assertAlmostEqual(b["winding_heat_W"] + b["external_heat_W"], c["winding_heat_W"])
        self.assertGreater(c["winding_heat_W"] / b["winding_heat_W"], 2.0)
        self.assertLess(max(max(x["max_independent_state_error"]) for x in (a, b, c)), 1e-6)
        self.assertGreater(abs(b["terminal_fit"]["a10_R"] - 0.792), 0.01)
        self.assertFalse(result["hardware_acceptance"])
        for r, expected in zip(result["equilibrium_reference"], (0.373, 0.787), strict=True):
            self.assertAlmostEqual(r["a10_R"], expected, places=11)
