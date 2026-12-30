import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import chen_table3_cost_identity as m

PDF = os.environ.get("OEAL_CHEN_TABLE3_PDF")


class ChenTable3Test(unittest.TestCase):
    def test_cost_identity_and_tied_vertices(self):
        model = m.make_model()
        a, b, errors = m.costs(m.REF, m.REF, 0.37, model=model)
        self.assertLess(max(abs(a[k] - b[k]) for k in m.IDS), 1e-9)
        self.assertLess(max(errors), 1e-9)
        self.assertEqual(m.winner(a), m.winner(b))
        self.assertEqual(m.pairwise_inversions(a, b), 0)
        self.assertEqual(m.tie_check(model), {"zero": [0, 13], "zero_active_midpoint": [0, 1, 13]})
        for ld, lq in ((0, m.L), (m.L, math.nan), (-m.L, m.L)):
            with self.assertRaises(ValueError):
                m.costs(m.REF, m.REF, 0, ld, lq)
        with self.assertRaises(ValueError):
            m.winner({0: 0.0})
        with self.assertRaises(ValueError):
            m.paired_native(model, m.N + 1)

    def test_independent_qr_and_known_harmonics(self):
        t = [j * m.TS for j in range(241)]
        y = [
            0.1 + 4 * math.cos(math.tau * m.F * v) + 0.4 * math.sin(3 * math.tau * m.F * v)
            for v in t
        ]
        r, b = m.solve_harmonics(t, y, order=5)
        q = m.qr_reference(t, y, order=5)
        self.assertAlmostEqual(r["thd_percent"], 10.0, places=10)
        self.assertAlmostEqual(r["fundamental_peak_A"], 4.0, places=10)
        self.assertLess(max(abs(a - z) for a, z in zip(b, q, strict=True)), 1e-10)
        with self.assertRaisesRegex(ValueError, "fundamental absent"):
            m.solve_harmonics(t, [1.0] * len(t), order=5)
        with self.assertRaises(ValueError):
            m.solve_harmonics(t[::-1], y, order=5)
        with self.assertRaises(ValueError):
            m.harmonic_matrix(t, order=61)

    def test_printed_intervals_and_native_short(self):
        self.assertEqual(m.rounding("0.9"), (0.85, 0.95))
        self.assertEqual(m.rounding("7.08"), (7.075, 7.085))
        h, native = m.paired_native(m.make_model(), 32)
        self.assertEqual(native["holds"], 64)
        self.assertEqual(native["all_eight_cost_comparisons"], 256)
        self.assertEqual(native["strict_pairwise_inversions"], 0)
        self.assertEqual(h["MPCC"], h["MPVC"])
        self.assertLess(native["max_native_exact_endpoint_error_A"], 1e-7)

    @unittest.skipUnless(PDF, "exact local publisher VOR required")
    def test_actual_source_and_same_clock_native(self):
        result = m.build(PDF)
        n = result["native"]
        self.assertEqual(n["holds"], 3120)
        self.assertEqual(n["native_rk4_substeps"], 12480)
        self.assertEqual(n["strict_pairwise_inversions"], 0)
        self.assertEqual(n["max_paired_state_difference_A"], 0.0)
        self.assertLess(n["max_scaled_cost_identity_error_V2"], 1e-8)
        self.assertLess(n["max_native_exact_endpoint_error_A"], 1e-7)
        for row in n["negatives"].values():
            self.assertGreater(row["winner_sets_disjoint"], 0)
            self.assertGreater(row["strict_pairwise_inversions"], 0)
        self.assertEqual(result["metrics"]["MPCC"], result["metrics"]["MPVC"])
        row = result["metrics"]["MPCC"]
        self.assertEqual(row["samples"], 960)
        self.assertAlmostEqual(row["thd_percent"], 11.393863506285786, places=8)
        self.assertAlmostEqual(row["q_current_peak_to_peak_A"], 4.024669081068571, places=8)
        self.assertLess(row["independent_qr_max_coefficient_error_A"], 1e-9)
        self.assertTrue(result["source_printed_intervals_disjoint"]["q_current_peak_to_peak_A"])
        self.assertTrue(result["source_printed_intervals_disjoint"]["thd_percent"])
        self.assertFalse(result["source_printed_intervals_disjoint"]["torque_peak_to_peak_Nm"])
        for row in result["table3_comparisons"].values():
            self.assertTrue(row["printed_torque_consistent_with_q_ripple_same_metric"])
            self.assertFalse(any(v["overlap"] for v in row["metrics"].values()))
        self.assertFalse(result["scientific_acceptance"])
        self.assertFalse(result["hardware_acceptance"])
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "source.pdf"
            raw = Path(PDF).read_bytes()
            p.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "identity differs"):
                m.source(p)
            p.unlink()
            p.symlink_to(PDF)
            with self.assertRaisesRegex(ValueError, "unlinked"):
                m.source(p)


if __name__ == "__main__":
    unittest.main()
