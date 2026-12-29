"""Identity-sidecar checks only; no paper PDF or new native simulation needed."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from benchmarks import ab8_wrobel_intersample as w


class WrobelProvenanceTests(unittest.TestCase):
    def test_no_git_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(
                w.git_identity(Path(d).resolve(), {}),
                {"actual_git_head": "unknown", "tracked_inputs_match_head": None},
            )

    @unittest.skipUnless(shutil.which("git"), "Git required for local identity test")
    def test_checked_head_and_dirty_input_and_forged_environment(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.PIPE)

            git("init")
            git("config", "user.email", "test@example.invalid")
            git("config", "user.name", "Local provenance test")
            git("config", "commit.gpgsign", "false")
            p = root / "module.py"
            p.write_text("pass\n", encoding="utf-8")
            git("add", "module.py")
            git("commit", "-m", "local fixture")
            head = git("rev-parse", "HEAD").decode().strip()
            with patch.dict(os.environ, {"GIT_DIR": str(root / "wrong")}, clear=False):
                self.assertEqual(
                    w.git_identity(root, {"module.py": w.digest(p)}),
                    {"actual_git_head": head, "tracked_inputs_match_head": True},
                )
            p.write_text("changed = True\n", encoding="utf-8")
            self.assertEqual(
                w.git_identity(root, {"module.py": w.digest(p)}),
                {"actual_git_head": head, "tracked_inputs_match_head": False},
            )
            (root / ".git/info/grafts").write_text("", encoding="utf-8")
            self.assertEqual(
                w.git_identity(root, {"module.py": w.digest(p)})["actual_git_head"], "unknown"
            )

    def test_unavailable_git_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / ".git").mkdir()
            with patch.object(w.subprocess, "run", side_effect=OSError("git unavailable")):
                self.assertEqual(
                    w.git_identity(root, {}),
                    {"actual_git_head": "unknown", "tracked_inputs_match_head": None},
                )

    def test_fake_native_import_path(self):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d) / "source.pdf"
            source.write_bytes(b"Test-only identity fixture")
            fake = SimpleNamespace(__file__=str(Path(d) / "untrusted_model.py"))
            with (
                patch.object(w, "SOURCE_SHA", w.digest(source)),
                patch.object(w.importlib, "import_module", return_value=fake),
                self.assertRaisesRegex(ValueError, "native import is not pinned checkout"),
            ):
                w.verify_inputs(source)

    def test_fake_provenance_and_wrong_source_and_historical_summary(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = root / "source.pdf"
            source.write_bytes(b"Local provenance unit test; not a source PDF.")
            out = root / "output"
            out.mkdir()
            traces = {}
            for name in w.EVIDENCE_FILES:
                if name.endswith(".csv"):
                    (out / name).write_bytes(b"synthetic unit-test data\n")
                    traces[name] = w.digest(out / name)
            summary = out / "summary.json"
            summary.write_text(
                json.dumps(
                    {
                        "base": w.HISTORICAL_REFERENCE_BASE,
                        "source_sha256": w.digest(source),
                        "trace_sha256": traces,
                        "groups": {
                            "0.0005": {
                                "one_interval_false_safe": 36,
                                "max_false_safe_overshoot": 0.0002,
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            original_sha = w.digest(summary)
            unknown = {"actual_git_head": "unknown", "tracked_inputs_match_head": None}
            expected = {name: w.digest(out / name) for name in w.EVIDENCE_FILES}
            with (
                patch.object(w, "SOURCE_SHA", w.digest(source)),
                patch.object(w, "git_identity", return_value=unknown),
                patch.object(w, "LEGACY_OUTPUT_SHA256", expected),
            ):
                rec = w.output_binding(out, w.execution_identity(source))
                sidecar = out / w.PROVENANCE_FILE

                def write(rec):
                    sidecar.write_text(json.dumps(rec), encoding="utf-8")

                write(rec)
                self.assertEqual(w.verify_output(source, out), rec)
                self.assertEqual(w.digest(summary), original_sha)
                for key, value in [
                    ("actual_git_head", "a" * 40),
                    ("historical_reference_base", "a" * 40),
                    ("source_pdf_sha256", "a" * 64),
                    ("generator_sha256", "a" * 64),
                    ("summary_sha256", "a" * 64),
                    ("legacy_archive_sha256", "a" * 64),
                    ("tracked_inputs_match_head", True),
                    ("scope", "forged producer claim"),
                ]:
                    with self.subTest(key=key):
                        write({**rec, key: value})
                        with self.assertRaisesRegex(ValueError, "execution provenance mismatch"):
                            w.verify_output(source, out)
                write(rec)
                source.write_bytes(b"forged source")
                with self.assertRaisesRegex(ValueError, "Exact Wrobel source PDF"):
                    w.verify_output(source, out)
                source.write_bytes(b"Local provenance unit test; not a source PDF.")
                (out / "trace.csv").write_bytes(b"forged trace")
                with self.assertRaisesRegex(
                    ValueError, "independent historical output SHA-256 mismatch"
                ):
                    w.verify_output(source, out)
                (out / "trace.csv").write_bytes(b"synthetic unit-test data\n")
                changed = json.loads(summary.read_text(encoding="utf-8"))
                changed["base"] = "a" * 40
                summary.write_text(json.dumps(changed), encoding="utf-8")
                # Even a recomputed receipt digest cannot redefine legacy base.
                write({**rec, "summary_sha256": hashlib.sha256(summary.read_bytes()).hexdigest()})
                with self.assertRaisesRegex(
                    ValueError, "independent historical output SHA-256 mismatch"
                ):
                    w.verify_output(source, out)
                # Coordinated re-sealing: forged witness, changed result counters,
                # internally consistent trace SHA and all changed sidecar output SHA.
                # The summary stays syntactically valid and its legacy base is retained.
                changed["base"] = w.HISTORICAL_REFERENCE_BASE
                witness = out / "witnesses.csv"
                witness.write_bytes(b"continuous_margin=123456\n")
                changed["trace_sha256"]["witnesses.csv"] = w.digest(witness)
                changed["groups"]["0.0005"] = {
                    "one_interval_false_safe": 0,
                    "max_false_safe_overshoot": 0,
                }
                summary.write_text(json.dumps(changed), encoding="utf-8")
                resealed = {name: w.digest(out / name) for name in w.EVIDENCE_FILES}
                write(
                    {**rec, "output_sha256": resealed, "summary_sha256": resealed["summary.json"]}
                )
                with self.assertRaisesRegex(
                    ValueError, "independent historical output SHA-256 mismatch"
                ):
                    w.verify_output(source, out)
                # The run's post-output binding checks the same independent pins.
                with self.assertRaisesRegex(
                    ValueError, "independent historical output SHA-256 mismatch"
                ):
                    w.output_binding(out, w.execution_identity(source))


if __name__ == "__main__":
    unittest.main()
