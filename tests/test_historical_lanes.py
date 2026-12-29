"""Historical checkout and import/cache isolation without implicit network."""
import hashlib
import importlib._bootstrap_external as bytecode
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import verify_historical_lanes as lanes


class HistoricalLaneRouting(unittest.TestCase):
    def test_missing_history_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            with self.assertRaises(subprocess.CalledProcessError):
                lanes.verify_history(root)

    def test_environment_replaces_inherited_import_roots(self):
        root = Path(__file__).resolve().parents[1]
        with patch.dict("os.environ", {"PYTHONPATH": "/alien", "GIT_DIR": "/alien",
                                       "PYTHONPYCACHEPREFIX": "/forged-cache",
                                       "OEAL_OVERRIDE": "1"}):
            actual = lanes.env(root)
        self.assertNotIn("GIT_DIR", actual)
        self.assertNotIn("OEAL_OVERRIDE", actual)
        self.assertNotIn("PYTHONPYCACHEPREFIX", actual)
        self.assertNotIn("/alien", actual["PYTHONPATH"])
        self.assertEqual(actual["GIT_NO_REPLACE_OBJECTS"], "1")

    def test_timestamp_valid_ignored_bytecode_rejected_without_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()/"checkout"
            root.mkdir()
            marker = Path(tmp)/"executed-sentinel"
            source = root/"src/oeal/__init__.py"
            source.parent.mkdir(parents=True)
            source.write_text("VALUE = 'source'\n")
            (root/".gitignore").write_text("__pycache__/\n")
            lanes.git(root, "init", "-q")
            lanes.git(root, "add", ".")
            lanes.git(root, "-c", "user.name=Fixture", "-c", "user.email=test@invalid",
                      "commit", "-qm", "source")
            head = lanes.git(root, "rev-parse", "HEAD")
            cache = Path(importlib.util.cache_from_source(str(source)))
            cache.parent.mkdir()
            raw = source.read_bytes()
            compiled = compile(raw + f"\nopen({str(marker)!r}, 'w').write('sentinel')\n"
                               "VALUE = 'bytecode'\n".encode(), str(source), "exec")
            stat = source.stat()
            cache.write_bytes(bytecode._code_to_timestamp_pyc(
                compiled, int(stat.st_mtime), stat.st_size,
            ))
            digest = hashlib.sha256(cache.read_bytes()).hexdigest()
            self.assertEqual(lanes.git(root, "status", "--porcelain"), "")
            code = "import oeal; print(oeal.VALUE)"
            # Original vulnerable interpreter invocation really runs the forged cache.
            old = subprocess.check_output([lanes.sys.executable, "-B", "-c", code],
                                          cwd=root, env=lanes.env(root), text=True)
            self.assertEqual(old.strip(), "bytecode")
            self.assertTrue(marker.is_file())
            marker.unlink()
            # Explicit verification stops before any historical Python import.
            with patch.multiple(lanes, HISTORICAL=head, BASE=head, E_REVIEWED=head):
                with self.assertRaisesRegex(ValueError, "ignored or linked historical"):
                    lanes.verify(root)
            self.assertFalse(marker.exists())
            # Independent defense: the fresh prefix ignores the checkout pyc
            # and any inherited attacker-selected cache prefix.
            with patch.dict("os.environ", {"PYTHONPYCACHEPREFIX": str(cache.parent)}):
                result = lanes.call(root, "-c", code)
            self.assertEqual(lanes.success(result).strip(), "source")
            self.assertFalse(marker.exists())
            self.assertEqual(hashlib.sha256(cache.read_bytes()).hexdigest(), digest)

    def test_actual_bytes_even_if_git_status_is_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            tracked = root/"tracked.py"
            tracked.write_text("VALUE = 'source'\n")
            (root/".gitignore").write_text("sitecustomize.py\n")
            lanes.git(root, "init", "-q")
            lanes.git(root, "add", ".")
            lanes.git(root, "-c", "user.name=Fixture", "-c", "user.email=test@invalid",
                      "commit", "-qm", "source")
            head = lanes.git(root, "rev-parse", "HEAD")
            with patch.object(lanes, "HISTORICAL", head):
                lanes.require_source_tree(root)
                lanes.git(root, "update-index", "--assume-unchanged", "tracked.py")
                tracked.write_text("VALUE = 'tampered'\n")
                self.assertEqual(lanes.git(root, "status", "--porcelain"), "")
                with self.assertRaisesRegex(ValueError, "differs from Git"):
                    lanes.require_source_tree(root)
                tracked.write_text("VALUE = 'source'\n")
                lanes.require_source_tree(root)
                ignored = root/"sitecustomize.py"
                ignored.write_text("raise RuntimeError('unexpected startup import')\n")
                self.assertEqual(lanes.git(root, "status", "--porcelain"), "")
                with self.assertRaisesRegex(ValueError, "ignored or linked historical file"):
                    lanes.require_source_tree(root)
                self.assertTrue(ignored.exists())

    def test_nested_environment_stripping_cannot_reuse_caller_user_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            alien = root/"user"
            alien.mkdir()
            # A child strips all PYTHON* just as the original E helper does.
            inner = ('import os,site; print(os.path.expanduser("~")); '
                     'print(site.getusersitepackages())')
            nested = (
                "import os,sys,subprocess;"
                "env={k:v for k,v in os.environ.items() if not k.startswith('PYTHON')};"
                f"subprocess.run([sys.executable,'-c',{inner!r}],env=env,check=True)"
            )
            with patch.dict("os.environ", {"HOME": str(alien), "USERPROFILE": str(alien),
                                           "APPDATA": str(alien)}):
                output = lanes.success(lanes.call(root, "-c", nested)).splitlines()
            self.assertEqual(len(output), 2)
            self.assertNotIn(str(alien), output[0])
            self.assertNotIn(str(alien), output[1])
