"""Sorrentino source-domain/gear port and actual selected source replay."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_sorrentino_friction as b


class SorrentinoTests(unittest.TestCase):
    def test_wrong_source_before_optional_decoder(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "wrong Sorrentino source identity"):
                b.run(Path(d))

    def test_source_model_domain_and_odd_extension(self):
        x = np.array([-0.5, -0.1, 0, 0.1, 0.5])
        for kind in ("cv", "scv_abs", "helper"):
            v = b.paper_friction(x, kind)
            np.testing.assert_allclose(v, -v[::-1], atol=1e-12)
            self.assertTrue(np.all(x * v >= 0))
        with self.assertRaisesRegex(ValueError, "unconfirmed"):
            b.paper_friction(x, "literal")
        m = b.compile_source()
        out = m.step(dict(v=0.0, cur=1.0, tanhsc=0.0, expabs=1.0))["outputs"]
        self.assertAlmostEqual(out["load"], -160 * 0.066468037)
        self.assertEqual(out["fr"], 0)


@unittest.skipUnless(
    os.getenv("OEAL_SORRENTINO_ROOT")
    and importlib.util.find_spec("h5py")
    and importlib.util.find_spec("scipy"),
    "actual source and optional decoders required",
)
class SorrentinoActual(unittest.TestCase):
    def test_actual_data_metrics(self):
        r = b.run(Path(os.environ["OEAL_SORRENTINO_ROOT"]).resolve())
        self.assertEqual(len(r["source_sha256"]), 12)
        self.assertEqual(r["paper_epochs"], 350)
        self.assertEqual(r["public_config_epochs"], 700)
        self.assertFalse(r["original_joint_torque_recovered"])
        self.assertFalse(r["original_pinn_recovered"])
        self.assertFalse(r["independent_hardware_acceptance"])
        a, z = (r["rows"][n] for n in ("sinusoid.mat", "ramp.mat"))
        self.assertEqual(a["samples"] + z["samples"], 120629)
        self.assertEqual(a["chunks"] + z["chunks"], 43)
        self.assertEqual(a["cross_gap_windows_if_naive"] + z["cross_gap_windows_if_naive"], 779)
        self.assertEqual(
            a["negative_velocity_literal_float_power_invalid"]
            + z["negative_velocity_literal_float_power_invalid"],
            59790,
        )
        self.assertTrue(all(x["rational_signed_friction_max_Nm"] > 30 for x in (a, z)))
        self.assertAlmostEqual(z["position_ratio"], -160.2581281148383, places=8)
        self.assertGreater(z["filter_boundary_torque_max_Nm"], 17.8)
        self.assertGreater(z["wrong_motor_velocity_friction_max_Nm"], 38.0)
        self.assertEqual(sum(x["compiler_probes"] for x in (a, z)), 2000)
        self.assertLess(max(x["compiler_max_abs_Nm"] for x in (a, z)), 1e-12)
