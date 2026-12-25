"""Focused, offline checks of the robot-only asset preparation path."""

import importlib.util
import json
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "benchmarks/prepare_robot_inputs.py"
SPEC = importlib.util.spec_from_file_location("prepare_robot_inputs", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class RobotInputPreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "outputs"
        examples = self.root / "examples"
        examples.mkdir()
        (examples / "p6-open-models.json").write_text(json.dumps({
            "sources": {"menagerie_commit": "pinned-rev", "mujoco_version": "3.3.7"}
        }))
        vendor = self.root / "vendor/menagerie/universal_robots_ur5e"
        vendor.mkdir(parents=True)
        (vendor / "ur5e.xml").write_text("<mujoco/>")
        (self.root / "research/licenses").mkdir(parents=True)
        for name in ("motulator", "mujoco", "ur5e"):
            (self.root / f"research/licenses/{name}-refinement.txt").write_text(name)

        def prepare(source, output):
            shutil.copytree(source, output / "ur5e", dirs_exist_ok=True)
            return output / "ur5e/ur5e.xml"

        self.prepare = Mock(side_effect=prepare)
        self.resolve = Mock()
        self.mujoco = types.SimpleNamespace(__version__="3.3.7")
        self.modules = {
            "mujoco": self.mujoco,
            "oeal.backends.robot": types.SimpleNamespace(prepare_ur5e=self.prepare),
            "oeal.studies": types.SimpleNamespace(resolve_assets=self.resolve),
        }

    def run_helper(self, revision="pinned-rev"):
        with patch.dict(sys.modules, self.modules), patch.object(
            MODULE.subprocess, "check_output", return_value=revision + "\n"
        ), patch("urllib.request.urlretrieve", side_effect=AssertionError("network forbidden")):
            return MODULE.prepare_robot_inputs(self.root, self.output)

    def test_local_assets_only_and_licenses(self):
        self.assertEqual(self.run_helper(), self.output / "ur5e/ur5e.xml")
        self.assertTrue((self.output / "ur5e/ur5e.xml").is_file())
        self.resolve.assert_called_once_with("ur5e_joint_v1", self.output)
        self.assertFalse((self.output / "baldor_400rpm_map.npz").exists())
        for name in ("motulator", "mujoco", "ur5e"):
            self.assertEqual((self.output / (name + "-LICENSE.txt")).read_text(), name)

    def test_wrong_vendor_revision_fails_before_copy(self):
        with self.assertRaisesRegex(ValueError, "Menagerie commit"):
            self.run_helper("wrong")
        self.prepare.assert_not_called()
        self.resolve.assert_not_called()

    def test_wrong_runtime_version_fails_before_copy(self):
        self.mujoco.__version__ = "9.0"
        with self.assertRaisesRegex(ValueError, "MuJoCo version"):
            self.run_helper()
        self.prepare.assert_not_called()

    def test_lock_rejection_is_not_masked(self):
        self.resolve.side_effect = ValueError("pinned asset hash mismatch")
        with self.assertRaisesRegex(ValueError, "asset hash mismatch"):
            self.run_helper()
        self.assertFalse((self.output / "ur5e-LICENSE.txt").exists())


if __name__ == "__main__":
    unittest.main()
