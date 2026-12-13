"""Boundary conditions and mutations after recomputing all outer hashes."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from audit import audit, check_saved
from binding import HERE, checked, dump, sha
from compare import MANIFEST, REVIEW
from local import cases, inspect, run


class Archives(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.directory = Path(self.scratch.name) / "local"
        self.file = Path(self.scratch.name) / "local.json"
        self.req = dict(hz=-710, scale=0.52, target_a=-0.7, age_ns=16555, pulse_ticks=42)

    def test_package_never_picks_up_user_exports(self):
        from shutil import copyfile
        from unittest.mock import patch

        import kit_finite as package

        root = Path(self.scratch.name)
        trial = root / "experiments" / "hu_finite"
        trial.mkdir(parents=True)
        for f in HERE.iterdir():
            if f.is_file() and f.suffix in (".py", ".json", ".md", ".txt"):
                copyfile(f, trial / f.name)
        (trial / "evidence").mkdir()
        for name in ("manifest.json", "review.json"):
            copyfile(HERE / "evidence" / name, trial / "evidence" / name)
        for rel in [
            "LICENSE",
            "research/licenses/SciPy-1.15.3.txt",
            "research/reviews/hu-finite.md",
            *package.PLAN["source_sha256"],
            *package.PARENT["sources"]["sha256"],
        ]:
            if not rel.endswith(".zip"):
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                copyfile(package.ROOT / rel, root / rel)
        with patch.object(package, "HERE", trial), patch.object(package, "ROOT", root):
            package.pack(root / "a.zip")
            for name in ("my-run.json", "notes.md", "private.py", "log.txt"):
                (trial / name).write_text("excluded")
            package.pack(root / "b.zip")
        self.assertEqual((root / "a.zip").read_bytes(), (root / "b.zip").read_bytes())

    def test_custom_ranges(self):
        for key, value in (
            ("hz", float("inf")),
            ("hz", 1167),
            ("scale", 0.399),
            ("target_a", 0),
            ("target_a", -8.01),
            ("age_ns", True),
            ("age_ns", 1.1),
            ("age_ns", 25001),
            ("pulse_ticks", 4),
            ("pulse_ticks", 101),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                cases(**{**self.req, key: value})
        self.assertEqual(len(cases(0, 1.3, 0.05, 0, 5)), 3)

    def test_export_mutations_and_replay(self):
        saved = run(self.directory, self.req)
        dump(self.file, saved)
        report = inspect(self.directory, self.file)
        self.assertEqual(report["kind"], "local")
        self.assertEqual(report["ticks"], 861)
        with self.assertRaises(FileExistsError):
            run(self.directory, self.req)
        with self.assertRaisesRegex(ValueError, "archive scope"):
            audit(self.directory)
        data = json.loads(saved["data"])
        data["waves"]["predicted"]["seen_q"][22] += 0.1
        saved["data"] = json.dumps(data)
        self.file.write_text(json.dumps(saved))
        with self.assertRaisesRegex(ValueError, "checksum"):
            inspect(self.directory, self.file)
        saved["sha256"] = sha(saved["data"].encode())
        self.file.write_text(json.dumps(saved))
        with self.assertRaisesRegex(ValueError, "export changed"):
            inspect(self.directory, self.file)

    def test_raw_checksum_and_independent_check(self):
        run(self.directory, self.req)
        manifest = self.directory / "manifest.json"
        wave = self.directory / "now.npz"
        with np.load(wave, allow_pickle=False) as z:
            table = dict(z)
        table["v1_d"][15] += 0.1
        np.savez_compressed(wave, **table)
        plan = cases(**self.req)
        with self.assertRaisesRegex(ValueError, "wrong length|wave hash"):
            audit(self.directory, plan)
        original = json.loads(manifest.read_bytes())
        original["records"]["now"].update(size=wave.stat().st_size, sha256=sha(wave.read_bytes()))
        manifest.write_text(json.dumps(original))
        with self.assertRaisesRegex(ValueError, "bus_v"):
            audit(self.directory, plan)

    def test_original_outcomes_and_strict_flags(self):
        manifest = json.loads(checked(HERE / "evidence/manifest.json", MANIFEST))
        saved = json.loads(checked(HERE / "evidence/review.json", REVIEW))
        self.assertEqual(saved["manifest"], MANIFEST)
        self.assertEqual(len(manifest["records"]), 222)
        self.assertEqual(saved["groups"]["holdout"]["p_half"]["joint"], 0)
        # 28 seven-way stimuli plus 8 three-way calibrated controls.
        expected = {
            "versus_now": 28 * 6 + 8 * 2,
            "versus_raw": 28 * 3 + 8,
            "calibrated_minus_nominal": 8 * 3,
        }
        self.assertEqual(len(saved["pairs"]), sum(expected.values()))
        for kind, n in expected.items():
            self.assertEqual(sum(p["kind"] == kind for p in saved["pairs"]), n)
        self.assertTrue(all(e["applicable"] for e in saved["long"].values()))
        for v in (True, 0, 1, None):
            with self.assertRaisesRegex(ValueError, "disagreement"):
                check_saved(saved["results"]["core-059"]["short"]["joint"], v)
