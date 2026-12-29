"""Read-only Git preflight for Track F. The recorded base comes from Git, never the replay."""

import hashlib
import importlib.machinery
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINS = (
    "2afcdca77f75e93babd9d613a26ef5111f49a2e3",
    "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f",
)
FIXTURES = (
    "examples/studies/native_joint_v1.json", "examples/foc_step.json",
    "tests/test_pmsm.py", "tests/test_refined_thermal.py", "benchmarks/validate_open_models.py",
)
SOURCES = {
    "benchmarks/track_f_synthetic.py":
        "b9843d6fa0f7708ac8f373e535bcb57f02abee00351963b579339f50f5caf2d9",
    "tests/test_track_f_synthetic.py":
        "f3d0135ea8bfe3d9e96e299ec3c617506fc7c858f85e358797226f87785cb31a",
    "docs/track-f-synthetic.md":
        "0262dbf7c7383348e7b87d864fd265ddab16608f98e0f3b0d1970d602ae4422e",
}
DISPATCH = {"src/oeal/cli.py", "src/oeal/paper_confirmation.py"}
PATHS = ("src/oeal", "LICENSE", "reports/p6-dashboard.html", *FIXTURES, *SOURCES)
# As-of identities of the integration files in the original 94-file release.
# Restore these ONLY after validating every byte of the reviewed live adapter.
HISTORICAL = {
    "audit.py": "4f9e74474740f0228f70f19127e92e44d81b3d05b0e189f2cc68be5d9f8d631f",
    "replay.py": "d72a023a959f53b95ef1d82be886f85a74ea88049f6cb23d34dd1f04a7912f91",
    "followup/audit.py": "b083ddbd629d7b9e56f422a5783194c33d4f09afdcabde1da05ef3d27332032f",
    "followup/existing.py": "61b67734da9dab175c1099ded28790059d27bb8fbb8209334b888d654edc2e0f",
    "followup/replay.py": "c3d32b9dd69d9efef61db5bcc0c7e0b0bcdf3b69f15d1287c7bc93ef96c39f9f",
    "followup/test_contract.py": "ff9ace73c9bfc45550acdf21eea60e3da0424a07c937b31e1d016ecce31b3065",
    "wrobel/check_cli.py": "686824fca2d1b0d56388d18d190417bb026423e92fec8e765d4c97f0b1ec364d",
}
LIVE = "9d363988533ac4847fd04da9d6bf49565b5553081583f89d13349e3dcaed77e8"
ORIGINAL = "0f91eec958780022d2cf19b2279cf12799838fa32239a77eabed4ddd63da8d57"
# Only these exact archived inventories can select the historical code identities.
# Pair = complete experiment manifest, component provenance file (both byte hashes).
ARCHIVES = {
    PINS[0]: ("b24c069df80b38b9ee384b38efc7fc128c37933ccce2e1fd25610e7bce014159",
              "65bc3519174dfb4f7b34958f8ea973e0224ebe20364f26086ac17c552a779eac"),
    PINS[1]: ("b75a25a86ab79113c6a6c94e2a868f2e5040cf0695b71f0ee529780795730b1b",
              "a6aa26c096895efbbb43564df24c54e27e636f1ea383fbb7da83e8c264aafa61"),
}


def _git(root, *args, allowed=(0,)):
    # No inherited alternate worktree, index, graft or replacement references.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")
    result = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True)
    if result.returncode not in allowed:
        raise ValueError("Git could not verify "+args[0])
    return result.stdout.rstrip("\n") if result.returncode == 0 else None


def identify(root=ROOT):
    """Choose the most recent reviewed ancestor, without falling back on a dirty newer pin."""
    if Path(_git(root, "rev-parse", "--show-toplevel")).resolve() != root.resolve():
        raise ValueError("wrong repository root")
    grafts = root/_git(root, "rev-parse", "--git-path", "info/grafts")
    if grafts.exists() or _git(root, "for-each-ref", "refs/replace"):
        raise ValueError("overridden Git history")
    head = _git(root, "rev-parse", "--verify", "HEAD^{commit}")
    for pin in reversed(PINS):
        if (_git(root, "cat-file", "-t", pin, allowed=(0, 128)) == "commit"
                and _git(root, "merge-base", "--is-ancestor", pin, head, allowed=(0, 1))
                is not None):
            return head, pin
    raise ValueError("no reviewed ancestor in this checkout (full Git history required)")


