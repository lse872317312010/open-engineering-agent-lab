import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_liu_rank_fig2 as m


class LiuRankFig2(unittest.TestCase):
    def test_null_equilibrium_and_excitation(self):
        wm = 300 * math.tau / 60
        iq = m.RATIO * m.P * wm
        u = m.voltage(m.R0, m.PSI0, m.L1, wm, iq)
        self.assertEqual(u, m.voltage(m.R1, m.PSI1, m.L1, wm, iq))
        a = m.native(m.R0, m.PSI0, m.L1, wm, u, iq, 1.0, 20e-6)
        b = m.native(m.R1, m.PSI1, m.L1, wm, u, iq, 1.0, 20e-6)
        self.assertGreater(
            abs(complex(*a["terminal_current_A"]) - complex(*b["terminal_current_A"])), 0.9
        )
        self.assertLess(max(a["independent_max_error_A"], b["independent_max_error_A"]), 2e-11)
        self.assertNotEqual(u, m.voltage(m.R0, m.PSI0, m.L0, wm, iq))

    def test_wrong_source_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "source.pdf"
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
        os.getenv("OEAL_LIU_RANK_FIG2_PDF") and importlib.util.find_spec("PIL"),
        "exact source and optional raster dependency absent",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_LIU_RANK_FIG2_PDF"]))
        for key, n in (("source_fig2c_held", 4), ("source_fig2b_held", 3)):
            rows = r[key]
            self.assertEqual(len(rows), n)
            self.assertTrue(all(a["overlap"] and not a["wrong_sign_overlap"] for a in rows))
        self.assertEqual(r["negative_R_physical_rejected"], [True] * 4)
        self.assertEqual(r["conditional_null_voltage_difference_V"], 0.0)
        self.assertEqual(r["native_cases"][0]["terminal_current_difference_A"], 0.0)
        self.assertGreater(r["native_cases"][1]["terminal_current_difference_A"], 0.9)
        self.assertGreater(r["native_cases"][2]["terminal_current_difference_A"], 0.6)
        self.assertGreater(r["native_cases"][3]["terminal_current_difference_A"], 1.3)
        self.assertGreater(
            abs(r["literal_nominal_L_negative"]["expected_d_voltage_difference_V"]), 0.4
        )
        self.assertEqual(
            sum(
                m[q]["native_steps"]
                for a in r["native_cases"]
                for m in a["models"]
                for q in ("coarse", "fine")
            )
            + sum(r["literal_nominal_L_negative"][q]["native_steps"] for q in ("coarse", "fine")),
            6750,
        )
        self.assertIsNone(r["source_operating_speed_rpm"])
        self.assertIsNone(r["source_operating_iq_A"])
        self.assertFalse(r["hardware_acceptance"])
