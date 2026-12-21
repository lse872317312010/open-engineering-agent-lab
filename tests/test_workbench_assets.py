"""Small, network-free regression tests for the workbench Actions pipeline."""

import hashlib
import importlib.util
import io
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "tools/workbench"


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    with patch.object(sys, "path", [str(path.parent), *sys.path]):
        spec.loader.exec_module(module)
    return module


actions = load(LAB / "action_assets.py")
snapshot = load(LAB / "site_snapshot.py")
site = load(LAB / "site/build.py")


def zip_bytes(assets):
    stream = io.BytesIO()
    with ZipFile(stream, "w") as z:
        for name, contents in assets.items():
            z.writestr(name, contents)
    return stream.getvalue()


def descriptor(data, asset=1):
    return {"digest": "sha256:" + hashlib.sha256(data).hexdigest(), "id": asset}


class AssetRecovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cache = self.root / "cache"
        self.payload = b"registered archive contents"
        self.archive = zip_bytes({"experiment.zip": self.payload, "../other": b"unrelated"})
        self.meta = {
            "api": "actions/artifacts/17/zip",
            "sha256": hashlib.sha256(self.payload).hexdigest(),
        }
        self.index = json.dumps({"experiment": self.meta}).encode()
        release = {
            "manifest": descriptor(self.index, 1),
            "archive": descriptor(self.archive, 2),
            "url": "release",
        }
        (self.root / "input_release.json").write_text(json.dumps(release))
        (self.root / "sources.json").write_bytes(self.index)
        for p in [
            patch.object(actions, "HERE", self.root),
            patch.object(actions, "CACHE", self.cache),
            patch.dict(actions.restore.__globals__, CACHE=self.cache),
            patch.dict(os.environ, GITHUB_OUTPUT=str(self.root / "output"), VERIFY_RELEASE="false"),
        ]:
            p.start()
            self.addCleanup(p.stop)

    def download(self, args, *, stdout, check):
        self.assertTrue(check)
        self.assertEqual(args[:2], ["gh", "api"])
        self.assertIn("Accept: application/octet-stream", args)
        files = {"1": self.index, "2": self.archive}
        stdout.write(files[args[2].split("/")[-1]])

    def test_expired_artifact_restores_mirror_only_and_renews(self):
        with (
            patch.object(actions, "api", return_value={"artifacts": [{"id": 12, "expired": True}]}),
            patch.object(actions.subprocess, "run", side_effect=self.download) as request,
        ):
            actions.inputs()
        self.assertEqual(request.call_count, 2)
        self.assertEqual((self.cache / "experiment.zip").read_bytes(), self.payload)
        self.assertFalse((self.root / "other").exists())
        self.assertIn("renew=true", (self.root / "output").read_text())

    def test_release_does_not_override_new_evidence(self):
        changed = dict(self.meta, sha256="a" * 64)
        with patch.object(actions.subprocess, "run", side_effect=self.download) as request:
            self.assertEqual(actions.from_release({"experiment": changed}), 0)
        self.assertEqual(request.call_count, 1)
        self.assertFalse(self.cache.exists())

    def test_corrupt_release_stops_before_extraction(self):
        self.archive += b"tampering"
        with patch.object(actions.subprocess, "run", side_effect=self.download):
            with self.assertRaisesRegex(ValueError, "Digest mismatch"):
                actions.from_release({"experiment": self.meta})
        self.assertFalse(self.cache.exists())

    def test_actions_restore_rechecks_inner_hash(self):
        item = dict(descriptor(self.archive), expires_at="2099-12-01T00:00:00Z")
        (self.root / "sources.json").write_text(
            json.dumps({"experiment": dict(self.meta, sha256="0" * 64)})
        )
        with (
            patch.object(actions, "previous", return_value=item),
            patch.object(
                actions.subprocess,
                "run",
                side_effect=lambda cmd, stdout, check: stdout.write(self.archive),
            ),
            self.assertRaisesRegex(ValueError, "Digest mismatch"),
        ):
            actions.inputs()

    def test_reject_artifacts_from_different_workflows_and_forks(self):
        ref = {"head_branch": "main", "id": 1, "head_sha": "abc"}
        item = {"workflow_run": ref, "expired": False, "name": "bundle", "id": 2}
        run = {
            "path": actions.WORKFLOW,
            "head_sha": "abc",
            "event": "push",
            "head_repository": {"full_name": actions.REPO},
            "html_url": "source",
        }
        for changes in [
            {"path": "another.yml"},
            {"event": "pull_request"},
            {"head_repository": {"full_name": "other/fork"}},
            {"head_sha": "different"},
        ]:
            with patch.object(actions, "api", side_effect=[{"artifacts": [item]}, run | changes]):
                self.assertIsNone(actions.previous("bundle"))

    def test_cache_miss_cannot_start_an_implicit_rebuild(self):
        for event, flag in [("push", "true"), ("push", "false"), ("workflow_dispatch", "false")]:
            with (
                self.subTest(event=event, flag=flag),
                patch.dict(
                    os.environ,
                    GITHUB_EVENT_NAME=event,
                    RECOMPUTE=flag,
                    RESTORE_VERIFIED_SITE="false",
                ),
                patch.object(actions, "native_key", return_value="registered"),
                patch.object(actions, "previous", return_value=None),
                self.assertRaisesRegex(SystemExit, "No solver was started"),
            ):
                actions.native()
        self.assertFalse((self.root / "output").exists())

    def test_only_explicit_manual_dispatch_requests_recompute(self):
        with (
            patch.dict(os.environ, GITHUB_EVENT_NAME="workflow_dispatch", RECOMPUTE="true"),
            patch.object(actions, "native_key", return_value="registered"),
            patch.object(actions, "previous") as lookup,
        ):
            actions.native()
        lookup.assert_not_called()
        self.assertIn("hit=false", (self.root / "output").read_text())

    def test_site_recovery_checks_recipe_model_and_clock_before_network(self):
        motor = b"motor"
        ref = {"recipe_sha256": "original", "model": snapshot.sha(motor)}
        spec = {"model": ref["model"], "runs": [{"points": range(285)}] * 52}
        snapshot.check_sources(ref, "original", spec, motor)
        with patch.object(snapshot, "block") as fetch:
            for recipe, inputs, model in [
                ("other", spec, motor),
                ("original", spec, b"other"),
                ("original", dict(spec, runs=[]), motor),
            ]:
                with self.assertRaises(ValueError):
                    snapshot.restore(ref, recipe, inputs, model)
        fetch.assert_not_called()

    def test_site_recovery_rejects_modified_download(self):
        content = b"wrong"
        meta = {"sha": snapshot.sha(b"right"), "size": len(content)}
        with patch.object(snapshot.urllib.request, "urlopen", return_value=io.BytesIO(content)):
            with self.assertRaisesRegex(ValueError, "failed SHA-256"):
                snapshot.block(meta)

    def test_missing_artifact_reuses_validated_site_without_solving(self):
        destination = self.root / "data/replay-magnetic.json"
        proof = self.root / "proof"
        proof.mkdir()
        (proof / destination.name).write_bytes(self.payload)
        with (
            patch.dict(
                os.environ,
                GITHUB_EVENT_NAME="push",
                RECOMPUTE="false",
                RESTORE_VERIFIED_SITE="true",
            ),
            patch.object(actions, "native_key", return_value="registered"),
            patch.object(actions, "PROOF", proof),
            patch.object(actions, "SOLUTIONS", destination),
            patch.object(actions, "previous", return_value=None),
            patch.object(actions, "HERE", LAB),
            patch.object(actions, "recover_site") as restore,
            patch.object(actions, "audit") as audit,
        ):
            actions.native()
        restore.assert_called_once()
        audit.assert_called_once()
        self.assertEqual(destination.read_bytes(), self.payload)
        self.assertIn("hit=true", (self.root / "output").read_text())

    def test_warm_build_restores_solution_into_clean_checkout(self):
        destination = self.root / "data/replay-magnetic.json"
        proof = self.root / "proof"
        proof.mkdir()
        (proof / destination.name).write_bytes(self.payload)
        with (
            patch.dict(os.environ, GITHUB_EVENT_NAME="push", RECOMPUTE="false"),
            patch.object(actions, "native_key", return_value="registered"),
            patch.object(actions, "PROOF", proof),
            patch.object(actions, "SOLUTIONS", destination),
            patch.object(actions, "previous", return_value={"id": 17}),
            patch.object(actions, "recover") as recover,
            patch.object(actions, "audit") as audit,
        ):
            actions.native()
        recover.assert_called_once()
        audit.assert_called_once()
        self.assertEqual(destination.read_bytes(), self.payload)
        self.assertIn("hit=true", (self.root / "output").read_text())

    def test_native_proof_must_cover_every_frame_and_match_the_solution(self):
        metrics = {
            "runs": 52,
            "frames": 14820,
            "distinct_inputs": 13657,
            "elements": 562130310,
            "max_vector_error_t": 0.0000999,
            "rms_vector_error_t": 0.0000043,
        }
        proof = self.root / "browser-check.json"
        proof.write_text(json.dumps(metrics))
        (self.root / actions.SOLUTIONS.name).write_bytes(self.payload)
        (self.root / "origin.json").write_text(json.dumps(dict(self.meta, name="registered")))
        with (
            patch.object(actions, "PROOF", self.root),
            patch.object(actions, "native_key", return_value="registered"),
        ):
            actions.audit()
            for wrong in [{"frames": 364}, {"max_vector_error_t": 0.000101}, {"elements": 0}]:
                proof.write_text(json.dumps(metrics | wrong))
                with self.assertRaises(ValueError):
                    actions.audit()
            proof.write_text(json.dumps(metrics))
            (self.root / actions.SOLUTIONS.name).write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "Digest mismatch"):
                actions.audit()


