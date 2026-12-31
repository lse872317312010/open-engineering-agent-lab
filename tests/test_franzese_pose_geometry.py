"""Franzese exact pose-file geometry and independent ordered matching negatives."""

import itertools
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import franzese_pose_geometry as m


class FranzesePoseTests(unittest.TestCase):
    def test_ordered_match_against_independent_enumeration(self):
        # Count distinct monotone edge sequences, not duplicated skip paths.
        for bits in range(1 << 9):
            mask = np.array([bool(bits & (1 << i)) for i in range(9)]).reshape(3, 3)
            nodes = [tuple(int(v) for v in x) for x in np.argwhere(mask)]
            choices = []
            for n in range(4):
                for seq in itertools.combinations(nodes, n):
                    if all(a[0] < b[0] and a[1] < b[1] for a, b in zip(seq, seq[1:], strict=False)):
                        choices.append(seq)
            count = max(map(len, choices))
            optimal = [x for x in choices if len(x) == count]
            actual = m.monotonic(mask)
            self.assertEqual(actual["matched"], count)
            self.assertEqual(actual["optimal_sequence_count"], len(optimal))
            self.assertEqual(actual["representative"], list(min(optimal)))
        # Identical pose candidates: two choices for each q, cannot assert a unique time.
        mask = np.array([[True, True, False], [False, True, True]])
        actual = m.monotonic(mask)
        self.assertEqual(actual["matched"], 2)
        self.assertEqual(actual["optimal_sequence_count"], 3)

    def test_orientation_and_frame_negative(self):
        wxyz = np.array([np.sqrt(0.5), 0, 0, np.sqrt(0.5)])
        r = m.quat_matrix(wxyz, "wxyz")
        np.testing.assert_allclose(r, [[0, -1, 0], [1, 0, 0], [0, 0, 1]], atol=1e-14)
        np.testing.assert_allclose(m.quat_matrix(-wxyz, "wxyz"), r, atol=1e-14)
        np.testing.assert_allclose(m.quat_matrix(wxyz[[1, 2, 3, 0]], "xyzw"), r, atol=1e-14)
        for q in [np.zeros(4), np.zeros(3), np.array([np.nan, 0, 0, 0])]:
            with self.assertRaises(ValueError):
                m.quat_matrix(q, "xyzw")
        t = np.eye(4)[None, :, :]
        t[0, :3, :3] = r
        p = np.array([[0.0, 0.0, 0.0, *wxyz]])
        pos, rot = m.errors(t, p, "wxyz")
        self.assertEqual(pos[0, 0], 0.0)
        self.assertLess(rot[0, 0], 1e-14)
        _, wrong = m.errors(t, p, "xyzw")
        self.assertGreater(wrong[0, 0], 1.0)

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "source"
            source.mkdir()
            with self.assertRaises(ValueError):
                m.assets(source)
            result = root / "result.json"
            with patch.object(m, "report", return_value={"ok": True}):
                m.publish(source, result)
                m.publish(source, result, verify_only=True)
                with self.assertRaises(FileExistsError):
                    m.publish(source, result)
                with self.assertRaises(ValueError):
                    m.publish(source, source / "new.json")
                with self.assertRaises(ValueError):
                    m.publish(source, source / ".." / "new.json")
                link = root / "link"
                link.symlink_to(result)
                with self.assertRaises(ValueError):
                    m.publish(source, link, verify_only=True)
                with patch.object(m.os, "link", side_effect=OSError("failure")):
                    with self.assertRaises(OSError):
                        m.publish(source, root / "failed.json")
                self.assertFalse((root / "failed.json").exists())
                self.assertFalse(any(x.name.startswith(".franzese-stage-") for x in root.iterdir()))

    @unittest.skipUnless(
        os.getenv("OEAL_FRANZESE_SOURCE"), "exact author private-local inputs absent"
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_FRANZESE_SOURCE"]))
        s = r["summary"]
        self.assertEqual(r["source_q_rows"], 199)
        self.assertEqual(r["source_pose_like_rows"], 204)
        self.assertEqual(r["native_transform_products"], 4378)
        self.assertLess(r["independent_translation_max_m"], 1e-12)
        self.assertLess(r["independent_rotation_matrix_max"], 1e-12)
        self.assertEqual(
            [x["nominal_tcp_wxyz_primary"]["matched"] for x in r["cases"]], [28, 28, 28, 28, 41, 28]
        )
        self.assertEqual(s["primary_matched"], 181)
        self.assertEqual(s["strict_matched"], 82)
        self.assertEqual(s["primary_same_index"], 169)
        self.assertEqual(s["primary_skip_first_q_only_same_index"], 0)
        self.assertEqual(s["primary_unmatched_q"], 18)
        self.assertEqual(s["primary_unmatched_pose"], 23)
        self.assertEqual(s["primary_q_with_pos_but_no_joint_candidate"], 14)
        self.assertEqual(s["primary_pose_with_pos_but_no_joint_candidate"], 14)
        self.assertEqual(s["primary_optimal_sequence_product"], 1)
        self.assertEqual(s["other_alternative_count"], 90)
        self.assertEqual(s["other_alternative_matched"], 0)
        self.assertLess(s["nominal_selected"]["position_max_m"], 0.0001)
        self.assertGreater(s["calibrated_on_nominal_selected"]["position_rms_m"], 0.009)
        self.assertEqual(r["source_timestamp_rows"], 0)
        self.assertEqual(r["independent_external_pose_rows"], 0)
        self.assertFalse(r["source_pose_producer_frame_documented"])
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
