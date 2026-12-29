"""Stdlib CI entry. Synthetic Git histories work even in a depth-one checkout."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from experiments import track_f_checkout as gate


class TrackFCheckout(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=test@invalid",
             "-c", "commit.gpgSign=false", *args], cwd=self.root, text=True,
        ).strip()

    def write(self, name, body="fixture"):
        path = self.root/name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(body, encoding="utf-8")
        return path

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.git("init", "-q")
        self.native = self.write("src/oeal/ir.py")
        self.write("src/oeal/models/__init__.py")
        for name in gate.DISPATCH:
            self.write(name)
        self.write("LICENSE")
        self.write("reports/p6-dashboard.html")
        for name in gate.FIXTURES:
            self.write(name)
        self.early = self.commit("early")
        files = {name: gate._digest(self.write(name)) for name in gate.SOURCES}
        self.benchmark = self.root/"benchmarks/track_f_synthetic.py"
        self.late = self.commit("late")
        # Only the miniature repository has different pinned identities. No CLI overrides.
        for attr, value in (("PINS", (self.early, self.late)), ("SOURCES", files),
                            ("ROOT", self.root)):
            override = patch.object(gate, attr, value)
            override.start()
            self.addCleanup(override.stop)

    def test_both_exact_and_descendants(self):
        for base, benchmark in ((self.early, False), (self.late, True)):
            self.git("checkout", "-q", "--detach", base)
            self.assertEqual(gate.identify(self.root), (base, base))
            self.assertEqual(gate._native(self.root)["synthetic_benchmark"], benchmark)
            self.write("unrelated.md")
            head = self.commit("permitted")
            with patch.dict(os.environ, {"BASE": self.late, "HEAD": self.early,
                                         "GIT_DIR": "/unrelated", "GIT_INDEX_FILE": "/fake"}):
                receipt = gate._native(self.root)
            self.assertEqual(receipt["evidence_base"], base)
            self.assertEqual(receipt["actual_head"], head)
            self.assertEqual(receipt["actual_git_entries_sha256"],
                             receipt["evidence_git_entries_sha256"])
            self.assertEqual(receipt["synthetic_benchmark"], benchmark)
            self.assertEqual(gate.producer(receipt, base)["actual_head"], base)

    def test_producer_must_be_real_ancestor_with_same_native_tree(self):
        other = self.git("commit-tree", "HEAD^{tree}", "-m", "unrelated")
        self.write("src/oeal/paper_queue.py")
        self.commit("different source inventory")
        receipt = gate._native(self.root)
        for fake in ("0"*40, "HEAD", self.late[:7], other, self.early, self.late, 42):
            with self.subTest(fake=fake), self.assertRaisesRegex(ValueError, "producer"):
                gate.producer(receipt, fake)

    def test_committed_namespace_additions_and_dispatch_deltas(self):
        additions = {}
        for module in ("paper_metadata", "paper_queue", "hinkkanen_confirmation"):
            name = "src/oeal/"+module+".py"
            additions[name] = gate._digest(self.write(name))
        self.commit("new modules")
        receipt = gate._native(self.root)
        self.assertEqual(receipt["added_modules"], additions)
        self.assertNotEqual(receipt["actual_git_entries_sha256"],
                            receipt["evidence_git_entries_sha256"])
        self.assertEqual(receipt["changed_dispatch"], {})
        for name in gate.DISPATCH:
            self.write(name, "new dispatch")
        with self.assertRaisesRegex(ValueError, "bytes"):
            gate._native(self.root)
        self.commit("committed dispatch delta")
        receipt = gate._native(self.root)
        self.assertEqual(set(receipt["changed_dispatch"]), gate.DISPATCH)
        for name, delta in receipt["changed_dispatch"].items():
            self.assertEqual(delta["base_blob"], self.git("rev-parse", self.late+":"+name))
            self.assertEqual(delta["sha256"], gate._digest(self.root/name))

    def test_committed_package_shadow_is_rejected(self):
        self.write("src/oeal/models.py")
        self.commit("package collision")
        with self.assertRaisesRegex(ValueError, "package shadow"):
            gate._native(self.root)

    def test_unrelated_same_bytes_and_forged_history(self):
        other = self.git("commit-tree", "HEAD^{tree}", "-m", "no parents")
        self.git("checkout", "-q", "--detach", other)
        self.write("provenance.json", '{"base_commit":"'+self.late+'"}')
        with self.assertRaisesRegex(ValueError, "ancestor"):
            gate._native(self.root)
        self.git("replace", other, self.late)
        with self.assertRaisesRegex(ValueError, "history"):
            gate._native(self.root)

    def test_changed_in_commit_even_if_restored_in_worktree(self):
        self.native.write_text("changed")
        self.commit("native change")
        self.native.write_text("fixture")
        with self.assertRaisesRegex(ValueError, "revision"):
            gate._native(self.root)

    def test_staged_change_even_if_restored_in_worktree(self):
        self.benchmark.write_text("changed")
        self.git("add", "benchmarks")
        self.benchmark.write_text("fixture")
        with self.assertRaisesRegex(ValueError, "staged"):
            gate._native(self.root)

    def test_missing_or_dirty_fixture_even_when_git_ignores_it(self):
        fixture = gate.FIXTURES[0]
        self.git("update-index", "--assume-unchanged", fixture)
        self.write(fixture, "changed")
        with self.assertRaisesRegex(ValueError, "bytes"):
            gate._native(self.root)
        (self.root/fixture).unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            gate._native(self.root)

    def test_no_benchmark_downgrade_or_injected_module(self):
        self.benchmark.unlink()
        self.commit("delete")
        with self.assertRaisesRegex(ValueError, "revision"):
            gate._native(self.root)
        self.git("checkout", "-q", "--detach", self.early)
        self.write("benchmarks/track_f_synthetic.py")
        with self.assertRaisesRegex(ValueError, "shadow"):
            gate._native(self.root)

    def test_changed_benchmark_and_untracked_import_shadows(self):
        self.benchmark.write_text("changed")
        with self.assertRaisesRegex(ValueError, "bytes"):
            gate._native(self.root)
        self.benchmark.write_text("fixture")
        self.write(".gitignore", "*.py\n")
        for name in ("src/oeal/shadow.py", "oeal/__init__.py",
                     "src/benchmarks/__init__.py", "src/experiments/__init__.py",
                     "experiments/__init__.py", "src/oeal.py", "benchmarks.py",
                     "benchmarks/track_f_synthetic/__init__.py"):
            with self.subTest(name=name):
                path = self.write(name)
                with self.assertRaisesRegex(ValueError, "shadow"):
                    gate._native(self.root)
                path.unlink()
                if "/" in name and name != "src/oeal.py" and name != "src/oeal/shadow.py":
                    path.parent.rmdir()

    def test_same_byte_symlink(self):
        self.native.unlink()
        self.native.symlink_to(self.root/"LICENSE")
        with self.assertRaisesRegex(ValueError, "redirected"):
            gate._native(self.root)

    def test_edited_tracked_gate(self):
        verifier = self.write("experiments/track_f_checkout.py")
        self.commit("integrated gate")
        with patch.object(gate, "__file__", str(verifier)), patch.object(gate, "frozen_adapter"):
            self.assertEqual(gate.review()["gate_sha256"], gate._digest(verifier))
            verifier.write_text("altered pins")
            with self.assertRaisesRegex(ValueError, "modified Track F"):
                gate.review()


class TrackFRelease(unittest.TestCase):
    def test_actual_adapter_and_historical_seal(self):
        source = gate.ROOT/"experiments/track_f"
        self.assertEqual(len(gate.frozen_adapter(source)), 94)
        with patch.dict(gate.HISTORICAL, {"audit.py": "0"*64}):
            with self.assertRaisesRegex(ValueError, "unreviewed"):
                gate.frozen_adapter(source)

    def test_source_identity_even_without_commit_history(self):
        self.assertEqual(len(gate.ARCHIVES), 2)
        for pin in gate.PINS:
            self.assertIn(pin, gate.ARCHIVES)
        tracked = gate._tree(gate.ROOT, "HEAD")
        actual = {p: gate._digest(gate.ROOT/p) for p in gate.SOURCES
                  if (gate.ROOT/p).exists() or (gate.ROOT/p).is_symlink()}
        expected = gate.SOURCES if gate.SOURCES.keys() & tracked.keys() else {}
        self.assertEqual(actual, expected)
        # Clean historical acceptance belongs to the pinned historical runner;
        # current native source must never pass the old Track F source gate.
        with self.assertRaisesRegex(ValueError,
                                    "native revision|native or fixture bytes|no reviewed ancestor"):
            gate.review()
