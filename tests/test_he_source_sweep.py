"""Source-local He signed summary table and synthetic native dq checks."""

import os
import shutil
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from benchmarks import he_source_sweep as h


class HeSourceSweepTests(unittest.TestCase):
    def test_signed_reference_and_native_port(self):
        c=h.compare(h.model(),Decimal(".1362"),Decimal(".142"),Decimal("4.08"))
        self.assertLess(c["native_percent"],0.)
        self.assertFalse(c["fixed_nominal_compatible"])
        self.assertFalse(c["rounded_nominal_compatible"])
        r=h.port_audit([dict(sweep="speed_rpm",condition=2500.,
                             parameters=dict(zip(h.NAMES,
                                 [{"value":.697},{"value":5.733},{"value":.1362}],strict=True)))])
        self.assertEqual(r["representative_dq_cases"],3)
        self.assertLess(r["native_dq_reference_max_A_per_s"],1e-8)

    def test_source_guard(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"source.pdf"
            with self.assertRaises(ValueError):
                h.extract(p)
            with p.open("wb") as f:
                f.truncate(h.PDF_SIZE)
            with self.assertRaisesRegex(ValueError,"source PDF bytes"):
                h.extract(p)
            linked=Path(d)/"link.pdf"
            linked.symlink_to(p)
            with self.assertRaises(ValueError):
                h.extract(linked)

    @unittest.skipUnless(os.getenv("OEAL_HE_SWEEP_PDF") and shutil.which("pdftotext"),
                         "operator-local exact PDF or optional pdftotext missing")
    def test_exact_sweeps(self):
        r=h.audit(os.environ["OEAL_HE_SWEEP_PDF"])
        self.assertEqual(r["native_ratio_evaluations"],54)
        self.assertEqual(r["representative_dq_cases"],54)
        self.assertLess(r["native_ratio_reference_max_pp"],1e-10)
        self.assertLess(r["native_dq_reference_max_A_per_s"],1e-8)
        self.assertEqual(r["proposed_absolute_smallest_count"],6)
        self.assertEqual(r["table2_flux_methods_with_abs_error_below_3"],2)
        for k in ("fixed_nominal_incompatible","rounded_nominal_incompatible"):
            a=r[k]
            self.assertEqual([(v["sweep"],v["condition"],v["parameter"]) for v in a],
                             [("speed_rpm",2500.,"flux_Wb"),("speed_rpm",3000.,"flux_Wb")])
            self.assertTrue(all(v["printed_percent"]>0 and v["native_percent"]<0 for v in a))
        self.assertFalse(r["source_FFRLS_replay"])
        self.assertFalse(r["hardware_acceptance"])


if __name__=="__main__":
    unittest.main()
