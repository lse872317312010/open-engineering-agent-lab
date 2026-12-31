import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import wolfrom_virtual_impedance as w


class WolfromVirtualImpedanceTests(unittest.TestCase):
    def test_native_projection_and_adverse_ports(self):
        got = w.algebra()
        self.assertEqual(got["native_momentum_projection_probes"], 54)
        self.assertLess(got["max_acceleration_difference_rad_s2"], 2e-10)
        self.assertEqual(list(got["adverse_nonzero_difference_counts_of_6"].values()), [6, 6, 4, 3])
        for args in ((0, 0, 1), (1, -1, 1), (1, 0, 0), (math.nan, 0, 1)):
            with self.assertRaises(ValueError):
                w.motor_command(0, 0, 0, 0, 0, 0, *args)
        for frac in (0.0, 1.0, math.nan):
            with self.assertRaises(ValueError):
                w.rigid_native(0, 0, 0, 0, 0, 0, frac)
        with self.assertRaises(ValueError):
            w.free_release(0.001, q0=90)

    def test_rising_crossing_bracket(self):
        self.assertAlmostEqual(w.rising_zero(1.0, -2.0, 1.0, 0.003), 1.002)
        self.assertEqual(w.rising_zero(1.0, -2.0, 0.0, 0.25), 1.25)
        for args in ((1, 1, 2, 0.003), (1, -1, -2, 0.003), (1, -1, 1, 0), (math.nan, -1, 1, 0.003)):
            with self.assertRaises(ValueError):
                w.rising_zero(*args)

    def test_output_path_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            p = root / "result.json"
            self.assertEqual(w.output_path(p, False), p)
            with self.assertRaises(ValueError):
                w.output_path(p, True)
            p.write_bytes(b"result")
            self.assertEqual(w.output_path(p, True), p)
            with self.assertRaises(ValueError):
                w.output_path(p, False)
            link = root / "alias.json"
            link.symlink_to(p)
            for verify in (False, True):
                with self.assertRaises(ValueError):
                    w.output_path(link, verify)
            sub = root / "sub"
            sub.mkdir()
            alias = root / "diralias"
            alias.symlink_to(sub, target_is_directory=True)
            for untrusted in (alias / "fresh.json", sub / ".." / "fresh.json"):
                with self.assertRaises(ValueError):
                    w.output_path(untrusted, False)

    def test_full_ideal_and_negative_branches(self):
        result = w.calculate()
        free = result["free_release"]
        self.assertAlmostEqual(free["ideal_period_s"], 3.91834191290712)
        self.assertGreater(free["measured_minus_ideal_s"], 0.08)
        self.assertIsNone(free["wrong_collision_Cd"]["first_two_crossing_period_s"])
        self.assertGreater(
            free["conditional_hold_net_command_1ms"]["relative_virtual_energy_change"], 0.01
        )
        self.assertLess(free["ideal_continuous"][-1]["native_reference_max_state_abs"], 1e-8)
        for branch in free["ideal_continuous"]:
            for t, factor in zip(
                branch["first_two_rising_crossing_times_s"], (0.75, 1.75), strict=True
            ):
                self.assertAlmostEqual(t, factor * free["ideal_period_s"], places=7)
        self.assertGreater(
            result["forced_ideal"]["rows"][-1]["max_motor_speed_rpm_ideal_rigid_ratio"], 50000
        )
        self.assertFalse(result["scientific_full_acceptance"])
        self.assertFalse(result["independent_hardware"])

    def test_source_rejects_missing_wrong_linked(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "wrong.pdf"
            with self.assertRaises(ValueError):
                w.exact_source(p)
            p.write_bytes(b"%PDF-" + b"x" * (w.SOURCE_SIZE - 5))
            with self.assertRaises(ValueError):
                w.exact_source(p)
            link = Path(folder) / "link.pdf"
            link.symlink_to(p)
            with self.assertRaises(ValueError):
                w.exact_source(link)

    @unittest.skipUnless(os.getenv("OEAL_WOLFROM_IMPEDANCE_PDF"), "exact local source not supplied")
    def test_exact_source_positive(self):
        w.exact_source(os.environ["OEAL_WOLFROM_IMPEDANCE_PDF"])
