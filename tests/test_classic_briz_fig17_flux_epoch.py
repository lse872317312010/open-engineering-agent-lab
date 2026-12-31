import os
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import classic_briz_fig17_flux_epoch as m


class BrizFluxEpoch(unittest.TestCase):
    def test_domain_and_source_priority(self):
        with self.assertRaises(ValueError):
            m.trajectory(50, "classic", m.MODES[0], 4)
        with self.assertRaises(ValueError):
            m.matrices(1., 0., "unknown")
        with patch.object(m, "trajectory") as native:
            with self.assertRaises(ValueError):
                m.run(Path("/missing"))
            native.assert_not_called()

    @unittest.skipUnless(os.getenv("OEAL_BRIZ_FIG17_ARCHIVE"), "exact prior archive")
    def test_actual(self):
        r = m.run(Path(os.environ["OEAL_BRIZ_FIG17_ARCHIVE"]))
        self.assertFalse(r["source_pdf_reverified"])
        self.assertFalse(r["prior_archive_replay"])
        self.assertFalse(r["actual_flux_observer_replayed"])
        self.assertTrue(r["same_state_sign_negative_checked"])
        self.assertEqual(len(r["cases"]), 4)
        for c in r["cases"]:
            self.assertEqual([v["mode"] for v in c["rows"]], list(m.MODES))
            for v in c["rows"]:
                self.assertLess(v["fine"]["max_native_reference_current_A"], 3e-9)
                self.assertLess(v["refinement_current_error_A"], 4e-8)
                self.assertFalse(v["minimum_within_prior_display_margin"])
            self.assertEqual(c["rows"][0]["max_q_delta_from_instantaneous_A"], 0.)
            self.assertLess(c["rows"][-1]["max_q_delta_from_instantaneous_A"], .104)
            self.assertGreater(c["rows"][-1]["max_sampled_cancellation_residual_V"],
                               c["rows"][1]["max_sampled_cancellation_residual_V"])
