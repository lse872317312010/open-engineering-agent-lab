"""Independent source-bound ISC DTM checks; optional actual author data."""

import math
import os
import unittest
from pathlib import Path

from benchmarks import frontier_zezula_isc_dtm as z


class ZezulaISCUnitTests(unittest.TestCase):
    def test_wrong_source_before_optional_decoder(self):
        with self.assertRaisesRegex(ValueError, "wrong source identity"):
            z.decode(Path("nonexistent-zezula-source").absolute())

    def test_compiled_current_and_torque(self):
        model = z.compiled_model()
        t = 0.4
        p = dict(
            id=0.2,
            iq=2.0,
            f=11.0,
            c=math.cos(t),
            s=math.sin(t),
            s2=math.sin(2 * t),
            s3=math.sin(3 * t),
        )
        out = model.step(p, model.initial_state)["outputs"]
        h = 0.2 - z.G * 11 * math.cos(t)
        q = 2 + z.G * 11 * math.sin(t)
        self.assertAlmostEqual(out["idh"], h)
        self.assertAlmostEqual(out["iqh"], q)
        self.assertAlmostEqual(
            out["te"],
            1.5 * 21 * (0.0184 * q + 0.00017 * h * q)
            - 21 * 0.4 / 6 * z.LF2 * 121 * math.sin(2 * t)
            + 21 * 0.4 / 6 * 11 * 0.0006 * math.sin(3 * t),
        )
        wrong = model.step(dict(p, c=p["s"], s=p["c"]), model.initial_state)["outputs"]
        self.assertGreater(abs(out["iqh"] - wrong["iqh"]), 0.2)

    def test_source_inductance_and_rotation(self):
        import numpy as np

        y = np.asarray([[0.2, 2.0, 11.0]])
        th = np.asarray([0.4])
        w = np.asarray([1400.0])
        u = np.asarray([[0.0, 25.0]])
        a = z.step_rk4(y, th, u, w)
        b = z.step_rk4(y, th, u, w, substeps=16)
        self.assertLess(float(np.max(abs(a - b))), 1e-8)
        self.assertGreater(float(np.max(abs(a - z.step_rk4(y, th, u, w, rotate=False)))), 0.03)
        self.assertGreater(float(np.max(abs(a - z.step_rk4(y, th, u, w, wire=False)))), 0.01)


@unittest.skipUnless(os.getenv("OEAL_ZEZULA_DTM_SOURCE"), "exact source data required")
class ZezulaISCActualTests(unittest.TestCase):
    def test_actual_source_log(self):
        r = z.run(Path(os.environ["OEAL_ZEZULA_DTM_SOURCE"]).resolve())
        self.assertEqual(r["samples"], 250001)
        self.assertEqual(r["named_timeseries"], 14)
        self.assertAlmostEqual(r["source_metrics"]["fault_s"], 16.572)
        self.assertGreater(r["source_metrics"]["sin_cos_speed_rad_s"], 1400)
        self.assertLess(r["source_metrics"]["swapped_cos_sin_speed_rad_s"], -1400)
        s = r["source_metrics"]["windows"]["settled_1s"]
        self.assertAlmostEqual(s["if_new"]["rmse"][0], 0.53169563, places=7)
        self.assertAlmostEqual(s["if_eul"]["rmse"][0], 1.02177408, places=7)
        self.assertGreater(s["idq_eul"]["rmse"][1], 7 * s["idq_new"]["rmse"][1])
        self.assertLess(r["one_step"]["new"]["torque_rmse_Nm"], 1e-7)
        self.assertLess(max(r["one_step"]["new"]["issued_kminus1_stationary"]), 0.003)
        self.assertGreater(r["one_step"]["new"]["wrong_constant_dq"][0], 0.05)
        self.assertGreater(r["one_step"]["new"]["without_wire_inductance"][2], 0.06)
        self.assertGreater(r["one_step"]["meas"]["issued_k_stationary"][2], 0.3)
        self.assertEqual(r["compiler"]["points"], 1000)
        self.assertLess(r["compiler"]["torque_max_Nm"], 1e-12)
        self.assertFalse(r["original_closed_loop_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
