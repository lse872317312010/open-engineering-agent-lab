"""Adversarial evidence checks. No production controller import is needed for the reports."""

import copy
import json
import unittest
from pathlib import Path

import numpy as np
from audit import check_spectra, load
from audit_aperture import confirmed, verdict
from inputs import HERE, Sources, check_clock, config, read_inputs, verified
from proof import attest, checked

EVIDENCE = HERE / "evidence"


class Integrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config()
        cls.src = Sources(
            cls.cfg, read_inputs(cls.cfg, HERE / "members" if (HERE / "members").is_dir() else None)
        )
        cls.meta, cls.raw, cls.rows, _ = load(EVIDENCE)
        cls.proof = (EVIDENCE / "axioms.txt").read_text()

    def test_every_lemma_and_reports(self):
        self.assertEqual(len(attest(False)), 30)
        for mutated in [
            self.proof.replace("Quot.sound", "sorryAx", 1),
            self.proof.replace("propext", "New.assume", 1),
            self.proof.split("\n", 1)[1],
            self.proof + self.proof.splitlines()[0],
        ]:
            with self.subTest(end=mutated[-24:]), self.assertRaises(ValueError):
                checked(mutated)

    def test_reject_missing_and_forged_pole(self):
        broken = self.rows.copy()
        changed = copy.deepcopy(broken[0])
        changed["poles"][0] = [0.23, 0.001]
        broken[0] = changed
        for rows in (self.rows[:-1], broken):
            with self.assertRaises(ValueError):
                check_spectra(self.cfg, self.src.base, self.src.original, self.raw, rows)

    def test_prevent_false_jury_on_mismatch(self):
        rows = self.rows.copy()
        self.assertFalse(rows[0]["matched"])
        rows[0] = dict(rows[0], margins=[1, 1, 1])
        with self.assertRaisesRegex(ValueError, "overclaim"):
            check_spectra(self.cfg, self.src.base, self.src.original, self.raw, rows)

    def test_tied_deadline_slot_compare_and_aperture(self):
        z = self.src.clock_record("late")
        tie = int(np.flatnonzero(z["slack_ns"] == 0)[0])
        for field in ("owner", "slot", "latch_a", "adc_time_ns", "missed"):
            broken = z.copy()
            broken[field] = z[field].copy()
            broken[field][tie] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_clock("late", broken, self.cfg["clocks"], self.src.clock)

    def test_no_silent_parent_change(self):
        data = Path(__file__).with_name("contract.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "source digest"):
            verified(data + b" ", self.meta["contract"], "contract")

    def test_integer_bracket_direction_and_width(self):
        case = json.loads((EVIDENCE / "aperture/changes.json").read_bytes())[0]
        key = (case["hz"], case["scale"], case["gain"], *case["grid_ns"])
        self.assertTrue(confirmed(case, key))
        for edit in (
            dict(age_ns=[case["age_ns"][0], case["age_ns"][1] + 1]),
            dict(verdicts=case["verdicts"][::-1]),
            dict(confirmed=False),
        ):
            with self.assertRaises(ValueError):
                confirmed(dict(case, **edit), key)
        boxes = copy.deepcopy(case["boxes"][0])
        boxes[0][4] -= 50
        with self.assertRaises(ValueError):
            verdict(boxes)

    def test_missed_profile_must_have_a_hold(self):
        masks = self.raw["late"]
        self.assertGreater(masks.sum(), 0)
        self.assertFalse(self.raw["fixed"].any())
        self.assertFalse(masks[0])


if __name__ == "__main__":
    unittest.main()