def _digest(path):
    if not path.is_file() or path.resolve() != path:
        raise ValueError(f"missing or redirected source: {path.name}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _files(root):
    if root.resolve() != root or not root.is_dir():
        raise ValueError("missing or redirected source tree")
    for p in root.rglob("*"):
        if p.is_symlink():
            raise ValueError("symlink in source tree")
        if p.is_dir() or (p.parent.name == "__pycache__" and p.suffix == ".pyc"):
            continue
        yield p


def _seal(mapping):
    data = json.dumps(mapping, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def frozen_adapter(folder):
    current = {p.relative_to(folder).as_posix(): _digest(p) for p in _files(folder)}
    if _seal(current) != LIVE or _seal(current | HISTORICAL) != ORIGINAL:
        raise ValueError("unreviewed Track F source or asset")
    return current | HISTORICAL


def _tree(root, commit):
    names = _git(root, "ls-tree", "-r", "-z", commit, "--", *PATHS)
    return {name: meta for meta, name in
            (item.split("\t", 1) for item in names.split("\0") if item)}


def _shadows(root, names):
    # Only import candidates, never a prefix match that would flag an unrelated .md.
    stems = ("oeal", "src/oeal", "benchmarks", "benchmarks/__init__",
             "benchmarks/track_f_synthetic", "experiments", "experiments/__init__",
             "experiments/track_f", "experiments/track_f_checkout", "src/benchmarks",
             "src/experiments")
    for stem in stems:
        allowed = {"src/oeal", "benchmarks", "experiments", "experiments/track_f"}
        for suffix in ("", *importlib.machinery.all_suffixes()):
            name = stem+suffix
            p = root/name
            if p.is_symlink() or (p.exists() and name not in names and name not in allowed
                                  and name != "experiments/track_f_checkout.py"):
                raise ValueError("unexpected import shadow")


def _native(root):
    head, base = identify(root)
    ref, tree = _tree(root, base), _tree(root, head)
    changed = {p for p in ref if ref[p] != tree.get(p)}
    added = tree.keys() - ref.keys()
    # The native study path imports neither dispatcher. The companion CLI is separate.
    if (changed - DISPATCH or ref.keys() - tree.keys() or
            _git(root, "diff", "--cached", "--name-only", head, "--", *PATHS)):
        raise ValueError("native revision or staged fixtures changed")
    for name in added:
        if (not re.fullmatch(r"src/oeal/[a-z][a-z0-9_]*\.py", name)
                or any(old.startswith(name[:-3]+"/") for old in ref)):
            raise ValueError("unexpected native module or package shadow")
    if any(not tree[name].startswith("100644 blob ") for name in changed | added):
        raise ValueError("unexpected native file mode")
    names = list(tree)
    # Hash raw files, even when the index uses skip-worktree or assume-unchanged.
    if any(not (root/p).is_file() or (root/p).resolve() != root/p for p in names):
        raise ValueError("missing or redirected native file")
    actual = _git(root, "hash-object", "--no-filters", "--", *names).splitlines()
    if actual != [meta.split()[2] for meta in tree.values()]:
        raise ValueError("native or fixture bytes changed")
    native = {p.relative_to(root).as_posix() for p in _files(root/"src/oeal")}
    if native != {p for p in names if p.startswith("src/oeal/")}:
        raise ValueError("shadow file in native tree")
    _shadows(root, names)
    present = {p: _digest(root/p) for p in SOURCES if (root/p).exists() or (root/p).is_symlink()}
    if present != {p: v for p, v in SOURCES.items() if p in names}:
        raise ValueError("benchmark does not match pinned sources")
    return {"actual_head": head, "evidence_base": base, "protected_files": len(ref),
            "evidence_git_entries_sha256": _seal(ref), "actual_git_entries_sha256": _seal(tree),
            "synthetic_benchmark": present == SOURCES,
            "added_modules": {p: _digest(root/p) for p in sorted(added)},
            "changed_dispatch": {p: {"base_blob": ref[p].split()[2], "sha256": _digest(root/p)}
                                 for p in sorted(changed)}}


def producer(receipt, recorded=None):
    """For verification allow only the same native snapshot at an actual ancestor."""
    head = receipt["actual_head"]
    owner = head if recorded is None else recorded
    if owner != head and (
        not isinstance(owner, str) or not re.fullmatch("[0-9a-f]{40}", owner)
        or _git(ROOT, "cat-file", "-t", owner, allowed=(0, 128)) != "commit"
        or _git(ROOT, "merge-base", "--is-ancestor", receipt["evidence_base"], owner,
                allowed=(0, 1)) is None
        or _git(ROOT, "merge-base", "--is-ancestor", owner, head, allowed=(0, 1)) is None
        or _tree(ROOT, owner) != _tree(ROOT, head)
    ):
        raise ValueError("unverified producer commit")
    return receipt | {"actual_head": owner}


def review():
    result = _native(ROOT)
    frozen_adapter(ROOT/"experiments/track_f")
    gate = Path(__file__).absolute()
    name = gate.relative_to(ROOT).as_posix()
    owner = _git(ROOT, "ls-tree", result["actual_head"], "--", name)
    # Before integration the gate is supplied by the patch. Once tracked, pin its bytes too.
    if owner and (owner.split()[2] != _git(ROOT, "hash-object", "--no-filters", "--", name)
                  or _git(ROOT, "diff", "--cached", "--name-only", "HEAD", "--", name)):
        raise ValueError("modified Track F checkout verifier")
    return result | {"runtime_adapter_sha256": LIVE, "as_of_adapter_sha256": ORIGINAL,
                     "gate_sha256": _digest(gate)}


if __name__ == "__main__":
    print(json.dumps(review(), indent=2))
