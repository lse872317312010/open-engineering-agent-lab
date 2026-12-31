import os
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from benchmarks import tulupov_span_diagnostic as m

ROOT = os.getenv("OEAL_TULUPOV_SPAN_SOURCE")
PRIOR = os.getenv("OEAL_TULUPOV_SPAN_PRIOR")


class SpanDiagnosticTest(unittest.TestCase):
    def test_decimal_rounding_and_missing(self):
        self.assertEqual(m.nearest(Decimal("2.5"), Decimal(5)), 0)
        self.assertEqual(m.nearest(Decimal("7.5"), Decimal(5)), 10)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"out.json"
            with self.assertRaises(ValueError):
                m.main([tmp,tmp,"--output",str(p)])
            self.assertFalse(p.exists())

    def test_source_and_checkout_output_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)
            p = source/"fresh.json"
            with self.assertRaises(ValueError):
                m.main([tmp,tmp,"--output",str(p)])
            self.assertFalse(p.exists())
            p.write_text("unchanged")
            with self.assertRaises(ValueError):
                m.main([tmp,tmp,"--output",str(p),"--verify-only"])
            self.assertEqual(p.read_text(),"unchanged")
            with self.assertRaises(ValueError):
                m.checked_output(m.ROOT/"not-created-span.json",source,False)

    @unittest.skipUnless(ROOT and PRIOR,"exact reviewed data and prior aggregate")
    def test_actual_row_definitions(self):
        r = m.replay(ROOT,PRIOR)
        v = r["stages"]
        self.assertEqual(v["alternative_raw_positive_torque"]["count"],925)
        self.assertEqual(v["alternative_raw_positive_torque"]["minimum_row"],[75])
        self.assertEqual(v["alternative_raw_positive_torque"]["maximum_row"],[945])
        self.assertEqual([k for k,q in v.items() if q["matches_exact_numerator"]],
                         ["alternative_raw_positive_torque"])
        self.assertEqual([k for k,q in v.items() if q["possible_with_printed_numerator"]],
                         ["alternative_raw_positive_torque"])
        self.assertEqual(v["documented_test_rows"]["count"],201)
        self.assertFalse(r["alternative_is_source_confirmed"])
        self.assertFalse(r["prior_heldout_fit_repeated"])
        self.assertFalse(r["original_numerical_acceptance"])
        self.assertEqual(r["bins_qualified"],16)

    @unittest.skipUnless(ROOT and PRIOR,"exact reviewed data and prior aggregate")
    def test_actual_atomic(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"out.json"
            args=[ROOT,PRIOR,"--output",str(p)]
            m.main(args)
            m.main([*args,"--verify-only"])
            with self.assertRaises(ValueError):
                m.main(args)
