"""Counterexamples for the gates, matched comparisons and sensor boundary."""

import unittest
from dataclasses import asdict

import numpy as np
from paired import CFG, START, TICKS, cells, followup, selection

# isort: split
from check_pairs import validate_record
from verify_pairs import METRICS, bandwidth, compare, effect, gate, response_command, sensor_input


class Pairs(unittest.TestCase):
    def test_response_matrix(self):
        all_cases = cells() + followup()
        self.assertEqual(len(set(c.key for c in all_cases)), 192)
        self.assertEqual(
            set(all_cases),
            {x for block in ("Af", "Ar", "Bf", "Br", "G", "C") for x in selection(block)},
        )
        c = selection("C")
        self.assertTrue({r.seed for r in c}.isdisjoint({r.seed for r in cells()}))
        self.assertEqual({r.alpha_i for r in c}, {100, 200})

    def test_reference_step_is_fixed(self):
        # With no change in measured speed, tracking torque at the step is
        # unchanged but its next integral increment doubles at alpha_i=200.
        for c in selection("C"):
            w = np.full(TICKS, 9.0 * c.direction)
            _, iq, ff = response_command(c, w)
            torque = iq * 6 * CFG["flux_wb"] * c.direction
            self.assertAlmostEqual(torque[0], 0)
            self.assertAlmostEqual(torque[20], 0.2)
            self.assertAlmostEqual(torque[40], 0.2 * (1 + 0.001 * c.alpha_i))
            self.assertLessEqual(abs(iq).max(), 0.88 + 1e-12)
            self.assertFalse(ff.any())

    def test_tail_and_strict_phase(self):
        target = np.ones(TICKS) * 10
        actual = target.copy()
        actual[:START] = 0
        self.assertTrue(gate(actual, target, 0.95)["speed_pass"])
        self.assertFalse(gate(actual, target, 0.95)["phase_review_pass"])
        actual[-200:] += 0.13
        decision = gate(actual, target, 0.94)
        self.assertFalse(decision["speed_pass"])
        self.assertEqual(decision["worst_start_tick"], TICKS - 200)
        actual[-200:] = 10
        actual[START] = 9.79
        self.assertFalse(gate(actual, target, 0.94)["speed_pass"])

    def test_matrix(self):
        rows = [
            dict(key=c.key, **asdict(c), passed=False, **dict.fromkeys(METRICS, 1.0))
            for c in cells()
        ]
        by = {r["key"]: r for r in rows}
        links = compare(rows)
        self.assertEqual(len(links), 96)
        for row in links:
            a, b = by[row["a"]], by[row["b"]]
            self.assertEqual([k for k in asdict(cells()[0]) if a[k] != b[k]], [row["axis"]])
        with self.assertRaises(ValueError):
            compare(rows[:-1] + rows[:1])

    def test_ambiguity(self):
        self.assertEqual(effect([1, 1], [0.9, 1.2])["direction"], "uncertain")
        self.assertEqual(effect([1, 1], [0.9, 0.7])["direction"], "uncertain")
        self.assertEqual(effect([2, 2.01], [1, 1.02])["direction"], "lower")
        self.assertEqual(effect([1, 1.02], [2, 2.01])["direction"], "higher")

    def test_gain(self):
        with self.assertRaises(ValueError):
            bandwidth(1, 4000)

    def test_sign_and_seed(self):
        c = cells()[0]
        z = {"edge_half": np.arange(TICKS * 2), "load_nm": np.full(TICKS, -0.030)}
        for key in ("ia_a", "ib_a", "vdc_v", "theta_rad"):
            z["edge_" + key] = np.zeros(TICKS * 2)
        noise = np.random.default_rng(c.seed).integers(-1, 2, (TICKS, 4))
        noise[0] = 0
        for k, x in zip(("a", "b", "bus", "encoder"), noise.T, strict=True):
            z["noise_" + k] = x.copy()
        with self.assertRaises(ValueError):
            sensor_input(z, c)
        z["load_nm"][1220:1720] = -0.045
        z["load_nm"][7220:7720] = 0.015
        sensor_input(z, c)
        z["noise_encoder"][7311] += 1
        with self.assertRaises(ValueError):
            sensor_input(z, c)

    def test_issued_word(self):
        c = cells()[0]
        # A substituted block with matching file size but a different direction
        # must be rejected before attempting to use any numeric signal.
        row = {**asdict(c), "direction": 1}
        with self.assertRaisesRegex(ValueError, "axis"):
            validate_record(c, row, {})


if __name__ == "__main__":
    unittest.main()
