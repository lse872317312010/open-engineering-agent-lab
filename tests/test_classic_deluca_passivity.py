import os
import unittest

from benchmarks import classic_deluca_passivity as m


class DeLucaPassivityTests(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            m.run(__file__)

    @unittest.skipUnless(os.getenv("OEAL_DELUCA_PDF"), "exact source absent")
    def test_storage_counterexamples(self):
        r = m.run(os.environ["OEAL_DELUCA_PDF"])
        self.assertEqual(sum(x["native_steps"] for x in r["rows"]), 30000)
        for i in (0, 3):
            a, b, c = r["rows"][i : i + 3]
            self.assertTrue(a["printed_numeric_pass"])
            self.assertFalse(a["storage_psd"])
            self.assertGreater(a["peak_energy_increase_J"], 3e-6)
            self.assertGreater(a["initial_energy_rate_W"], 0.0)
            self.assertFalse(b["printed_numeric_pass"])
            self.assertTrue(b["storage_psd"])
            self.assertEqual(b["positive_energy_rate_steps"], 0)
            self.assertTrue(c["printed_numeric_pass"])
            self.assertTrue(c["storage_psd"])
            self.assertEqual(c["positive_energy_rate_steps"], 0)
        self.assertLess(max(x["max_energy_balance_J"] for x in r["rows"]), 2e-14)
        self.assertLess(max(max(x["max_native_reference_error"]) for x in r["rows"]), 1e-9)
        self.assertLess(max(x["max_eq23_substitution_error"] for x in r["rows"]), 2e-12)
        self.assertFalse(r["hardware_acceptance"])
