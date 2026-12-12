"""Check input pairing and symmetry-aware split checks for external fitting."""
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

spec = importlib.util.spec_from_file_location(
    "p8_fit_external", Path(__file__).parents[1] / "benchmarks/p8_fit_external.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ExternalFitInputTest(unittest.TestCase):
    def test_vcs_install_uses_the_recorded_commit(self):
        origin = {"url": "https://github.com/Aalto-Electric-Drives/motulator-gradnet.git",
                  "vcs_info": {"vcs": "git", "commit_id": module.PINNED_GRADNET}}
        with patch.object(module, "distribution") as installed:
            installed.return_value.read_text.return_value = json.dumps(origin)
            self.assertEqual(module.installed_gradnet_commit(), module.PINNED_GRADNET)
            installed.assert_called_once_with("motulator-gradnet")
            installed.return_value.read_text.assert_called_once_with("direct_url.json")
            origin["vcs_info"]["commit_id"] = "not-a-commit"
            installed.return_value.read_text.return_value = json.dumps(origin)
            self.assertIsNone(module.installed_gradnet_commit())
            installed.return_value.read_text.return_value = None
            self.assertIsNone(module.installed_gradnet_commit())

    def test_local_checkout_movement_does_not_claim_installed_revision(self):
        with tempfile.TemporaryDirectory() as folder:
            checkout = Path(folder)

            def git(*args):
                return subprocess.check_output(
                    ["git", "-C", folder, "-c", "user.name=Test", "-c",
                     "user.email=test@example.invalid", *args],
                    text=True, stderr=subprocess.DEVNULL,
                ).strip()

            git("init")
            source = checkout / "train.py"
            source.write_text("seed = 42\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-m", "source at installation")
            first_revision = git("rev-parse", "HEAD")
            # A directory install records this URL, not the installation-time commit.
            metadata = json.dumps({"url": checkout.as_uri(), "dir_info": {}})
            with patch.object(module, "distribution") as installed:
                installed.return_value.read_text.return_value = metadata
                self.assertIsNone(module.installed_gradnet_commit())
                source.write_text("seed = 99\n", encoding="utf-8")
                git("add", ".")
                git("commit", "-m", "source moved after installation")
                self.assertNotEqual(git("rev-parse", "HEAD"), first_revision)
                # The unchanged installed metadata must not report this new HEAD.
                self.assertIsNone(module.installed_gradnet_commit())

    def test_seed_provenance_tracks_upstream_signature_and_commit(self):
        def pinned_train():
            pass

        def configurable_train(*, seed):
            pass

        self.assertEqual(
            module.training_seed(pinned_train, module.PINNED_GRADNET),
            ({}, {"upstream_seed": 42, "seed_source": "upstream_default"}),
        )
        self.assertEqual(
            module.training_seed(pinned_train, None),
            ({}, {"upstream_seed": None, "seed_source": "upstream_default"}),
        )
        self.assertEqual(
            module.training_seed(configurable_train, None),
            ({"seed": 42}, {"upstream_seed": 42, "seed_source": "explicit"}),
        )

    def test_loads_complex_paired_data(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "map.npz"
            current = np.array([0j, 1j, 1 + 1j, 2 + 1j])
            flux = current * 0.1 + 0.2
            np.savez(path, i_s_dq=current, psi_s_dq=flux)
            loaded_current, loaded_flux = module.load_points(path)
            np.testing.assert_array_equal(loaded_current, current)
            np.testing.assert_array_equal(loaded_flux, flux)

    def test_rejects_q_reflection_across_splits(self):
        train = (np.array([1 + 2j]), np.array([0.1 + 0.2j]))
        validation = (np.array([1 - 2j]), np.array([0.3 + 0.4j]))
        with self.assertRaises(ValueError):
            module.check_exact_separation(train, validation)
        validation = (np.array([2 + 3j]), np.array([0.1 - 0.2j]))
        with self.assertRaises(ValueError):
            module.check_exact_separation(train, validation)

    def test_rejects_invalid_nominal(self):
        for value in (0, -1, float("nan"), True, "3"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                module.positive_number({"current_a": value}, "current_a")

    def test_source_manifest_and_cross_split_compatibility(self):
        metadata = {"source_software": "example", "source_version": "1",
                    "model_id": "motor", "phase_sequence": "abc", "domain": "points",
                    "dq_convention": "motulator_peak_d_plus_jq", "pole_pairs": 2,
                    "temperature_c": None, "temperature_note": "not supplied"}
        manifest = {"format": "oeal-magnetic-points-v1", "metadata": metadata,
                    "source_csv_sha256": "a" * 64, "metadata_sha256": "b" * 64}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "map.npz"
            np.savez(path, manifest_json=np.asarray(json.dumps(manifest)))
            loaded = module.load_source_manifest(path)
            module.check_source_compatibility(loaded, loaded, 2)
            with self.assertRaises(ValueError):
                module.check_source_compatibility(loaded, loaded, 3)
            other = json.loads(json.dumps(loaded))
            other["metadata"]["phase_sequence"] = "acb"
            with self.assertRaises(ValueError):
                module.check_source_compatibility(loaded, other, 2)
            metadata.pop("temperature_note")
            np.savez(path, manifest_json=np.asarray(json.dumps(manifest)))
            with self.assertRaises(ValueError):
                module.load_source_manifest(path)
