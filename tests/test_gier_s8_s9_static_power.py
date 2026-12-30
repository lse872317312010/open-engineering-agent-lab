import importlib.util
import math
import os
import unittest
from pathlib import Path

from benchmarks import gier_s8_s9_static_power as m


class Contract(unittest.TestCase):
    def test_scalar_compiled(self):
        p = m.powers(60, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 48.0, 2.0)
        self.assertAlmostEqual(p[0], 2 * math.tau)
        self.assertAlmostEqual(p[1], 3 * math.tau)
        self.assertAlmostEqual(p[2], 1.5 * (4 * 6 + 5 * 7))
        self.assertEqual(p[3], 96.0)
        model = m.compiled()
        out = model.step(
            dict(
                omega=math.tau,
                shaft=2.0,
                em=3.0,
                vd=4.0,
                vq=5.0,
                id_a=6.0,
                iq_a=7.0,
                bus=48.0,
                idc=2.0,
            )
        )
        for got, expected in zip(out["outputs"].values(), p, strict=True):
            self.assertAlmostEqual(got, expected, places=12)
        self.assertEqual(out["state"], {})

    def test_missing(self):
        with self.assertRaises(ValueError):
            m.exact(Path("/missing"), m.PDF)

    @unittest.skipUnless(
        importlib.util.find_spec("scipy")
        and importlib.util.find_spec("openpyxl")
        and os.getenv("OEAL_GIER_S8_PDF")
        and os.getenv("OEAL_GIER_S8_COMPANION"),
        "exact private source and optional readers",
    )
    def test_actual(self):
        r = m.replay(
            Path(os.environ["OEAL_GIER_S8_PDF"]), Path(os.environ["OEAL_GIER_S8_COMPANION"])
        )
        self.assertEqual(r["parity"]["numeric_cells"], 572938)
        self.assertEqual(r["parity"]["nans"], 0)
        self.assertEqual(
            (r["source_points"], r["positive_domain"], r["exception_domain"]), (8550, 8170, 380)
        )
        self.assertEqual(r["exception_overlap_counts"]["terminal_tiny_positive"], 113)
        self.assertEqual(r["contrasts"]["shaft_signed_W"]["all"]["abs_over_1e_6"], 113)
        self.assertEqual(
            r["contrasts"]["terminal_minus_shaft_and_total_loss_W"]["all"]["abs_over_1e_6"], 330
        )
        self.assertLess(r["compiled"]["max_balanced_phase_reference_error_W"], 1e-8)
        self.assertFalse(r["hardware_acceptance"])
