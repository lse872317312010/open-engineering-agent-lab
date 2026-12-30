import importlib.util
import unittest

from benchmarks import classic_albu_stiffness as albu


@unittest.skipUnless(importlib.util.find_spec("scipy"), "optional SciPy matrix-exponential oracle")
class AlbuStiffness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = albu.run()

    def test_equivalence_and_scope(self):
        r = self.result
        self.assertEqual(r["equation_probes"], 3000)
        self.assertIsNone(r["source_pdf_sha256"])
        self.assertFalse(r["original_figure4_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(r["scientific_acceptance"], "not_evaluated")
        self.assertLess(r["equations"][0]["literal_eq55_margin"], 0)
        self.assertGreater(r["equations"][0]["schur_margin"], 0)
        self.assertAlmostEqual(
            r["equations"][0]["static_load_stiffness_nm_per_rad"],
            r["equations"][2]["static_load_stiffness_nm_per_rad"],
        )
        self.assertGreater(
            r["equations"][1]["static_load_stiffness_nm_per_rad"]
            / r["equations"][0]["static_load_stiffness_nm_per_rad"],
            2.29,
        )

    def test_fixed_point_and_native(self):
        r = self.result
        self.assertEqual(r["fixed_point_probes"], 404)
        self.assertEqual([x["failed"] for x in r["fixed_points"]], [0, 0, 0, 100])
        self.assertEqual(r["native_steps"], 60000)
        self.assertGreater(r["rejected_domain"]["max_real_pole_per_s"], 0)
        self.assertEqual(r["rejected_domain"]["fraction_1"], "singular")
        self.assertGreater(r["native"][-1]["terminal_load_error_rad"], 1e-4)
        albu.validate(r)

    def test_reject_changed_evidence(self):
        r = dict(self.result, fixed_points=[dict(x) for x in self.result["fixed_points"]])
        r["fixed_points"][-1]["failed"] = 0
        with self.assertRaises(ValueError):
            albu.validate(r)
