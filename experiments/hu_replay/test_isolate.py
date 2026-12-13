"""Independent limits and failure controls, registered before the replay adapter."""

import unittest

import numpy as np
from isolates import (
    analog_codes,
    assert_pinned,
    diagnostics,
    discrepancy,
    interventions,
    rails_expected,
    split,
)


class Paths(unittest.TestCase):
    def test_exact_limits(self):
        # Order is A, R, B, C, D.  Uniform inputs have zero change.
        f = split(9, 9, 9, 9, 9)
        self.assertEqual(f["total"], 0)
        self.assertEqual(f["screen"], "mixed")
        # Pure numerical change vs pure schedule change.
        self.assertEqual(split(0, 1, 1, 0, 1)["screen"], "fixed")
        self.assertEqual(split(0, 0, 0, -1, -1)["screen"], "words")
        self.assertEqual(split(0, 0, 0, 1e-10, 1e-10)["screen"], "mixed")
        self.assertEqual(split(0, 0, 0, 2, -1)["screen"], "mixed")
        with self.assertRaises(ValueError):
            split(1, 2, np.nan, 3, 4)

    def test_interaction_and_reversal(self):
        u = split(10, 13, 11, 16, 19)
        self.assertEqual(u["total"], 9)
        self.assertEqual(u["quadrature"], 3)
        self.assertEqual(u["diode"], -2)
        self.assertEqual(u["feedback"], 8)
        self.assertEqual(u["words_first"], 6)
        self.assertEqual(u["grid_last"], 3)
        self.assertEqual(u["fixed_symmetric"], 2)
        self.assertEqual(u["words_symmetric"], 7)
        self.assertEqual(u["interaction"], 2)
        self.assertEqual(u["screen"], "words")
        v = split(19, 18, 16, 11, 10)
        self.assertEqual(v["words_symmetric"], -7)
        self.assertEqual(v["fixed_symmetric"], -2)
        self.assertEqual(v["interaction"], 2)

    def test_registered_pairs_only(self):
        self.assertEqual(interventions(None), [(1, 2), (2, 4), (4, 8)])
        self.assertEqual(interventions(4), [(4, 8)])
        for bad in [0, 3, True, 8, 1.5, "1"]:
            with self.assertRaises(ValueError):
                interventions(bad)

    def test_code_limits(self):
        t = np.array([-2.5, -1.5, -0.5, 0.5, 1.5, 2.5, 4099.0])
        data = dict(probe_ia=t / 1024, probe_ib=-t / 1024, probe_bus=t / 256)
        data["nominal_theta"] = np.array([-2, -1, 0, 1, 2, 262143, 262144]) * (np.pi / 131072)
        noise = np.zeros((7, 4), dtype="<i4")
        codes = analog_codes(data, noise)
        self.assertEqual(codes["adc_a"].tolist(), [-2, -2, 0, 0, 2, 2, 2047])
        self.assertEqual(codes["adc_b"][-1], -2048)
        self.assertEqual(codes["adc_bus"].tolist(), [0, 0, 0, 0, 2, 2, 4095])
        self.assertEqual(codes["encoder"].tolist(), [262142, 262143, 0, 1, 2, 262143, 0])
        noise[2, 0] = -1
        self.assertEqual(analog_codes(data, noise)["adc_a"][2], -2)

    def test_rails_and_duration(self):
        source = np.array([1, 1, 2, 7], dtype="u1")
        blank = np.array([0, 0, 0, 1, 1, 1, 0, 0], dtype="u1")
        live = np.array([1, 1, 1, 0, 3, 2, 7, 7], dtype="u1")
        forced = rails_expected(source, live, blank)
        np.testing.assert_array_equal(forced, source.repeat(2))
        out = discrepancy(forced, live, np.cumsum([1, 1, 2, 2, 3, 3, 1, 1]))
        self.assertEqual(out["substeps"], 2)
        self.assertEqual(out["units"], 5)
        self.assertEqual(out["first"], 3)
        for incorrect in [source[:-1], source + 1, source + 8]:
            with self.assertRaises(ValueError):
                rails_expected(incorrect, live, blank)
        with self.assertRaises(ValueError):
            discrepancy(live, live, np.zeros(8))

    def test_correct_ownership(self):
        # U2[k] takes effect in the first half of k+1. The very last U2 is unused.
        z = {
            k: np.zeros(6, dtype=int)
            for k in (
                "adc_a adc_b adc_bus encoder u1a u1b u1c u2a u2b u2c latch_a latch_b latch_c"
                " owner slot ref ff adc_time_ns"
            ).split()
        }
        y = {k: v.copy() for k, v in z.items()}
        y["adc_a"][2] = 1
        y["u2b"][2] = 1
        y["u1c"][4] = y["latch_c"][4] = 1
        event = diagnostics(z, y)
        self.assertEqual(event["first_input"], 2)
        self.assertEqual(event["first_issue"], 2)
        self.assertEqual(event["first_applied_half"], 6)
        self.assertEqual(event["first_latch"], 4)
        for key in ("ref", "encoder", "u2a", "latch_c", "owner", "slot", "adc_time_ns"):
            bad = dict(z)
            bad[key] = z[key] + 1
            with self.assertRaises(ValueError):
                assert_pinned(z, bad)
        with self.assertRaises(ValueError):
            diagnostics(z, dict(y, adc_a=z["adc_a"]))
        t = dict(z, adc_a=y["adc_a"], u2a=np.array([0, 0, 0, 0, 0, 1]))
        self.assertIsNone(diagnostics(z, t)["first_applied_half"])


if __name__ == "__main__":
    unittest.main()
