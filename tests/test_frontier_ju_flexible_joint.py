import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_ju_flexible_joint as m


class JuFlexibleTest(unittest.TestCase):
    def test_native(self):
        _, _, a = m.dynamics(1.6072793081482615e-5, 58, 113)
        _, _, b = m.dynamics(1.6072793081482615e-5, 58, 113, dt=0.0025)
        self.assertLess(a, 1e-4)
        self.assertLess(b, a / 10)

    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "wrong.pdf"
            p.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.guard(p)

    @unittest.skipUnless(
        os.getenv("OEAL_JU_PDF") and importlib.util.find_spec("PIL"),
        "exact local source and optional raster dependency required",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_JU_PDF"]))
        self.assertEqual(len(r["source_fig5a_peaks"]), 8)
        self.assertEqual([a["held_inside"] for a in r["branch_results"]], [5, 0])
        self.assertGreater(r["source_second_to_first_excess_ratio"], 0.8)
        self.assertLess(r["small_root_second_to_first_excess_ratio"], 1e-100)
        self.assertFalse(r["hardware_acceptance"])
