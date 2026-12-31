"""Source-locked transport geometry and bounded native result checks."""

import cmath
import json
import math
import os
import unittest
from pathlib import Path

from benchmarks import sun_vsinc_frame_transport as s


class SunFrameTest(unittest.TestCase):
    def test_transport_preserves_stationary_basis(self):
        w = 2.0 + 3j
        theta, future = .2, .4
        unchanged = w*cmath.exp(1j*(theta-future))
        q = s.geometry(w, theta, unchanged, future, unchanged, future)
        self.assertLess(q["preservation_error"], 1e-12)
        self.assertFalse(q["polarity_transition"])
        self.assertFalse(q["transported_mismatch"])
        self.assertTrue(q["untransported_mismatch"])
        self.assertFalse(q["predicted_mismatch"])
        changed = -unchanged
        r = s.geometry(w, theta, changed, future, unchanged, future)
        self.assertTrue(r["polarity_transition"])
        self.assertTrue(r["transported_mismatch"])
        self.assertTrue(r["predicted_mismatch"])
        with self.assertRaises(ValueError):
            s.transport(w, math.nan, future)
        with self.assertRaises(ValueError):
            s.experiment({}, "unreviewed")

    def test_wrong_source_rejected(self):
        with self.assertRaises(ValueError):
            s.check_frozen(Path(__file__).resolve(), Path(__file__).resolve())

    def test_actual_aggregate(self):
        paths = [os.environ.get(n) for n in (
            "OEAL_SUN_FRAME_PDF", "OEAL_SUN_FRAME_PRIOR", "OEAL_SUN_FRAME_RESULT")]
        if not all(paths):
            self.skipTest("operator-local exact source/prior/result required")
        _, prior = s.check_frozen(Path(paths[0]), Path(paths[1]))
        r = json.loads(Path(paths[2]).read_bytes())
        self.assertEqual(r["runner_sha256"], s.b.sha(Path(s.__file__).read_bytes()))
        self.assertEqual(r["frozen_result_sha256"], s.FROZEN_RESULT)
        self.assertEqual(prior["holds"], 40500)
        self.assertEqual((r["holds"], r["substeps"]), (4500, 36000))
        self.assertFalse(r["original_numerical_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
        a, b = r["rows"]
        for row, transitions in ((a,756),(b,432)):
            self.assertIsNone(row["stop"])
            self.assertLess(row["max_stationary_transport_error"], 1e-12)
            self.assertLess(row["native_reference_max_A"], 1e-7)
            self.assertEqual(row["counts"]["polarity_transition"], transitions)
            self.assertEqual(row["counts"]["transported_mismatch"], transitions)
            self.assertEqual(row["counts"]["untransported_mismatch"], 2250)
            self.assertEqual(row["counts"]["rotation_only_untransported"], 2250-transitions)
            self.assertEqual(row["counts"]["applied_circle_excess"], 0)
            self.assertEqual(row["counts"]["command_clip"], 0)
        self.assertEqual(a["counts"]["wd_guard"], 198)
        self.assertEqual(a["counts"]["estimate_clip"], 351)
        self.assertGreater(a["primary"]["phase_a"]["thd_2_20_percent"],
                           r["prior_controls"]["VSINC_50"]["phase_thd_2_20_percent"])
        self.assertLess(b["primary"]["phase_a"]["thd_2_20_percent"],
                        r["prior_controls"]["oracle_scalar_sample"]["phase_thd_2_20_percent"])
        self.assertGreater(b["primary"]["dq_tracking_rms_A"],
                           r["prior_controls"]["ESO_start"]["dq_tracking_rms_A"])


if __name__ == "__main__":
    unittest.main()
