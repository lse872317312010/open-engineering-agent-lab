"""Independent coherence, native short hold and exclusive output checks."""
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import cui_inverter_harmonics as b


class CuiInverter(unittest.TestCase):
    def test_coherence(self):
        t = np.arange(3000)*b.TS
        x = 10*np.sin(b.W*t)+.5*np.sin(5*b.W*t)+.2*np.cos(7*b.W*t)
        r = b.spectrum(x)
        self.assertAlmostEqual(r["fundamental_or_dc"], 10)
        self.assertAlmostEqual(r["fifth_percent"], 5)
        self.assertAlmostEqual(r["seventh_percent"], 2)
        self.assertAlmostEqual(r["thd_harmonics_percent"], math.sqrt(29))
        q = b.spectrum(1000+36*np.cos(6*b.W*t), torque=True)
        self.assertAlmostEqual(q["thd_harmonics_percent"], 3.6)
        self.assertAlmostEqual(q["sixth_percent"], 3.6)
        self.assertGreater(b.spectrum(x[:2800], coherent=False)["bin_vs_exact_frequency_max"], .01)
        with self.assertRaises(ValueError):
            b.spectrum(x[:2800])

    def test_native_short_and_branch(self):
        self.assertEqual(len(b.inventory()), 14)
        r = b.case(300, "baseline", "midpoint", .8, steps=8)
        self.assertEqual(r["native_rk4_substeps"], 32)
        self.assertEqual(r["current_ref_limit_ticks"], 8)
        self.assertLess(r["max_independent_local_A"], 1e-5)
        self.assertNotIn("windows", r)
        with self.assertRaises(ValueError):
            b.case(300, "unknown", "midpoint")
        with self.assertRaises(ValueError):
            b.replay(Path("/__absent_cui_source__"))

    def test_exclusive_publish_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp).resolve()
            source = p/"source"
            source.mkdir()
            out = p/"new.json"
            args = [str(source/"source.pdf"), "--out", str(out)]
            with patch.object(b, "replay", return_value={"ok": True}):
                b.main(args)
                self.assertTrue(out.exists())
                b.main(args+["--verify-only"])
                with self.assertRaises((ValueError, FileExistsError)):
                    b.main(args)
                out.write_text("tampered")
                with self.assertRaises(ValueError):
                    b.main(args+["--verify-only"])
            bad = p/"partial.json"
            with patch.object(b, "replay", return_value={"ok": True}), patch.object(
                b.atom, "write_stage", side_effect=OSError("injected")
            ):
                with self.assertRaises(OSError):
                    b.main([str(source/"source.pdf"), "--out", str(bad)])
            self.assertFalse(bad.exists())
            self.assertFalse(list(p.glob(".cui-inverter-stage-*")))

    def test_substituted_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp).resolve()
            source = p/"source"
            source.mkdir()
            target = p/"target"
            target.mkdir()
            replacement = p/"replace"
            replacement.mkdir()
            original = p/"original"
            out = target/"new.json"

            def substitute(_):
                target.rename(original)
                target.symlink_to(replacement, target_is_directory=True)
                return {"ok": True}

            with patch.object(b, "replay", side_effect=substitute):
                with self.assertRaises((ValueError, OSError)):
                    b.main([str(source/"source.pdf"), "--out", str(out)])
            self.assertFalse((original/"new.json").exists())
            self.assertFalse((replacement/"new.json").exists())

    @unittest.skipUnless(os.getenv("OEAL_CUI_INVERTER_RESULT"), "private exact aggregate absent")
    def test_reviewed_aggregate(self):
        import json
        r = json.loads(Path(os.environ["OEAL_CUI_INVERTER_RESULT"]).read_text())
        self.assertEqual(r["runner_sha256"], b.check_code())
        self.assertEqual(r["core_pins"], b.PINS)
        self.assertEqual(r["source_sha256"], b.cui.PDF_SHA)
        self.assertEqual(r["source_metrics"], b.SOURCE)
        self.assertFalse(r["source_scientific_acceptance"])
        self.assertFalse(r["independent_hardware"])
        self.assertEqual(len(r["rows"]), 14)
        for item in r["rows"]:
            self.assertEqual(item["native_rk4_substeps"], item["steps"]*4)
            self.assertLessEqual(item["max_cmd_dq_V"], b.BUS/math.sqrt(3)+1e-8)
            self.assertLess(item["max_independent_local_A"], 1e-5)
            if "windows" in item:
                for window in item["windows"].values():
                    self.assertEqual(window["current"]["thd_orders"], [2, 25])
                    self.assertEqual(window["torque"]["thd_orders"], [1, 25])
                    self.assertTrue(window["current"]["coherent"])
                    self.assertFalse(window["noncoherent_current"]["coherent"])
