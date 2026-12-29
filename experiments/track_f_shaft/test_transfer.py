"""Scoped regression checks. No other drive cases or Track F papers are simulated."""

import unittest
from copy import deepcopy
from importlib.util import find_spec
from itertools import product
from unittest.mock import patch

import numpy as np

from experiments.track_f_shaft import control, reach, reference


class VertexLabels(unittest.TestCase):
    """No plant rerun. Use the two recorded three-reading histories and held inputs."""

    def test_common_left_endpoint(self):
        offsets, radius, sensitivity = reference._corners()
        model = reference._transition(reference.STAND)
        cases = [
            (7, 179, 1, [-.05024074317259936, -.047679579660434304, -.045151309558319086],
             [0., 0.], -.1, 0, .10188522646775075, .10429969222535737),
            (8, 94, 4, [.14665693841088165, .1424446463213821, .15101049817411716],
             [0., .5], .2, 62, .11753368025873426, .12013529520253416),
        ]
        for mode, tick, stage, y, applied, target, index, peak, bound in cases:
            x = [*reference._recover(y, applied), 0.]
            _, plan = reference._predictions(x, 0., target, model, radius)
            windows = list(reference._witness(mode, tick, plan, offsets, radius, sensitivity))
            r = windows[stage-1]
            self.assertEqual(r["critical_vertex"], index)
            self.assertAlmostEqual(r["corner_peak_shaft_pu"], peak, delta=2e-14)
            self.assertAlmostEqual(r["bound_shaft_pu"], bound, delta=2e-14)

    def test_global_tie_rule_never_rounds_the_peak_or_chains(self):
        peaks = np.zeros((64, 3))
        tol = 2.**-49
        peaks[0, 2], peaks[1, 2], peaks[2, 2] = .25-2*tol, .25-tol, .25
        old = peaks.copy()
        self.assertEqual(reference._critical_vertex(peaks), 1)
        np.testing.assert_array_equal(peaks, old)
        # One extra unit-scale ulp beyond the tie band must select the true extremum.
        peaks[1, 2] = .25-tol-np.spacing(1.)
        self.assertEqual(reference._critical_vertex(peaks), 2)
        peaks[0, 2] = .25-np.spacing(1.)
        self.assertEqual(reference._critical_vertex(peaks), 0)
        self.assertEqual(np.max(peaks), .25)

    def test_wrong_vertex_or_wrong_key_rejected(self):
        r = dict(mode=7, tick=179, stage=1, critical_vertex=0)
        reference.verify_vertices([r], [r.copy()])
        # 8 is a tied but noncanonical v1 ID. 16 is outside the extremal set.
        changes = [dict(critical_vertex=i) for i in (8, 16, 64, -1, .1)]+[dict(stage=2)]
        for change in changes:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "critical vertex"):
                reference.verify_vertices([r], [r | change])
        with self.assertRaises(ValueError):
            reference.verify_vertices([r], [])


