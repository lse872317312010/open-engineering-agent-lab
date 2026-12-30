import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_kircanski_friction_fig13 as m


class KircanskiFig13(unittest.TestCase):
    def test_conditional_native_work(self):
        for freq in (0.1, 0.5, 1.0):
            r = m.native_work(freq, 800)
            self.assertLess(r["angle_absolute_error_rad"], 1e-12)
            self.assertLess(r["max_work_absolute_error_J"], 1e-12)
            self.assertAlmostEqual(
                r["equivalent_reflected_work_J"], r["analytic_work_J"], places=12
            )
            self.assertAlmostEqual(
                r["wrong_reflected_torque_rotor_angle_work_J"] / r["equivalent_reflected_work_J"],
                50,
                places=10,
            )
            self.assertGreater(r["coulomb_work_J"], 0)
            self.assertGreater(r["viscous_work_J"], 0)
            self.assertEqual(r["actual_fixed_output_work_J"], 0)
        self.assertAlmostEqual(m.dynamic_residual(0, 1, 1e-10), 0.4, places=9)
        self.assertAlmostEqual(m.dynamic_residual(0, -1, 1e-10), -0.35, places=9)

    def test_wrong_source_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.pdf"
            p.write_bytes(b"bad")
            fresh = Path(td) / "result.json"
            with self.assertRaises(ValueError):
                m.publish(p, fresh)
            self.assertFalse(fresh.exists())
            with self.assertRaises(FileExistsError):
                m.publish(p, p)
            alias = Path(td) / "alias.json"
            alias.symlink_to(p)
            with self.assertRaises(FileExistsError):
                m.publish(p, alias)
            self.assertEqual(p.read_bytes(), b"bad")

    @unittest.skipUnless(
        os.getenv("OEAL_KIRCANSKI_FIG13_PDF") and importlib.util.find_spec("PIL"),
        "exact local source and optional raster dependency absent",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_KIRCANSKI_FIG13_PDF"]))
        self.assertEqual(len(r["source_graph"]), 32)
        for region, sign, expected in (
            ("central", 1, 7),
            ("central", -1, 8),
            ("outer", 1, 6),
            ("outer", -1, 8),
        ):
            a = [a for a in r["source_graph"] if a["region"] == region and a["ink_sign"] == sign]
            self.assertEqual(len(a), 8)
            self.assertEqual(sum(a["inside_union"]["reflected"] for a in a), expected)
        self.assertEqual(sum(a["inside_union"]["unreflected"] for a in r["source_graph"]), 1)
        self.assertEqual(sum(a["inside_union"]["wrong_N_squared"] for a in r["source_graph"]), 0)
        self.assertEqual(
            [
                sum(a["conditional_dynamic"][i]["inside_union"] for a in r["source_graph"])
                for i in range(3)
            ],
            [29, 25, 21],
        )
        self.assertEqual(
            sum(
                a[q]["native_steps"]
                for a in r["native_prescribed_work"]
                for q in ("coarse", "fine")
            ),
            7200,
        )
        self.assertTrue(r["source_axis_conflict"])
        self.assertIsNone(r["source_frequency_Hz"])
        self.assertFalse(r["source_synchronized_velocity"])
        self.assertFalse(r["hardware_acceptance"])
