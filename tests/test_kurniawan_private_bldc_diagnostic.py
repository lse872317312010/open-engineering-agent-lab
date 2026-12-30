"""Offline guards; optional exact private source integration test."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import kurniawan_private_bldc_diagnostic as b


class TestKurniawanPrivateDiagnostic(unittest.TestCase):
    def test_authorization_precedes_access(self):
        with patch.object(b, "read_sources") as reader:
            with self.assertRaisesRegex(ValueError, "Confirm authorized private use"):
                b.run("unused", "unused")
            reader.assert_not_called()

    def test_identity_and_linked_file_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "result"
            first = root / b.CAL
            first.parent.mkdir(parents=True)
            first.write_bytes(b"x" * b.SOURCES[b.CAL][0])
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                b.run(root, target, authorized_private_use=True)
            self.assertFalse(target.exists())
            first.unlink()
            copy = root / "other.csv"
            copy.write_bytes(b"x")
            first.symlink_to(copy)
            with self.assertRaisesRegex(ValueError, "Missing or linked"):
                b.read_sources(root)

    def test_shape_finite_cadence_and_labels(self):
        prefix = b"time_s,current_A,speed_rpm,torque_Nm,load_state\n"
        valid = prefix + b"0,1,20,1,baseline\n.1,1,30,2,load\n"
        data, labels = b.parse(valid, b.DYN_COLS, 2, label=True, cadence=True)
        self.assertEqual(data.shape, (2, 4))
        self.assertEqual(labels, ("baseline", "load"))
        for raw, error in (
            (valid.replace(b"time_s", b"bad"), "header mismatch"),
            (valid.replace(b",2,load", b",load"), "dimensions mismatch"),
            (valid.replace(b".1,", b".2,"), "cadence mismatch"),
            (valid.replace(b",30,", b",NaN,"), "Nonfinite"),
            (valid.replace(b"baseline", b"other"), "labels mismatch"),
        ):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                b.parse(raw, b.DYN_COLS, 2, label=True, cadence=True)

    def test_duplicate_and_failed_render(self):
        with self.assertRaisesRegex(ValueError, "duplicate identity mismatch"):
            b.replay({b.DYN: b"x", b.DUP: b"y"})
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "result"
            with (
                patch.object(b, "read_sources"),
                patch.object(b, "replay", side_effect=RuntimeError("injected failure")),
            ):
                with self.assertRaisesRegex(RuntimeError, "injected"):
                    b.run("unused", out, authorized_private_use=True)
            self.assertFalse(out.exists())

    def test_private_publication_and_tamper(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "result"
            with (
                patch.object(b, "read_sources"),
                patch.object(b, "replay", return_value={"only_aggregate": 1}),
            ):
                b.run("unused", out, authorized_private_use=True)
                self.assertEqual({p.name for p in out.iterdir()}, {"result.json", "receipt.json"})
                b.run("unused", out, authorized_private_use=True, verify_only=True)
                with self.assertRaisesRegex(ValueError, "fresh"):
                    b.run("unused", out, authorized_private_use=True)
                (out / "result.json").write_bytes(b"tampered")
                with self.assertRaisesRegex(ValueError, "Receipt replay mismatch"):
                    b.run("unused", out, authorized_private_use=True, verify_only=True)

    @unittest.skipUnless(
        os.environ.get("OEAL_KURNIAWAN_AUTHORIZED_PRIVATE_ROOT"),
        "operator-supplied exact private inputs absent",
    )
    def test_exact_private_data(self):
        source = os.environ["OEAL_KURNIAWAN_AUTHORIZED_PRIVATE_ROOT"]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            one = b.run(source, root / "one", authorized_private_use=True)
            two = b.run(source, root / "two", authorized_private_use=True)
            self.assertEqual(one, two)
            self.assertEqual(one["dynamic"]["one_steps"], 400)
            self.assertEqual(one["dynamic"]["rollout_steps"], 400)
            self.assertTrue(one["dynamic"]["all_four_measurement_branches_failed"])
            self.assertEqual(len(one["dynamic"]["branches"]), 4)
            self.assertFalse(one["data_rights_verified"])
            self.assertFalse(one["independent_hardware_verified"])
            self.assertFalse(one["scientific_acceptance"])
            self.assertAlmostEqual(
                one["curve_audit"]["computed_error_rpm"]["rmse"], 7.37032928158628, places=9
            )
            for name in ("result.json", "receipt.json"):
                self.assertEqual(
                    (root / "one" / name).read_bytes(), (root / "two" / name).read_bytes()
                )
