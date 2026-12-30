import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import mtpa_motor2_source as m
from oeal.models.pmsm import PMSMState, electromagnetic_torque

SOURCE = os.environ.get("OEAL_MTPA_PDF")
try:
    import fitz  # noqa: F401

    HAS_FITZ = True
except ImportError:
    HAS_FITZ = False


class MTPAMotor2Test(unittest.TestCase):
    def test_independent_native_optima_and_bad_derivative(self):
        for ld in m.LDS.values():
            for scheme in m.SCHEMES:
                for radius in (1.0, 2.0, 3.0, 4.0):
                    x, q, v, gap = m.operating_point(radius, scheme, ld)
                    self.assertAlmostEqual(math.hypot(x, q), radius, places=12)
                    self.assertGreaterEqual(gap, -1e-9)
                    self.assertLess(gap, 1e-6)
                    self.assertAlmostEqual(m.trajectory(q, scheme, ld), x, places=11)

                    def torque(i, radius=radius, scheme=scheme, ld=ld):
                        qq = math.sqrt(radius**2 - i**2)
                        return electromagnetic_torque(
                            PMSMState(i, qq), m.parameters(qq, scheme, ld)
                        )

                    self.assertAlmostEqual(
                        (torque(x + 1e-6) - torque(x - 1e-6)) / 2e-6, 0.0, places=7
                    )
                    self.assertAlmostEqual(v, torque(x), places=12)
        # Incorrectly omitting PM-fit slope shifts optimum on same actual map.
        x, q, _, _ = m.operating_point(4.0, "Lq_only", 0.0329)
        self.assertGreater(abs(m.derivative_id_q(x, q, "Lq_and_PM", 0.0329)), 0.01)
        for r in (0.0, 4.01, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                m.operating_point(r, "Lq_and_PM", 0.0329)
        with self.assertRaises(ValueError):
            m.trajectory(-1.0, "Lq_and_PM", 0.0329)

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact original PDF and PyMuPDF required")
    def test_exact_display(self):
        r = m.build(SOURCE)
        self.assertEqual(len(r["fig14"]), 15)
        self.assertEqual(len(r["fig15b"]), 12)
        self.assertEqual(r["fig14_overlap_counts"], dict(estimated_32_9mH=0, nominal_38_1mH=15))
        self.assertEqual(r["fig15b_overlap_counts"], dict(estimated_32_9mH=1, nominal_38_1mH=1))
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(r, m.build(SOURCE))

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact original PDF and PyMuPDF required")
    def test_source_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.pdf"
            raw = bytearray(Path(SOURCE).read_bytes())
            raw[len(raw) // 2] ^= 1
            p.write_bytes(raw)
            with self.assertRaises(ValueError):
                m.build(p)
            p.unlink()
            p.symlink_to(Path(SOURCE))
            with self.assertRaises(ValueError):
                m.build(p)
