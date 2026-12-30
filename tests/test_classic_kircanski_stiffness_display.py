import os
import tempfile
import unittest
from pathlib import Path


class KircanskiStiffnessDisplayTests(unittest.TestCase):
    def test_wrong_pdf(self):
        from benchmarks.classic_kircanski_stiffness_display import audit

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wrong.pdf"
            path.write_bytes(b"not source")
            with self.assertRaisesRegex(ValueError, "wrong original PDF"):
                audit(path)

    @unittest.skipUnless(os.getenv("OEAL_KIRCANSKI_PDF"), "exact local source absent")
    def test_actual(self):
        from benchmarks.classic_kircanski_stiffness_display import audit

        r = audit(os.environ["OEAL_KIRCANSKI_PDF"])
        self.assertEqual(len(r["stiffness_rows"]), 8)
        self.assertEqual(len(r["held_rows"]), 6)
        self.assertEqual(r["compiled_literal_checks"], 12)
        self.assertLess(r["max_compiler_torque_error_Nm"], 1e-12)
        self.assertLess(r["max_independent_inverse_error_deg"], 1e-10)
        rows = r["held_rows"]
        self.assertEqual(sum(a["literal_envelope_overlap"] for a in rows), 0)
        self.assertEqual(sum(a["tangent_proxy_both_inside"] for a in rows), 0)
        self.assertEqual(sum(a["tangent_proxy_envelope_overlap"] for a in rows), 3)
        self.assertEqual(sum(a["tangent_proxy_graphical_overlap"] for a in rows), 4)
        self.assertFalse(rows[0]["tangent_proxy_graphical_overlap"])
        self.assertFalse(rows[-1]["tangent_proxy_graphical_overlap"])
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
