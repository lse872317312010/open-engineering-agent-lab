import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import liu_test3_archived_receipt as m

TRACK = os.getenv("OEAL_LIU_TEST3_TRACK")
SOURCE = os.getenv("OEAL_LIU_TEST3_SOURCE")
DISPLAY = os.getenv("OEAL_LIU_TEST3_DISPLAY")


class LiuArchivedTest3(unittest.TestCase):
    def test_guards_and_reference(self):
        self.assertEqual(m.reference(0.0, 5.0), [0.0, 0.0, 0.0])
        self.assertAlmostEqual(m.reference(5.0, 5.0)[2], 30 * 6.283185307179586)
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.zip"
            bad.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.archive(bad, m.ZIP)
        with patch.object(m, "checks") as local:
            with self.assertRaises(ValueError):
                m.run("/missing", "/missing", "/missing")
            local.assert_not_called()

    @unittest.skipUnless(TRACK and SOURCE and DISPLAY, "exact reviewed three archives")
    def test_actual(self):
        r = m.run(TRACK, SOURCE, DISPLAY)
        self.assertEqual(r["new_native_steps"], 0)
        self.assertFalse(r["full_grid_digest_recomputed"])
        self.assertFalse(r["prior_archive_code_executed"])
        self.assertEqual(len(r["rows"]), 9)
        primary = [v for v in r["rows"] if v["primary"]]
        self.assertEqual(len(primary), 6)
        self.assertEqual(sum(v["peak_rounding_match"] for v in primary), 0)
        self.assertEqual(sum(v["settle_rounding_match"] for v in primary), 4)
        self.assertEqual(sum(v["display_comparisons"][0]["peak_in_display"] for v in primary), 1)
        self.assertEqual(sum(v["display_comparisons"][1]["peak_in_display"] for v in primary), 4)
        self.assertEqual(
            sum(v["display_comparisons"][1]["settling_in_display"] for v in primary), 4
        )
        for v in r["rows"]:
            d = v["diagnostics"]
            if v["mode"] == "average":
                self.assertEqual(
                    (d["retained_rows"], d["adjacent_pairs"], d["fully_covered_flux_pairs"]),
                    (1193, 240, 240),
                )
                self.assertLess(d["max_residual"]["flux_V"], 1e-7)
            else:
                self.assertEqual(
                    (
                        d["retained_rows"],
                        d["adjacent_pairs"],
                        d["fully_covered_flux_pairs"],
                        d["gate_rows"],
                        d["complete_sampled_carriers"],
                    ),
                    (2169, 1215, 1214, 7038, 1006),
                )
                self.assertLess(d["max_residual"]["flux_V"], 0.004)
                self.assertLess(d["max_residual"]["momentum_Nm"], 0.002)
                self.assertLess(d["max_residual"]["carrier_mean"], 1.2e-8)
