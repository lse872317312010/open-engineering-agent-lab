"""Exact Liu author thermal data and notebook preprocessing regression checks."""

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_liu_lptn as b


class LiuLptnTests(unittest.TestCase):
    def test_wrong_source_before_compute(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "wrong Liu LPTN source identity"):
                b.run(Path(d))

    def test_equilibrium_and_positive_domain(self):
        x = b.compile_step()
        d = dict(
            w=20.0, s=20.0, r=20.0, pw=0.0, ps=0.0, pr=0.0, gsr=1.0, gra=0.2, cool=20.0, amb=20.0
        )
        self.assertEqual(x.step(d)["outputs"], dict(wn=20.0, sn=20.0, rn=20.0))
        with self.assertRaisesRegex(ValueError, "positive thermal source domain"):
            b.source_terms((25.0, 25.0, 25.0), 0.0, -1.0, 20.0, 20.0, "source")
        a = np.zeros((2, len(b.HEADER)))
        with self.assertRaisesRegex(ValueError, "unknown thermal branch"):
            b.thermal_replay(a, "wrong")


@unittest.skipUnless(os.getenv("OEAL_LIU_LPTN_ROOT"), "exact source profiles required")
class LiuLptnActual(unittest.TestCase):
    def test_actual_source_and_heldout(self):
        r = b.run(Path(os.environ["OEAL_LIU_LPTN_ROOT"]).resolve())
        self.assertEqual(r["samples"], 97725)
        self.assertEqual(len(r["source_sha256"]), 20)
        self.assertEqual(len(r["rows"]), 16)
        self.assertEqual(sum(x["rows"] for x in r["rows"]), 97725)
        self.assertFalse(r["source_vor_bytes_recovered"])
        self.assertFalse(r["source_clock_timestamp_available"])
        self.assertFalse(r["source_lstm_weights_recovered"])
        self.assertFalse(r["independent_hardware_acceptance"])
        self.assertEqual(tuple(r["test_profiles"]), (6, 15))
        self.assertEqual(tuple(r["excluded_profiles"]), (14,))
        self.assertEqual(sum(x["source"]["compiler_probes"] for x in r["rows"]), 1284)
        self.assertLess(max(x["source"]["compiler_max_abs_C"] for x in r["rows"]), 1e-12)
        self.assertLess(max(x["source"]["energy_balance_max_W"] for x in r["rows"]), 1e-10)
        self.assertLess(max(x["source"]["saved_max_abs_C"] for x in r["rows"]), 1e-12)
        s = r["scaling"]
        self.assertEqual(s["changed_global_scalers"], 9)
        self.assertEqual(s["test_changed_train_scalers"], 2)
        self.assertEqual(s["excluded_changed_train_scalers"], 7)
        self.assertEqual(s["pure_q_low_d_count"], 7)
        self.assertAlmostEqual(s["wrong_current_max_abs_A"], 311.76)
        self.assertGreater(
            s["skip_zero_residual_scaling"]["active_wind"]["heldout_max_abs_C"], 12.0
        )
        a = r["rows"][15]
        self.assertGreater(a["branches"]["duplicate_d"]["max_vs_source_C"], 15)
        self.assertLess(a["branches"]["speed_exponent_raw"]["rmse"][2], a["source"]["rmse"][2])
