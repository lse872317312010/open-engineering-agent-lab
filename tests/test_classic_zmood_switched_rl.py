import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.classic_zmood_switched_rl import run, simulate


class ClassicZmoodSwitchedRLTest(unittest.TestCase):
    def test_wrong_source_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            wrong = Path(work) / "wrong.pdf"
            wrong.write_bytes(b"not the source")
            with self.assertRaisesRegex(ValueError, "wrong source"):
                run(wrong)

    def test_native_switched_and_detuned(self):
        pi = simulate("pi", 10.0, 0)
        pr = simulate("pr", 10.0, 0)
        detuned = simulate("pr", 10.0, 0, 55.0)
        self.assertGreater(pi["fundamental_error_a"], 0.5)
        self.assertLess(pr["fundamental_error_a"], 1e-5)
        self.assertGreater(detuned["fundamental_error_a"], 0.1)
        for case in (pi, pr, detuned):
            self.assertLess(case["native_abc_max_a"], 1e-9)
            self.assertLess(case["pwm_dwell_mean_error_v"], 1e-9)
            self.assertLess(case["neutral_sum_max_a"], 1e-9)

    @unittest.skipUnless(os.environ.get("OEAL_ZMOOD_PDF"), "authorized source PDF not supplied")
    def test_source_full_matrix(self):
        result = run(os.environ["OEAL_ZMOOD_PDF"])
        self.assertEqual(len(result["cases"]), 15)
        self.assertFalse(result["hardware_acceptance"])
        negative = next(
            c
            for c in result["cases"]
            if c["mode"] == "pr" and c["kp_v_per_a"] == 58 and c["delay_samples"] == 1
        )
        self.assertLess(negative["fundamental_error_a"], 0.1)
        self.assertGreater(negative["residual_peak_to_peak_a"], 10)
        self.assertGreater(negative["waveform_rms_error_a"], 1)
        self.assertGreater(negative["clipped_ticks"], 900)
