"""Exercise independent verifier rejection paths against freshly produced raw arrays."""

import argparse
import unittest
from pathlib import Path

import numpy as np
from fixture import CONTRACT, TRACKING, groups, key, read
from verify import Reference, check_trace, load_trace, poles


class EvidenceChecks(unittest.TestCase):
    def setUp(self):
        self.hz, self.target, self.scale = 1050.0, -2.5, 1.25
        mode = "hu_return_edge"
        base = read(CONTRACT)
        self.cfg = {**dict(groups(base, "edge"))["holdout1050"], "actual_scale": self.scale}
        self.tracking = read(TRACKING)
        root = self.directory / "edge"
        tune = read(root / "manifest.json")["tuning"][str(self.hz)]["pi_tune_rad_s"]
        self.ref = Reference(self.cfg, self.hz, self.scale, mode, tune)
        case = key(self.hz, self.scale, mode, self.target)
        self.trace = load_trace(root / "traces" / (case + ".npz"))
        self.release = 2 * (self.cfg["pulse_ticks"] + self.cfg["pre_ticks"])

    def audit(self, z):
        return check_trace(z, self.cfg, self.ref, self.hz, self.target, self.tracking)

    def test_independent_release_edge_and_tracking(self):
        result = self.audit(self.trace)
        self.assertEqual(result["trigger_reason"], 2)
        self.assertTrue(result["joint_pass"])
        self.assertLessEqual(
            result["physical_first_band_entry_ticks"] * self.cfg["period_s"], result["recovery_s"]
        )

    def test_mutated_raw_channels_are_rejected(self):
        for name, at, delta in [
            ("t_s", 5, 1e-6),
            ("word_tick", 4, 1),
            ("word_slot", 4, -1),
            ("iq_ref_a", self.release, 1),
            ("end_iq_a", -1, 0.02),
            ("word_q_v", 19, 0.1),
            ("request_q_v", 19, 0.1),
            ("memory_d_v", 21, 0.1),
            ("applied_q_v", 13, 0.02),
            ("duty_a", 21, 0.005),
            ("return_active", self.release, -1),
            ("trigger_reason", self.release, -1),
            ("horizon_ticks", self.release, 1),
        ]:
            with self.subTest(name=name):
                z = {**self.trace, name: self.trace[name].copy()}
                z[name][at] = float(z[name][at]) + delta
                with self.assertRaises(ValueError):
                    self.audit(z)

    def test_common_mode_duty_and_incomplete_trace_are_rejected(self):
        z = {
            **self.trace,
            **{"duty_" + phase: self.trace["duty_" + phase] + 0.003 for phase in "abc"},
        }
        with self.assertRaisesRegex(ValueError, "PWM duty mismatch"):
            self.audit(z)
        with self.assertRaisesRegex(ValueError, "invalid samples"):
            self.audit({name: column[:-1] for name, column in self.trace.items()})

    def test_hidden_delay_state_and_stress_poles(self):
        mats = read(self.directory / "tick-jacobians.json")
        hz = 125.0
        cfg = read(CONTRACT)
        tune = read(self.directory / "manifest.json")["tuning"][str(hz)]["pi_tune_rad_s"]
        for mode in ("pi", "hu_dual"):
            for scale, expected in [(1, "stable"), (0.1, "unstable")]:
                with self.subTest(mode=mode, scale=scale):
                    ref = Reference(cfg, hz, scale, mode, tune)
                    mat = np.array(mats[key(hz, scale, mode)])
                    self.assertEqual(poles(ref, mat, cfg["checks"])["class"], expected)
                    mat[0, -2] += 0.01
                    with self.assertRaisesRegex(ValueError, "Jacobian mismatch"):
                        poles(ref, mat, cfg["checks"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    EvidenceChecks.directory = parser.parse_args().directory
    unittest.main(argv=[__file__], verbosity=2)
