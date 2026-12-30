import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import wang_source_fig18 as w


class WangSourceFig18Test(unittest.TestCase):
    def test_hash_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "source.pdf"
            p.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "identity"):
                w.read_images(p)
            p.write_bytes(b"x" * w.PDF_BYTES)
            with self.assertRaisesRegex(ValueError, "hash"):
                w.read_images(p)

    def test_unknown_transition_bracket(self):
        result = w.transitions([(1, 0), (2, None), (3, None), (4, 1), (5, 0)])
        self.assertEqual(result[:3], (0, 0, [(1, 4, 0, 1), (4, 5, 1, 0)]))
        self.assertEqual(result[3:], (2, 2))
        with self.assertRaisesRegex(ValueError, "no stable"):
            w.transitions([(1, None)])
        with self.assertRaisesRegex(ValueError, "out-of-order"):
            w.transitions([(2, 0), (1, 1)])

    def test_calibration_and_overlap(self):
        f = w.fraction_bounds(282, 286)
        self.assertTrue(f[0] < (282 - 179) / 430 < f[1])
        with self.assertRaisesRegex(ValueError, "outside"):
            w.fraction_bounds(0, 1)
        with self.assertRaisesRegex(ValueError, "overlap"):
            w.width_bounds([0.1, 0.3], [0.2, 0.4])

    @unittest.skipUnless(os.environ.get("OEAL_WANG_FIG18_PDF"), "exact source absent")
    def test_actual_source_and_tamper(self):
        source = Path(os.environ["OEAL_WANG_FIG18_PDF"])
        with tempfile.TemporaryDirectory() as temp:
            a, b = (Path(temp) / n for n in ("a", "b"))
            w.run(source, a)
            w.run(source, b)
            self.assertEqual((a / "result.json").read_bytes(), (b / "result.json").read_bytes())
            self.assertEqual((a / "receipt.json").read_bytes(), (b / "receipt.json").read_bytes())
            w.run(source, a, verify=True)
            r = json.loads((a / "result.json").read_text())
            self.assertEqual(r["existing_oeal_edge_count"], 6)
            self.assertEqual(r["traces"]["teal"]["display_edge_count"], 0)
            self.assertGreater(r["second_to_first_black_pulse_width_ratio_bounds"][0], 1.0)
            self.assertTrue(
                r["display_metadata"]["zoom_absolute_endpoint_inconsistent_with_local_scale"]
            )
            self.assertFalse(r["independent_hardware_validation"])
            (a / "result.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "replay mismatch"):
                w.run(source, a, verify=True)


if __name__ == "__main__":
    unittest.main()
