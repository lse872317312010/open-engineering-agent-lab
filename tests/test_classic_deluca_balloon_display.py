import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_deluca_balloon_display as m


class DeLucaDisplayTest(unittest.TestCase):
    def test_integral(self):
        m.core_guard()
        val, err = m.integrate((2, 180), (2, 180), 0.1)
        self.assertAlmostEqual(val, 0.2 * math.pi)
        self.assertLess(err, 1e-14)
        val, err = m.integrate((2, -180), (2, -180), 0.1)
        self.assertAlmostEqual(val, -0.2 * math.pi)
        self.assertLess(err, 1e-14)

    def test_wrong_source_and_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "source.pdf"
            p.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.guard(p)
            with self.assertRaises(FileExistsError):
                m.publish(p, p)
            out = Path(td) / "out.json"
            with self.assertRaises(ValueError):
                m.publish(p, out)
            self.assertFalse(out.exists())
            self.assertEqual(p.read_bytes(), b"bad")

    @unittest.skipUnless(
        os.getenv("OEAL_DELUCA_PDF") and importlib.util.find_spec("PIL"),
        "exact source and optional raster dependency required",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_DELUCA_PDF"]))
        self.assertEqual(len(r["rows"]), 6)
        self.assertEqual([a["strategy"] for a in r["rows"]], [0, 2, 3, 0, 2, 3])
        self.assertEqual(sum(a["supported_proxy_intervals"] for a in r["rows"]), 656)
        self.assertLess(max(a["independent_integral_max_error"] for a in r["rows"]), 1e-14)
        self.assertGreater(
            r["rows"][0]["residual_peak_box_Nm"][0], r["rows"][1]["residual_peak_box_Nm"][1]
        )
        self.assertLess(
            r["rows"][5]["residual_peak_box_Nm"][0], r["rows"][3]["residual_peak_box_Nm"][1]
        )
        self.assertFalse(r["hardware_acceptance"])
