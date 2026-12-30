import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import bam_erob_reversal_local as m

SOURCE = os.environ.get("OEAL_BAM_REVERSAL_SOURCE")


def fixture(disabled=False):
    d = np.zeros((480, 7))
    d[:, 5] = 1
    d[:, 6] = np.arange(len(d)) * m.DT
    d[:180, 1] = 0.2
    d[180:190, 1] = 0.0
    d[190:, 1] = -0.2
    if disabled:
        d[185, 5] = 0
    return d


class BamReversalTest(unittest.TestCase):
    def test_threshold_window_and_matched_control(self):
        d = fixture()
        windows, counts = m.events(0, "gain_only", d)
        self.assertEqual(counts["accepted"], 1)
        self.assertEqual(len(windows), 1)
        w = windows[0]
        self.assertEqual((w.start, w.stop, w.old_sign, w.crossing), (130, 240, 1, 190))
        self.assertEqual(m.first_opposite(d[w.start : w.stop + 1, 1], w.old_sign), 60)
        controls, gaps = m.match_controls(0, d, windows)
        self.assertEqual(len(controls), 1)
        c = controls[0]
        self.assertEqual(c.stop - c.start, w.stop - w.start)
        self.assertLess(c.stop, w.start)
        self.assertEqual(gaps, [0.0])
        self.assertIsNone(m.first_opposite(d[c.start : c.stop + 1, 1], 1))
        ww, cc = m.events(0, "gain_only", fixture(disabled=True))
        self.assertFalse(ww)
        self.assertEqual(cc["disabled"], 1)
        self.assertIsNone(m.first_opposite(np.array([0.2] * 20 + [-0.1] * 9 + [0.0]), 1))
        self.assertEqual(m.first_opposite(np.array([0.2] * 20 + [-0.1] * 10), 1), 20)
        self.assertEqual(m.final_direction(np.array([0.2] * 10), 1), "old_stable")
        self.assertEqual(m.final_direction(np.array([-0.2] * 10), 1), "opposite_stable")

    def test_independent_discrete_step(self):
        p = dict(kt=7.0, armature=0.8, friction_base=5.0, friction_viscous=8.0)
        q, v, d = m.step(0.1, 0.002, -1.0, 3.1, p, 1, "measured", m.source.compile_kinematics())
        self.assertTrue(np.isfinite([q, v]).all())
        self.assertLess(d["compiler_speed_error_rad_s"], 1e-9)
        self.assertLess(d["stop_torque_error_Nm"], 1e-9)
        self.assertLess(d["scalar_position_error_rad"], 1e-9)
        self.assertLess(d["free_speed_excess_rad_s"], 1e-9)
        with self.assertRaises(ValueError):
            m.step(0.1, float("nan"), 1.0, 3.1, p, 1, "measured")
        with self.assertRaises(ValueError):
            m.step(0.1, 0.1, 1.0, 3.1, p, 1, "invented")
        with self.assertRaises(ValueError):
            m.events(0, "gain_only", np.zeros((4, 7)))

    @unittest.skipUnless(SOURCE, "exact operator-local source required")
    def test_actual_reversal_and_control(self):
        r = m.run(SOURCE)
        self.assertEqual(r["all_log_inventory"]["accepted"], 180)
        self.assertEqual(r["all_log_inventory"]["disabled"], 19)
        self.assertEqual(r["heldout_inventory"]["accepted"], 66)
        self.assertEqual(r["heldout_inventory"]["disabled"], 5)
        self.assertEqual(r["heldout_event_logs"], 8)
        self.assertEqual(r["matched_control_windows"], 49)
        self.assertEqual(r["unmatched_event_windows"], 17)
        self.assertEqual(
            r["event_selection_sha256"],
            "f0eb9ff5571e52df827b0dc81d5d5191b594648462afa1eb9c78ae54227c08c3",
        )
        self.assertEqual(
            r["control_selection_sha256"],
            "1c15324aca9e1794eb4f5af1e77ffa3bda500160c2c4e024467107d8eef6e0d8",
        )
        expected = {
            "M1_measured": (61, 27),
            "M6_measured": (65, 33),
            "M6_wrong_demand": (65, 35),
            "M6_literal_quadratic": (65, 34),
            "M6_zero_friction": (60, 11),
        }
        for label, pair in expected.items():
            a = r["results"][label]["reversal"]
            b = r["results"][label]["matched_control"]
            self.assertEqual(a["completed"], 66)
            self.assertEqual((a["predicted_opposite_stable_event"], a["timely_within_10ms"]), pair)
            self.assertEqual(a["missing_opposite_stable_event"], 66 - pair[0])
            self.assertEqual(b["completed"], 49)
            self.assertEqual(b["false_opposite_stable_event"], 0)
            self.assertEqual(a["stats"]["ticks"], 8872)
            self.assertEqual(b["stats"]["ticks"], 6291)
            for d in (a, b):
                self.assertLess(max(d["max_independent_errors"].values()), 1e-9)
        p = r["paired_common_support_comparisons"]["M1_measured_vs_M6_measured"]["reversal"]
        self.assertEqual(p["common_completed"], 66)
        self.assertEqual(
            p["common_hits"] + p["only_a_hit"] + p["only_b_hit"] + p["neither_hit"], 66
        )
        self.assertEqual(
            p["b_lower_abs_delay"] + p["b_higher_abs_delay"] + p["equal_abs_delay"],
            p["common_hits"],
        )
        self.assertFalse(r["author_original_fit_membership_known"])
        self.assertFalse(r["actual_torque_measured"])
        self.assertFalse(r["hardware_acceptance"])

    @unittest.skipUnless(SOURCE, "exact operator-local source required")
    def test_wrong_source_identity(self):
        # Source loader rejects linked and wrong bytes before any simulation.
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "alias"
            p.symlink_to(Path(SOURCE).absolute(), target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "linked source root"):
                m.run(p)
            q = Path(root) / "bad"
            q.mkdir()
            with self.assertRaisesRegex(ValueError, "wrong source identity"):
                m.run(q)


if __name__ == "__main__":
    unittest.main()
