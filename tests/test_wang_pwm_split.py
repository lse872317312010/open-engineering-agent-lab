"""Source-bound PWM component checks: not author closed-loop validation."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from benchmarks.wang_pwm_split import half_wave, phase_order, probe, voltage


class WangPWMTest(unittest.TestCase):
    def test_interpretation_and_edge_negative(self):
        report = probe()
        m = report["metrics"]
        self.assertEqual(len(report["cases"]), 432)
        self.assertGreater(m["printed_literal"]["mean_voltage_error_max_v"], 170)
        self.assertLess(m["candidate"]["mean_voltage_error_max_v"], 1e-10)
        self.assertEqual(m["candidate"]["fixed_rank_max_edges"], 6)
        self.assertEqual(m["candidate"]["changed_rank_max_edges"], 8)
        self.assertEqual(m["candidate"]["fixed_rank_phase_a_deviation_improved"], 30)
        self.assertEqual(m["candidate"]["fixed_rank_phase_a_deviation_worsened"], 42)
        self.assertEqual(report["closed_loop_admission"], "blocked")

    def test_cli_help_and_usage_do_not_write_a_witness(self):
        root = Path(__file__).resolve().parents[1]
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(root), str(root / "src")]))
        for args, status in ((["--help"], 0), (["-h"], 0), ([], 2), (["--wrong"], 2)):
            with self.subTest(args=args), tempfile.TemporaryDirectory() as tmp:
                result = subprocess.run(
                    [sys.executable, "-m", "benchmarks.wang_pwm_split", *args],
                    env=env, cwd=tmp, capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, status)
                self.assertIn("usage:", result.stderr if status else result.stdout)
                self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_invalid_duty_rejected(self):
        for bad in ((0., .5, .9), (.2, .2, .9), (-.2, .5, .9), (.9, .7, 1.1)):
            with self.assertRaises(ValueError):
                phase_order(bad)

    def test_common_mode_does_not_change_voltage(self):
        self.assertAlmostEqual(abs(voltage((.2, .5, .8))-voltage((.3, .6, .9))), 0.)
        with self.assertRaises(ValueError):
            half_wave((.1, .4, .9), {}, "unknown")


if __name__ == "__main__":
    unittest.main()
