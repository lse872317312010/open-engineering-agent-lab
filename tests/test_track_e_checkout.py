"""Track E checkout contract. No SciPy, network or non-shallow CI checkout needed."""
import contextlib
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.track_e.swarm import checkout as gate
from benchmarks.track_e.swarm import study


class Checkout(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@invalid",
             "-c", "commit.gpgSign=false", *args], cwd=self.root, text=True,
        ).strip()

    def write(self, name, text="fixture"):
        path = self.root/name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text, encoding="utf-8")
        return path

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.git("init", "-q")
        self.native = self.write("src/oeal/current_control.py")
        self.fixture = self.write("examples/foc_step.json")
        self.write("benchmarks/track_e/evidence.py")
        self.write("src/oeal/cli.py")
        self.early = self.commit()
        self.write("src/oeal/cli.py", "reviewed")
        self.write("src/oeal/paper_queue.py")
        self.late = self.commit()
        self.write(gate.SWARM+"checkout.py")
        self.host = self.write(gate.SWARM+"study.py")
        seal = gate.seal({gate.SWARM+"study.py": hashlib.sha256(b"fixture").hexdigest()})
        mock = patch.multiple(gate, PINS=(self.early, self.late), ADAPTER=seal)
        mock.start()
        self.addCleanup(mock.stop)

    def test_exact_pins_patch_and_merged_descendant(self):
        for pin in (self.early, self.late):
            self.git("checkout", "-q", "--detach", pin)
            self.assertEqual(gate.review(self.root)["reviewed_ancestor"], pin)
        merged = self.commit()
        self.write("unrelated.md")
        descendant = self.commit()
        with patch.dict(os.environ, GIT_DIR="/invalid", GIT_INDEX_FILE="/invalid"):
            live = gate.review(self.root)
        self.assertEqual((live["evidence_base"], live["reviewed_ancestor"], live["actual_head"]),
                         (self.early, self.late, descendant))
        self.assertEqual(gate.review(self.root, merged)["actual_head"], merged)

    def test_no_wildcards_or_older_fallback(self):
        for path in ("src/oeal/unseen.py", "src/oeal/paper_queue.py", "src/oeal/cli.py",
                     "benchmarks/track_e/evidence.py", "examples/foc_step.json"):
            with self.subTest(path=path):
                self.write(path, "unreviewed")
                self.commit()
                with self.assertRaisesRegex(ValueError, "revision"):
                    gate.review(self.root)
                self.git("checkout", "-q", "--detach", self.late)

    def test_d2_only_as_a_complete_pair(self):
        self.commit()
        old = gate.review(self.root)
        folder = self.write("out/reports/results.json", "{}").parents[1]
        gate.receipt(folder, old, False, self.root)
        cli, queue = "src/oeal/cli.py", "src/oeal/paper_queue.py"
        pair = {}
        for name in (cli, queue):
            data = self.write(name, "D2 "+name).read_bytes()
            pair[name] = self.git("hash-object", name), hashlib.sha256(data).hexdigest()
        with patch.object(gate, "D2", pair):
            self.commit()
            new = gate.review(self.root)
            self.assertEqual(new["reviewed_ancestor"], self.late)
            self.assertNotEqual(new["source_entries_sha256"], old["source_entries_sha256"])
            with self.assertRaisesRegex(ValueError, "receipt"):
                gate.receipt(folder, new, True, self.root)
            with patch.dict(pair, {cli: (pair[cli][0], "0"*64)}):
                with self.assertRaisesRegex(ValueError, "D2 source"):
                    gate.review(self.root)
            for name in (cli, queue):
                self.git("restore", "--source", self.late, "--staged", "--worktree", name)
                self.commit()
                with self.assertRaisesRegex(ValueError, "revision"):
                    gate.review(self.root)
                self.write(name, "D2 "+name)
            self.write("src/oeal/extra.py")
            self.commit()
            with self.assertRaisesRegex(ValueError, "revision"):
                gate.review(self.root)

    def test_no_rollback_to_an_older_review(self):
        self.git("restore", "--source", self.early, "--staged", "--worktree", "src/oeal")
        self.commit()
        with self.assertRaisesRegex(ValueError, "revision"):
            gate.review(self.root)

    def test_staged_and_hidden_worktree_divergence(self):
        self.fixture.write_bytes(b"staged")
        self.git("add", "examples/foc_step.json")
        self.fixture.write_bytes(b"fixture")
        with self.assertRaisesRegex(ValueError, "staged"):
            gate.review(self.root)
        self.git("restore", "--staged", "examples/foc_step.json")
        self.git("update-index", "--assume-unchanged", "src/oeal/current_control.py")
        self.native.write_bytes(b"hidden")
        with self.assertRaisesRegex(ValueError, "bytes"):
            gate.review(self.root)

    def test_untracked_shadow_and_adapter(self):
        for p in ("src/oeal/foreign.py", "src/benchmarks.py", "benchmarks/__init__.py",
                  gate.SWARM+"surprise.py"):
            file = self.write(p)
            with self.assertRaises(ValueError):
                gate.review(self.root)
            file.unlink()
        self.host.write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "adapter"):
            gate.review(self.root)

    def test_symlink_and_replace(self):
        self.fixture.unlink()
        self.fixture.symlink_to(self.native)
        with self.assertRaisesRegex(ValueError, "redirected"):
            gate.review(self.root)
        self.git("replace", self.late, self.early)
        with self.assertRaisesRegex(ValueError, "overridden"):
            gate.review(self.root)

    def test_producer_and_original_index(self):
        self.commit()
        receipt = gate.review(self.root)
        report = self.write("runs/reports/results.json", "{}")
        folder = report.parents[1]
        gate.receipt(folder, receipt, False, self.root)
        self.write("unrelated.md")
        self.commit()
        live = gate.review(self.root)
        checked = gate.receipt(folder, live, True, self.root)
        self.assertEqual(checked["actual_head"], receipt["actual_head"])
        for bad in ("HEAD", "0"*40, self.git("commit-tree", "HEAD^{tree}", "-m", "unrelated")):
            with self.assertRaises(ValueError):
                gate.review(self.root, bad)
        with self.assertRaisesRegex(ValueError, "receipt"):
            gate.receipt(folder, live | {"reviewed_ancestor": self.early}, True, self.root)
        report.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "receipt"):
            gate.receipt(folder, live, True, self.root)
        (folder/"checkout.json").unlink()
        with self.assertRaisesRegex(ValueError, "receipt"):
            gate.receipt(folder, live, True, self.root)
        with patch.object(gate, "ARCHIVES", {hashlib.sha256(b"changed").hexdigest()}):
            legacy = gate.receipt(folder, live, True, self.root)
            self.assertNotIn("actual_head", legacy)

    def test_cli_without_scipy(self):
        log = io.StringIO()
        with (
            patch.object(study, "preflight", return_value={"actual_head": self.late}),
            patch.object(study, "find_spec", return_value=None),
            patch.object(study, "call") as call,
            contextlib.redirect_stdout(log), contextlib.redirect_stderr(log),
        ):
            with patch.object(sys, "argv", ["study", "test", "--paper", "wang"]):
                study.main()
            self.assertEqual(call.call_count, 1)  # projection tests only
            for mode in ("generate", "verify"):
                args = ["study", mode, "--paper", "wang", "--root", str(self.root/"new")]
                with patch.object(sys, "argv", args), self.assertRaises(SystemExit):
                    study.main()
        self.assertIn("requires SciPy", log.getvalue())
        self.assertFalse((self.root/"new").exists())
