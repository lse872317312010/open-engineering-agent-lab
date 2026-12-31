"""Bounded source vector, native matrix, and atomic output guard tests."""

import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import xiang_dual_encoder_step as gate


class TestXiangStep(unittest.TestCase):
    def test_source_and_matrix_admission(self):
        import numpy as np

        for convention in ("time_constants", "integral_gains"):
            A, B = gate.matrix(0.7, 15.0, convention, 1.0)
            rhs = gate.native(0.7, 15.0, convention, 1.0)
            self.assertTrue(np.allclose(A, np.column_stack([rhs(x, 0.0) for x in np.eye(12)])))
            self.assertTrue(np.allclose(B, rhs(np.zeros(12), 1.0)))
            eig = np.linalg.eigvals(A)
            self.assertGreater(max(eig.real), 0)
            self.assertGreater(gate.radius(eig, gate.TPWM), 1)
        with self.assertRaises(ValueError):
            gate.matrix(0.7, 15.0, "integral_gains", math.inf)
        with self.assertRaises(ValueError):
            gate.matrix(1.1, 15.0, "integral_gains", 1.0)
        with self.assertRaises(ValueError):
            gate.matrix(0.7, 15.0, "unrecognized", 1.0)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional SciPy reference absent")
    def test_refined_reference(self):
        r = gate.evaluate(0.7, 15.0, "integral_gains", 0.00001, native_duration=0.005)
        self.assertEqual(r["status"], "stable_conditional_refined_native_initial_segment")
        self.assertTrue(r["source_100us_grid_rejected"])
        self.assertEqual([x["native_ticks"] for x in r["native_runs"]], [2500, 5000])
        self.assertLess(r["matrix_native_max_abs"], 1e-8)
        self.assertTrue(all(x["independent_terminal_state_abs"] < 1e-4 for x in r["native_runs"]))
        bad = gate.evaluate(0.7, 15.0, "time_constants", 1.0)
        self.assertEqual(bad["native_runs"], [])

    @unittest.skipUnless(os.getenv("OEAL_XIANG_STEP_PDF"), "exact original source not selected")
    def test_source(self):
        source = Path(os.environ["OEAL_XIANG_STEP_PDF"])
        gate.verify_pdf(source)
    @unittest.skipUnless(os.getenv("OEAL_XIANG_STEP_PDF") and importlib.util.find_spec("fitz"),
                         "optional exact source vector reader absent")
    def test_source_vectors(self):
        source = Path(os.environ["OEAL_XIANG_STEP_PDF"])
        gate.verify_pdf(source)
        r=gate.source_vectors(source)
        self.assertEqual(len(r),4)
        for x in r:
            self.assertLess(x["motor"]["first_rise_s"]["90"][1],
                            x["reducer"]["first_rise_s"]["90"][0])
            self.assertEqual(x["reducer"]["tail_peak_to_peak_rpm"][0],0.)

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d).resolve()
            sd = p / "source"
            sd.mkdir()
            source = sd / "dummy.pdf"
            source.write_bytes(b"unchanged")
            out = p / "result.json"
            with self.assertRaises(ValueError):
                gate.verify_pdf(source)
            with patch.object(gate, "run", return_value={"test": 1}):
                gate.publish(source, out)
                before = out.read_bytes()
                gate.publish(source, out, True)
                with self.assertRaises(FileExistsError):
                    gate.publish(source, out)
                with self.assertRaises(ValueError):
                    gate.publish(source, sd / "result.json")
                alias = p / "alias"
                alias.symlink_to(sd, target_is_directory=True)
                with self.assertRaises(ValueError):
                    gate.publish(alias / "dummy.pdf", p / "new.json")
                with self.assertRaises(OSError):
                    gate.publish(source, alias / "new.json")
                alias.unlink()
                alias = p / "dangling.json"
                alias.symlink_to(p / "missing.json")
                with self.assertRaises(FileExistsError):
                    gate.publish(source, alias)
                with self.assertRaises(ValueError):
                    gate.publish(source, alias, True)
                alias.unlink()
                with patch.object(gate.os, "link", side_effect=OSError("injected")):
                    with self.assertRaises(OSError):
                        gate.publish(source, p / "failed.json")
                self.assertFalse(list(p.glob(".xiang-step-stage-*")))
                self.assertFalse((p / "failed.json").exists())
                self.assertFalse((p / "missing.json").exists())
                self.assertEqual(out.read_bytes(), before)
                self.assertEqual(source.read_bytes(), b"unchanged")


if __name__ == "__main__":
    unittest.main()
