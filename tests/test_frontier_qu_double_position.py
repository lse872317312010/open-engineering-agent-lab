import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_qu_double_position as m


class QuDoublePositionTests(unittest.TestCase):
    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong original Qu PDF"):
                m.run(wrong)

    def test_native_matrix_modes(self):
        for name, n, s, g in m.BRANCHES:
            for mode in ("semi", "full", "blend"):
                _, a, b, err = m.models(n, s, g, mode)
                self.assertLess(err / max(np.max(np.abs(a)), np.max(np.abs(b))), 1e-14)
                if name == "output_coordinate_torque":
                    self.assertEqual(max(np.linalg.eigvals(a).real) > 0, mode == "full")

    @unittest.skipUnless(os.getenv("OEAL_QU_PDF"), "exact source absent")
    def test_actual(self):
        r = m.run(os.environ["OEAL_QU_PDF"])
        rows = r["branches"]
        self.assertEqual(len(rows), 15)
        self.assertEqual(sum(a.get("native_ticks", 0) for a in rows), 24000)
        self.assertLess(max(a.get("max_native_expm_state_error", 0.0) for a in rows), 1e-10)
        self.assertLess(max(a["native_matrix_relative_error"] for a in rows), 1e-14)
        self.assertLess(
            max(
                abs(a.get("modal_projection_ratio", 0) - a.get("expected_modal_envelope_ratio", 0))
                for a in rows
            ),
            1e-8,
        )
        self.assertAlmostEqual(r["rigid_speed_check"]["computed_load_rpm"], 2.4691, places=4)
        self.assertEqual(r["rigid_speed_check"]["native_geared_strain_rate_rad_s"], 0)
        self.assertGreater(r["rigid_speed_check"]["native_literal_strain_rate_rad_s"], 20.0)
        self.assertEqual(r["source_fig6_peaks"]["full"], (13.5442, 11.9881))
        self.assertLess(r["notch_order_hypotheses"][0]["center_db"], -12)
        self.assertGreater(r["notch_order_hypotheses"][1]["center_db"], 12)
        self.assertTrue(
            all(
                a["candidate_ode3_step_radius"] > 1
                for a in rows
                if a["branch"].startswith("motor_coordinate")
            )
        )
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
