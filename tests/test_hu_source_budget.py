"""Source timing arithmetic works without optional PDF-vector extraction."""

import importlib.util
import os
import shutil
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from benchmarks import hu_source_budget as h


class HuSourceBudgetTests(unittest.TestCase):
    def test_epoch_not_utilization(self):
        m=h.model()
        a=h.compute(m,Decimal("11.8"),10000,50000,1)
        b=h.compute(m,Decimal("11.8"),10000,50000,2)
        self.assertAlmostEqual(a["util"],11.8)
        self.assertAlmostEqual(a["slack_us"],-1.8)
        self.assertAlmostEqual(b["slack_us"],8.2)
        self.assertAlmostEqual(h.compute(m,6.95,100000,50000,1)["util"],69.5)

    def test_source_guard(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"source.pdf"
            with self.assertRaises(ValueError):
                h.source(p)
            with p.open("wb") as f:
                f.truncate(h.PDF_SIZE)
            with self.assertRaisesRegex(ValueError,"PDF bytes"):
                h.source(p)
            linked=Path(d)/"link.pdf"
            linked.symlink_to(p)
            with self.assertRaises(ValueError):
                h.source(linked)

    @unittest.skipUnless(os.getenv("OEAL_HU_BUDGET_PDF") and shutil.which("pdftotext"),
                         "operator-local exact source or optional pdftotext missing")
    def test_exact_source_tables(self):
        r=h.tables(h.source(os.environ["OEAL_HU_BUDGET_PDF"]))
        self.assertEqual(len(r["source_THD_table3"]),8)
        self.assertEqual(len(r["source_average_exec_table4"]),10)
        self.assertEqual(r["native_budget_evaluations"],203)
        self.assertLess(r["native_budget_reference_max"],1e-9)
        self.assertEqual(r["average_service_deadline_negative_counts"],
                         {"0.0":2,"2.0":3,"5.0":4})
        last=r["source_average_exec_table4"][-1]
        self.assertAlmostEqual(last["conventional_one_per_cycle_load_percent"],34.75)
        self.assertAlmostEqual(last["conventional_two_per_cycle_load_percent"],69.5)
        self.assertAlmostEqual(last["proposed_derived_load_percent"],11.8)

    @unittest.skipUnless(os.getenv("OEAL_HU_BUDGET_PDF") and shutil.which("pdftotext")
                         and importlib.util.find_spec("fitz"),
                         "optional local vector source absent")
    def test_exact_vector_figure(self):
        r=h.audit(os.environ["OEAL_HU_BUDGET_PDF"])
        self.assertEqual(r["source_fig16_marker_evaluations"],20)
        self.assertEqual(r["source_fig16_markers_within_geometry_guard"],20)
        self.assertLess(r["source_fig16_marker_max_difference_pp"],.05)
        self.assertEqual(r["conventional_one_per_cycle_within_guard"],0)
        self.assertAlmostEqual(r["conventional_one_per_cycle_max_difference_pp"],34.75,places=2)
        self.assertFalse(r["author_firmware_run"])
        self.assertFalse(r["wcet_measured"])
        self.assertFalse(r["hardware_acceptance"])


if __name__=="__main__":
    unittest.main()
