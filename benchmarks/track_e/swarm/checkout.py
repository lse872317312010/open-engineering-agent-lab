"""Read-only Track E checkout validation. Never select a pin from replay data."""
import hashlib
import importlib.machinery
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).absolute().parents[3]
PINS = ("1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f",
        "a452ca6c10ff8b83d24365778fbc82b0a61644bc")
# One atomic overlay on a452ca6. Neither file may be substituted independently.
D2 = {
    "src/oeal/cli.py": ("508288f922ca67e419ff2d01f4122d09f96c9e1a",
                        "3b0d536ec8074756825fbd51cdf9aafbb316e38a409486def44541bdac402b79"),
    "src/oeal/paper_queue.py": (
        "7bb1c553170ce40bc1ce6f3f187076a36696f476",
        "5147c68387193eff6b2d0992f9bcb7ff096669fc8e75da0ca0df935ae31b0a64"),
}
SWARM = "benchmarks/track_e/swarm/"
PAPERS = ("zhang", "liu", "wang", "kahsay")
PATHS = ("src/oeal", "benchmarks/track_e", "examples/foc_step.json",
         "examples/studies/native_joint_v1.json", "tests/test_track_e_evidence.py",
         *(f"examples/paper/track_e_{p}.md" for p in PAPERS),
         *(f"tests/test_track_e_{p}.py" for p in PAPERS))
# All 38 integration files apart from this new verifier, including the CLI and views.
ADAPTER = "b407c39b777eac1fde27e2cc0ea1f40d57be88fb9d2e06b53bb3302084cb4a3b"
# Only byte-identical original report indexes predate the producer receipt.
ARCHIVES = {
    "dd024b5296642d866b964152d01fb942108eddea39afc359cfeacfb0cf665d25",
    "252cd224112ba6114c380c031d56931901ffb14ddba2b25f9af1eb7bc3fca0f2",
    "78c6bc33d65c85ffe15cbd125756fa870187947a03e15e41dbb4ba60eb768975",
    "c640427a28375d138c7fc1515f368dfb6b12f51135d466bcea2530d57c5bb01e",
    "6d414675e2e0e6270a3d1f7317b9535426482962309c01663a3187bcea7a52d6",
}


def git(root, *args, allowed=(0,)):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")
    p = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True)
    if p.returncode not in allowed:
        raise ValueError("cannot verify git "+args[0]+" (fetch full history)")
    return p.stdout.rstrip("\n") if not p.returncode else None


def ancestor(root, base, head):
    return (git(root, "cat-file", "-t", base, allowed=(0, 128)) == "commit"
            and git(root, "merge-base", "--is-ancestor", base, head, allowed=(0, 1)) is not None)


def tree(root, rev):
    raw = git(root, "ls-tree", "-rz", rev, "--", *PATHS)
    return {name: meta for meta, name in
            (entry.split("\t", 1) for entry in raw.split("\0") if entry)}


def seal(entries):
    return hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()


def files(folder):
    for p in folder.rglob("*"):
        if p.is_symlink():
            raise ValueError("linked E or native source")
        if p.is_dir() or (p.parent.name == "__pycache__" and p.suffix == ".pyc"):
            continue
        yield p


def check_paths(root, entries):
    # Namespace packages must not be replaced by earlier import candidates.
    packages = ("src/oeal", "benchmarks", "benchmarks/track_e")
    for stem in (*packages, "oeal", "src/benchmarks", "benchmarks/__init__"):
        for suffix in ("", *importlib.machinery.all_suffixes()):
            path = root/(stem+suffix)
            if path.is_symlink() or (path.exists() and (suffix or stem not in packages)):
                raise ValueError("import shadow "+stem+suffix)
    for stem in ("src/oeal", "benchmarks/track_e"):
        folder = root/stem
        if folder.resolve() != folder or not folder.is_dir():
            raise ValueError("redirected source folder")
        actual = {f.relative_to(root).as_posix() for f in files(folder)}
        if actual != {p for p in entries if p.startswith(stem+"/")}:
            raise ValueError("unexpected or missing source under "+stem)
    if any(not (root/p).is_file() or (root/p).resolve() != root/p for p in entries):
        raise ValueError("redirected or missing fixture")
    # Read actual bytes, even for assume-unchanged / skip-worktree entries.
    hashes = git(root, "hash-object", "--no-filters", "--", *entries).splitlines()
    if ["100644 blob "+h for h in hashes] != list(entries.values()):
        raise ValueError("source or fixture bytes differ from Git")


