"""Scoped algebra/native and rank-admission regression tests."""

import unittest
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_brescia_epoch as mdl
from oeal.ir import document_hash


class BresciaEpochTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = mdl.replay()

    def test_reviewed_transcription_identity(self):
        self.assertEqual(self.r["source_transcription_sha256"], mdl.TRANSCRIPTION_SHA)
        self.assertFalse(self.r["original_raw_data"])
        with patch.object(mdl, "TEXT", mdl.TEXT + "altered"):
            with self.assertRaisesRegex(ValueError, "transcription SHA differs"):
                mdl.compile_eq3()
        self.assertEqual(self.r["closed_loop_admission"], "blocked")

    def test_conditional_source_scale_not_native_measurement(self):
        x = self.r["conditional_plot_scale"]
        self.assertAlmostEqual(x["angle_deg"], 13.5)
        nominal = x["nominal_L_mH"]
        self.assertAlmostEqual(nominal["source"], 1.211673632, places=8)
        self.assertAlmostEqual(nominal["none"], 0.795774715, places=8)
        self.assertAlmostEqual(nominal["reversed"], 0.335901161, places=8)
        self.assertTrue(x["box_L_mH"]["source"][0] < 1.25 < x["box_L_mH"]["source"][1])

    def test_phase_scan_and_rank(self):
        scans = self.r["synthetic_phase_scan"]
        self.assertEqual([a["distinct_distortion_phases"] for a in scans], [20, 20, 5])
        self.assertGreater(scans[0]["max_scanned_mean_voltage_bias_V"], 0.011)
        self.assertGreater(scans[2]["max_scanned_mean_voltage_bias_V"], 0.046)
        ws = self.r["synthetic_windows"]
        for i in (0, 1, 2, 4):
            fit = ws[i]["branches"]["source"]
            self.assertEqual(fit["rank"], 2)
            self.assertAlmostEqual(fit["joint_L_H"], mdl.L, places=12)
            self.assertAlmostEqual(fit["joint_Vdead_V"], mdl.VDEAD, places=10)
        alias = ws[3]["branches"]["source"]
        self.assertEqual(ws[3]["distinct_distortion_phases"], 1)
        self.assertEqual(alias["rank"], 1)
        self.assertIsNone(alias["joint_Vdead_V"])
        self.assertIsNone(alias["sequential_Vdead_V"])
        self.assertEqual(ws[5]["branches"]["source"]["status"], "zero_speed_or_current")
        with self.assertRaises(ValueError):
            mdl.estimate(np.array([1.0, np.nan]), np.ones(2), np.ones(2), np.ones(2))

    def test_actual_native_epoch_and_independent_reference(self):
        n = self.r["synthetic_native"]
        self.assertEqual(n["periods"], 200)
        self.assertEqual(n["rk4_substeps"], 1600)
        self.assertLess(n["native_vs_exact_max_A"], 1e-8)
        self.assertLess(n["compiler_eq3_state_index_max_V"], 1e-10)
        self.assertLess(n["compiler_eq7_inductance_error_H"], 1e-12)
        self.assertLess(n["phase_distortion_native_vs_direct_max"], 1e-10)
        self.assertAlmostEqual(n["max_abs_id_A"], 0.061057379, places=7)
        self.assertTrue(n["within_source_linear_voltage_circle"])
        self.assertEqual(document_hash(n["synthetic_trace_rows"]), n["synthetic_trace_sha256"])
        self.assertEqual(len(n["synthetic_trace_rows"]), 200)
        b = n["branches"]
        self.assertLess(abs(b["source"]["joint_L_H"] - mdl.L), 3e-6)
        self.assertLess(abs(b["source"]["joint_Vdead_V"] - mdl.VDEAD), 0.005)
        self.assertGreater(abs(b["wrong_index_k"]["joint_Vdead_V"] - mdl.VDEAD), 0.25)
        self.assertGreater(abs(b["none"]["joint_L_H"] - mdl.L), 0.0004)
        self.assertGreater(abs(b["terminal_as_reference_double"]["joint_Vdead_V"] - mdl.VDEAD), 0.3)

    def test_q_pair_rank_sign_and_noise(self):
        good, rank1, bad = self.r["synthetic_q_pair"]
        self.assertAlmostEqual(good["R_ohm"], mdl.R)
        self.assertAlmostEqual(good["psi_Wb"], mdl.PSI)
        self.assertAlmostEqual(good["literal_indexed_minus_omega_psi_Wb"], -mdl.PSI)
        self.assertEqual(rank1["rank"], 1)
        self.assertIsNone(rank1["R_ohm"])
        self.assertEqual(bad["rank"], 2)
        self.assertGreater(bad["normalized_condition_number"], 1e4)
        self.assertLess(bad["R_ohm"], 0)
        self.assertEqual(bad["status"], "nonphysical_or_ill_conditioned")
        self.assertTrue(all(not x["accepted_for_model"] for x in (good, rank1, bad)))


if __name__ == "__main__":
    unittest.main()
