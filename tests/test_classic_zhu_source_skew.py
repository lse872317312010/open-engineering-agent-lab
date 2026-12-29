"""Synthetic integrity regressions; actual private-source replay is separate."""

import hashlib
import io
import json
import os
import py_compile
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from benchmarks import classic_zhu_source_skew as zhu


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ZhuIntegrity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.pdf"
        self.source.write_bytes(b"test source")
        self.archive = self.root / "archive.zip"
        self.runner = b"not executed by these tests"
        self.result = self.root / "evidence"
        self.result.mkdir()
        self.outputs = {"summary.json": b"summary", "unreadable.csv": b"missing"}
        for name, data in self.outputs.items():
            (self.result / name).write_bytes(data)
        self.pins = {"native.py": sha(b"native")}
        (self.root / "native.py").write_bytes(b"native")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr("run.py", self.runner)
            for name, data in self.outputs.items():
                archive.writestr(f"evidence/{name}", data)
        self.archive.write_bytes(buf.getvalue())
        self.mock = patch.multiple(
            zhu,
            SOURCE_SHA=sha(self.source.read_bytes()),
            ANCHOR_ARCHIVE_SHA=sha(buf.getvalue()),
            RUNNER_SHA=sha(self.runner),
            OUTPUT_SHA={name: sha(data) for name, data in self.outputs.items()},
            PINS=self.pins,
        )
        self.mock.start()
        self.addCleanup(self.mock.stop)

    def verify(self):
        return zhu.replay(self.source, self.archive, self.result, verify_only=True, root=self.root)

    def test_verify_read_only(self):
        before = {p.name: p.stat().st_mtime_ns for p in self.result.iterdir()}
        with patch.object(zhu.subprocess, "run") as run:
            self.verify()
        run.assert_not_called()
        self.assertEqual(before, {p.name: p.stat().st_mtime_ns for p in self.result.iterdir()})

    def test_wrong_source_and_archive(self):
        for path in (self.source, self.archive):
            original = path.read_bytes()
            path.write_bytes(original + b"changed")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                self.verify()
            path.write_bytes(original)

    def test_native_pin_mismatch(self):
        (self.root / "native.py").write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "native pin"):
            self.verify()

    def test_resealed_summary_rejected(self):
        # Even a coordinated change to summary and evidence cannot change the
        # independent frozen output identities in the module.
        (self.result / "summary.json").write_bytes(b"new sealed summary")
        (self.result / "unreadable.csv").write_bytes(b"new missing claims")
        with self.assertRaisesRegex(ValueError, "Historical output"):
            self.verify()

    def test_missing_extra_and_symlink(self):
        extra = self.result / "extra"
        extra.write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "output set"):
            self.verify()
        extra.unlink()
        p = self.result / "summary.json"
        p.unlink()
        with self.assertRaisesRegex(ValueError, "output set"):
            self.verify()
        p.symlink_to(self.source)
        with self.assertRaisesRegex(ValueError, "regular local file"):
            self.verify()

    def test_existing_output_not_overwritten(self):
        with patch.object(zhu.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "new directory"):
                zhu.replay(self.source, self.archive, self.result, root=self.root)
        run.assert_not_called()

    def test_normalize_only_generated_key_order(self):
        trace_names = ("summary-trace.csv", "other-trace.csv")
        hashes = {name: sha(name.encode()) for name in trace_names}
        for name in trace_names:
            (self.result / name).write_bytes(name.encode())
        original = {"number": 1, "trace_hashes": hashes}
        expected = (json.dumps(original, indent=2) + "\n").encode()
        reversed_hashes = dict(reversed(list(hashes.items())))
        p = self.result / "summary.json"
        with patch.multiple(
            zhu,
            TRACE_HASH_ORDER=trace_names,
            OUTPUT_SHA={**hashes, "summary.json": sha(expected)},
        ):
            p.write_text(json.dumps({"number": 1, "trace_hashes": reversed_hashes}, indent=2))
            zhu.normalize_generated_summary(self.result)
            self.assertEqual(p.read_bytes(), expected)

            p.write_text(json.dumps({"number": 0, "trace_hashes": reversed_hashes}, indent=2))
            with self.assertRaisesRegex(ValueError, "immutable historical"):
                zhu.normalize_generated_summary(self.result)

            p.write_text(json.dumps({"number": 1, "trace_hashes": {"fake": "digest"}}, indent=2))
            with self.assertRaisesRegex(ValueError, "trace identities"):
                zhu.normalize_generated_summary(self.result)

    def test_fresh_pycache_defeats_timestamp_valid_checkout_cache(self):
        # A timestamp-valid old .pyc can execute despite current source hash
        # and an isolated (-I) interpreter. Construct one without touching
        # real checkout modules or the original research archive.
        package = self.root / "src" / "oeal"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text("")
        (package / "paper_source.py").write_text("")
        module = package / "algorithm_model.py"
        module.write_text("MARKER = 'stale'\n")
        timestamp = module.stat()
        py_compile.compile(
            str(module), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP
        )
        module.write_text("MARKER = 'clean'\n")
        os.utime(module, ns=(timestamp.st_atime_ns, timestamp.st_mtime_ns))
        stage = self.root / "child-stage"
        stage.mkdir()
        runner = stage / "run.py"
        runner.write_text("from oeal.algorithm_model import MARKER\nprint(MARKER)\n")
        command = zhu.runner_command(stage, runner, self.source, self.root, self.result)
        # Baseline demonstrates the exact failure mode: -I and -B alone still
        # consume stale cache. Fresh prefix in production command prevents it.
        baseline = command[:3] + command[5:]
        stale = subprocess.run(baseline, check=True, capture_output=True, text=True)
        clean = subprocess.run(command, check=True, capture_output=True, text=True)
        self.assertEqual(stale.stdout.strip(), "stale")
        self.assertEqual(clean.stdout.strip(), "clean")
        self.assertFalse((stage / "fresh-pycache").exists())

    def test_failed_staged_run_does_not_publish(self):
        destination = self.root / "new-output"
        with patch.object(zhu.subprocess, "run", side_effect=OSError("simulated failure")):
            with self.assertRaisesRegex(OSError, "simulated failure"):
                zhu.replay(self.source, self.archive, destination, root=self.root)
        self.assertFalse(destination.exists())
        self.assertFalse(list(self.root.glob(".oeal-zhu-*")))
