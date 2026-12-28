import cmath
import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from benchmarks.fang_binding import CONTROL, PLANT, TOL_A, _simulate, probe, project
from oeal.agent_tools import record_ledger_object
from oeal.models import MotorParameters
from oeal.paper_confirmation import STATES, UPDATES, _complex_reference
from oeal.studies import MOTOR
from oeal.transforms import inverse_park


class FangBindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = probe()

    def test_same_conditions_and_independent_recurrence(self):
        self.assertEqual(self.record["status"], "simulated")
        self.assertTrue(self.record["closed_loop_admission"].startswith("blocked"))
        self.assertEqual(self.record["scientific_acceptance"], "not_evaluated")
        for name, run in self.record["runs"].items():
            self.assertLess(run["peak_command_v"], 48 / math.sqrt(3))
            self.assertLess(run["max_reference_error_a"], TOL_A)
            rows = run["trace"]["samples"]
            self.assertEqual(len(rows), 300)
            state = dict.fromkeys(STATES, 0.)
            previous = current = 0j
            for k, row in enumerate(rows):
                t, theta, d, q, r, pd, pq, a, b, vd, vq, ud, uq, nd, nq, xd, xq, *mem = row
                self.assertEqual(t, k * .0001)
                self.assertAlmostEqual(theta, .05 * k)
                self.assertEqual(r, .1 if k >= 50 else 0.)
                self.assertEqual(complex(d, q), current)
                self.assertEqual(complex(pd, pq), previous)
                self.assertLess(abs(complex(a, b) - previous * cmath.exp(.05j * (k-1))), 1e-11)
                self.assertLess(abs(complex(vd, vq) - previous * cmath.exp(-.05j)), 1e-11)
                if name == "mfcc":
                    sample = dict(i_d=d, i_q=q, r_d=0., r_q=r, v_d=pd, v_q=pq)
                    ref = _complex_reference(sample, state)
                    self.assertAlmostEqual(ud, ref["ud"], places=10)
                    self.assertAlmostEqual(uq, ref["uq"], places=10)
                    new = {key: ref[value] for key, value in UPDATES.items()}
                    for observed, expected in zip(mem, [*state.values(), *new.values()],
                                                  strict=True):
                        self.assertAlmostEqual(observed, expected, places=10)
                    state = new
                elif k == 0:
                    self.assertEqual((ud, uq), (0., 15.))
                current = complex(nd, nq)
                self.assertLess(abs(current - complex(xd, xq)), TOL_A)
                previous = complex(ud, uq)

    def test_blocked_without_partial_trajectories(self):
        for options in (dict(motor=MotorParameters(**MOTOR)), dict(omega=501.),
                        dict(motor=replace(PLANT, q_inductance_h=.008)),
                        dict(control=replace(CONTROL, control_period_s=50e-6)),
                        dict(control=replace(CONTROL, delay_samples=0)),
                        dict(control=replace(CONTROL, bandwidth_per_s=2000.))):
            result = probe(**options)
            self.assertEqual(result["status"], "blocked")
            self.assertNotIn("runs", result)
        result = probe(control=replace(CONTROL, iq_reference_a=.25))
        self.assertIn("saturation", result["reason"])
        self.assertNotIn("runs", result)

    def test_pi_limiter_blocks_even_at_initial_feedforward(self):
        with self.assertRaisesRegex(ValueError, "PI saturation at tick 0"):
            _simulate(None, PLANT, replace(CONTROL, vdc_v=20.), 500.)

    def test_wrong_projection_and_corrupt_plant_blocked(self):
        with patch("benchmarks.fang_binding.inverse_park",
                   lambda d, q, angle: inverse_park(d, q, angle + .05)):
            self.assertIn("epoch", probe()["reason"])
        with patch("benchmarks.fang_binding.advance_electrical", return_value=(0., 0.)):
            self.assertIn("reference mismatch", probe()["reason"])

    def test_view_is_ledger_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp)
            for record in (self.record, probe(omega=499.)):
                digest = record_ledger_object(ledger, record)
                view = project(ledger, record)
                self.assertEqual(view["ledger_object_sha256"], digest)
                self.assertEqual(view["experiment"].get("runs"), record.get("runs"))
                self.assertEqual(len(view["nodes"]), 12)
                for signal in view["signals"]:
                    trace = record["runs"][signal["run"]]["trace"]
                    self.assertIn(signal["column"], trace["columns"])
                (ledger / (digest + ".json")).write_text("{}")
                with self.assertRaisesRegex(ValueError, "corrupt"):
                    project(ledger, record)
