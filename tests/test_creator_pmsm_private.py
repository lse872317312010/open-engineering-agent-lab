"""Guard, provenance and optional exact local noncommercial replay."""

import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from benchmarks import creator_pmsm_private as b


class TestCreatorPrivate(unittest.TestCase):
    def metadata(self):
        return {
            "id": "sns1d-77m43",
            "pids": {"doi": {"identifier": b.DOI}},
            "metadata": {
                "version": "1",
                "publication_date": "2024-11-04",
                "rights": [{"id": b.LICENSE_ID, "props": {"url": b.LICENSE_URL}}],
            },
            "access": {"files": "public"},
            "is_published": True,
            "files": {
                "entries": {
                    k: {"checksum": "md5:" + m, "size": n} for k, (n, m, _) in b.SOURCES.items()
                }
            },
        }

    def test_noncommercial_ack_precedes_source_access(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(b, "render") as render:
            with self.assertRaisesRegex(ValueError, "noncommercial"):
                b.run(Path(temp), Path(temp) / "out")
            render.assert_not_called()

    def test_metadata_verifies_rights_and_source_pins(self):
        m = self.metadata()
        self.assertEqual(b.validate_metadata(json.dumps(m).encode())["license_id"], b.LICENSE_ID)
        m["metadata"]["rights"][0]["id"] = "cc-by-4.0"
        with self.assertRaisesRegex(ValueError, "rights"):
            b.validate_metadata(json.dumps(m).encode())
        m = self.metadata()
        m["files"]["entries"][b.ARCHIVE]["size"] += 1
        with self.assertRaisesRegex(ValueError, "identity"):
            b.validate_metadata(json.dumps(m).encode())

    def test_archive_rejects_traversal_before_crc(self):
        z = Mock()
        info = [zipfile.ZipInfo("PM_synchronous_motor/" + str(i)) for i in range(132)]
        for i in range(131):
            info[i].file_size = 136765
        info[131].file_size = 18055887 - sum(x.file_size for x in info[:131])
        info[0].filename = "../evil"
        z.infolist.return_value = info
        with self.assertRaisesRegex(ValueError, "Unsafe ZIP"):
            b.validate_archive(z)
        z.testzip.assert_not_called()

    def test_phase_order_and_native_independent_parity(self):
        angle = np.linspace(0, 2, 16)
        phi = 0.3
        shifts = np.array([0, -2 * np.pi / 3, 2 * np.pi / 3])
        abc = 10 * np.cos(angle[:, None] - phi - shifts)
        order, errors = b.phase_order(angle, abc, 10.0, phi)
        self.assertEqual(order, -1)
        self.assertLess(errors["-1"]["rmse"], 1e-12)
        native, ref = b.native_fundamental(angle, 10.0, phi, order)
        self.assertLess(np.max(abs(native - ref)), 1e-12)
        self.assertLess(np.max(abs(native - abc)), 1e-12)

    def test_wrong_source_before_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "exact CREATOR source"):
                b.run(root, root / "out", noncommercial_research=True)
            self.assertFalse((root / "out").exists())

    def test_atomic_and_verify_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out"
            with patch.object(b, "render", side_effect=RuntimeError("failure")):
                with self.assertRaisesRegex(RuntimeError, "failure"):
                    b.run(root, out, noncommercial_research=True)
            self.assertFalse(out.exists())
            with patch.object(b, "render", return_value={"test": 1}):
                b.run(root, out, noncommercial_research=True)
                b.run(root, out, noncommercial_research=True, verify_only=True)
                (out / "result.json").write_bytes(b"tamper")
                with self.assertRaisesRegex(ValueError, "replay mismatch"):
                    b.run(root, out, noncommercial_research=True, verify_only=True)

    @unittest.skipUnless(
        os.environ.get("OEAL_CREATOR_PRIVATE_SOURCE_ROOT"), "exact NC source absent"
    )
    def test_exact_noncommercial_replay_and_tamper(self):
        root = Path(os.environ["OEAL_CREATOR_PRIVATE_SOURCE_ROOT"])
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            first = b.run(root, out / "one", noncommercial_research=True)
            second = b.run(root, out / "two", noncommercial_research=True)
            self.assertEqual(first, second)
            for name in ("result.json", "receipt.json"):
                self.assertEqual(
                    (out / "one" / name).read_bytes(), (out / "two" / name).read_bytes()
                )
            self.assertEqual(
                b.run(root, out / "one", noncommercial_research=True, verify_only=True), first
            )
            emf = first["back_emf"]
            self.assertEqual(emf["train_u_rows"], 3840)
            self.assertEqual(emf["holdout_rows"], 3841)
            self.assertEqual(emf["phase_order_selected_on_training"], -1)
            self.assertAlmostEqual(
                emf["harmonic_diagnostic"]["holdout_voltage_error_V"]["rmse"],
                0.5584890393128575,
                places=8,
            )
            for flag in (
                "raw_or_fitted_tables_exported",
                "author_JMAG_executed",
                "native_closed_loop_verified",
                "independent_hardware_verified",
                "scientific_acceptance",
                "commercial_use_authorized",
            ):
                self.assertFalse(first[flag])
            tampered = out / "tamper"
            tampered.mkdir()
            for name in (*b.SOURCES, b.METADATA):
                (tampered / name).write_bytes((root / name).read_bytes())
            p = tampered / b.ARCHIVE
            raw = p.read_bytes()
            p.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                b.run(tampered, out / "bad", noncommercial_research=True)
            self.assertFalse((out / "bad").exists())
