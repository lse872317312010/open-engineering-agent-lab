import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_briz_induction_fig21 as m


class BrizInductionFig21Test(unittest.TestCase):
    def test_native(self):
        m.core_guard()
        a = m.model("classical", 1.0, 3.0)
        b = m.model("classical", 1.0, 3.0, 0.00005)
        self.assertEqual((a["native_steps"], b["native_steps"]), (700, 1400))
        self.assertLess(a["independent_error_A"], 1e-4)
        self.assertLess(b["independent_error_A"], a["independent_error_A"] / 10)

    def test_wrong_source_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "source.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(FileExistsError):
                m.publish(p, p)
            fresh = Path(td) / "result.json"
            with self.assertRaises(ValueError):
                m.publish(p, fresh)
            self.assertFalse(fresh.exists())

    @unittest.skipUnless(
        os.getenv("OEAL_BRIZ_FIG21_PDF") and importlib.util.find_spec("PIL"),
        "exact source and optional raster dependency required",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_BRIZ_FIG21_PDF"]))
        self.assertEqual(len(r["rows"]), 6)
        self.assertEqual(sum(len(a["points"]) for a in r["rows"]), 48)
        self.assertEqual(
            sum(b["native_steps"] + b["fine_steps"] for a in r["rows"] for b in a["branches"]),
            37800,
        )
        self.assertEqual(sum(p["lower_axis_censored"] for a in r["rows"] for p in a["points"]), 8)
        self.assertEqual(
            [[b["visible_union_matches"] for b in a["branches"]] for a in r["rows"]],
            [[1, 1, 2], [5, 1, 4], [8, 6, 5], [3, 4, 5], [2, 4, 5], [3, 3, 5]],
        )
        self.assertIsNone(r["source_rated_slip_Hz"])
        self.assertFalse(r["hardware_acceptance"])
