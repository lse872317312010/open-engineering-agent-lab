"""Strict history and source identity tests for Sun's conditional native replay."""

import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import ab8_sun_native_conditional as sun


class SunNativeConditionalTests(unittest.TestCase):
    def test_bad_source_before_output(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake = root / "not-source.pdf"
            fake.write_bytes(b"not exact source")
            out = root / "new" / "output"
            with self.assertRaisesRegex(ValueError, "pinned file"):
                sun.run(fake, out)
            self.assertFalse(out.parent.exists())

    def test_fixed_history_not_self_resealed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            raw = b'{"sample_current_guard_A":15,"scientific_acceptance":"not_evaluated"}\n'
            expected = {"summary.json": hashlib.sha256(raw).hexdigest()}
            (root / "summary.json").write_bytes(raw)
            (root / "execution-provenance.json").write_text("{}")
            with (
                patch.object(sun, "SEALED_OUTPUTS", expected),
                patch.object(sun, "execution_provenance", return_value={}),
            ):
                sun.verify_output(root)
                (root / "summary.json").write_text('{"sample_current_guard_A":999}')
                with self.assertRaisesRegex(ValueError, "pinned file"):
                    sun.verify_output(root)

    @unittest.skipUnless(shutil.which("git"), "trusted local Git on PATH required")
    def test_git_binding_is_not_inherited(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            first, second, empty = root / "first", root / "second", root / "empty"
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            for case in (first, second):
                case.mkdir()
                subprocess.run(["git", "init", "-q", str(case)], env=env, check=True)
                (case / "fixture").write_text(case.name, encoding="utf-8")
                subprocess.run(["git", "-C", str(case), "add", "fixture"], env=env, check=True)
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(case),
                        "-c",
                        "user.name=OEAL-test",
                        "-c",
                        "user.email=test@example.invalid",
                        "commit",
                        "--quiet",
                        "-m",
                        case.name,
                    ],
                    env=env,
                    check=True,
                )
            expected, _ = sun.local_git_identity(first)
            other, _ = sun.local_git_identity(second)
            self.assertNotEqual(expected, "unknown")
            self.assertNotEqual(expected, other)
            with patch.dict(
                os.environ,
                {
                    "GIT_DIR": str(second / ".git"),
                    "GIT_WORK_TREE": str(first),
                    "GIT_OBJECT_DIRECTORY": str(second / ".git" / "objects"),
                    "GIT_COMMON_DIR": str(second / ".git"),
                    "GIT_CONFIG_COUNT": "1",
                    "GIT_CONFIG_KEY_0": "core.worktree",
                    "GIT_CONFIG_VALUE_0": str(first),
                },
            ):
                self.assertEqual(sun.local_git_identity(first), (expected, False))
                empty.mkdir()
                self.assertEqual(sun.local_git_identity(empty), ("unknown", "unknown"))
            # A physically external metadata binding is conservative unknown.
            (empty / ".git").write_text(f"gitdir: {second / '.git'}\n")
            self.assertEqual(sun.local_git_identity(empty), ("unknown", "unknown"))

    def test_git_string_is_not_commit_identity(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            (root / ".git" / "objects").mkdir(parents=True)
            for head in ("0" * 40, "1" * 40):

                def spoof(args, head=head, **kwargs):
                    if "--show-toplevel" in args:
                        value = str(root).encode()
                    elif "--absolute-git-dir" in args or "--git-common-dir" in args:
                        value = str(root / ".git").encode()
                    elif "--git-path" in args:
                        value = str(root / ".git" / args[-1]).encode()
                    elif "for-each-ref" in args:
                        value = b""
                    elif "rev-parse" in args:
                        value = head.encode()
                    elif "-t" in args:
                        value = b"commit"
                    else:
                        value = b"fake commit body"
                    return subprocess.CompletedProcess(args, 0, value, b"")

                with patch.object(sun.subprocess, "run", side_effect=spoof):
                    self.assertEqual(sun.local_git_identity(root), ("unknown", "unknown"))

    @unittest.skipUnless(os.environ.get("OEAL_SUN_PDF"), "exact local Sun PDF supplied")
    def test_actual_and_resealed_negative_cases(self):
        source = Path(os.environ["OEAL_SUN_PDF"]).resolve()
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "output"
            existing = os.environ.get("OEAL_SUN_NATIVE_EVIDENCE")
            if existing:
                # Test an already generated same-checkout evidence copy, not the original.
                shutil.copytree(Path(existing), out)
            else:
                sun.run(source, out)
            before = {f.name: (sun.sha(f), f.stat().st_mtime_ns) for f in out.iterdir()}
            self.assertEqual({n: before[n][0] for n in sun.SEALED_OUTPUTS}, sun.SEALED_OUTPUTS)
            sun.run(source, out, verify_only=True)
            after = {f.name: (sun.sha(f), f.stat().st_mtime_ns) for f in out.iterdir()}
            self.assertEqual(before, after)
            with self.assertRaisesRegex(ValueError, "fresh"):
                sun.run(source, out)
            with (out / "400-ab_positive.csv").open(newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            errors = [math.hypot(float(r["id"]), float(r["iq"]) - float(r["qref"])) for r in rows]
            self.assertAlmostEqual(
                math.sqrt(sum(x * x for x in errors[40:]) / 120), 10.927811614582806
            )
            self.assertAlmostEqual(
                math.sqrt(sum(x * x for x in errors[140:]) / 20), 10.198134814765552
            )
            summary_file = out / "summary.json"
            sidecar = out / "execution-provenance.json"
            original, original_sidecar = summary_file.read_bytes(), sidecar.read_bytes()
            for field in ("successful_cases", "sample_current_guard_A", "scientific_acceptance"):
                result = json.loads(original)
                if field == "successful_cases":
                    for row in result["results"]:
                        row["stop"] = None
                        row["periods"] = 160
                else:
                    result[field] = 999 if field == "sample_current_guard_A" else "passed"
                summary_file.write_text(json.dumps(result))
                forged = json.loads(original_sidecar)
                forged["historical_output_sha256"]["summary.json"] = sun.sha(summary_file)
                sidecar.write_text(json.dumps(forged))
                with self.assertRaisesRegex(ValueError, "pinned file"):
                    sun.run(source, out, verify_only=True)
                summary_file.write_bytes(original)
                sidecar.write_bytes(original_sidecar)
            forged = json.loads(original_sidecar)
            forged["actual_checked_git_head"] = "0" * 40
            sidecar.write_text(json.dumps(forged))
            with self.assertRaisesRegex(ValueError, "provenance mismatch"):
                sun.run(source, out, verify_only=True)
            sidecar.write_bytes(original_sidecar)
            sun.run(source, out, verify_only=True)
            with patch.object(sun, "compile_model", lambda *args: None):
                with self.assertRaisesRegex(ValueError, "actual import path mismatch"):
                    sun.run(source, Path(td) / "wrong-import")
            self.assertFalse((Path(td) / "wrong-import").exists())
            optimized = subprocess.run(
                [
                    sys.executable,
                    "-O",
                    "-m",
                    "benchmarks.ab8_sun_native_conditional",
                    "--source-pdf",
                    str(source),
                    "--output-dir",
                    str(Path(td) / "optimized"),
                ],
                cwd=sun.REPO,
                env={**os.environ, "PYTHONPATH": "src:."},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(optimized.returncode, 0)
            self.assertIn("assertions enabled", optimized.stderr)
            self.assertFalse((Path(td) / "optimized").exists())


if __name__ == "__main__":
    unittest.main()
