"""Source-bound rotating display aperture and frozen map checks."""

import importlib.util
import os
import unittest

import numpy as np

from benchmarks import mtpa_motor2_fig16_rotation as m


class MtpaRotating(unittest.TestCase):
    def test_axis_and_unreadable(self):
        a = np.full((543, 933, 3), 255, dtype=int)
        q = m.aperture(a, m.AXES[0], 0.65, "red")
        self.assertFalse(q["readable"])
        self.assertIsNone(q["guards"][0]["torque_nm"])
        self.assertLess(q["guards"][1]["current_a"][0], 0.65)
        self.assertGreater(q["guards"][1]["current_a"][1], 0.65)
        x = m.affine_bounds([45, 55], 0, 100, 0, 1, 0)
        self.assertEqual(x, [0.45, 0.55])

    def test_native_common_map_and_domain(self):
        p = m.predict(3.5, "Lq_and_PM", 0.0329, [3.49, 3.51])
        self.assertAlmostEqual(p["common_map_center_nm"], 3.42774976148113)
        self.assertLess(p["max_native_torque_formula_residual_nm"], 1e-12)
        with self.assertRaises(ValueError):
            m.predict(3.99, "Lq_and_PM", 0.0329, [3.98, 4.01])

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            m.exact("/missing-fig16", m.prior.PDF_SIZE, m.PDF_SHA)

    @unittest.skipUnless(
        importlib.util.find_spec("fitz")
        and os.getenv("OEAL_MTPA_FIG16_PDF")
        and os.getenv("OEAL_MTPA_FIG16_PRIOR"),
        "source and optional PyMuPDF",
    )
    def test_actual(self):
        r = m.run(os.environ["OEAL_MTPA_FIG16_PDF"], os.environ["OEAL_MTPA_FIG16_PRIOR"])
        rows = r["torque_display"]
        self.assertEqual(len(rows), 48)
        self.assertEqual(sum(q["readable"] for q in rows), 44)
        self.assertEqual(len(r["paired_display"]), 32)
        for k in m.prior.LDS:
            self.assertEqual(
                [
                    sum(q["frozen_model_branches"][k]["overlap"][i] is True for q in rows)
                    for i in (0, 1)
                ],
                [10, 13],
            )
            self.assertFalse(
                any(
                    q["frozen_model_branches"][k]["overlap"][1] is True
                    for q in rows
                    if q["panel"] == "c"
                )
            )
        for other, n in (("fixed_intercepts", 12), ("Lq_only", 14)):
            q = [
                p["guards"][1]
                for p in r["paired_display"]
                if p["comparison"] == other and p["guards"][1] is not None
            ]
            self.assertEqual(len(q), n)
            self.assertTrue(all(g["gain_nm"][0] <= 0 <= g["gain_nm"][1] for g in q))
        self.assertFalse(r["hardware_acceptance"])
