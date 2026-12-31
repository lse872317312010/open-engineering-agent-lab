"""Targeted source/clock/spectrum/publication tests for Fig17."""

import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import zhou_czd_fig17_step as b


class TestZhouCzdFig17(unittest.TestCase):
    def test_integer_aperture(self):
        import numpy as np

        theta = math.tau * np.arange(2 * b.N) / b.N
        q = b.coherent(np.sin(theta) + 0.03 * np.cos(5 * theta) + 0.04 * np.sin(7 * theta), 2)
        self.assertAlmostEqual(q["thd_2_20_percent"], 5.0, places=10)
        self.assertAlmostEqual(q["h5_percent"], 3.0, places=10)
        self.assertLess(q["projection_max_a"], 1e-12)
        with self.assertRaisesRegex(ValueError, "integer-cycle"):
            b.coherent(np.ones(2 * b.N - 1), 2)
        with self.assertRaisesRegex(ValueError, "fundamental"):
            b.coherent(np.zeros(b.N), 1)
        with self.assertRaisesRegex(ValueError, "clock"):
            b.native(None, period=b.prior.TS)

    def test_publish_guards(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            srcdir = root / "src"
            srcdir.mkdir()
            src = srcdir / "source.pdf"
            src.write_bytes(b"not source")
            output = root / "result.json"
            with self.assertRaises(ValueError):
                b.check_source(src)
            with self.assertRaises(ValueError):
                b.publish(src, srcdir / "result.json")
            output.write_bytes(b"old")
            with self.assertRaises(FileExistsError):
                b.publish(src, output)
            self.assertEqual(output.read_bytes(), b"old")
            output.unlink()
            output.symlink_to(root / "missing")
            with self.assertRaises(FileExistsError):
                b.publish(src, output)
            output.unlink()
            with patch.object(b, "run", return_value={"derived": 1}):
                with patch.object(b.os, "fsync", side_effect=OSError("injected")):
                    with self.assertRaises(OSError):
                        b.publish(src, output)
                self.assertEqual(sorted(p.name for p in root.iterdir()), ["src"])
                b.publish(src, output)
                b.publish(src, output, verify_only=True)
                output.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    b.publish(src, output, verify_only=True)

    def test_actual_source_display(self):
        pdf = os.environ.get("OEAL_ZHOU_FIG17_PDF")
        if not pdf:
            self.skipTest("operator-local exact source not supplied")
        b.check_source(Path(pdf))
        try:
            import fitz  # noqa: F401
        except ImportError:
            self.skipTest("optional source decoder unavailable")
        rows = b.display(pdf)
        self.assertEqual(len(rows), 4)

        def span(r, w):
            return rows[r]["windows"][w]["signals"]["id_red"]["span_a"]

        self.assertGreater(span(0, 0)[0], span(1, 0)[1])
        self.assertLess(span(1, 1)[1], 0.95)
        self.assertLess(span(0, 1)[0], span(1, 1)[1])
        self.assertEqual(rows[3]["image_sha256"], b.IMAGES[3][-1])

    def test_actual_aggregate(self):
        result = os.environ.get("OEAL_ZHOU_FIG17_RESULT")
        if not result:
            self.skipTest("operator-local actual derived result not supplied")
        q = json.loads(Path(result).read_bytes())
        self.assertEqual(q["source_sha256"], b.PDF_SHA)
        self.assertEqual(q["runner_sha256"], b.sha(Path(b.__file__).read_bytes()))
        self.assertEqual(q["dependency_sha256"], b.PINS)
        self.assertFalse(q["independent_hardware_acceptance"])
        self.assertFalse(q["source_original_numerical_acceptance"])
        self.assertEqual(q["source_fig17"]["printed_ripple_a"], [[0.30, 0.95], [0.21, 0.09]])
        self.assertEqual(q["native"]["holds"], 8 * 6 * 900)
        self.assertEqual(q["native"]["substeps"], 8 * 8 * 6 * 900)
        for r in q["native"]["rows"]:
            self.assertEqual(r["region_counts"], [900, 900, 1800])
            self.assertLess(r["native_reference_max_a"], 1e-8)
            self.assertLess(r["compiler_voltage_max_v"], 1e-10)
            for phase in ("early", "late"):
                self.assertLess(r[phase]["phase_a"]["projection_max_a"], 1e-10)


if __name__ == "__main__":
    unittest.main()