def review(root=ROOT, producer=None):
    if Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("wrong repository root")
    if (root/git(root, "rev-parse", "--git-path", "info/grafts")).exists() or git(
            root, "for-each-ref", "refs/replace"):
        raise ValueError("overridden Git history")
    head = git(root, "rev-parse", "--verify", "HEAD^{commit}")
    owner = head if producer is None else producer
    if (not isinstance(owner, str) or not re.fullmatch("[0-9a-f]{40}", owner)
            or not ancestor(root, owner, head) or not ancestor(root, PINS[0], owner)):
        raise ValueError("no reviewed E ancestor or invalid producer (fetch full history)")
    # Compare complete Git entries at the newest applicable pin. The second snapshot
    # admits precisely three new modules and two changed dispatchers, with no wildcard.
    pin = next(p for p in reversed(PINS) if ancestor(root, p, owner))
    ref, current = tree(root, pin), tree(root, owner)
    native = {p: v for p, v in current.items() if not p.startswith(SWARM)}
    if native != ref:
        ref = ref | {p: "100644 blob "+blob for p, (blob, _) in D2.items()}
        if pin != PINS[1] or native != ref:
            raise ValueError("unreviewed native, adapter or fixture revision")
        if any(not (root/p).is_file() or (root/p).resolve() != root/p
               or hashlib.sha256((root/p).read_bytes()).hexdigest() != sha
               for p, (_, sha) in D2.items()):
            raise ValueError("D2 source bytes changed")
    gate = SWARM+"checkout.py"
    live = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in files(root/SWARM)}
    guard = live.pop(gate, None)
    if not guard or seal(live) != ADAPTER:
        raise ValueError("unreviewed Track E adapter")
    # Before integration the CLI and gate are supplied by the untracked patch.
    extra = [*live, gate]
    blobs = git(root, "hash-object", "--no-filters", "--", *extra).splitlines()
    expected = ref | {p: "100644 blob "+b for p, b in zip(extra, blobs, strict=True)}
    if current != native and current != expected:
        raise ValueError("unreviewed producer adapter")
    if owner == head:
        if git(root, "diff", "--cached", "--name-only", head, "--", *PATHS):
            raise ValueError("staged E dependency")
        check_paths(root, expected)
    return dict(evidence_base=PINS[0], reviewed_ancestor=pin, actual_head=owner,
                source_entries_sha256=seal(ref), protected_files=len(ref),
                adapter_sha256=ADAPTER, verifier_sha256=guard)


def receipt(folder, active, verify, root=ROOT):
    path = folder/"checkout.json"
    digest = hashlib.sha256((folder/"reports/results.json").read_bytes()).hexdigest()
    if not verify:
        with path.open("x", encoding="utf-8") as f:
            json.dump(active | {"results_sha256": digest}, f, indent=2)
            f.write("\n")
        return active
    if not path.exists() and not path.is_symlink() and digest in ARCHIVES:
        return {"evidence_base": PINS[0], "archive_index_sha256": digest}
    if not path.is_file() or path.is_symlink():
        raise ValueError("missing or linked E checkout receipt")
    saved = json.loads(path.read_bytes())
    if (not isinstance(saved, dict)
            or saved.get("reviewed_ancestor") != active["reviewed_ancestor"]
            or saved.get("source_entries_sha256") != active["source_entries_sha256"]
            or saved != review(root, saved.get("actual_head")) | {"results_sha256": digest}):
        raise ValueError("invalid E producer receipt")
    return saved
