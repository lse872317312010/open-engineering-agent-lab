import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.classic_gao_paired_identification import friction, load_from_motor, run


class GaoPairedIdentificationTest(unittest.TestCase):
    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong source"):
                run(p)

    def test_independent_implicit_effort(self):
        for velocity in (-80.0, -50.0, 50.0, 80.0):
            for temp in (14.0, 25.0, 40.0):
                for effort in (-450.0, -10.0, 0.0, 10.0, 450.0):
                    v = math.radians(velocity)
                    motor = effort + friction(v, temp, effort)
                    recovered = load_from_motor(v, temp, motor)
                    oracle = load_from_motor(v, temp, motor, True)
                    self.assertAlmostEqual(recovered, effort, places=11)
                    self.assertAlmostEqual(recovered, oracle, places=11)

    @unittest.skipUnless(
        os.getenv("OEAL_GAO_PDF") and importlib.util.find_spec("scipy"),
        "authorized source PDF and SciPy required",
    )
    def test_source_native_pairs(self):
        r = run(os.environ["OEAL_GAO_PDF"])
        self.assertEqual(r["doi"], "10.1109/IROS.2017.8206141")
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertEqual(len(r["traverses"]), 7)
        self.assertEqual(sum(t["native_steps"] for t in r["traverses"]), 27622)
        for t in r["traverses"]:
            self.assertLess(t["max_reference_state_error"][1], 1e-6)
            self.assertLess(t["compiled_friction_max_permille"], 1e-10)
            self.assertLess(t["independent_load_max_permille"], 1e-10)
            self.assertLessEqual(t["max_abs_load_permille"], 480.0)
            self.assertLessEqual(t["max_abs_speed_deg_s"], 100.0)
        p = r["pairs"]
        self.assertEqual(len(p), 6)
        self.assertTrue(
            all(c["points"] == 161 and c["pair_identity_max_permille"] < 1e-10 for c in p)
        )
        self.assertLess(p[0]["friction_rms_error_permille"], 1e-9)
        self.assertGreater(p[1]["gravity_rms_error_permille"], 1.0)
        self.assertGreater(p[2]["friction_rms_error_permille"], 4.0)
        self.assertGreater(p[3]["gravity_rms_error_permille"], 15.0)
        self.assertGreater(p[4]["differential_total_load_rms_permille"], 14.0)
        self.assertGreater(p[5]["gravity_rms_error_permille"], 10.0)
