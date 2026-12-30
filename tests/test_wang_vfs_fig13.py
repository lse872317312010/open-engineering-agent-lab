import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import wang_vfs_fig13 as w


class WangFig13(unittest.TestCase):
    def test_literal_gate_and_cross_sign(self):
        r = w.compiler_witness()
        self.assertEqual(
            [x["status"] for x in r], ["rejected", "admitted_scalar", "admitted_scalar"]
        )
        plus = w.dq_predict(1 + 2j, 250j, "cross_plus")
        minus = w.dq_predict(1 + 2j, 250j, "physical")
        self.assertAlmostEqual((plus - minus).imag, 2 * w.W * w.T)
        self.assertAlmostEqual((plus - minus).real, 0.0)

    def test_small_native_sequence(self):
        r = w.simulate("ab_future", 0.0, counts=[25, 50, 50])
        self.assertEqual(r["ticks"], 125)
        self.assertIsNone(r["stop"])
        self.assertLess(r["max_local_reference_a"], 3e-7)
        self.assertLess(abs(r["plateaus"][-1]["q_mean"] - 4), 0.05)
        with self.assertRaisesRegex(ValueError, "outside source"):
            w.simulate("ab_future", 3.0, counts=[25, 50, 50])

    def test_bad_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "exact Wang"):
                w.source_pages(p)

    def test_original_source(self):
        p = os.getenv("OEAL_WANG_VFS_FIG13_PDF")
        pages = os.getenv("OEAL_WANG_VFS_FIG13_PAGES")
        if not p:
            self.skipTest("exact local original PDF absent")
        r = w.source_display(w.source_pages(Path(p), Path(pages) if pages else None))
        self.assertEqual(r["source_header"]["contiguous_improved_s"], 1.0)
        self.assertEqual(r["source_header"]["printed_both_plot_s"], 2.0)
        a = r["plateaus"]["traditional"][2]["axes"]["q"]
        b = r["plateaus"]["improved"][2]["axes"]["q"]
        self.assertGreater(a["center_a"], b["center_a"])
        self.assertGreater(a["display_bounds_a"][0], 4.0)
