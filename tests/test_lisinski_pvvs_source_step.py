"""Source-bound 4 A PVVS initial-step evidence and negative timing."""

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import lisinski_pvvs_source_step as p

PDF = os.environ.get("OEAL_PVVS_STEP_PDF")
PAGES = os.environ.get("OEAL_PVVS_STEP_PAGES")


class PVVSStepGuards(unittest.TestCase):
    def test_native_reference_and_domain(self):
        x = np.array([0.3, 1.2, 1.0, 0.07])
        for frame in ("stationary", "rotor_dq"):
            a = p.native_hold(x, 10 + 20j, frame)
            b = p.independent_hold(x, 10 + 20j, frame)
            self.assertLess(np.linalg.norm(a[:2] - b[:2]), 1e-11)
            self.assertLess(abs(a[2] - b[2]), 1e-12)
            self.assertLess(abs(a[3] - b[3]), 1e-12)
        m = p.pv.model()
        with self.assertRaisesRegex(ValueError, "unknown hold"):
            p.case(m, 1.0, 1.0, "predicted_k1", "wrong", 1)
        with self.assertRaisesRegex(ValueError, "outside reviewed"):
            p.case(m, 2.0, 1.0, "predicted_k1", "stationary", 1)
        self.assertIsNone(p.crossing([0.0, 0.1, 0.2], 0.4))

    def test_bad_pdf(self):
        with tempfile.TemporaryDirectory() as root:
            pdf = Path(root) / "article.pdf"
            pdf.write_bytes(b"%PDF-wrong")
            with self.assertRaisesRegex(ValueError, "exact unlinked"):
                p.source(pdf, Path(root))


@unittest.skipUnless(PDF and PAGES, "operator-local exact PVVS source and pinned pages required")
class PVVSStepActual(unittest.TestCase):
    def test_actual_source_step(self):
        r = p.run(Path(PDF), Path(PAGES))
        self.assertEqual(r["source"]["intake"]["status"], "rejected")
        self.assertEqual(r["source"]["source_q_step_a"], 4.0)
        self.assertEqual(r["source"]["source_external_load_interval_s"], [0.6, 0.9])
        self.assertFalse(r["scientific_acceptance"])
        self.assertEqual(r["native_holds"], 400)
        self.assertEqual(len(r["rows"]), 8)
        for row in r["rows"]:
            self.assertEqual(row["native_holds"], 50)
            self.assertGreater(row["speed_pi_p_contribution_min_a"], 27.0)
            self.assertLess(row["max_local_current_error_a"], 1e-11)
            self.assertLess(row["max_local_speed_error_rad_s"], 1e-12)
            self.assertLess(row["max_local_angle_error_rad"], 1e-12)
            self.assertLess(row["peak_applied_voltage_v"], 100.00000001)
            self.assertLess(row["peak_speed_rad_s"], 1.2)
            self.assertLess(row["rise_10_90"]["bracket_s"][1], 0.0007)
        rows = r["rows"]
        self.assertGreater(rows[0]["overshoot_above_4_a"], 0.60)
        self.assertEqual(rows[1]["overshoot_above_4_a"], 0.0)
        self.assertGreater(rows[3]["overshoot_above_4_a"], 0.26)
        self.assertLess(rows[5]["overshoot_above_4_a"], 0.03)
        self.assertGreater(rows[-1]["overshoot_above_4_a"], 0.10)
        self.assertEqual(rows[-1]["command_delay_samples"], 0)