@unittest.skipUnless(find_spec("scipy"), "optional research dependency")
class StandTransfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.stops, cls.params, _ = control.run()
        cls.data["feasibility"], cls.certs = reach.run(cls.data, cls.stops)
        # No producer ranking, observer reconstruction, expm, LP or native integration on audit.
        with (
            patch.object(control, "select", side_effect=AssertionError),
            patch.object(control.Stand, "estimate", side_effect=AssertionError),
            patch.object(control.Mechanics, "advance", side_effect=AssertionError),
            patch("scipy.linalg.expm", side_effect=AssertionError),
            patch("scipy.optimize.linprog", side_effect=AssertionError),
        ):
            cls.results, cls.windows = reference.check(cls.data, cls.stops, cls.params)
            cls.bounds = reach.verify(cls.data, cls.stops, cls.certs)

    def rows(self, name, kind="native"):
        return [r for r in self.data[kind] if r["mode"] == control.MODES.index(name)]

    def test_refusal_is_not_an_applied_command(self):
        self.assertEqual((self.results["native_holds"], self.results["decisions"]), (1652, 1412))
        self.assertLess(self.results["max_signal_residual"], 2e-11)
        for name, k in zip(control.MODES[:4], [18, 17, 29, 148], strict=True):
            self.assertEqual(self.stops[name]["tick"], k)
            self.assertEqual(self.stops[name]["feasible_pairs"], 0)
            self.assertEqual(self.rows(name)[-1]["tick"], k-1)
            self.assertEqual(self.rows(name, "decisions")[-1]["tick"], k-1)
        audit = self.results["continuous"]
        self.assertAlmostEqual(audit["legacy_d1"]["first_violation_s"], .079242352562, places=10)
        self.assertEqual(audit["legacy_d0"]["violated_intervals"], 3)
        self.assertEqual(audit["truth_nominal"]["violated_intervals"], 1)
        self.assertEqual(audit["pi"]["violated_intervals"], 14)
        for name in control.MODES[4:-1]:
            self.assertEqual(len(self.rows(name)), 240)
            self.assertEqual(audit[name]["violated_intervals"], 0)

    def test_same_endpoints_with_and_without_queue(self):
        self.assertEqual(self.bounds["cases"], 105)
        self.assertLess(self.bounds["widest_bracket_pu"], 1e-12)
        self.assertLess(self.bounds["max_witness_gap_pu"], 2e-12)
        rows = [r for r in self.rows("legacy_d1", "feasibility")
                if r["truth"] and r["matched"] and r["tick"] >= 14 and r["endpoints"] == 4]
        self.assertEqual([r["feasible_pairs"] for r in rows if r["queued"]], [12, 0, 0, 0, 0])
        self.assertEqual([r["feasible_pairs"] for r in rows if not r["queued"]], [15, 12, 0, 0, 15])
        self.assertEqual(rows[0]["first_mask"], 7)
        self.assertGreater(rows[2]["first_min_pu"], .608)
        self.assertLess(rows[2]["upper_pu"], -.011)
        self.assertGreater(rows[3]["lower_pu"], .026)
        legacy = [r for r in self.rows("legacy_d1", "feasibility")
                  if not r["truth"] and not r["matched"] and r["queued"]]
        self.assertEqual((legacy[-1]["first_empty_stage"], rows[-2]["first_empty_stage"]), (2, 1))

    def test_handover_preserves_history_until_the_first_nonviable_request(self):
        original, live = self.rows("legacy_d1"), self.rows("handover")
        monitor = self.data["monitor"]
        self.assertEqual([r["continuations"] for r in monitor[11:]], [3, 1, 0])
        self.assertEqual([r["tick"] for r in monitor if r["switched"]], [13])
        for k in range(14):
            for c in ("w1_pu", "w2_pu", "shaft_pu", "applied_pu"):
                self.assertEqual(original[k][c], live[k][c])
        self.assertEqual([live[k]["applied_pu"] for k in (13, 14)], [.5, -1.])
        self.assertEqual([live[k]["command_pu"] for k in (12, 13)], [.5, -1.])
        self.assertAlmostEqual(self.bounds["handover"]["box_load_forecast_pu"], .61329224)
        self.assertLess(self.bounds["handover"]["original_load_forecast_pu"], .6)
        self.assertEqual([r["command_pu"] for r in self.rows("guard")],
                         [r["command_pu"] for r in self.rows("causal")])
        self.assertEqual(sum(r["center_pairs"]-r["feasible_pairs"]
                             for r in self.rows("guard", "decisions")), 20)

    def test_measurement_and_load_vertices(self):
        self.assertEqual(self.results["guard_vertex_holds"], 122880)
        critical = min(self.windows, key=lambda r: r["sensor_contact_pu"])
        self.assertEqual((critical["mode"], critical["tick"], critical["stage"]), (8, 11, 4))
        self.assertLess(max(r["bound_shaft_pu"] for r in self.windows), .597)
        self.assertGreater(min(r["sensor_sufficient_pu"] for r in self.windows), 7.2e-6)
        # Reconstruct the endpoint directly from the three readings, actual past commands,
        # 64 disturbance vectors and eight independent signed sensor error histories.
        k = 11
        run = self.rows("handover")
        y = np.array([r["w1_pu"] for r in run[k-3:k]])
        u = [r["applied_pu"] for r in run[k-2:k]]
        plan = [r["planned_pu"] for r in self.windows if r["mode"] == 8 and r["tick"] == k]
        peak = 0.
        for noise, loads in product(product((-1., 1.), repeat=3), reference.SIGNS):
            actual = y-np.array(noise)*critical["sensor_contact_pu"]
            x = reference._recover(actual, u, loads[:2])
            for action, load in zip(plan, loads[2:], strict=True):
                x = reference.mechanical(reference.STAND, [*x, load], action, .005)[:3]
            peak = max(peak, abs(x[2]))
        self.assertAlmostEqual(peak, .6, places=11)

    def test_corrupt_inputs_rejected(self):
        for name, col in (("native", "applied_pu"), ("decisions", "est_shaft_pu"),
                          ("decisions", "feasible_pairs"), ("decisions", "next_shaft_pu")):
            altered = self.data[name].copy()
            altered[8] = altered[8] | {col: altered[8][col]+.5}
            with self.subTest(name=name, col=col), self.assertRaises(ValueError):
                reference.check(self.data | {name: altered}, self.stops, self.params)
        params = deepcopy(self.params)
        params["radius_pu"][0] = [0.]*3  # omits past unknown loads
        with self.assertRaises(ValueError):
            reference.check(self.data, self.stops, params)
        for field, value in (("dual_weights", [-1.]), ("inequality_order", "(u,v,v)"),
                             ("prefix_counts", [25]*3)):
            certs = self.certs.copy()
            certs[0] = certs[0] | {field: value}
            with self.subTest(field=field), self.assertRaises(ValueError):
                reach.verify(self.data, self.stops, certs)
