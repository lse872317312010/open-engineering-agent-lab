"""Fast checks using the delivered numerical witnesses. Run replay.py for full rechecks."""
import json
import math
import os
import unittest
from pathlib import Path

import numpy as np
from benchmarks.track_e import evidence, liu
from oeal.ir import document_hash

import diagnostics as d
import replay
from probe import HERE, sha

RESULT = Path(os.environ.get("OEAL_LIU_RESULT", HERE/"evidence"))


def signals(run):
    tr = run["trace"]
    data = np.array(tr["samples"], dtype=float)
    return (dict(zip(tr["columns"], data.T, strict=True)),
            np.rint(data[:, 0]*d.HZ).astype(int))


class LocalTheory(unittest.TestCase):
    def test_constant_torque_limit_and_opposing_load_sign(self):
        # A frozen zero net torque across test 1's load jump. This local
        # fixture checks only the conditional identity, never paper metrics.
        run = liu.probe()["runs"]["t1_modified"]
        ticks = 8*d.HZ + np.arange(-1, 2)
        delta = -3*d.D/.0045
        trace = dict(iq_a=np.zeros(3), load_nm=np.array([0., 3., 3.]),
                     speed_rad_s=np.array([0., 0., delta]),
                     measured_speed_rad_s=np.array([0., 0., delta/2]))
        report = d.shock(trace, ticks, run)
        self.assertAlmostEqual(report["scaled_increment_difference"], .5)
        self.assertLess(report["bound_abs_difference_from_half"], 1e-12)
        with self.assertRaisesRegex(ValueError, "opposing half impulse"):
            d.shock(trace | {"measured_speed_rad_s": trace["speed_rad_s"]}, ticks, run)
        with self.assertRaisesRegex(ValueError, "load sign"):
            d.shock(trace | {"load_nm": -trace["load_nm"]}, ticks, run)

    def test_lean_receipt(self):
        obj = json.loads((HERE/"lean.json").read_bytes())
        self.assertEqual(sha(HERE/"Speed.lean"), obj["source_sha256"])
        self.assertNotIn("sorryAx", obj["checked"]["stdout"])
        for key in ("halfImpulse", "residual"):
            self.assertEqual(1, obj["negative"][key]["exit_code"])
            self.assertIn("LiuSpeed."+key, obj["checked"]["stdout"])


class RetainedMeasurements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = replay.load_archive(RESULT)
        cls.summary = replay.read(RESULT/"summary.json")
        cls.view = replay.read(RESULT/"result.json")["view"]

    def test_scope_and_completeness(self):
        self.assertEqual(self.doc["provenance"], evidence.provenance("liu"))
        self.assertEqual(self.doc["settings"]["implementation"],
                         {f: sha(HERE/f) for f in replay.SOURCES})
        self.assertEqual(self.summary["scientific_acceptance"], "not_evaluated")
        self.assertEqual(self.summary["ticks"], 34_800_000)
        self.assertEqual(self.summary["trajectories"], 12)
        self.assertEqual(self.summary["exact_windows"], 54)
        self.assertEqual(self.summary["exact_ticks"], 10_320)
        self.assertEqual(len(self.doc["runs"]), 24)
        workers = replay.jobs_from_record(self.doc)
        self.assertEqual(self.doc["checks"]["job_hashes"],
                         {k: document_hash(job) for k, job in workers.items()})

    def test_readout_wiring_and_inactive_observer(self):
        edges = self.view["edges"]
        for key in replay.KEYS:
            def targets(column, k=key):
                return {e["target"] for e in edges if e["signal"] == k+"."+column}

            self.assertIn("readout", targets("angle_rad"))
            self.assertFalse(targets("speed_rad_s"))
            expected = {"cta", "pi"} if key.endswith("_cta") else {"cta", "pi", "observer"}
            self.assertSetEqual(targets("measured_speed_rad_s"), expected)
            self.assertNotIn("observer", targets("iq_ref_a"))
            self.assertEqual("observer" in targets("iq_a"), not key.endswith("_cta"))

    def test_all_sampled_equations_and_settling(self):
        for key in replay.KEYS:
            run = self.doc["runs"][key]
            x, ticks = signals(run)
            with self.subTest(key=key):
                errors = d.signals(x, ticks, run)
                d.witnesses(x, ticks, run)
                check = self.doc["checks"]["retained"][key]
                self.assertEqual(check["retained_residuals"], errors)
                self.assertEqual(check["jump"], d.shock(x, ticks, run))

    def test_wrong_sign_epoch_speed_and_units(self):
        run = self.doc["runs"]["t3_standard"]
        x, ticks = signals(run)
        s = x["measured_speed_rad_s"]
        for wrong in (-s, 2*s, 60*s/math.tau, np.roll(s, 1), x["speed_rad_s"]):
            with self.assertRaisesRegex(ValueError, "causal secant"):
                d.signals(x | {"measured_speed_rad_s": wrong}, ticks, run)
        with self.assertRaisesRegex(ValueError, "speed memory"):
            d.signals(x | {"previous_angle_rad": x["angle_rad"]}, ticks, run)

    def test_reference_port_pi_and_plant_negatives(self):
        run = self.doc["runs"]["t3_standard"]
        x, ticks = signals(run)
        n = np.searchsorted(ticks, 13*d.HZ)
        # Mutate exactly one Eq. 8 increment to the Fig. 2 command port.
        h = x["speed_hat_rad_s"].copy()
        h[n+1] += 314*d.D*(x["iq_ref_a"][n]-x["iq_a"][n])
        with self.assertRaisesRegex(ValueError, "speed_hat_increment"):
            d.signals(x | {"speed_hat_rad_s": h}, ticks, run)
        with self.assertRaisesRegex(ValueError, "pi_v"):
            d.signals(x | {"vd_v": -x["vd_v"]}, ticks, run)
        with self.assertRaisesRegex(ValueError, "physical_disturbance"):
            d.signals(x | {"load_nm": -x["load_nm"]}, ticks, run)
        with self.assertRaisesRegex(ValueError, "return witness"):
            d.witnesses(x, ticks, run | {"settling_s": run["settling_s"]+d.D})

    def test_panel_d_evidence(self):
        self.assertEqual(set(self.doc["panel_d"]), {"3", "4", "5", "6"})
        for panel in self.doc["panel_d"].values():
            self.assertEqual(panel["frame_negative"], "panel frame")
            self.assertIn(panel["clock_negative"], ("zero reference", "missing shock pulse"))
            for mode in ("direct", "secant"):
                peak = panel[mode]
                v = np.array(peak["samples"])
                self.assertGreaterEqual(peak["replayed_checkpoints"], 222)
                self.assertGreater(abs(peak["wrong_units_minus_red_px"]), 20)
                self.assertAlmostEqual(max(abs(v[:, -1])), abs(peak["peak_rpm"]))
                self.assertTrue(np.allclose(v[:, -1], (v[:, 1]-v[:, 3])*30/np.pi,
                                            atol=1e-12, rtol=0.))


if __name__ == "__main__":
    unittest.main()
