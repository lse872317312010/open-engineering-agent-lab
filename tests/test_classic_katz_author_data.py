"""Offline admission tests; no author assets or optional scientific packages needed."""

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import classic_katz_author_data as katz


def digest(data):
    return hashlib.sha256(data).hexdigest()


class KatzAuthorAdmission(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pdf = self.root / "fixture.pdf"
        self.pdf.write_bytes(b"synthetic fixture identity, not a paper")
        self.author = self.root / "author"
        self.author.mkdir()
        pins = {}
        for name in katz.SOURCE_PINS:
            data = ("fixture " + name).encode()
            (self.author / name).write_bytes(data)
            pins[name] = digest(data)
        self.git("init", "-q")
        self.git("add", ".")
        self.git(
            "-c", "user.name=Fixture", "-c", "user.email=fixture@invalid", "commit", "-qm", "source"
        )
        self.head = self.git("rev-parse", "HEAD")
        self.tree = self.git("rev-parse", "HEAD^{tree}")
        self.output = self.root / "output"
        self.derived = {name: ("fake output " + name).encode() for name in katz.OUTPUT_PINS}
        self.derived["NOTE.md"] = katz.NOTE.read_bytes()
        mock = patch.multiple(
            katz,
            SOURCE_PDF_SHA256=digest(self.pdf.read_bytes()),
            AUTHOR_COMMIT=self.head,
            AUTHOR_TREE=self.tree,
            SOURCE_PINS=pins,
            OUTPUT_PINS={n: digest(d) for n, d in self.derived.items()},
        )
        mock.start()
        self.addCleanup(mock.stop)

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.author), *args], text=True).strip()

    def mock_replay(self, source, author, target):
        self.assertEqual(source, self.pdf)
        self.assertEqual(author, self.author)
        for name, data in self.derived.items():
            (target / name).write_bytes(data)

    def create(self):
        with patch.object(katz, "replay", side_effect=self.mock_replay):
            result = katz.run(self.pdf, self.author, self.output)
        self.assertEqual(result["scientific_acceptance"], "open")

    def test_fresh_result_and_verify_only(self):
        self.create()
        with patch.object(katz, "replay", side_effect=AssertionError("must not replay")):
            self.assertEqual(
                katz.run(self.pdf, self.author, self.output, verify_only=True), katz.receipt()
            )
            with self.assertRaisesRegex(ValueError, "must be new"):
                katz.run(self.pdf, self.author, self.output)

    def test_pdf_four_files_and_commit_fail_before_replay(self):
        with patch.object(katz, "replay", side_effect=AssertionError("must not replay")):
            raw = self.pdf.read_bytes()
            self.pdf.write_bytes(raw + b"modified")
            with self.assertRaisesRegex(ValueError, "pinned file"):
                katz.run(self.pdf, self.author, self.output)
            self.pdf.write_bytes(raw)
            for name in katz.SOURCE_PINS:
                path = self.author / name
                raw = path.read_bytes()
                path.write_bytes(raw + b"modified")
                with self.assertRaisesRegex(ValueError, "pinned file"):
                    katz.run(self.pdf, self.author, self.output)
                path.write_bytes(raw)
            self.git(
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@invalid",
                "commit",
                "--allow-empty",
                "-qm",
                "different commit",
            )
            with self.assertRaisesRegex(ValueError, "commit mismatch"):
                katz.run(self.pdf, self.author, self.output)
        self.assertFalse(self.output.exists())

    def test_head_ref_without_object_and_replacement_rejected(self):
        fake = self.root / "fake-author"
        fake.mkdir()
        subprocess.run(["git", "-C", str(fake), "init", "-q"], check=True)
        for name in katz.SOURCE_PINS:
            (fake / name).write_bytes((self.author / name).read_bytes())
        (fake / ".git/HEAD").write_text(self.head + "\n")
        self.assertEqual(
            subprocess.check_output(
                ["git", "-C", str(fake), "rev-parse", "HEAD"], text=True
            ).strip(),
            self.head,
        )
        with self.assertRaisesRegex(ValueError, "missing or invalid author commit"):
            katz.run(self.pdf, fake, self.output)
        self.assertFalse(self.output.exists())
        # Preserve exactly the four pinned files while changing the commit/tree.
        (self.author / "unrelated").write_bytes(b"tree mutation")
        self.git("add", "unrelated")
        self.git(
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@invalid",
            "commit",
            "-qm",
            "changed tree",
        )
        changed = self.git("rev-parse", "HEAD")
        with patch.object(katz, "AUTHOR_COMMIT", changed):
            with self.assertRaisesRegex(ValueError, "tree identity mismatch"):
                katz.run(self.pdf, self.author, self.output)
        self.git("checkout", "-q", "--detach", self.head)
        self.git("replace", self.head, changed)
        with self.assertRaisesRegex(ValueError, "replacement objects forbidden"):
            katz.run(self.pdf, self.author, self.output)
        self.git("replace", "-d", self.head)
        self.create()

    def test_same_pinned_working_files_wrong_committed_blob_rejected(self):
        path = self.author / next(iter(katz.SOURCE_PINS))
        source = path.read_bytes()
        path.write_bytes(b"wrong committed bytes")
        self.git("add", path.name)
        self.git(
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@invalid",
            "commit",
            "-qm",
            "wrong blob",
        )
        path.write_bytes(source)
        with patch.multiple(
            katz,
            AUTHOR_COMMIT=self.git("rev-parse", "HEAD"),
            AUTHOR_TREE=self.git("rev-parse", "HEAD^{tree}"),
        ):
            with self.assertRaisesRegex(ValueError, "committed blob bytes mismatch"):
                katz.run(self.pdf, self.author, self.output)
        self.assertFalse(self.output.exists())

    def test_output_rehash_scope_extra_and_symlink_fail(self):
        self.create()
        receipt = self.output / katz.RECEIPT
        original = receipt.read_bytes()
        result = self.output / "result.json"
        result.write_bytes(b"forged")
        forged = json.loads(original)
        forged["output_sha256"]["result.json"] = digest(b"forged")
        receipt.write_text(json.dumps(forged))
        with self.assertRaisesRegex(ValueError, "pinned file"):
            katz.run(self.pdf, self.author, self.output, verify_only=True)
        result.write_bytes(self.derived["result.json"])
        forged = json.loads(original)
        forged["scientific_acceptance"] = "passed"
        receipt.write_text(json.dumps(forged))
        with self.assertRaisesRegex(ValueError, "scientific scope"):
            katz.run(self.pdf, self.author, self.output, verify_only=True)
        receipt.write_bytes(original)
        extra = self.output / "raw.csv"
        extra.write_bytes(b"unapproved")
        with self.assertRaisesRegex(ValueError, "inventory"):
            katz.run(self.pdf, self.author, self.output, verify_only=True)
        extra.unlink()
        result.unlink()
        target = self.root / "outside"
        target.write_bytes(self.derived["result.json"])
        try:
            result.symlink_to(target)
        except OSError:
            self.skipTest("symlink creation unavailable")
        with self.assertRaisesRegex(ValueError, "linked"):
            katz.run(self.pdf, self.author, self.output, verify_only=True)

    def test_failed_replay_is_not_admitted(self):
        def fail(source, author, target):
            self.mock_replay(source, author, target)
            (target / "result.json").write_bytes(b"bad replay")

        with patch.object(katz, "replay", side_effect=fail):
            with self.assertRaisesRegex(ValueError, "pinned file"):
                katz.run(self.pdf, self.author, self.output)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
