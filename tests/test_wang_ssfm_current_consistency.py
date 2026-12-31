"""Source-scoped Wang Fig4 exact numerical and atomic publication gates."""

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from benchmarks import wang_ssfm_current_consistency as gate


class TestWangCurrentConsistency(unittest.TestCase):
    def test_training_correlation_and_holdout(self):
        rows = [
            dict(speed_rad_s=0.1, centroid_bound_A=[0.24, 0.26], visible_ink_bound_A=[0.2, 0.3]),
            dict(speed_rad_s=1.0, centroid_bound_A=[0.28, 0.29], visible_ink_bound_A=[0.27, 0.31]),
        ]
        report = gate.crosscheck(rows, "literal", [[0.74, 0.74], [1.07, 1.07]])
        for a in report:
            self.assertEqual(a["rows"][0]["source_current_ratio"], [1.0, 1.0])
            self.assertEqual(a["rows"][0]["model_torque_ratio"], [1.0, 1.0])
            self.assertEqual(a["rows"][0]["torque_residual_numeric"], [0.0, 0.0])
            self.assertEqual(a["rows"][0]["native_torque_port_probes"], 4)
            self.assertEqual(a["rows"][1]["native_torque_port_probes"], 8)
            self.assertEqual(a["rows"][1]["native_torque_identity_max"], 0.0)
        self.assertFalse(report[0]["rows"][1]["current_interval_overlap"])
        for x in ([0.0, 1.0], [2.0, 1.0], [1.0, float("inf")]):
            with self.assertRaises(ValueError):
                gate.divide([1.0, 1.0], x)

    @unittest.skipUnless(
        os.getenv("OEAL_WANG_FIG4_PDF") and os.getenv("OEAL_WANG_FIG5_RESULT"),
        "exact authorized sources missing",
    )
    def test_source_identity(self):
        gate.exact_inputs(
            Path(os.environ["OEAL_WANG_FIG4_PDF"]), Path(os.environ["OEAL_WANG_FIG5_RESULT"])
        )

    @unittest.skipUnless(
        importlib.util.find_spec("fitz")
        and os.getenv("OEAL_WANG_FIG4_PDF")
        and os.getenv("OEAL_WANG_FIG5_RESULT"),
        "optional exact display reader missing",
    )
    def test_actual_full(self):
        actual = gate.run(
            Path(os.environ["OEAL_WANG_FIG4_PDF"]), Path(os.environ["OEAL_WANG_FIG5_RESULT"])
        )
        self.assertEqual(actual["compiler_eq2_3_5_max_error"], 0.0)
        self.assertEqual([x["speed_rad_s"] for x in actual["source_display"]], [0.1, 0.3, 0.5, 1.0])
        self.assertTrue(
            all(
                x["supported_columns"] == 700
                for a in actual["source_display"]
                for x in a["color_thresholds"]
            )
        )
        self.assertEqual(
            [x["current_interval_overlap"] for x in actual["reviews"][0]["rows"][1:]],
            [False, False, False],
        )
        self.assertEqual(
            [x["current_interval_overlap"] for x in actual["reviews"][1]["rows"][1:]],
            [True, True, False],
        )
        self.assertEqual(
            actual["reviews"][-1]["rows"][1]["status"], "prior_source_display_value_unavailable"
        )
        self.assertFalse(actual["original_scientific_acceptance"])
        self.assertFalse(actual["independent_hardware_acceptance"])
        if os.getenv("OEAL_WANG_FIG4_RESULT"):
            self.assertEqual(
                actual, json.loads(Path(os.environ["OEAL_WANG_FIG4_RESULT"]).read_bytes())
            )

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d).resolve()
            sd = p / "source"
            sd.mkdir()
            pdf = sd / "source.pdf"
            pdf.write_bytes(b"unchanged")
            old = p / "old.json"
            old.write_bytes(b"prior")
            out = p / "result.json"
            with self.assertRaises(ValueError):
                gate.exact_inputs(pdf, old)
            with patch.object(gate, "run", return_value={"test": 1}):
                gate.publish(pdf, old, out)
                before = out.read_bytes()
                gate.publish(pdf, old, out, verify_only=True)
                with self.assertRaises(FileExistsError):
                    gate.publish(pdf, old, out)
                with self.assertRaises(ValueError):
                    gate.publish(pdf, old, sd / "result.json")
                with self.assertRaises(ValueError):
                    gate.publish(pdf, old, old)
                alias = p / "alias"
                alias.symlink_to(sd, target_is_directory=True)
                with self.assertRaises(ValueError):
                    gate.publish(alias / "source.pdf", old, p / "new.json")
                with self.assertRaises(OSError):
                    gate.publish(pdf, old, alias / "new.json")
                alias.unlink()
                alias = p / "dangling"
                alias.symlink_to(p / "absent")
                with self.assertRaises(FileExistsError):
                    gate.publish(pdf, old, alias)
                with self.assertRaises(ValueError):
                    gate.publish(pdf, old, alias, verify_only=True)
                alias.unlink()
                with patch.object(gate.os, "link", side_effect=OSError("injected")):
                    with self.assertRaises(OSError):
                        gate.publish(pdf, old, p / "failed")
                with patch.object(gate, "stage_bytes", side_effect=OSError("short write")):
                    with self.assertRaises(OSError):
                        gate.publish(pdf, old, p / "failed")
                mock = Mock()
                mock.write.return_value = 1
                with self.assertRaises(OSError):
                    gate.stage_bytes(mock, b"long")
                mock.flush.assert_not_called()
                self.assertFalse(list(p.glob(".wang-fig4-stage-*")))
                self.assertFalse((p / "failed").exists())
                self.assertFalse((p / "absent").exists())
                self.assertEqual(out.read_bytes(), before)
                self.assertEqual(pdf.read_bytes(), b"unchanged")
                self.assertEqual(old.read_bytes(), b"prior")


if __name__ == "__main__":
    unittest.main()
