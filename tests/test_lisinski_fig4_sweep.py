"""Bounded conditional sweep contract; original trajectory still unavailable."""

import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import lisinski_fig4_sweep as b


class SweepTest(unittest.TestCase):
    def test_reference_and_invalid(self):
        a = b.DISPLAY_AMPLITUDE
        self.assertEqual(b.reference(.1, a, "cos_offset"), (0., 0., 0.))
        self.assertEqual(b.reference(.5, a, "cos_offset")[:2], (0., 0.))
        self.assertAlmostEqual(b.reference(.5, a, "sine")[1], a*math.tau*2)
        t, dt = 1.23, 1e-6
        p, w, acc = b.reference(t, a, "cos_offset")
        left = b.reference(t-dt, a, "cos_offset")
        right = b.reference(t+dt, a, "cos_offset")
        self.assertAlmostEqual((right[0]-left[0])/(2*dt), w, places=7)
        self.assertAlmostEqual((right[1]-left[1])/(2*dt), acc, places=5)
        self.assertGreaterEqual(p, 0)
        for bad in (-1, 6.1):
            with self.assertRaises(ValueError):
                b.reference(bad, a, "sine")
        with self.assertRaises(ValueError):
            b.reference(1, .123, "cos_offset")
        with self.assertRaises(ValueError):
            b.run(b.li.JS[1], "hybrid_CCS", "literal_rad", True, "held_k1", 100)
        with self.assertRaises(ValueError):
            b.run(b.li.JS[1], "full_CCS", "literal_rad", True, "invalid_epoch", 100)
        with self.assertRaises(ValueError):
            b.replay(Path("/missing"))

    def test_bounded_short_native(self):
        b.check_code()
        for mode in b.TABLE5:
            r = b.run(b.li.JS[1], mode, "display_speed_bound", True, "held_k1",
                      100 if mode == "full_CCS" else 1, steps=8)
            self.assertEqual(r["controller_ticks"], 8)
            self.assertEqual(r["native_rk4_steps"], 8)
            self.assertLessEqual(r["max_voltage_V"], 100)
            self.assertNotIn("conditional_metrics", r)

    def test_atomic_failure(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            source, parent, moved = root/"source", root/"parent", root/"moved"
            source.mkdir()
            parent.mkdir()
            pdf, out = source/"article.pdf", parent/"result.json"
            args = [str(pdf), "--out", str(out)]
            with patch.object(b, "replay", return_value={"test": 1}):
                b.main(args)
                complete = out.read_bytes()
                with self.assertRaises(ValueError):
                    b.main(args)
                b.main(args+["--verify-only"])
                self.assertEqual(out.read_bytes(), complete)
                out.unlink()

            def fail(fd, raw):
                with os.fdopen(fd, "wb") as f:
                    f.write(raw[:3])
                    raise OSError("injected")

            with (
                patch.object(b, "replay", return_value={"test": 1}),
                patch.object(b.atom, "write_stage", side_effect=fail),
                self.assertRaises(OSError),
            ):
                b.main(args)
            self.assertEqual(list(parent.iterdir()), [])

            def substitute(_):
                parent.rename(moved)
                parent.symlink_to(source, target_is_directory=True)
                return {"test": 1}

            with (
                patch.object(b, "replay", side_effect=substitute),
                self.assertRaises(ValueError),
            ):
                b.main(args)
            self.assertEqual(list(moved.iterdir()), [])
            self.assertEqual(list(source.iterdir()), [])

    @unittest.skipUnless(os.getenv("OEAL_LISINSKI_SWEEP_RESULT"), "reviewed result required")
    def test_actual_aggregate(self):
        r = json.loads(Path(os.environ["OEAL_LISINSKI_SWEEP_RESULT"]).read_text())
        self.assertEqual(r["runner_sha256"], b.check_code())
        self.assertEqual(r["core_pins"], b.PINS)
        self.assertEqual(r["source_sha256"], b.li.PDF_SHA)
        self.assertEqual(r["source_table5"], b.TABLE5)
        self.assertEqual(len(r["rows"]), len(b.inventory()))
        for row in r["rows"]:
            self.assertLessEqual(row["max_voltage_V"], 100+1e-9)
            self.assertEqual(row["native_rk4_steps"], row["controller_ticks"]*row["substeps"])
            if row["stop"] is None:
                self.assertEqual(row["controller_ticks"], b.N)
                self.assertEqual(len(row["conditional_window_ticks"]), 10)
                self.assertEqual(len(row["conditional_metrics"]), 5)
            else:
                self.assertNotIn("conditional_metrics", row)
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["independent_hardware"])
