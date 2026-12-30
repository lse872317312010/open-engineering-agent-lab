import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.research_impact_shadow import classify

PROFILE = "src/oeal/zhang_confirmation.py"


class ImpactShadowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.write("src/oeal/__init__.py", "")
        self.write("src/oeal/physical.py", "def run():\n    return 1\n")
        self.write(PROFILE, "def confirm():\n    return 1\n")
        self.base = self.commit("baseline")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True).strip()

    def write(self, path, source):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def result(self, head, **kwargs):
        result = classify(self.repo, self.base, head, **kwargs)
        self.assertFalse(result["skip_authorized"])
        self.assertEqual(result["physical_acceptance"], "not_evaluated")
        self.assertTrue(all(group["physical_pass"] is None for group in result["groups"].values()))
        return result

    def test_isolated_profile_shadow_only(self):
        self.write(PROFILE, "from .physical import run\ndef confirm():\n    return run()\n")
        head = self.commit("isolated profile")
        actual = self.result(head)
        self.assertEqual(actual["shadow_decision"], "ISOLATED_CANDIDATE_SHADOW")
        self.assertEqual(actual["reasons"], [])
        self.assertEqual(actual, self.result(head))
        self.assertEqual(len(actual["diff_sha256"]), 64)
        json.dumps(actual)

    def test_unreviewed_core_and_catalog_full(self):
        self.write(PROFILE, "answer = 2\n")
        self.write("src/oeal/physical.py", "answer = 3\n")
        self.write("src/oeal/data/paper-experiments.json", "{}")
        result = self.result(self.commit("mixed"))
        self.assertEqual(result["shadow_decision"], "FULL")
        self.assertIn("unreviewed changed path: src/oeal/physical.py", result["reasons"])
        self.assertIn("unreviewed changed path: src/oeal/data/paper-experiments.json",
                      result["reasons"])

    def test_manual_tree_and_invalid_full(self):
        self.write(PROFILE, "answer = 2\n")
        head = self.commit("profile")
        self.assertEqual(self.result(head, manual=True)["shadow_decision"], "FULL")
        self.assertIn("tree snapshot only: commit ancestry cannot be established",
                      self.result(self.git("rev-parse", "HEAD^{tree}"))["reasons"])
        self.assertEqual(self.result("not-a-full-sha")["shadow_decision"], "FULL")

    def test_dynamic_alias_and_unknown_import_full(self):
        self.write(PROFILE, "from importlib import import_module as load\nload('oeal.physical')\n")
        result = self.result(self.commit("dynamic"))
        self.assertEqual(result["shadow_decision"], "FULL")
        self.assertTrue(result["dependency_audits"]["head"]["hazards"])
        self.write(PROFILE, "import arbitrary_plugin\n")
        result = self.result(self.commit("unknown"))
        self.assertTrue(any("arbitrary_plugin" in h
                            for h in result["dependency_audits"]["head"]["hazards"]))

    def test_reverse_dependency_absolute_alias_relative_local(self):
        for source in (
            "from oeal import zhang_confirmation as z\n",
            "def go():\n    from .zhang_confirmation import confirm\n",
            "import oeal.zhang_confirmation\n",
        ):
            with self.subTest(source=source):
                self.write("src/oeal/physical.py", source)
                self.base = self.commit("existing reverse edge")
                self.write(PROFILE, "answer = 2\n" if "answer = 3" in
                           (self.repo / PROFILE).read_text() else "answer = 3\n")
                result = self.result(self.commit("profile only"))
                self.assertEqual(result["shadow_decision"], "FULL")
                self.assertIn(["src/oeal/physical.py", PROFILE],
                              result["dependency_audits"]["head"]["nonisolated_edges"])

    def test_deletion_mode_and_parse_full(self):
        self.write(PROFILE, "def invalid(\n")
        self.assertEqual(self.result(self.commit("parse error"))["shadow_decision"], "FULL")
        (self.repo / PROFILE).chmod(0o755)
        self.assertEqual(self.result(self.commit("mode change"))["shadow_decision"], "FULL")
        (self.repo / PROFILE).unlink()
        self.assertEqual(self.result(self.commit("delete"))["shadow_decision"], "FULL")

    def test_nonancestor_full(self):
        self.write(PROFILE, "answer = 2\n")
        unrelated = self.commit("one branch")
        self.git("checkout", "--detach", self.base)
        self.write(PROFILE, "answer = 3\n")
        self.base = self.commit("other branch")
        self.assertIn("nonancestor or unresolved comparison",
                      self.result(unrelated)["reasons"])

    def test_transitive_package_initializer_full(self):
        self.write("src/oeal/helper.py", "from . import zhang_confirmation\n")
        self.write("src/oeal/__init__.py", "from . import helper\n")
        self.base = self.commit("package initializer reaches profile")
        self.write(PROFILE, "answer = 5\n")
        result = self.result(self.commit("isolated diff, nonisolated relationship"))
        self.assertEqual(result["shadow_decision"], "FULL")
        self.assertIn(["src/oeal/physical.py", PROFILE],
                      result["dependency_audits"]["head"]["nonisolated_edges"])


if __name__ == "__main__":
    unittest.main()
