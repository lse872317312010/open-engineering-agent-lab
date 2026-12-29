"""Run unchanged Track E/F history tests from their exact reviewed checkout.

No implicit fetch, archive regeneration, or fallback to the current source.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORICAL = "6e5247f0914b468192044b80c56b49ba6027d1d5"
BASE = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"
E_REVIEWED = "a452ca6c10ff8b83d24365778fbc82b0a61644bc"
CORE = ("src/oeal/foc_io.py", "src/oeal/model_view.py", "src/oeal/studies.py")
E_GATE = ("-m", "experiments.track_e_crosschecks", "preflight")
F_GATE = ("-m", "experiments.track_f_checkout")


def env(root):
    clean = {k: v for k, v in os.environ.items()
             if not k.startswith(("GIT_", "PYTHON", "OEAL_"))}
    return dict(clean, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
                PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
                PYTHONPATH=os.pathsep.join(map(str, (root/"src", root, root/"tests"))),
                OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")


def git(root, *args):
    command = ["git", "--no-optional-locks", "-c", "core.fsmonitor=false",
               "-c", "core.untrackedCache=false", *args]
    return subprocess.check_output(command, cwd=root, env=env(root), text=True).strip()


def verify_history(root):
    if Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("wrong Git checkout")
    if git(root, "for-each-ref", "refs/replace"):
        raise ValueError("replacement refs forbidden")
    if (root/git(root, "rev-parse", "--git-path", "info/grafts")).exists():
        raise ValueError("grafted history forbidden")
    if git(root, "cat-file", "-t", HISTORICAL) != "commit":
        raise ValueError("historical commit missing")
    for pin in (BASE, E_REVIEWED):
        git(root, "merge-base", "--is-ancestor", pin, HISTORICAL)


def require_source_tree(root):
    """Check actual files, not just Git's ignore/assume-unchanged index view.

    In particular the original E subprocess environment removes PYTHON*,
    so an ignored timestamp-valid pyc cannot be allowed anywhere in a
    supplied checkout before any historical Python code starts.
    """
    if (root/".git").is_symlink():
        raise ValueError("linked Git metadata")
    expected = {}
    directories = set()
    for entry in git(root, "ls-tree", "-rz", HISTORICAL).split("\0"):
        if not entry:
            continue
        meta, name = entry.split("\t", 1)
        mode, kind, blob = meta.split()
        relative = Path(name)
        if (mode not in ("100644", "100755") or kind != "blob"
                or relative.is_absolute() or ".." in relative.parts
                or relative.suffix in (".pyc", ".pyo")
                or "__pycache__" in relative.parts):
            raise ValueError("unsupported historical tree entry: "+name)
        expected[relative] = blob
        directories.update(relative.parents)
    found = set()

    def fail_walk(error):
        raise error

    for folder, dirs, files in os.walk(root, followlinks=False, onerror=fail_walk):
        parent = Path(folder)
        # Git metadata is not an import root; inspect only the actual checkout.
        if parent == root:
            dirs[:] = [d for d in dirs if d != ".git"]
            files[:] = [f for f in files if f != ".git"]
        for name in dirs:
            path = parent/name
            if path.is_symlink() or path.relative_to(root) not in directories:
                raise ValueError("untracked, ignored or linked historical path: "+
                                 str(path.relative_to(root)))
        for name in files:
            path = parent/name
            relative = path.relative_to(root)
            if path.is_symlink() or not path.is_file() or relative not in expected:
                raise ValueError("untracked, ignored or linked historical file: "+str(relative))
            raw = path.read_bytes()
            blob = hashlib.sha1(f"blob {len(raw)}\0".encode()+raw,
                                usedforsecurity=False).hexdigest()
            if blob != expected[relative]:
                raise ValueError("historical file differs from Git: "+str(relative))
            found.add(relative)
    if found != set(expected):
        raise ValueError("historical file inventory differs from Git")


def call(root, *args):
    # An empty sibling cache root and disabled writes for each direct process.
    # Descendants that strip PYTHON* still see a verified cache-free source tree.
    with tempfile.TemporaryDirectory(prefix="oeal-history-runtime-") as folder:
        home, cache = Path(folder)/"home", Path(folder)/"pycache"
        home.mkdir()
        cache.mkdir()
        # The frozen E launcher strips PYTHON* when starting descendants.
        # Empty user directories also prevent those descendants from using
        # the caller's default user-site packages or per-user caches.
        settings = env(root) | {
            "PYTHONPYCACHEPREFIX": str(cache), "HOME": str(home),
            "USERPROFILE": str(home), "APPDATA": str(home/"appdata"),
            "LOCALAPPDATA": str(home/"localappdata"), "XDG_CACHE_HOME": str(home/"cache"),
            "XDG_CONFIG_HOME": str(home/"config"), "XDG_DATA_HOME": str(home/"data"),
        }
        return subprocess.run([sys.executable, "-B", *args], check=False, cwd=root,
                              env=settings, text=True, capture_output=True)


def source_call(root, *args):
    require_source_tree(root)
    return call(root, *args)


def success(result):
    if result.returncode:
        raise ValueError(result.stderr or result.stdout)
    return result.stdout


def verify(root):
    verify_history(root)
    if git(root, "rev-parse", "HEAD") != HISTORICAL or git(
        root, "status", "--porcelain=v1", "--untracked-files=all",
    ):
        raise ValueError("expected exact clean historical checkout")
    imported = success(source_call(root, "-c", "import oeal; print(oeal.__file__)")).strip()
    if Path(imported).resolve() != root/"src/oeal/__init__.py":
        raise ValueError("wrong historical import root")
    e = json.loads(success(source_call(root, *E_GATE)))
    f = json.loads(success(source_call(root, *F_GATE)))
    if (e["checkout"]["actual_head"] != HISTORICAL or f["actual_head"] != HISTORICAL
            or e["checkout"]["evidence_base"] != BASE or f["evidence_base"] != BASE
            or e["checkout"]["reviewed_ancestor"] != E_REVIEWED):
        raise ValueError("unexpected historical gate identity")
    tests = source_call(root, "-m", "unittest", "-v", "test_track_e_evidence",
                 "test_track_e_crosschecks", "test_track_f_checkout")
    print(tests.stderr, end="", file=sys.stderr)
    success(tests)
    require_source_tree(root)
    return {"scope": "original source gates and original tests; no external ZIP/Lean replay",
            "E": e["checkout"], "F": f, "test_output": tests.stderr}


def reject_candidate(root):
    """Negative experiment on ephemeral checkout, after clean proof is complete."""
    original = {p: (root/p).read_bytes() for p in CORE}
    updated = {p: (ROOT/p).read_bytes() for p in CORE}
    if original == updated:
        raise ValueError("current core still matches historical core")
    try:
        for path, data in updated.items():
            (root/path).write_bytes(data)
        rejected = {}
        for name, command, marker in (
            ("E", E_GATE, "source or fixture bytes differ from Git"),
            ("F", F_GATE, "native or fixture bytes changed"),
        ):
            result = call(root, *command)
            if result.returncode == 0 or marker not in result.stderr:
                raise ValueError("historical gate did not reject changed source: "+name)
            rejected[name] = marker
        return rejected
    finally:
        for path, data in original.items():
            (root/path).write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path,
                        help="existing, exact clean historical checkout (read-only use)")
    args = parser.parse_args()
    try:
        if args.checkout:
            result = verify(args.checkout.resolve())
        else:
            # Validate all commit objects before creating a temporary checkout.
            verify_history(ROOT)
            with tempfile.TemporaryDirectory(prefix="oeal-history-") as folder:
                checkout = Path(folder)/"checkout"
                hooks = Path(folder)/"no-hooks"
                hooks.mkdir()
                git(ROOT, "-c", f"core.hooksPath={hooks}", "worktree", "add",
                    "--detach", str(checkout), HISTORICAL)
                try:
                    result = verify(checkout.resolve())
                    result["candidate_rejected"] = reject_candidate(checkout.resolve())
                    # Includes ignored caches, source bytes, and inventory.
                    require_source_tree(checkout.resolve())
                    if git(checkout, "status", "--porcelain=v1", "--untracked-files=all"):
                        raise ValueError("historical negative test failed to restore clean tree")
                finally:
                    git(ROOT, "worktree", "remove", "--force", str(checkout))
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print("Historical validation blocked or failed:", exc, file=sys.stderr)
        print("Provide exact clean historical checkout with ancestry at "+HISTORICAL+
              "; no history is fetched implicitly. Existing files are preserved; "+
              "use the default disposable checkout if caches or products remain.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
