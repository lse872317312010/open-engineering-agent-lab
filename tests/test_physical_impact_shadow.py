"""Diagnostic-only regression fixtures; no hosted Actions or physics runtime."""

import hashlib
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.physical_impact_shadow import classify, inspect, load_review, path_model

KIC = "benchmarks/frontier_kic_thermal_epigraph.py"
ZHANG = "benchmarks/zhang_svd_decoupling.py"
HAS_YAML = importlib.util.find_spec("yaml") is not None


def change(path, status="A", old="000000", new="100644"):
    return {"path": path, "status": status, "old_mode": old, "new_mode": new}


def decision(rows, **updates):
    args = {"event": "push", "branch": "main", "exact_range": True, "pin_mismatches": []}
    args.update(updates)
    return classify(load_review(), rows, **args)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ImpactShadowTests(unittest.TestCase):
    def test_manifest_identity_and_environment_distinction(self):
        review = load_review()
        self.assertEqual(len(review["workflows"]), 6)
        self.assertEqual(len(review["closure_pins"]), 54)
        self.assertEqual(len(review["resource_pins"]), 160)
        groups = {n: w["environment_group"] for n, w in review["workflows"].items()}
        self.assertEqual(
            {n for n, group in groups.items() if group == "refined"},
            {"coupling-evidence", "energy-evidence", "refined-models"},
        )
        self.assertEqual(set(groups.values()), {"refined", "design", "p6", "thermal"})
        self.assertIsNone(review["resource_pins"]["tests/conftest.py"])

    @unittest.skipUnless(HAS_YAML, "optional PyYAML for existing path matcher")
    def test_reviewed_kic_zhang_and_manual(self):
        review = load_review()
        rows = path_model(review, [KIC, ZHANG], "push", "main")
        self.assertEqual(sum(v["current_path_model_trigger"] for v in rows.values()), 6)
        self.assertEqual(rows["thermal-endurance"]["matched"], [KIC])
        for name, item in rows.items():
            if name != "thermal-endurance":
                self.assertEqual(item["matched"], [KIC, ZHANG])
        for path in [KIC, ZHANG]:
            result = decision([change(path)])
            self.assertEqual(result["proposed_shadow"], "REVIEWED_PAPER_ONLY")
            self.assertFalse(result["skip_authorized"])
            self.assertEqual(result["general_dependency_rich_test_parity"], "NOT_ESTABLISHED")
        self.assertEqual(decision([change(KIC)], event="workflow_dispatch")[
            "proposed_shadow"
        ], "FULL")

    def test_mixed_unknown_or_physical_resources_fail_closed(self):
        for path in [
            "src/oeal/foc.py", "src/oeal/data/paper-experiments.json",
            "research/licenses/FMPy-v0.3.26.txt", "examples/p6-open-models.json",
            "benchmarks/p6-requirements.txt", "tests/conftest.py",
            ".github/workflows/p6-evidence.yml", "docs/unknown.md",
        ]:
            with self.subTest(path=path):
                self.assertEqual(decision([change(KIC), change(path)])[
                    "proposed_shadow"
                ], "FULL")
        for rows in [
            [], [change(KIC), change(KIC)], [change(KIC, "D", "100644", "000000")],
            [change(KIC, "A", "000000", "120000")],
            [change(KIC, "M", "100755", "100644")],
        ]:
            self.assertEqual(decision(rows)["proposed_shadow"], "FULL")
        self.assertEqual(decision([change(KIC)], exact_range=False)["proposed_shadow"], "FULL")
        self.assertEqual(decision([change(KIC)], pin_mismatches=[KIC])[
            "proposed_shadow"
        ], "FULL")

    def test_matcher_unavailable_is_full(self):
        with patch("tools.physical_impact_shadow.path_model", side_effect=ImportError):
            out = decision([change(KIC)])
        self.assertEqual(out["proposed_shadow"], "FULL")
        self.assertIsNone(out["workflow_path_model"])

    @unittest.skipUnless(HAS_YAML, "optional PyYAML for existing path matcher")
    def test_exact_git_range_dynamic_and_resource_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)

            def git(*args):
                return subprocess.check_output(["git", "-C", str(repo), *args]).decode().strip()

            def put(path, data):
                p = repo / path
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)

            def commit(message):
                git("add", ".")
                git("commit", "-qm", message)
                return git("rev-parse", "HEAD")

            git("init", "-q")
            git("config", "user.name", "Fixture")
            git("config", "user.email", "fixture@example.invalid")
            core = "src/oeal/foc.py"
            resource = "research/licenses/FMPy-v0.3.26.txt"
            fixture = b"pass\n"
            put(core, fixture)
            put(resource, fixture)
            base = commit("base")
            reviewed = b"import json\n"
            put(KIC, reviewed)
            head = commit("paper")
            manifest = load_review()
            manifest.update({
                "review_base": base, "closure_pins": {core: sha(fixture)},
                "resource_pins": {resource: sha(fixture), "tests/conftest.py": None},
                "reviewed_paper_pins": {KIC: sha(reviewed)},
            })
            with patch("tools.physical_impact_shadow.load_review", return_value=manifest):
                out = inspect(repo, base, head, "push", "main")
                self.assertEqual(out["proposed_shadow"], "REVIEWED_PAPER_ONLY")
                self.assertEqual(out["pin_mismatches"], [])
                tree = git("rev-parse", "HEAD^{tree}")
                self.assertEqual(inspect(repo, base, tree, "push", "main")[
                    "proposed_shadow"
                ], "FULL")
                put(KIC, b"import importlib\nimportlib.import_module('oeal.foc')\n")
                dynamic = commit("dynamic")
                out = inspect(repo, base, dynamic, "push", "main")
                self.assertEqual(out["proposed_shadow"], "FULL")
                self.assertIn(KIC, out["pin_mismatches"])
                put(KIC, reviewed)
                put(resource, b"changed")
                mixed = commit("resource")
                out = inspect(repo, base, mixed, "push", "main")
                self.assertEqual(out["proposed_shadow"], "FULL")
                self.assertIn(resource, out["pin_mismatches"])
                self.assertEqual(inspect(repo, mixed, base, "push", "main")[
                    "proposed_shadow"
                ], "FULL")
