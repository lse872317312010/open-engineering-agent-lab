import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import tulupov_table7_firmware as t


class Table7FirmwareTest(unittest.TestCase):
    def test_display_and_metric(self):
        self.assertFalse(t.comparison(14.334998, "14.34")["compatible"])
        self.assertTrue(t.comparison(14.335001, "14.34")["compatible"])
        self.assertFalse(t.comparison(395.999, "396", True)["compatible"])
        self.assertEqual(t.metrics([1.0, 2.0], [1.0, 2.0])["r2"], 1.0)
        with self.assertRaises(ValueError):
            t.metrics([1.0, 2.0], [1.0])

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                t.checked_output(root / "fresh.json", root, False)
            with self.assertRaises(ValueError):
                t.checked_output(t.ROOT / "fresh.json", root, False)
            with self.assertRaises(ValueError):
                t.report(root)

    @unittest.skipUnless(
        os.getenv("OEAL_TULUPOV_TABLE7_SOURCE"), "exact private source not supplied"
    )
    def test_exact_source(self):
        from importlib.util import find_spec

        if find_spec("scipy") is None:
            self.skipTest("SciPy required for the optional source interpolation check")
        root = Path(os.environ["OEAL_TULUPOV_TABLE7_SOURCE"])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "result.json"
            args = [str(root), "--output", str(out)]
            t.main(args)
            r = json.loads(out.read_bytes())
            a, b = r["table7"], r["fig15"]
            self.assertEqual((a["compatible"], b["compatible"]), (34, 6))
            self.assertFalse(a["fields"]["constant_dq"]["cross_rmse"]["compatible"])
            self.assertEqual(a["rectangular_counts"], [372, 396, 15])
            self.assertEqual(a["reference"]["bilinear"]["shape"], [22, 18])
            self.assertLess(a["reference"]["bilinear"]["interpolation_reference_max_Nm"], 1e-10)
            self.assertEqual(b["common_count"], 22)
            self.assertFalse(r["independent_hardware"])
            before = out.read_bytes()
            t.main(args + ["--verify-only"])
            self.assertEqual(out.read_bytes(), before)
            with self.assertRaises(ValueError):
                t.main(args)
