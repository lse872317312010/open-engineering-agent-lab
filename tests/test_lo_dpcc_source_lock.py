import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import lo_dpcc_source_lock as m


class LoSourceLock(unittest.TestCase):
    def test_map_and_port(self):
        for rpm in m.SPEEDS:
            for sign in m.SIGNS:
                *_, row = m.observer(rpm, sign)
                self.assertGreater(row["literal_departure_from_zoI"], 0.009)
                self.assertLess(row["literal_spectral_radius"], 1.0)
                self.assertLess(row["independent_map_residual"], 1e-12)
        for rpm in (-1, 42, 3001, True):
            with self.assertRaises(ValueError):
                m.matrix(rpm, m.SIGNS[0])
        with self.assertRaises(ValueError):
            m.matrix(800, "wrong")
        rows = m.power_cases()
        self.assertEqual(len(rows), 24)
        self.assertAlmostEqual(
            max(abs(x["claimed_steady_energy_residual_W"]) for x in rows), 4.4484951974831475
        )
        self.assertLess(max(abs(x["actual_native_energy_residual_W"]) for x in rows), 1e-12)
        self.assertLess(max(x["native_independent_endpoint_error_A"] for x in rows), 1e-8)

    def test_reference_epoch_gain(self):
        rows, _ = m.step_cases()
        cases = [c for r in rows for c in r["compiled_cases"]]
        self.assertEqual(len(cases), 24)
        self.assertLess(max(x["independent_max_abs"] for x in cases), 1e-12)
        self.assertAlmostEqual(
            max(x["held_reference_boundary_error_A"] for x in cases), m.LAMBDA * 0.2
        )
        self.assertAlmostEqual(
            max(x["two_reference_voltage_difference_V"] for x in cases), m.LAMBDA * 0.2 / m.B
        )
        self.assertTrue(
            all(x["held_reference_boundary_error_A"] < 1e-12 for x in cases if x["pole"] == 0)
        )
        self.assertGreater(max(x["wrong_immediate_command_error_A"] for x in cases), 0.32)
        self.assertAlmostEqual(
            max(x["terminal_in_net_model_error_A"] for x in cases), m.B * m.omega(3000) * m.PSI
        )

    def test_rating_unknown_and_bad_source(self):
        r = m.rating()
        self.assertFalse(r["source_current_peak_or_rms_known"])
        self.assertFalse(r["source_Ke_line_vs_phase_known"])
        self.assertEqual([x["feasible"] for x in r["conditional_cases"]], [True, False] * 3)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.source(p)

    @unittest.skipUnless(
        os.getenv("OEAL_LO_DPCC_PDF") and os.getenv("OEAL_LO_DPCC_RESULT"),
        "exact private source/result",
    )
    def test_actual(self):
        pdf = Path(os.environ["OEAL_LO_DPCC_PDF"])
        result = Path(os.environ["OEAL_LO_DPCC_RESULT"])
        before = m.sha(pdf.read_bytes())
        r = m.run(pdf)
        self.assertEqual(m.encode(r), result.read_bytes())
        self.assertEqual(r["actual_native_holds"], 24)
        self.assertEqual(r["native_substeps"], 192)
        self.assertFalse(r["old_dynamic_trajectories_rerun"])
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.pdf"
            raw = bytearray(pdf.read_bytes())
            raw[len(raw) // 2] ^= 1
            with p.open("xb") as f:
                f.write(raw)
            with self.assertRaises(ValueError):
                m.source(p)
            p.unlink()
            p.symlink_to(pdf.absolute())
            with self.assertRaises(ValueError):
                m.source(p)
            p.unlink()
        self.assertEqual(m.sha(pdf.read_bytes()), before)
