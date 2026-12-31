"""Bounded conditional delay and coefficient confounding, no source trial replay."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import armstrong_delay_identifiability as m


class ArmstrongDelayIdentifiability(unittest.TestCase):
    def test_known_positive_ramp_and_offset(self):
        r = m.report()
        self.assertEqual(r["compiled_static_projections"], 64)
        self.assertLess(r["independent_rational_max_difference"], 1e-12)
        self.assertEqual(r["cases"][0]["reference_overlap_delay_ticks"]["0.01"], list(m.LAGS))
        self.assertEqual(r["cases"][1]["reference_overlap_delay_ticks"]["0.01"], [5])
        self.assertEqual(r["cases"][1]["reference_overlap_delay_ticks"]["0.05"], list(range(3, 10)))
        self.assertEqual(r["cases"][3]["reference_overlap_delay_ticks"]["0.05"], [5])
        self.assertEqual(r["cases"][4]["reference_overlap_delay_ticks"]["0.05"], [4, 5, 6])
        for x in r["coefficient_offset_nonuniqueness"]:
            self.assertLess(abs(x["training_residual_N"]), 1e-12)
            if x["delay_ticks"] != 5:
                self.assertTrue(
                    all(
                        abs(y["shifted_minus_reference_N"]) > 0.04 for y in x["held_distinct_ramps"]
                    )
                )
        self.assertEqual(len(r["negative_guards"]), 7)
        self.assertFalse(r["historical_pdf_reverified"])
        self.assertFalse(r["historical_receipt_loaded"])
        self.assertFalse(r["native_dynamic_replay"])
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])

    def test_wrong_case(self):
        with self.assertRaises(ValueError):
            m.history(4.0, 5)
        with self.assertRaises(ValueError):
            m.history(0.5, 1)

    def test_atomic(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            p = root / "result.json"
            with patch.object(m, "report", return_value={"ok": True}):
                m.publish(p)
                m.publish(p, True)
                with self.assertRaises(FileExistsError):
                    m.publish(p)
                p.write_text("wrong")
                with self.assertRaises(ValueError):
                    m.publish(p, True)
                link = root / "alias.json"
                link.symlink_to(p)
                with self.assertRaises(ValueError):
                    m.publish(link, True)
                with patch.object(m.os, "link", side_effect=OSError("forced")):
                    with self.assertRaises(OSError):
                        m.publish(root / "failed.json")
            self.assertFalse((root / "failed.json").exists())
            self.assertFalse(list(root.glob(".armstrong-delay-stage-*")))
