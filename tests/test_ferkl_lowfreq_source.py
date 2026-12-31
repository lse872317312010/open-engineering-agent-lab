import math
import unittest

from benchmarks import ferkl_lowfreq_source as b


class TestFerklLowfreq(unittest.TestCase):
    def test_source_budget(self):
        a = b.inertia_budget()
        self.assertAlmostEqual(a["ratio"], 9.3018018018018)
        self.assertAlmostEqual(a["eq2_total_kg_m2"], 6.139951565032333)
        self.assertTrue(all(a["table2_matches_display_rounding"]))
        self.assertTrue(all(a["table3_matches_display_rounding"]))
        self.assertEqual(a["independent_kinetic_energy_residual_J"], [0., 0., 0.])
        self.assertGreater(a["effective_table_shift_kg_m2"], 0.36)

    def test_no_fit_lowfreq(self):
        a = b.run()
        self.assertEqual([r["rigid_inside_whole_union"] for r in a["rows"]], [False, False, True])
        self.assertEqual([sum(c["master_inside_whole_union"] for c in
                              r["existing_local_linear_candidates"]) for r in a["rows"]],
                         [0, 0, 10])
        self.assertLess(max(c["independent_elimination_relative_error"] for r in a["rows"]
                            for c in r["existing_local_linear_candidates"]), 1e-11)
        self.assertEqual(a["local_tangent_frequency_point_count"], 30)
        self.assertFalse(a["source_pdf_binary_verified"])
        self.assertFalse(a["native_physical_time_replay"])
        self.assertFalse(a["original_numerical_acceptance"])
        self.assertFalse(a["independent_hardware_acceptance"])
        self.assertEqual(b.canonical(a), b.canonical(b.run()))

    def test_domain(self):
        for x in ((0., 1., 1.), (1., -1., 1.), (1., 1., math.nan)):
            with self.assertRaises(ValueError):
                b.rigid(*x)
        with self.assertRaises(ValueError):
            b.db(0)
