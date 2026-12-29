"""Additional native fixture, timing, unit and negative checks. Offline."""

import unittest

import numpy as np
from benchmarks.track_e import wang

import wang_figures as figures
import wang_timing as t


class TimingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = t.run_joint(t.M, t.C, t.J)["samples"][:, :10]
        cls.mo = t.simulate(t.POLICIES["mo_latest"])

    def test_native_channel_identity(self):
        direct, _, _ = t.simulate()
        np.testing.assert_array_equal(direct, self.native)
        simultaneous = t.simulate(t.POLICIES["parallel"])
        np.testing.assert_array_equal(simultaneous[0], self.mo[0])
        self.assertGreater(t.peak(simultaneous[1][:, 12]-self.mo[1][:, 12]), 1e-4)
        self.assertGreater(t.peak(direct[:, 1]-self.mo[0][:, 1]), .1)

    def test_only_first_transmission_released(self):
        for name, expected in (("mo_latest", (0, -1)), ("mo_paired", (-1, -1)),
                               ("om_latest", (-1, 0)), ("om_paired", (-1, -1))):
            p = t.POLICIES[name]
            link = t.Link(p)
            x = np.zeros(9)
            for ns in [0, t.L, t.U]:
                link.event(ns, x)
            read = link.read(t.U, x)
            motor, output = (round(v*t.NS)//t.H for v in read[1:3])
            self.assertEqual((motor, output), expected)
            link.event(2*t.L, x)
            self.assertEqual(link.available, [0, 0])

    def test_independent_inspector_detects_wrong_packet_or_rotation(self):
        p = t.POLICIES["mo_latest"]
        self.assertEqual(t.inspect(p, self.mo, self.native)["mismatched_frame_ticks"], 30)
        for trace, column in ((1, 1), (1, 17), (1, 21), (2, 5)):
            altered = [v.copy() for v in self.mo]
            altered[trace][7, column] += 1e-4
            with self.assertRaises((AssertionError, ValueError)):
                t.inspect(p, altered, self.native)

    def test_printed_rate_jump(self):
        # Unit direction for beta3 only, evaluated at a common z1=0. No controller run.
        def normalized(theta):
            rates, _, _ = wang.printed_adrc((0, 0, 0), theta=theta, omega_ref=0, accel_ref=0,
                                            integral=0, f=0, fn=0, beta=(0, 0, 1),
                                            kps=0, kis=0, b0=1)
            return rates[2]

        d = self.mo[1]
        actual = np.diff([normalized(th) for th in d[:, 5]], prepend=0.)
        np.testing.assert_array_equal(actual, d[:, 10])
        self.assertGreater(t.peak(actual), .01)

    def test_negative_unaligned_acquisition(self):
        with self.assertRaisesRegex(ValueError, "unaligned"):
            t.simulate(t.Policy(output_ns=t.L+1))

    def test_rigid_and_graph_units(self):
        rows = t.rigid()
        d = rows["100"]["unrounded_arcsec_at_frame_plus_50us"]
        self.assertAlmostEqual(d["mo_latest"]-d["mo_paired"], 2160.)
        self.assertLess(rows["1000"]["rms_speed_error_rad_s"], rows["100"]["rms_speed_error_rad_s"])
        paper = figures.audit()
        self.assertEqual([x["unit"] for x in paper["figures"].values()], ["arcsec","arcsec","A"])
        current = paper["figures"]["9"]["readings"]
        raw = current["threshold_30_gap_0"]["visible"]
        self.assertAlmostEqual(raw["FOC"]["time_range_s"][1], 9., delta=.05)
        self.assertAlmostEqual(raw["ADRC"]["time_range_s"][0], 9., delta=.05)
        self.assertGreater(raw["ADRC"]["span"],
                           current["threshold_30_gap_4"]["visible"]["ADRC"]["span"])
        values = paper["table1_conversion"]
        self.assertIsNone(values["adopted_case"])
        self.assertTrue(all(abs(v["minus_rated_nm"]) > .2 for v in values["ideal_cases"].values()))


if __name__ == "__main__":
    unittest.main()
