import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_lugre_fig3_lag as m
from benchmarks.classic_paper_components import load

SOURCE = os.environ.get("OEAL_LUGRE_PDF")
HAS_SOURCE_RENDER = (
    importlib.util.find_spec("PIL") is not None and shutil.which("pdftoppm") is not None
)


class LuGreLagTest(unittest.TestCase):
    def test_native_hold_continuous_and_memoryless(self):
        a, s = m.trace(25, load("lugre"))
        self.assertEqual(s["samples"], 2513)
        self.assertLess(s["compiled_held_force_error_N"], 1e-12)
        self.assertLess(s["compiled_held_update_error_N"], 1e-12)
        self.assertLess(s["independent_reference_convergence_N"], 1e-9)
        self.assertLess(s["continuous_vs_compiled_max_force_error_N"], 0.001)
        self.assertGreater(s["wrong_new_state_force_max_error_N"], 1e-5)
        for v in (0.0006, 0.001, 0.0017):
            compiled, continuous, memoryless = m.implied_width(a, v)
            self.assertGreater(continuous[0], continuous[1])
            self.assertLessEqual(
                abs((compiled[0] - compiled[1]) - (continuous[0] - continuous[1])),
                2 * s["continuous_vs_compiled_max_force_error_N"] + 1e-12,
            )
            self.assertAlmostEqual(memoryless[0], memoryless[1], places=8)
        with self.assertRaises(ValueError):
            m.trace(100, load("lugre"))
        with self.assertRaises(ValueError):
            m.implied_width(a, 0.003)

    @unittest.skipUnless(
        SOURCE and HAS_SOURCE_RENDER, "exact source with optional Pillow/Poppler required"
    )
    def test_original_figure(self):
        r = m.build(SOURCE)
        self.assertEqual(
            r["counts"],
            dict(lower_overlap=7, upper_overlap=7, width_overlap=7, quasistatic_width_overlap=1),
        )
        self.assertEqual(sum(v["samples"] for v in r["native"].values()), 71627)
        for row in r["source"]["regions"]:
            widths = [row["center_widths_N"][str(w)]["continuous"] for w in m.FREQUENCIES]
            self.assertLess(widths[0], widths[1])
            self.assertLess(widths[1], widths[2])
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])

    @unittest.skipUnless(
        SOURCE and HAS_SOURCE_RENDER, "exact source with optional Pillow/Poppler required"
    )
    def test_source_mutation_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "source.pdf"
            b = bytearray(Path(SOURCE).read_bytes())
            b[len(b) // 2] ^= 1
            p.write_bytes(b)
            with self.assertRaises(ValueError):
                m.source_regions(p)
            p.unlink()
            p.symlink_to(Path(SOURCE).absolute())
            with self.assertRaises(ValueError):
                m.source_regions(p)
