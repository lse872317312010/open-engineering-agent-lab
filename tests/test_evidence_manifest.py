import json
import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from tools import evidence_manifest

GIT_SHA = "1" * 40
ABC_SHA = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


class EvidenceManifestTest(TestCase):
    def test_generate_and_verify_portable_inventory(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "data").mkdir()
            artifact = root / "data" / "input.txt"
            artifact.write_bytes(b"abc")
            env = {
                "GITHUB_SHA": GIT_SHA,
                "GITHUB_RUN_ID": "17",
                "GITHUB_RUN_ATTEMPT": "2",
                "RUNNER_OS": "Windows",
                "RUNNER_ARCH": "X64",
                "ImageOS": "win2025",
                "ImageVersion": "20261130.1",
            }
            with patch.dict(os.environ, env):
                manifest = evidence_manifest.generate(
                    root, "p8-external-fit", ["data/input.txt"], {"motulator": "0.25.0"},
                    42, "smoke", "data/input.txt",
                )
            path = root / "manifest.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual(manifest["schema"], "oeal-evidence-v1")
            self.assertEqual(manifest["runner"], {
                "os": "Windows", "arch": "X64", "image": "win2025", "image_version": "20261130.1",
            })
            self.assertRegex(manifest["python"], r"^\d+\.\d+\.\d+$")
            self.assertEqual(manifest["lockfile_sha256"], ABC_SHA)
            self.assertEqual(manifest["upstream"], {
                "motulator": "0.25.0", "motulator_gradnet": None, "menagerie": None,
            })
            self.assertEqual(manifest["seed"], 42)
            self.assertEqual(manifest["evidence_tier"], "smoke")
            self.assertTrue(manifest["created_at_utc"].endswith("Z"))
            file_entry = {"path": "data/input.txt", "sha256": ABC_SHA}
            self.assertEqual(manifest["inputs"], [file_entry])
            self.assertEqual(manifest["outputs"], [file_entry])
            self.assertEqual(manifest["source_commit"], GIT_SHA)
            self.assertEqual(manifest["artifacts"], {"data/input.txt": ABC_SHA})
            self.assertEqual(
                evidence_manifest.verify(root, "p8-external-fit", GIT_SHA, 17, 2), manifest
            )
            with self.assertRaisesRegex(ValueError, "run attempt"):
                evidence_manifest.verify(root, attempt=1)
            (root / "extra.txt").touch()
            with self.assertRaisesRegex(ValueError, "cover all artifact files"):
                evidence_manifest.verify(root)
            (root / "extra.txt").unlink()
            artifact.write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "changed inputs file"):
                evidence_manifest.verify(root)

    def test_gitkeep_is_ignored_during_generation_and_verification(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / ".gitkeep").touch()
            (root / "result.txt").write_bytes(b"abc")
            env = {
                "GITHUB_SHA": GIT_SHA,
                "GITHUB_RUN_ID": "17",
                "GITHUB_RUN_ATTEMPT": "2",
            }
            with patch.dict(os.environ, env):
                manifest = evidence_manifest.generate(root, "p8-external-fit", [], {}, 42, "smoke")
            (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual(manifest["outputs"], [{"path": "result.txt", "sha256": ABC_SHA}])
            self.assertEqual(manifest["artifacts"], {"result.txt": ABC_SHA})
            self.assertEqual(evidence_manifest.verify(root), manifest)

    def test_rejects_other_hidden_files_and_gitkeep_directories(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            secret = root / ".secret"
            secret.touch()
            with self.assertRaisesRegex(ValueError, r"unsupported artifact path: \.secret"):
                evidence_manifest.inventory(root)
            secret.unlink()
            (root / ".gitkeep").mkdir()
            with self.assertRaisesRegex(ValueError, r"unsupported artifact path: \.gitkeep"):
                evidence_manifest.inventory(root)