class WorkbenchSource(unittest.TestCase):
    def test_assembled_site_shell(self):
        offline = runpy.run_path(str(LAB.parent / "build_workbench.py"))
        src = (LAB / "index.html").read_text("utf8")
        src = src.replace("/*EXPERIMENTS*/", (LAB / "experiments.js").read_text("utf8"))
        src = src.replace("/*ANALYSIS*/", offline["analysis_code"]())
        body = site.script_body(src)
        self.assertIn("OEALData.arrays", body)
        self.assertIn("showArchive", body)
        self.assertNotIn("../outputs", body)
        if shutil.which("node"):
            script = (
                "function mountLab(D) {\n"
                + body
                + "\n"
                + (LAB / "site/route.js").read_text("utf8")
                + "\n}\n"
            )
            subprocess.run(["node", "--check"], input=script.encode(), check=True)

    def test_report_index_is_available_without_large_generated_assets(self):
        records = json.loads((LAB / "catalog.json").read_bytes())
        self.assertEqual(len(records), 54)
        self.assertEqual(sum(r["template"] for r in records), 41)
        self.assertEqual(sum(len(r["series"]) for r in records), 681)
        for record in records:
            if record["template"]:
                self.assertTrue((ROOT / "reports" / (record["key"] + ".html")).is_file())
