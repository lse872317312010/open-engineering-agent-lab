"""Negative-case source diagnostic unit tests (not replacement experiment data)."""

import hashlib
import unittest

import numpy as np

from benchmarks import frontier_lizarraga_pid as liz


class LizarragaRejection(unittest.TestCase):
    def setUp(self):
        self.t = np.arange(121) * 0.025
        self.r = np.where(self.t >= 0.5, 90.0, 0.0)
        self.y = -1200 * self.t
        self.u = np.where(self.t >= 0.5, 255.0, 0.0)
        self.obj = {"w_e": 1, "w_u": 0.0001, "w_du": 0.001}
        self.pen = {"Jfail": 1e12, "lambda_y": 50000, "y_abs_max": 135}

    def test_exact_manifest_binding_and_tamper(self):
        b = b"source fixture"
        desc = (
            "test",
            len(b),
            hashlib.sha256(b).hexdigest(),
            hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest(),
        )
        self.assertEqual(liz._checked_bytes(b, desc), b)
        with self.assertRaises(ValueError):
            liz._checked_bytes(b"source fixturE", desc)
        with self.assertRaises(ValueError):
            liz._checked_bytes(b, (*desc[:3], "0" * 40))

    def test_negative_direction_divergence_not_zero_overshoot_pass(self):
        m = liz._metrics(self.t, self.r, self.y, self.u, self.obj, self.pen)
        self.assertEqual(m["Mp"], 0)
        self.assertFalse(m["admissible"])
        self.assertEqual(m["reason"], "divergence")
        self.assertEqual(m["P"], 1e12 + 50000 * (3600 - 135) ** 2)
        self.assertLess(m["scalar_reference_max_error"], 1e-8)
        self.assertIsNone(m["settling_source_formula_s"])

    def test_nondivergent_case_cannot_be_admitted(self):
        with self.assertRaises(ValueError):
            liz._metrics(self.t, self.r, self.r, self.u, self.obj, self.pen)

    def test_reject_incomplete_nonfinite_and_out_of_domain(self):
        for t, r, y, u in (
            (self.t[:-1], self.r, self.y, self.u),
            (self.t, self.r, self.y * float("nan"), self.u),
            (self.t * 1e3, self.r, self.y, self.u),
            (self.t, self.r, self.y, self.u + 1),
            (self.t, -self.r, self.y, self.u),
        ):
            with self.subTest(), self.assertRaises(ValueError):
                liz._metrics(t, r, y, u, self.obj, self.pen)

    def test_source_manifest(self):
        self.assertEqual(len(liz.LOGS), 20)
        self.assertEqual(len({row[2] for row in liz.LOGS}), 20)
        self.assertEqual(sum(row[1] for row in liz.LOGS), 87242)
        self.assertEqual(liz.STATE[1], 3411)


if __name__ == "__main__":
    unittest.main()
