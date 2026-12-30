import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import liu_source_test234_metrics as m


class Liu234Metrics(unittest.TestCase):
    def test_piecewise_excursion(self):
        parts = [
            ((0.0, 0.0), (1.0, 0.3)),
            ((1.0, 0.3), (2.0, 0.0)),
            ((3.0, 0.0), (2.0, 0.0)),
            ((3.0, 0.0), (4.0, -0.2)),
            ((4.0, -0.2), (5.0, 0.0)),
        ]
        self.assertAlmostEqual(m.last_excursion(parts, 0.0, 3.0, 0.1), 5 / 3)
        self.assertAlmostEqual(m.last_excursion(parts, 0.0, 5.0, 0.1), 4.5)
        self.assertEqual(m.extrema(parts, 0.0, 3.0), (0.0, 0.3))
        with self.assertRaises(ValueError):
            m.last_excursion(parts, 0.0, 5.0, 0.0)

    def test_exact_source_guard_before_optional_parser(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.run(p)
            alias = Path(temp) / "alias.pdf"
            alias.symlink_to(p)
            with self.assertRaises(ValueError):
                m.run(alias)

    @unittest.skipUnless(os.getenv("OEAL_LIU_TEST234_PDF"), "operator-local exact PDF required")
    def test_actual_source(self):
        try:
            import fitz  # noqa:F401
        except ImportError:
            self.skipTest("optional PyMuPDF absent")
        r = m.run(Path(os.environ["OEAL_LIU_TEST234_PDF"]))
        self.assertEqual(len(r["rows"]), 9)
        for width in (0, 1):
            self.assertTrue(all(q["guards"][width]["peak_overlap"] for q in r["rows"]))
            self.assertTrue(all(q["guards"][width]["local_overlap"] for q in r["rows"]))
            self.assertEqual(
                [q["guards"][width]["full_overlap"] for q in r["rows"]], [True] * 6 + [False] * 3
            )
        for case in r["command_display"]:
            self.assertEqual([sum(p["overlap"][i] for p in case["rows"]) for i in (0, 1)], [13, 5])
        self.assertFalse(r["native_controller_rerun"])
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
