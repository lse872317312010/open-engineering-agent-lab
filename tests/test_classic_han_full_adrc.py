import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.classic_han_full_adrc import (
    alternative_fhan,
    case,
    disturbance_segments,
    eso,
    run,
)
from benchmarks.classic_han_td_reachability import fhan


class ClassicHanFullADRCTest(unittest.TestCase):
    def test_source_identity(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong source"):
                run(p)

    def test_independent_fhan_and_eso(self):
        for variant in ("printed", "dimensional"):
            for x in (-1.0, -0.001, 0.0, 0.001, 1.0):
                for v in (-1.0, 0.0, 1.0):
                    self.assertAlmostEqual(
                        fhan(x, v, 20.0, 0.008, variant),
                        alternative_fhan(x, v, 20.0, 0.008, variant),
                        places=12,
                    )
        for y in (-0.01, 0.0, 0.01):
            a = eso((0.001, 0.001, 1.0), y, 2.0, 0.002, 1.0)
            b = eso((0.001, 0.001, 1.0), y, 2.0, 0.002, 1.0, oracle=True)
            for x, z in zip(a, b, strict=True):
                self.assertAlmostEqual(x, z, places=12)

    def test_source_disturbance_split(self):
        segments = disturbance_segments(6.282, 0.002)
        self.assertEqual(len(segments), 2)
        self.assertEqual([s[2] for s in segments], [1.0, -1.0])
        self.assertAlmostEqual(sum(b - a for a, b, _ in segments), 0.002)

    def test_nominal_and_raw_port_negative(self):
        nominal = case("dimensional", "predict")
        failed = case("dimensional", "predict", limit=2.0, feedback="raw")
        self.assertFalse(nominal["terminated_scope_exceeded"])
        self.assertLess(nominal["terminal_rms"], 1e-6)
        self.assertTrue(failed["terminated_scope_exceeded"])
        self.assertIsNone(failed["terminal_rms"])
        self.assertGreater(failed["clipped_ticks"], 1000)
        self.assertLess(max(failed["same_input_plant_position_speed_max"]), 1e-9)

    @unittest.skipUnless(os.getenv("OEAL_HAN_PDF"), "authorized source PDF required")
    def test_source_matrix(self):
        r = run(os.environ["OEAL_HAN_PDF"])
        cases = r["cases"]
        self.assertEqual(len(cases), 16)
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(sum(c["native_steps"] for c in cases), 65222)
        self.assertGreater(cases[4]["terminal_rms"], 0.7)
        self.assertLess(cases[10]["terminal_rms"], 1e-6)
        self.assertGreater(cases[6]["independent_plant_state_max"], 0.1)
        self.assertGreater(cases[14]["tracking_rms"], 1.0)
        self.assertTrue(cases[15]["terminated_scope_exceeded"])
        for c in cases:
            self.assertLess(c["independent_local_max"], 1e-8)
            self.assertLess(max(c["same_input_plant_position_speed_max"]), 1e-9)
