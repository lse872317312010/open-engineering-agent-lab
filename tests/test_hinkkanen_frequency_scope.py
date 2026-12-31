"""Bounded harmonic witness; optional SciPy import only in actual native test."""

import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch


class HinkkanenFrequencyScope(unittest.TestCase):
    @unittest.skipUnless(find_spec("scipy"), "existing SciPy native benchmark dependency")
    def test_exclusive_output_and_dependency_guard(self):
        from benchmarks import hinkkanen_frequency_scope as m

        with patch.dict(m.PINS, {"examples/paper/hinkkanen_syrm.md": "0"*64}):
            with self.assertRaisesRegex(ValueError, "dependency"):
                m.experiment()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            target = root / "valid.json"
            with patch.object(m, "experiment", return_value={"checked": True}) as run:
                m.write_result(target)
                self.assertEqual(target.read_text(), '{\n  "checked": true\n}\n')
                with self.assertRaises(FileExistsError):
                    m.write_result(target)
                linked = root / "link.json"
                linked.symlink_to(target)
                with self.assertRaises(FileExistsError):
                    m.write_result(linked)
                directory = root / "alias"
                directory.symlink_to(root)
                with self.assertRaises(ValueError):
                    m.write_result(directory / "new.json")
                self.assertEqual(run.call_count, 1)
            failed = root / "failed.json"
            with patch.object(m, "experiment", side_effect=ValueError("stop")):
                with self.assertRaisesRegex(ValueError, "stop"):
                    m.write_result(failed)
            self.assertFalse(failed.exists())

    @unittest.skipUnless(find_spec("scipy"), "existing SciPy native benchmark dependency")
    def test_native_harmonic_identity_and_counterexamples(self):
        import numpy as np

        from benchmarks.hinkkanen_frequency_scope import experiment

        result = experiment()
        self.assertEqual(result["native_holds"], 240)
        self.assertEqual(result["rk4_substeps"], 15360)
        rows = result["cases"]
        target = complex(result["target"]["real"], result["target"]["imag"])
        z = np.exp(2j*np.pi/20)
        p = 1-np.exp(-2*np.pi*100*.0005)
        self.assertLess(abs(z*z*target - (1-p)*z*target - p), 1e-14)
        for row in rows.values():
            self.assertLess(row["reference_max_error_a"], 2e-8)
            self.assertLess(row["periodic_current_closure_a"], 2e-8)
            self.assertLess(row["periodic_sum_closure_a"], 2e-8)
            self.assertLess(row["periodic_held_closure_v"], 2e-7)
        self.assertLess(rows["d4_eq"]["target_complex_max_error"], 2e-8)
        self.assertGreater(rows["d4_printed"]["cross_axis_max_a_per_a"], .002)
        for name in ("d2_eq", "d2_printed", "d2_endpoint"):
            self.assertGreater(rows[name]["cross_axis_max_a_per_a"], 1)
        self.assertGreater(rows["d4_old_angle"]["cross_axis_max_a_per_a"], 5)


if __name__ == "__main__":
    unittest.main()
