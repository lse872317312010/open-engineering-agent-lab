import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import bacha_calibration_groups as m


class CalibrationGroupTests(unittest.TestCase):
    def test_domain_and_alias_guards(self):
        for adc, divider in ((0, 10000), (1023, 10000), (500, 5000)):
            with self.assertRaises(ValueError):
                m.basis(np.array([adc]), divider)
        with self.assertRaises(ValueError):
            m.predict(np.array([[1., 2., 3.]]), np.array([-1., 0., 0.]))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"out.json"
            with self.assertRaises(ValueError):
                m.main([tmp, "--output", str(p)])
            self.assertFalse(p.exists())

    @unittest.skipUnless(os.getenv("OEAL_BACHA_CALIBRATION_ARCHIVE"), "exact source required")
    def test_actual_groups_and_held_leakage(self):
        source = os.environ["OEAL_BACHA_CALIBRATION_ARCHIVE"]
        members = m.verify_source(source)
        groups = m.groups(members)
        result = m.assess(groups)
        self.assertEqual([len(a) for a in groups.values()], [907, 641, 809, 710])
        self.assertEqual(sum(len(a) for a in groups.values()), 3067)
        self.assertEqual([g["curves"][2]["train_adc_range"]["count"] for g in result],
                         [92, 641, 809, 364])
        for hold, g in zip(m.GROUPS, result, strict=True):
            self.assertNotIn(hold, g["training_records"])
            self.assertEqual(g["training_rank"], 3)
            changed = {k: a.copy() for k, a in groups.items()}
            changed[hold][:, 3] += 1.
            other = next(q for q in m.assess(changed) if q["held_record"] == hold)
            self.assertEqual(g["curves"][2]["coefficients"], other["curves"][2]["coefficients"])
        bad = dict(members)
        bad[m.CAL+"temperature_data.csv"] = b"invalid"
        with self.assertRaises(ValueError):
            m.groups(bad)

    @unittest.skipUnless(os.getenv("OEAL_BACHA_CALIBRATION_ARCHIVE"), "exact source required")
    def test_actual_output(self):
        source = os.environ["OEAL_BACHA_CALIBRATION_ARCHIVE"]
        r = m.replay(source)
        self.assertEqual(r["held_fault_class_unseen_in_training"], 9)
        self.assertEqual(r["documented_divider_ohm"], 10000)
        self.assertEqual(r["hypothetical_negative_divider_ohm"], 1000)
        self.assertTrue(all(
            q["curves"][1]["name"] == "hypothetical_1k_same_coefficients"
            for q in r["groups"]
        ))
        self.assertFalse(r["classifier_trained"])
        self.assertFalse(r["same_sensor_as_fault_verified"])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"out.json"
            args = [source, "--output", str(p)]
            m.main(args)
            m.main([*args, "--verify-only"])
            with self.assertRaises(ValueError):
                m.main(args)
