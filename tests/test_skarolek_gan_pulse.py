"""Exact source fixture, pulse omission and two-clock native differential tests."""

import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import skarolek_gan_pulse as s


class GanPulseTests(unittest.TestCase):
    def test_source_conventions(self):
        self.assertAlmostEqual(s.fit(1), 12.152)
        with self.assertRaises(ValueError):
            s.fit(1.1)
        with self.assertRaisesRegex(ValueError, "tie"):
            s.centered((0.0, 0.0, 0.0))
        d = (0.02, 0.5, 0.98)
        np.testing.assert_allclose(s.omit(d, 0.05, "dual"), [0, 0.5, 1])
        np.testing.assert_allclose(s.omit(d, 0.05, "literal_first"), [0, 0.5, 0.98])
        with self.assertRaisesRegex(ValueError, "equality"):
            s.omit((0.05, 0.5, 0.98), 0.05, "literal_first")
        with self.assertRaises(ValueError):
            s.omit(d, 0.6, "dual")
        mod = s.modulation()
        self.assertEqual(mod["unshifted_negative_cases"], 720)
        self.assertLess(mod["centered_plus_half_native_max"], 1e-12)
        self.assertLess(mod["independent_voltage_max_v"], 1e-10)
        self.assertGreater(mod["rows"][1]["literal_first_upper_short_slots"], 0)
        self.assertGreater(
            mod["rows"][3]["rms_voltage_error_v"], mod["rows"][1]["rms_voltage_error_v"]
        )

    def test_source_and_publication(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            out = p / "result.json"
            receipt = p / "result.receipt.json"
            wrong = p / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "identity"):
                s.pin(wrong, s.PDF)
            receipt.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                s.publish(out, b"new", b"new")
            self.assertFalse(out.exists())
            self.assertEqual(receipt.read_bytes(), b"existing")
            receipt.unlink()
            real = s.os.link

            def fail(p, t, **kwargs):
                if t == receipt:
                    receipt.write_bytes(b"late")
                return real(p, t, **kwargs)

            with patch.object(s.os, "link", side_effect=fail):
                with self.assertRaises(FileExistsError):
                    s.publish(out, b"result", b"receipt")
            self.assertFalse(out.exists())
            self.assertEqual(receipt.read_bytes(), b"late")
            self.assertFalse(list(p.glob(".gan-stage-*")))

    @unittest.skipUnless(
        os.environ.get("OEAL_GAN_PULSE_SOURCE") and os.environ.get("OEAL_GAN_PULSE_RESULT"),
        "operator-local exact GaN source and reviewed result required",
    )
    def test_actual_source_and_result(self):
        root = Path(os.environ["OEAL_GAN_PULSE_SOURCE"])
        self.assertEqual(len(s.pin(root / "source.pdf", s.PDF)), 7036479)
        source = s.source_figures(root)
        self.assertEqual(source["pwm_per_control"], 4)
        self.assertEqual(source["control_per_lut"], 2500)
        self.assertEqual(sum(x["baseline_in_guard"] for x in source["table"]), 7)
        self.assertEqual(sum(x["limited_in_guard"] for x in source["table"]), 9)
        self.assertEqual(sum(x["within_3px"] for x in source["lut"]), 6)
        self.assertFalse(source["source_thd_numeric_available"])
        r = json.loads(Path(os.environ["OEAL_GAN_PULSE_RESULT"]).read_text())
        self.assertFalse(r["scientific_acceptance"])
        self.assertEqual(len(r["intake"]["control_glyphs"]), 1)
        self.assertEqual(sum(x["native_hold_intervals"] for x in r["conditional"]), 31500)
        self.assertLess(max(x["independent_max_a"] for x in r["conditional"]), 1e-10)
        self.assertLess(max(x["flux_cancel_negative_check_max_a"] for x in r["conditional"]), 1e-10)
        self.assertGreater(
            r["conditional"][3]["final_period_rms_delta_current_a"],
            r["conditional"][1]["final_period_rms_delta_current_a"],
        )
        self.assertFalse(
            math.isclose(
                r["conditional"][1]["final_period_rms_delta_current_a"],
                r["conditional"][-1]["final_period_rms_delta_current_a"],
            )
        )


if __name__ == "__main__":
    unittest.main()
