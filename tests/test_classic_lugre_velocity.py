import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.classic_lugre_velocity import INITIAL, energy, run


class ClassicLuGreVelocityTest(unittest.TestCase):
    def test_exact_source_gate(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong source"):
                run(p)

    def test_theorem_storage_identity(self):
        # Exact theorem assumptions; no sampled or mismatched claim.
        for t in (0.0, 0.3, 1.0, 2.5):
            for speed in (-0.002, 0.0, 0.002):
                state = INITIAL.copy()
                state[1] = speed
                value, implied, direct = energy(t, state)
                self.assertGreaterEqual(value, 0)
                self.assertLessEqual(implied, 0)
                self.assertAlmostEqual(implied, direct, places=14)

    @unittest.skipUnless(
        os.environ.get("OEAL_LUGRE_PDF") and importlib.util.find_spec("scipy"),
        "authorized PDF and SciPy required",
    )
    def test_source_bound_full_matrix(self):
        result = run(os.environ["OEAL_LUGRE_PDF"])
        self.assertEqual(len(result["cases"]), 10)
        self.assertFalse(result["hardware_acceptance"])
        self.assertFalse(result["original_scientific_acceptance"])
        nominal = result["cases"][0]
        self.assertLess(nominal["energy_identity_max"], 1e-12)
        self.assertLess(nominal["max_positive_energy_step"], 1e-12)
        self.assertLess(max(nominal["max_oracle_by_state"]), 1e-8)
        bias, mismatch, no_comp = result["cases"][1:4]
        self.assertGreater(abs(bias["final_force_estimation_error_n"]), 0.01)
        self.assertGreater(mismatch["tracking_rms_m_s"], 5 * nominal["tracking_rms_m_s"])
        self.assertGreater(no_comp["tracking_rms_m_s"], 20 * nominal["tracking_rms_m_s"])
        fast, slow = result["cases"][5], result["cases"][7]
        self.assertGreater(slow["tracking_rms_m_s"], 20 * fast["tracking_rms_m_s"])
        for case in result["cases"][4:]:
            self.assertFalse(case["terminated_scope_exceeded"])
            self.assertLess(case["held_observer_state_max_m"], 1e-15)
            self.assertLess(case["compiled_force_max_n"], 1e-10)
        self.assertAlmostEqual(
            fast["tracking_rms_m_s"], result["cases"][9]["tracking_rms_m_s"], places=10
        )
