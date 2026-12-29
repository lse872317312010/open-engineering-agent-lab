"""Analytic controls and tiny, unmeasured arrays in the benchmark's column order."""

import copy
import itertools
import json
import unittest

import numpy as np

from benchmarks.f_tnn_real_data import BOUNDARY, HEADER, NAMES
from experiments.track_f_closure import oltem


def _tiny():
    cases = {
        4: [[1, 3, 4, 5, 0, 7], [2, 3, 4, 9, 0, 7]],
        60: [[1, 3, 4, 5, 1, 7], [1, 3, 0, 5, 1, 7]],
        62: [[a, 5, 6, 7, 8, 9] for a in (4, 3, 2)],
        74: [[a, b, 6, 6, 6, 6] for a, b in ((0, 4), (1, 2), (4, 1), (2, 2))],
    }
    rows = []
    for pid, values in cases.items():
        block = np.zeros((len(values), len(HEADER)))
        block[:, [HEADER.index(k) for k in NAMES + BOUNDARY]] = values
        block[:, -1] = pid
        rows.append(block)
    return np.vstack(rows)


class TestOltem(unittest.TestCase):
    def test_local_global_and_reciprocal_obstructions(self):
        data = _tiny()
        traces, report = oltem.run(data)
        oltem.verify(traces, report, data)
        json.dumps([traces, report], allow_nan=False)
        a, b, c, d = traces["local"][-4:]
        self.assertEqual((a["ambiguous_rows"], a["forced_rows"], a["mean_width_k"]), (4, 1, 4))
        self.assertEqual((b["sign_failures"], b["monotone_failures"]), (0, 1))
        self.assertEqual(c["sign_failures"], 2)
        self.assertEqual(d["monotone_failures"], 0)
        _, b, c, d = traces["floor"][-4:]
        self.assertEqual((b["fixed_minimax_k"], b["all_minimax_k"]), (1, 0.5))
        self.assertEqual((c["fixed_minimax_k"], c["all_minimax_k"]), (2, 1))
        self.assertEqual(c["mse_lower_k2"], 0.625)
        self.assertEqual(c["mse_attained"], 1)
        self.assertEqual(d["fixed_minimax_k"], 0)
        witness = traces["cut"][-1]
        self.assertEqual(witness["conflicts"], 1)
        self.assertEqual(witness["residual_lower_k"], 0.25)
        self.assertEqual((witness["first_s"], witness["second_s"]), (0, 1))

    def test_no_conflict_at_ratio_equality(self):
        data = _tiny()
        # Both cuts require equality of the two capacities.
        data[-3, HEADER.index("stator_yoke")] = 3
        data[-1, HEADER.index("pm")] = 3
        traces, report = oltem.run(data)
        oltem.verify(traces, report, data)
        row = traces["cut"][-1]
        self.assertEqual((row["opposed_pairs"], row["conflicts"]), (1, 0))

    def test_all_short_envelopes_against_every_possible_witness(self):
        for values in itertools.product((0, 2, 4), repeat=7):
            a, b = values[:4], values[4:]
            fixed, moving = oltem._radii(a, b)
            expect_fixed = expect_moving = 0
            for r, k in itertools.combinations(range(4), 2):
                drop, room = a[r] - a[k], min(b[r:k]) - a[k]
                expect_fixed = max(expect_fixed, min(drop // (2 if r else 1), room))
                expect_moving = max(expect_moving, min(drop, room) // 2)
            self.assertEqual((fixed[0], moving[0]), (expect_fixed, expect_moving))

    def test_profile_validation_and_leakage(self):
        data = _tiny()
        augmented = np.vstack((np.full((2, len(HEADER)), 3.0), data))
        augmented[:, HEADER.index("torque")] = -500
        self.assertEqual(oltem.run(data), oltem.run(augmented))
        for bad in (data[:-4], data[:, :-1], np.vstack((data, data[:1]))):
            with self.assertRaises(ValueError):
                oltem.run(bad)
        data[2, 8] = np.nan
        with self.assertRaises(ValueError):
            oltem.run(data)

    def test_reject_alterations(self):
        data = _tiny()
        streams, report = oltem.run(data)
        self.assertEqual({r["profile"] for r in streams["oltem_controls"]}, {0, 1, 2, 3})
        for stem, key in (("oltem_controls", "b0_c"),
                          ("local", "sign_failures"), ("floor", "fixed_minimax_k"),
                          ("cut", "first_s"), ("cut", "residual_lower_k")):
            changed = copy.deepcopy(streams)
            changed[stem][-1][key] += 1
            with self.assertRaises(ValueError):
                oltem.verify(changed, report, data)
        changed = copy.deepcopy(report)
        changed["metrics"]["profiles"] += 1
        with self.assertRaises(ValueError):
            oltem.verify(streams, changed, data)


    def test_native_examples_and_standalone_controls(self):
        streams, report = oltem.run(None)
        result = oltem.verify(streams, report, None)
        self.assertEqual(result["certified_radii"], 8)
        self.assertEqual(report["parameters"]["synthetic_ids"], [0, 1, 2, 3])
        self.assertEqual(streams["local"][0]["intervals"], 6)
        pulse = streams["local"][1]
        self.assertEqual((pulse["sign_failures"], pulse["max_shortage_k"]), (0, 2.5))
        self.assertEqual(streams["cut"][2]["residual_lower_k"], 0.625)
        self.assertEqual(streams["floor"][3]["mse_lower_k2"], 11.71875)

    def test_display_allowance_and_independent_reset(self):
        data = np.full((20, len(HEADER)), 10.)
        data[:, -1] = np.repeat([17, 71], 10)
        data[:10, 8] = np.arange(9, -1, -1)
        data[10:, :-1] = 0
        streams, report = oltem.run(data)
        oltem.verify(streams, report, data)
        self.assertEqual(len(streams["floor"]), 6)
        old, new = streams["floor"][-2:]
        self.assertEqual((old["fixed_minimax_k"], old["all_minimax_k"]), (9, 4.5))
        self.assertAlmostEqual(old["after_display_lower_k"], 4.5 - 5e-6)
        self.assertEqual(new["fixed_minimax_k"], 0)
        self.assertEqual(streams["floor"][3]["after_display_lower_k"], 5)
        data[9, -1] = 71
        with self.assertRaises(ValueError):
            oltem.run(data)

    def test_disjoint_bound_when_constant_minimum_is_not_certified(self):
        data = _tiny()
        data[4:7, 8] = [1., 4., 2.]
        streams, report = oltem.run(data)
        oltem.verify(streams, report, data)
        row = streams["floor"][-2]
        self.assertEqual(row["mse_attained"], 0)
        self.assertEqual(row["mse_lower_k2"], 0.25)


    def test_only_native_width_has_platform_tolerance(self):
        streams, report = oltem.run(None)
        perturbed = copy.deepcopy(streams)
        perturbed["local"][0]["mean_width_k"] += 5e-13
        oltem.verify(perturbed, report, None)
        for profile, col, delta in ((0, "mean_width_k", 2e-12), (1, "mean_width_k", 1e-15),
                                    (0, "max_shortage_k", 1e-15)):
            mutated = copy.deepcopy(streams)
            mutated["local"][profile][col] += delta
            with self.assertRaises(ValueError):
                oltem.verify(mutated, report, None)
