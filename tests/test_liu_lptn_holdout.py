import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import liu_lptn_holdout as b


class LiuHoldout(unittest.TestCase):
    def test_split_and_window(self):
        self.assertEqual(b.TEST, (6, 15))
        self.assertEqual(b.EXCLUDED, (14,))
        self.assertEqual(len(b.TRAIN), 13)
        self.assertEqual(set(b.TRAIN + b.TEST + b.EXCLUDED), set(range(16)))
        self.assertEqual((b.WINDOW, b.LOW, b.HIGH), (60, 0.25, 4))
        with self.assertRaises(ValueError):
            b.fit({6: np.zeros((61, len(b.source.HEADER)))})

    def test_exact_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "result.json"
            b.publish(p, b"exact", False)
            b.publish(p, b"exact", True)
            with self.assertRaises(FileExistsError):
                b.publish(p, b"changed", False)
            with self.assertRaises(ValueError):
                b.publish(p, b"changed", True)
            self.assertEqual(p.read_bytes(), b"exact")

    @unittest.skipUnless(
        os.environ.get("OEAL_LIU_LPTN_ROOT"), "operator-local source required"
    )
    def test_actual_source_and_compiler(self):
        root = Path(os.environ["OEAL_LIU_LPTN_ROOT"])
        b.source.source_identity(root)
        b.exact(os.environ["OEAL_LIU_LPTN_PRIOR"], b.PRIOR_RESULT)
        d = b.source.read(root / "id_6.csv", b.source.HEADER)[:61]
        x = b.replay(d, np.ones(7), b.compiler())
        self.assertEqual(x["ticks"], 60)
        self.assertLess(x["max_native_reference_C"], 1e-10)
        self.assertLess(x["max_energy_residual_W"], 1e-8)

    @unittest.skipUnless(
        os.environ.get("OEAL_LIU_LPTN_ROOT") and importlib.util.find_spec("scipy"),
        "operator-local source and optional SciPy required",
    )
    def test_actual_fit(self):
        x = b.run(
            Path(os.environ["OEAL_LIU_LPTN_ROOT"]),
            Path(os.environ["OEAL_LIU_LPTN_PRIOR"]),
        )
        self.assertEqual(x["train_rows"], 81149)
        self.assertEqual(x["training"]["windows"], 1348)
        self.assertEqual(x["training"]["remainder_intervals"], 256)
        self.assertEqual(x["training"]["rank"], 7)
        self.assertEqual(x["training"]["active_bounds"], [0, 0, 0, 1, 0, 0, 0])
        self.assertLess(x["training"]["fitted_rms_C"], x["training"]["original_rms_C"])
        self.assertEqual([r["profile"] for r in x["rows"]], [6, 15])
        self.assertEqual(sum(r["original"]["ticks"] for r in x["rows"]), 8345)
        self.assertFalse(x["heldout_fit_or_selection"])
        self.assertFalse(x["independent_hardware_acceptance"])
        for r in x["rows"]:
            self.assertLess(r["fitted_window_rms_C"], r["original_window_rms_C"])
            a, f, n = [
                np.array(r[k]["rmse_C"])
                for k in ("original", "fitted", "fitted_duplicate_d")
            ]
            self.assertTrue(np.all(f > a) if r["profile"] == 6 else np.all(f < a))
            self.assertTrue(np.all(n > f))
            for k in ("original", "fitted", "fitted_duplicate_d"):
                self.assertLess(r[k]["max_native_reference_C"], 1e-10)
                self.assertLess(r[k]["max_energy_residual_W"], 1e-8)
