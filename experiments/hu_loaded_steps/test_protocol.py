"""Known identities and causal null controls, independent of the new simulation output."""

import unittest

import numpy as np
from plan import (
    BASE,
    BY_KEY,
    GOAL,
    PAIRS,
    STUDY,
    all_trials,
    groups,
    prior,
    prior_selection,
    read,
    roles,
)


class Controls(unittest.TestCase):
    def test_schedule(self):
        self.assertEqual(prior_selection(), STUDY["diagnostic"])
        self.assertEqual(PAIRS, [(1, 2), (2, 4), (4, 8)])
        tasks = all_trials()
        self.assertEqual(len(tasks), len(set(t.key for t in tasks)))
        self.assertEqual(len(tasks), 174)
        self.assertEqual(sum(t.inherited for t in tasks), 60)
        self.assertEqual(sum(t.donor is not None for t in tasks), 54)
        self.assertEqual(len(groups()), 30)
        for t in tasks:
            self.assertFalse(t.cell.tracking)
            if t.inherited:
                self.assertEqual(BY_KEY[t.key]["status"], "complete")
        self.assertEqual(len(GOAL["inputs"]), 15)

    def test_user_request_is_never_a_control(self):
        q = read(BASE / "request.json")
        tasks = all_trials(q)
        self.assertEqual(len(tasks), 26)
        self.assertFalse(any(t.inherited for t in tasks))

    def test_only_one_input_changes_at_each_comparison(self):
        for point, arm in groups():
            for n, m in PAIRS:
                p = roles(point, arm, n)
                if "R" not in p:
                    continue
                a, b, c, d, r = (p[k] for k in "ABCDR")
                self.assertEqual(a.cell.n, c.cell.n)
                self.assertEqual(b.donor, r.donor)
                self.assertEqual(b.donor, a.cell)
                self.assertEqual(c.donor, d.cell)
                self.assertEqual(d.cell, r.cell)
                self.assertEqual(d.cell, b.cell)
                self.assertEqual(b.cell.n, m)

    def test_rail_override_must_be_blanked(self):
        masks = np.array([1, 3], dtype="i4")
        natural = np.array([1, 5, 2, 3])
        allowed = np.array([0, 4, 1, 0])
        np.testing.assert_array_equal(prior.rails_expected(masks, natural, allowed), [1, 1, 3, 3])
        with self.assertRaisesRegex(ValueError, "nonblanked"):
            prior.rails_expected(masks, natural, np.zeros(4, dtype=int))

    def test_exact_partition_and_opposite_orders(self):
        self.assertEqual(prior.split(1, 1, 1, 1, 1)["screen"], "mixed")
        for sign in (1, -1):
            self.assertEqual(prior.split(0, 0, 0, sign, sign)["screen"], "words")
            self.assertEqual(prior.split(0, sign, sign, 0, sign)["screen"], "fixed")
            q = prior.split(0, -1, 2, 3, 6)
            self.assertEqual(q["quadrature"], -1)
            self.assertEqual(q["diode"], 3)
            self.assertEqual(q["interaction"], 1)
            self.assertEqual(q["residual"], 0)

    def test_quantizer_ties_and_encoder_wrap(self):
        count = 262144
        origin = dict(
            probe_ia=np.array([0.5, 1.5, -0.5, -1.5]) / 1024,
            probe_ib=np.zeros(4),
            probe_bus=np.array([10.8] * 4),
            nominal_theta=np.array([-1, 1, count, count + 1]) * 2 * np.pi / count,
        )
        s = prior.analog_codes(origin, np.zeros((4, 4)))
        np.testing.assert_array_equal(s["adc_a"], [0, 2, 0, -2])
        np.testing.assert_array_equal(s["encoder"], [count - 1, 1, 0, 1])

    def test_terminal_u2_is_never_applied(self):
        a = {k: np.zeros(3, dtype=int) for k in (*prior.WORDS, *prior.SENSORS, *prior.LATCH)}
        b = {k: v.copy() for k, v in a.items()}
        b["u2c"][-1] = 1
        with self.assertRaisesRegex(ValueError, "before sensor"):
            prior.diagnostics(a, b)
        b["adc_bus"][-1] = 1
        d = prior.diagnostics(a, b)
        self.assertEqual(d["first_issue"], 2)
        self.assertIsNone(d["first_applied_half"])
