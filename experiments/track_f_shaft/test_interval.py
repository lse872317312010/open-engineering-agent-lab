"""A deliberately hidden peak on an auxiliary synthetic input, separate from the replay."""

import math
import unittest

from experiments.track_f.wrobel.model import Mechanics
from experiments.track_f_shaft.interval import audit


def _held(load):
    plant = Mechanics(dict(j_kg_m2=.0044, speed_rpm=1450, t1_s=.203, t2_s=.203, tc_s=.0026))
    x, rows = plant.to_si([0.]*4), []
    for k in range(11):
        for _ in range(10):
            x = plant.advance(x, .5, load, .0005)
        a, b, shaft, _ = plant.from_si(x, load)
        rows.append(dict(tick=k, time_s=k*.005, next_time_s=(k+1)*.005, applied_pu=.5,
                         load_pu=load, w1_pu=a, w2_pu=b, shaft_pu=shaft))
    return rows


class HeldIntervals(unittest.TestCase):
    def test_unseen_peak(self):
        rows = _held(.1001)
        self.assertLess(max(abs(r["shaft_pu"]) for r in rows), .6)
        result = audit(rows)
        self.assertEqual((result["hidden_intervals"], result["violated_intervals"]), (1, 1))
        self.assertAlmostEqual(result["peak_shaft_pu"], .6001, places=12)
        # From rest m = center (1 - cos(ft)), w1' = 0 at m = drive.
        f = math.sqrt(2/(.203*.0026))
        t = math.acos(1-.5/.30005)/f
        self.assertAlmostEqual(result["first_violation_s"], math.acos(1-.6/.30005)/f, places=12)
        self.assertAlmostEqual(result["peak_w1_pu"],
                               (.19995*t + .30005*math.sin(f*t)/f)/.203, places=12)
        self.assertLess(result["max_rk4_residual_pu"], 1e-12)
        self.assertEqual(audit(_held(.05))["first_violation_s"], -1)
        grazing = audit(_held(.1))
        self.assertEqual((grazing["grazing_intervals"], grazing["violated_intervals"]), (1, 0))

    def test_corrupt_endpoint_clock_or_quantization(self):
        rows = _held(.1001)
        for name, value in (("w2_pu", 0.), ("next_time_s", .05), ("applied_pu", .49)):
            with self.subTest(field=name), self.assertRaises(ValueError):
                audit(rows[:-1] + [rows[-1] | {name: value}])
