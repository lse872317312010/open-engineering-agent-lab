import os
import tempfile
import unittest
from pathlib import Path


class KahsaySimDifferenceTests(unittest.TestCase):
    def test_wrong_pdf(self):
        from benchmarks.kahsay_sim_difference_balance import audit

        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong original Kahsay PDF"):
                audit(wrong)

    @unittest.skipUnless(os.getenv("OEAL_KAHSAY_PDF"), "exact local source absent")
    def test_actual(self):
        from benchmarks.kahsay_sim_difference_balance import audit

        r = audit(os.environ["OEAL_KAHSAY_PDF"])
        self.assertEqual(r["snapshot_checks"], 404)
        self.assertEqual(len(r["rows"]), 4)
        self.assertTrue(all(a["support"] == [101] * 4 for a in r["rows"]))
        self.assertEqual(sum(sum(a["overlap"]) for a in r["rows"]), 12)
        self.assertEqual(
            [a["wrong_load_port_sign_overlap"] for a in r["rows"]], [False, False, False, True]
        )
        self.assertTrue(all(a["swapped_inertia_overlap"] for a in r["rows"]))
        self.assertLess(max(a["max_native_rhs_error"] for a in r["rows"]), 1e-12)
        self.assertLess(max(a["max_native_integral_error"] for a in r["rows"]), 1e-12)
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
