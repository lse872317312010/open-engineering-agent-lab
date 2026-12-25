"""Generate and verify portable evidence inventories."""

import argparse
import hashlib
import json
import os
import platform
import re
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "oeal-evidence-v1"
MANIFEST = "manifest.json"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inventory(root):
    files = {}
    for item in sorted(root.rglob("*")):
        relative = item.relative_to(root)
        is_symlink = item.is_symlink()
        if item.name == ".gitkeep" and not is_symlink and item.is_file():
            continue
        if is_symlink or any(
            part.startswith(".") or "\\" in part or ":" in part for part in relative.parts
        ):
            raise ValueError(f"unsupported artifact path: {relative}")
        if item.is_file() and relative.as_posix() != MANIFEST:
            files[relative.as_posix()] = sha256(item)
    return files


def entries(files):
    return [{"path": path, "sha256": digest} for path, digest in files.items()]


def generate(root, phase, paths, upstream, seed, tier, lockfile=None):
    files = inventory(root)
    return {
        "schema": SCHEMA,
        "phase": phase,
        "git_sha": os.environ["GITHUB_SHA"],
        "workflow_run": {
            "id": int(os.environ["GITHUB_RUN_ID"]),
            "attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
        },
        "runner": {
            "os": os.environ.get("RUNNER_OS", platform.system()),
            "arch": os.environ.get("RUNNER_ARCH", platform.machine()),
            "image": os.environ.get("ImageOS"),
            "image_version": os.environ.get("ImageVersion"),
        },
        "python": platform.python_version(),
        "lockfile_sha256": files[lockfile] if lockfile else None,
        "upstream": dict.fromkeys(("motulator", "motulator_gradnet", "menagerie")) | upstream,
        "seed": seed,
        "inputs": entries({path: files[path] for path in paths}),
        "outputs": entries(files),
        "evidence_tier": tier,
        "created_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source_commit": os.environ["GITHUB_SHA"],
        "artifacts": files,
    }


def matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def unique_fields(pairs):
    """Reject conflicting or repeated names before dictionary construction."""
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"duplicate evidence field: {name!r}")
        result[name] = value
    return result


def verify(root, phase=None, git_sha=None, run_id=None, attempt=None):
    path = root / MANIFEST
    if path.is_symlink():
        raise ValueError("manifest must be a regular file")
    manifest = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA:
        raise ValueError(f"expected {SCHEMA}")
    if not matches(manifest.get("git_sha"), r"[0-9a-f]{40}"):
        raise ValueError("invalid git_sha")
    if not matches(manifest.get("phase"), r"[a-z0-9]+(?:-[a-z0-9]+)*"):
        raise ValueError("invalid phase")
    run = manifest["workflow_run"]
    for key in ("id", "attempt"):
        if type(run[key]) is not int or run[key] < 1:
            raise ValueError(f"invalid workflow_run.{key}")
    for field, expected, actual in (
        ("phase", phase, manifest["phase"]),
        ("git_sha", git_sha, manifest["git_sha"]),
        ("run id", run_id, run["id"]),
        ("run attempt", attempt, run["attempt"]),
    ):
        if expected is not None and actual != expected:
            raise ValueError(f"manifest {field} does not match expected value")
    runner = manifest["runner"]
    for key in ("os", "arch", "image", "image_version"):
        if not matches(runner[key], r".+") and not (
            key in ("image", "image_version") and runner[key] is None
        ):
            raise ValueError(f"invalid runner.{key}")
    for key in ("python", "evidence_tier"):
        if not matches(manifest.get(key), r".+"):
            raise ValueError(f"invalid {key}")
    upstream = manifest["upstream"]
    if not isinstance(upstream, dict) or not {"motulator", "motulator_gradnet", "menagerie"} <= (
        upstream.keys()
    ) or any(value is not None and not matches(value, r".+") for value in upstream.values()):
        raise ValueError("invalid upstream")
    if manifest["seed"] is not None and type(manifest["seed"]) is not int:
        raise ValueError("invalid seed")
    created = manifest["created_at_utc"]
    if not matches(created, r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z"):
        raise ValueError("invalid UTC timestamp")
    datetime.fromisoformat(created[:-1] + "+00:00")

    files = inventory(root)
    for key in ("inputs", "outputs"):
        if not isinstance(manifest[key], list):
            raise ValueError(f"invalid {key} inventory")
        listed = {}
        for entry in manifest[key]:
            name, digest = entry["path"], entry["sha256"]
            if name in listed or name not in files or digest != files[name]:
                raise ValueError(f"duplicate, missing or changed {key} file: {name}")
            listed[name] = digest
        if key == "outputs" and (not listed or listed != files):
            raise ValueError("outputs must cover all artifact files")
    lock = manifest["lockfile_sha256"]
    if lock is not None and lock not in files.values():
        raise ValueError("lockfile hash must identify an artifact file")
    if manifest.get("source_commit", manifest["git_sha"]) != manifest["git_sha"]:
        raise ValueError("legacy source_commit disagrees with git_sha")
    if manifest.get("artifacts", files) != files:
        raise ValueError("legacy artifacts disagree with outputs")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("generate")
    check = commands.add_parser("verify")
    for command in (create, check):
        command.add_argument("root", type=Path)
        command.add_argument("--phase", required=command is create)
    create.add_argument("--input", action="append", default=[])
    create.add_argument("--upstream", action="append", default=[])
    create.add_argument("--seed", type=int)
    create.add_argument("--tier", required=True)
    create.add_argument("--lockfile")
    check.add_argument("--git-sha")
    check.add_argument("--run-id", type=int)
    check.add_argument("--attempt", type=int)
    args = parser.parse_args()
    try:
        if args.command == "generate":
            upstream = unique_fields(item.split("=", 1) for item in args.upstream)
            data = generate(
                args.root, args.phase, args.input, upstream, args.seed, args.tier, args.lockfile
            )
            (args.root / MANIFEST).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            verify(args.root)
        else:
            verify(args.root, args.phase, args.git_sha, args.run_id, args.attempt)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"Evidence manifest error: {exc}\n")


if __name__ == "__main__":
    main()
