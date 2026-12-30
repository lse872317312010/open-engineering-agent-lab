"""Fast offline guard/provenance tests; optional exact local author-data replay."""

import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from benchmarks import tulupov_author_data as b


class TestTulupovAuthorData(unittest.TestCase):
    def test_domain_prevents_compiler_execution(self):
        model = Mock()
        for d, q in [
            (-100, -300),
            (-100, 0),
            (1, 300),
            (-300, 14),
            (-301, 400),
            (0, 501),
            (math.nan, 300),
            (0, math.inf),
            (0, 1e308),
            (-1e308, 300),
        ]:
            with self.subTest(d=d, q=q), self.assertRaisesRegex(ValueError, "calibration hull"):
                b.guarded_torque(model, d, q)
        model.step.assert_not_called()
        model.step.return_value = {"outputs": {"torque_over_one_nm": 5.5}}
        for d, q in b.HULL:
            self.assertEqual(b.guarded_torque(model, d, q), 5.5)

    def test_missing_or_tampered_file_does_not_publish(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "Missing or linked"):
                b.run(root, root / "out")
            (root / "LICENSE").write_bytes(b"X" * b.SOURCES["LICENSE"][0])
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                b.run(root, root / "out")
            self.assertFalse((root / "out").exists())

    def test_sha_and_blob_both_required(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            raw = b"hello"
            (root / "LICENSE").write_bytes(raw)
            with patch.object(b, "SOURCES", {"LICENSE": (len(raw), b.sha(raw), "0" * 40)}):
                with self.assertRaisesRegex(ValueError, "identity mismatch"):
                    b.read_sources(root)

    def test_atomic_output_no_partial_on_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with (
                patch.object(b, "read_sources"),
                patch.object(b, "replay", side_effect=RuntimeError("injected failure")),
            ):
                with self.assertRaisesRegex(RuntimeError, "injected"):
                    b.run(root, root / "out")
            self.assertFalse((root / "out").exists())

    @unittest.skipUnless(
        os.environ.get("OEAL_TULUPOV_SOURCE_ROOT"), "exact local author data absent"
    )
    def test_exact_author_data_replay_and_tamper(self):
        root = Path(os.environ["OEAL_TULUPOV_SOURCE_ROOT"])
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            first = b.run(root, out / "one", True)
            second = b.run(root, out / "two", True)
            self.assertEqual(first, second)
            for filename in ("result.json", "trace.csv"):
                self.assertEqual(
                    (out / "one" / filename).read_bytes(), (out / "two" / filename).read_bytes()
                )
            self.assertEqual(first["record_count"], 797)
            self.assertEqual(first["guard_rejected_author_points"], 22)
            self.assertEqual(first["compiled_scalar_max_diff_Nm"], 0)
            self.assertEqual(first["gear_ratio_check"]["rows"], 768)
            self.assertAlmostEqual(
                first["records"][b.PATHS[1]]["all_offline"]["rmse_Nm"], 1.1457283688199333, places=9
            )
            for status in (
                "native_closed_loop_verified",
                "independent_hardware_verified",
                "pdf_binary_verified",
                "scientific_acceptance",
            ):
                self.assertFalse(first[status])
            tampered = out / "tampered"
            for name in b.SOURCES:
                p = tampered / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes((root / name).read_bytes())
            target = tampered / b.PATHS[1]
            raw = target.read_bytes()
            target.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                b.run(tampered, out / "bad")
            self.assertFalse((out / "bad").exists())
