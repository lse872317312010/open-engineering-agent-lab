"""Analytic checks and adverse examples for the registered work definitions."""

import csv
import io
import math
import unittest

import numpy as np
from period_math import curve, decision, decomposition, delta_work, study, table_check
from period_scope import BUDGET, CHECKS, HERE, digest, dump, plan, read
from review_period import curve_csv, match


def samples(step=0.5, end=90, *, bias=0, slope=0, scale=0):
    rows = []
    for i, x in enumerate(np.arange(0, end + step, step)):
        theta = math.radians(x)
        # Both channels have the same energy except for a deliberately
        # nonconservative offset. Force the sliding-band contribution to matter.
        u = slope * theta + scale * (math.cos(24 * theta) - 1)
        t = -slope + 24 * scale * math.sin(24 * theta)
        rows.append(
            dict(
                grid=0,
                key=f"p{i}",
                angle_deg=float(x),
                domain_j=4 + 0.3 * u,
                band_j=1 + 0.7 * u,
                stress_nm=t + bias,
                gap_nm=t,
                nodes=100,
                elements=180,
                newton_iterations=3,
                retained=False,
                solution=digest(b"a"),
            )
        )
    return rows


class NumericalEvidence(unittest.TestCase):
    def test_reference_work_and_independent_knots(self):
        ref, raw, history = table_check()
        self.assertEqual(raw.size, 91)
        self.assertNotEqual(raw[0], raw[-1])
        self.assertEqual(len(history["original"]["gap"]), 31)
        self.assertTrue(ref["same_integral"])
        self.assertLess(ref["max_difference_j"], CHECKS["spline_j"])
        self.assertAlmostEqual(ref["raw_j"], -0.003136068527939595, 14)

    def test_si_scale_and_derivative_on_open_interval(self):
        for h in [1, 0.5, 0.25]:
            r, y = curve(samples(h, 12, slope=0.14))
            self.assertAlmostEqual(r["energy_change_j"], 0.14 * math.radians(12), 14)
            np.testing.assert_allclose(y["virtual_nm"], -0.14, atol=1e-12)
            self.assertLess(r["channels"]["stress"]["prefix"]["abs"], 2e-15)
            self.assertIsNone(r["channels"]["stress"]["screen"]["consistent"])
            self.assertEqual(r["derivative_samples"], r["count"] - 4)
            self.assertEqual(r["channels"]["gap"]["pitch"], [])

    def test_small_bias_clears_torque_and_fails_period(self):
        b = -0.002
        r, y = curve(samples(bias=b, scale=0.01))
        c = r["channels"]["stress"]
        self.assertTrue(c["screen"]["torque_rms"])
        self.assertFalse(c["screen"]["net_work"])
        self.assertFalse(c["screen"]["consistent"])
        self.assertAlmostEqual(c["work_j"], b * math.pi / 2, 14)
        self.assertAlmostEqual(c["mean_nm"], b, 14)
        self.assertTrue(r["channels"]["gap"]["screen"]["consistent"])
        self.assertEqual(len(c["pitch"]), 6)
        self.assertAlmostEqual(sum(x["work_j"] for x in c["pitch"]), y["stress_j"][-1], 15)

    def test_prefix_cancellation_is_not_conservation(self):
        rows = samples()
        for r in rows:
            r["gap_nm"] = 0.02 * math.sin(4 * math.radians(r["angle_deg"]))
        a = curve(rows)[0]["channels"]["gap"]
        self.assertAlmostEqual(a["work_j"], 0.0, 14)
        self.assertTrue(a["screen"]["net_work"])
        self.assertTrue(a["screen"]["torque_rms"])
        self.assertFalse(a["screen"]["prefix"])
        self.assertFalse(a["screen"]["consistent"])
        self.assertAlmostEqual(a["prefix"]["index"] * 0.5, 45)

    def test_unwrapped_last_point_stored_change(self):
        rows = samples(1, 90)
        rows[-1]["domain_j"] += 0.001
        rows[-1]["stress_nm"] = 0.04
        r, _ = curve(rows)
        c = r["channels"]["stress"]
        self.assertAlmostEqual(c["work_j"], 0.02 * math.radians(1), 14)
        self.assertAlmostEqual(c["endpoint_difference_nm"], 0.04, 14)
        self.assertAlmostEqual(r["energy_change_j"], 0.001, 14)
        self.assertTrue(c["screen"]["net_work"])
        self.assertFalse(c["screen"]["stored_change"])
        self.assertFalse(c["screen"]["consistent"])

    def test_no_derivative_extrapolation_or_short_window_verdict(self):
        for n in range(2, 5):
            rows = samples(0.25, 1)[:n]
            r, y = curve(rows)
            self.assertEqual(y["virtual_nm"].size, 0)
            self.assertIsNone(r["channels"]["stress"]["torque_rms_nm"])
            self.assertIsNone(r["channels"]["stress"]["screen"]["consistent"])
        self.assertIsNone(decision(0, 0, 0, None, True)["consistent"])

    def test_csv_has_blank_endpoints_and_actual_aperture(self):
        req = read(HERE / "request.json")
        rows = samples(0.5, 15, slope=0.025)
        data = list(csv.DictReader(io.StringIO(curve_csv(rows, req).decode())))
        self.assertEqual(len(data), 31)
        self.assertEqual(float(data[-1]["aperture_deg"]), 37.5)
        self.assertEqual([i for i, r in enumerate(data) if not r["virtual_nm"]], [0, 1, 29, 30])
        self.assertAlmostEqual(float(data[8]["virtual_nm"]), -0.025, 12)
        self.assertAlmostEqual(float(data[-1]["gap_j"]), -0.025 * math.pi / 12, 14)

    def test_hard_bounds_and_order_specific_dominance(self):
        self.assertTrue(delta_work(0, BUDGET)["passes"])
        self.assertFalse(delta_work(0, math.nextafter(BUDGET, 1))["passes"])
        a = decomposition(-4, -4, -4, -4, -4, 0, 0, 0)
        self.assertEqual(a["dominant"], "extraction")
        b = decomposition(-4, -4, -4, -4, 0, 0, 0, 0)
        self.assertIsNone(b["dominant"])
        self.assertEqual(b["interaction_j"], -4)
        c = decomposition(-4, -2, -2, -2, 0, 0, 0, 0)
        self.assertIsNone(c["dominant"])

    def test_no_missing_angles_mixed_meshes_or_invalid_signal(self):
        rows = samples(0.5, 15)
        for corrupt in (
            rows[:5] + rows[6:],
            rows[1:] + rows[-1:],
            rows[:-1] + [dict(rows[-1], grid=1)],
            rows[:-1] + [dict(rows[-1], band_j=math.nan)],
            rows[:1],
        ):
            with self.assertRaises(ValueError):
                curve(corrupt)
        with self.assertRaisesRegex(ValueError, "full registered matrix"):
            study(rows)

    def test_schedule_endpoints_and_unaccepted_inputs(self):
        self.assertEqual(len(set(plan())), 1083)
        self.assertEqual(plan()[360:362], [(0, 360), (1, 0)])
        req = read(HERE / "request.json")
        self.assertEqual(plan(req), [(0, i) for i in range(0, 61, 2)])
        self.assertEqual(plan(dict(req, start_deg=2.25, end_deg=2.75)), [(0, 9), (0, 11)])
        for k, v in (
            ("grid", True),
            ("grid", 3),
            ("step_deg", 0.75),
            ("start_deg", 0.125),
            ("step_deg", 1.5),
            ("end_deg", 91),
            ("end_deg", 0.25),
            ("start_deg", -1),
            ("end_deg", math.inf),
            ("schema", "unexpected"),
            ("keep", True),
        ):
            with self.subTest(k=k, value=v), self.assertRaises(ValueError):
                plan(dict(req, **{k: v}))

    def test_numeric_tolerance_cannot_silence_failures(self):
        a = dict(value=0.00001, screen=dict(passes=False), short=None)
        match(a, dict(a, value=0.000010000000001))
        for fake in [
            dict(a, screen={"passes": True}),
            dict(a, screen={"passes": 0}),
            dict(a, value=0.000011),
            dict(a, short=True),
            dict(a, added=1),
        ]:
            with self.assertRaises(ValueError):
                match(a, fake)
        with self.assertRaises(ValueError):
            dump(dict(v=math.nan))
