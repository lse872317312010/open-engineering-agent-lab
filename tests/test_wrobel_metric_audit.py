"""Source metrics independent of SciPy; original PDF only for operator-local checks."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks import wrobel_metric_audit as w


class WrobelMetricTests(unittest.TestCase):
    def test_negative_witnesses(self):
        r = w.negatives()
        self.assertEqual(r["source_product_objective_cases"],[0.,1.,0.])
        self.assertEqual(r["source_one_sided_penalty_cases"][0]["printed_cost"],0.)
        self.assertEqual(r["source_one_sided_penalty_cases"][0]["symmetric_cost"],1.5)
        self.assertEqual(r["eq22_all_three_weight_sum"],1.)
        self.assertAlmostEqual(r["eq22_prefix_index_weight_sum"],13/6)
        a = r["signed_weight_sum_alone_cases"][-1]
        self.assertLess(a["individual_error"],.06)
        self.assertGreater(a["signed_weighted_error"],57)
        self.assertLess(a["convex_weighted_error"],.01)

    def test_source_digest_guard(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"source.pdf"
            with self.assertRaises(ValueError):
                w.extract(p)
            with p.open("wb") as f:
                f.truncate(w.PDF_SIZE)
            with self.assertRaisesRegex(ValueError,"source digest"):
                w.extract(p)
            linked = Path(d)/"link.pdf"
            linked.symlink_to(p)
            with self.assertRaises(ValueError):
                w.extract(linked)

    @unittest.skipUnless(os.getenv("OEAL_WROBEL_PDF") and shutil.which("pdftotext"),
                         "operator-local exact PDF or optional pdftotext missing")
    def test_exact_source_tables(self):
        r = w.audit(os.environ["OEAL_WROBEL_PDF"])
        self.assertEqual(r["native_ratio_evaluations"],28)
        self.assertEqual(r["printed_ratio_rounding_compatible"],27)
        self.assertEqual(r["table1_two_layer_better"],8)
        self.assertEqual(r["table1_two_layer_worse"],4)
        self.assertEqual(r["table2_two_layer_better"],4)
        self.assertLess(r["ratio_reference_max_pp"],1e-10)
        a = r["source_table2"][1]["single_vs_two_layer"]
        self.assertEqual(a["printed_percent"],212.1)
        self.assertAlmostEqual(a["recomputed_percent"],210.63829787234044)
        self.assertLess(a["rounding_interval_percent"][1],212.05)
        self.assertFalse(a["rounding_compatible"])
        self.assertFalse(r["source_fig4_5_simulation_run"])
        self.assertFalse(r["hardware_acceptance"])


if __name__=="__main__":
    unittest.main()
