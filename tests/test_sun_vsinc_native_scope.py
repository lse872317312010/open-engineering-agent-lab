"""Coherent aperture, source-bound aggregate, native hold and atomic guards."""

import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import sun_vsinc_native_scope as b


class TestSunVsincNative(unittest.TestCase):
    def test_coherent_and_secondary(self):
        theta = math.tau * 16 * np.arange(1500) / 1500
        x = (
            np.sin(theta)
            + 0.03 * np.cos(5 * theta)
            + 0.04 * np.sin(7 * theta)
            + 0.12 * np.sin(46 * theta)
        )
        q = b.spectrum(x, coherent=True)
        self.assertAlmostEqual(q["thd_2_20_percent"], 5.0, places=10)
        self.assertAlmostEqual(q["thd_to_order_limit_percent"], 13.0, places=10)
        self.assertEqual(q["harmonic_max_order"], 46)
        self.assertLess(q["direct_same_bin_max_error_A"], 1e-12)
        for n in (937, 938):
            y = b.spectrum(x[:n], coherent=False)
            self.assertFalse(y["coherent"])
            self.assertEqual(y["fft_fundamental_bin"], 10)
            self.assertEqual(y["harmonic_max_order"], 20)
        with self.assertRaises(ValueError):
            b.spectrum(x[:937], coherent=True)
        with self.assertRaises(ValueError):
            b.spectrum(x[:935], coherent=False)
        with self.assertRaises(ValueError):
            b.spectrum(np.zeros(1500), coherent=True)

    def test_independent_hold(self):
        # Native stationary hold at fixed speed against exact rotating dq solution.
        for i in (1j, complex(1.0, 3.0), -2j):
            for angle in (0.0, math.pi / 6, 1.3):
                z, err = b.hold(i, angle, complex(20.0, 30.0))
                self.assertTrue(math.isfinite(abs(z)))
                self.assertLess(err, 1e-7)
        v, cap, duty = b.limit(1000 + 10j)
        self.assertEqual(cap, 1)
        self.assertAlmostEqual(abs(v), b.V_CAP)
        self.assertTrue(all(0 <= d <= 1 for d in duty))

    def test_publication_guards(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            srcdir = root / "src"
            srcdir.mkdir()
            src = srcdir / "source.pdf"
            src.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                b.check_source(src)
            with self.assertRaises(ValueError):
                b.publish(src, srcdir / "inside.json")
            out = root / "result.json"
            out.symlink_to(root / "missing")
            with self.assertRaises(FileExistsError):
                b.publish(src, out)
            out.unlink()
            with patch.object(b, "run", return_value={"derived": 1}):
                with patch.object(b.os, "fsync", side_effect=OSError("injected")):
                    with self.assertRaises(OSError):
                        b.publish(src, out)
                self.assertFalse(out.exists())
                self.assertFalse(list(root.glob(".sun-vsinc-*")))
                b.publish(src, out)
                b.publish(src, out, verify_only=True)
                out.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    b.publish(src, out, verify_only=True)

    def test_actual_scope(self):
        pdf = os.environ.get("OEAL_SUN_VSINC_PDF")
        result = os.environ.get("OEAL_SUN_VSINC_RESULT")
        if not pdf or not result:
            self.skipTest("exact operator-local source and result not supplied")
        b.check_source(Path(pdf))
        q = json.loads(Path(result).read_bytes())
        self.assertEqual(q["source_sha256"], b.PDF_SHA)
        self.assertEqual(q["runner_sha256"], b.sha(Path(b.__file__).read_bytes()))
        self.assertEqual(q["holds"], 40500)
        self.assertEqual(q["substeps"], 324000)
        self.assertEqual(len(q["rows"]), 19)
        self.assertFalse(q["independent_hardware_acceptance"])
        rows = {(r["load_Nm"], r["options"]["label"]): r for r in q["rows"]}
        stop = rows[(10.0, "VSINC_strict_stop")]
        self.assertEqual(stop["holds"], 0)
        self.assertIsNone(stop["peak_current_A"])
        self.assertIsNone(stop["native_local_reference_max_A"])
        self.assertNotIn("primary", stop)
        self.assertEqual(stop["counts"]["wd_reject"], 1)
        for r in q["rows"]:
            if r["holds"]:
                self.assertEqual(r["holds"], 2250)
                self.assertIsNone(r["stop"])
                self.assertLess(r["native_local_reference_max_A"], 1e-7)
                self.assertEqual(r["primary"]["phase_a"]["samples"], 1500)
                self.assertEqual(r["counts"]["command_clip"], 0)
                self.assertEqual(r["counts"]["applied_circle_excess"], 0)
        for load in (10.0, 13.0):
            base = rows[(load, "ESO_start")]["primary"]
            for label in ("VSINC_50", "VSINC_200"):
                v = rows[(load, label)]["primary"]
                self.assertGreater(v["dq_tracking_rms_A"], base["dq_tracking_rms_A"])
                self.assertGreater(
                    v["phase_a"]["thd_2_20_percent"], base["phase_a"]["thd_2_20_percent"]
                )
            oracle = rows[(load, "oracle_scalar_sample")]["primary"]
            self.assertGreater(oracle["dq_tracking_rms_A"], base["dq_tracking_rms_A"])
            self.assertLess(
                oracle["phase_a"]["thd_2_20_percent"], base["phase_a"]["thd_2_20_percent"]
            )


if __name__ == "__main__":
    unittest.main()
