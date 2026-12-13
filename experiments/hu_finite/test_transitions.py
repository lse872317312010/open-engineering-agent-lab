import unittest
from dataclasses import replace

import numpy as np
from binding import grid, sources
from reference import field, validate
from simulate import trace


class Transitions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = sources()
        cls.t = grid()["core-074"]  # High rate, 8 A, nominal bias, prediction before the crossing.
        cls.z = trace(cls.src, cls.t)

    def test_correct(self):
        self.assertTrue(self.t.predicted)
        self.assertGreater(self.z["clip1"].sum(), 0)
        self.assertLess(max(validate(self.t, self.z).values()), 1e-10)

    def test_all_channels_are_checked(self):
        self.assertEqual(len(self.z), 38)
        for key, a in self.z.items():
            with self.subTest(channel=key):
                b = a.copy()
                b[50] += 1 if a.dtype.kind != "f" else 1e-4
                with self.assertRaises(ValueError):
                    validate(self.t, {**self.z, key: b})
        wrong = dict(self.z, sample_ns=self.z["sample_ns"].astype(float))
        with self.assertRaises(ValueError):
            validate(self.t, wrong)

    def test_mismatch_even_when_resealed(self):
        for t in [
            replace(self.t, bias="calibrated"),
            replace(self.t, predicted=False),
            replace(self.t, age_ns=23317),
            replace(self.t, scale=1),
            replace(self.t, hz=-self.t.hz),
            replace(self.t, target_a=-self.t.target_a),
        ]:
            with self.subTest(t=t), self.assertRaises(ValueError):
                validate(t, self.z)
        # A missing observation, a corrupted first sample and a wrong final unused U2.
        for name, n in [("raw_q", 0), ("seen_d", 78), ("u2_d", -1)]:
            altered = dict(self.z)
            altered[name] = self.z[name].copy()
            altered[name][n] += 0.2
            with self.assertRaisesRegex(ValueError, name.split("_")[0]):
                validate(self.t, altered)

    def test_no_newer_sample_or_full_scale_oracle(self):
        difference = field(self.z, "seen") - field(self.z, "i")
        self.assertGreater(max(abs(difference)), 0.001)
        for wrong in ("i", "raw", "mid"):
            tamper = {**self.z, "seen_q": self.z[wrong + "_q"]}
            with self.assertRaisesRegex(ValueError, "seen_a"):
                validate(self.t, tamper)

    def test_nominal_projection_is_identity_at_both_endpoints(self):
        task = replace(self.t, scale=1)
        fresh = trace(self.src, replace(task, age_ns=0, predicted=False))
        for age in (0, 1, 23316, 23317, 24999, 25000):
            trial = replace(task, age_ns=age)
            z = trace(self.src, trial)
            validate(trial, z)
            self.assertLess(np.max(abs(field(z, "i") - field(fresh, "i"))), 2e-6)
            self.assertLess(np.max(abs(field(z, "seen") - field(z, "i"))), 2e-8)
