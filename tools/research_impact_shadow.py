"""Read-only research-impact *shadow* classifier; never authorizes skipping jobs."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

POLICY_VERSION = 1
# Individually reviewed paths; no wildcard or catalog exemptions.
ROLES = {
    "src/oeal/li_lc_confirmation.py": "profile",
    "src/oeal/zezula_confirmation.py": "profile",
    "src/oeal/zhang_confirmation.py": "profile",
    "benchmarks/confirm_li_lc_predictive.py": "wrapper",
    "benchmarks/confirm_zezula_fault.py": "wrapper",
    "benchmarks/confirm_zhang_feedback.py": "wrapper",
    "tests/test_confirm_li_lc_predictive.py": "test",
    "tests/test_li_lc_confirmation.py": "test",
    "tests/test_zezula_confirmation.py": "test",
    "tests/test_zhang_confirmation_profile.py": "test",
    "docs/li-lc-confirmation-wrapper.md": "doc",
    "docs/li-lc-model-confirmation.md": "doc",
    "docs/zezula-fault-confirmation.md": "doc",
    "docs/zhang-model-confirmation.md": "doc",
}
PHYSICAL = (
    "coupling-evidence", "cyclic-mismatch", "energy-evidence", "fmi-host",
    "fmi-servo", "joint-robustness", "p1-evidence", "p5-cross-compile",
    "p6-evidence", "processor-emulation", "refined-models", "thermal-endurance",
    "unified-design",
)
KNOWN_EXTERNAL = {"numpy", "jsonschema", "pytest"}
# Deliberately broad, syntactic denylist. Not a sound Python security analysis.
HAZARD_NAMES = {
    "__import__", "import_module", "spec_from_file_location", "module_from_spec",
    "run_module", "run_path", "exec_module", "exec", "eval", "compile",
    "getattr", "setattr", "delattr", "globals", "locals", "vars", "open",
    "read_bytes", "read_text", "write_bytes", "write_text", "glob", "rglob",
    "walk", "listdir", "scandir", "entry_points", "iter_modules", "walk_packages",
    "system", "popen", "Popen", "check_output", "check_call", "subprocess",
    "importlib", "pkgutil", "runpy", "builtins", "ctypes",
}
SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, check=True, timeout=120,
    ).stdout


def exact_object(repo, value):
    if not SHA.fullmatch(value):
        raise ValueError("full hexadecimal Git object ID required")
    obj_type = git(repo, "cat-file", "-t", value).decode().strip()
    if obj_type not in {"commit", "tree"}:
        raise ValueError("object is neither commit nor tree")
    tree = git(repo, "rev-parse", "--verify", value + "^{tree}").decode().strip()
    return obj_type, tree


def raw_changes(repo, base, head):
    raw = git(repo, "diff-tree", "-r", "--raw", "-z", "--no-renames",
              "--no-abbrev", "--no-commit-id", base, head)
    fields = raw.split(b"\0")
    if fields.pop() != b"" or len(fields) % 2:
        raise ValueError("malformed Git diff")
    result = []
    for metadata, raw_path in zip(fields[::2], fields[1::2], strict=True):
        old_mode, new_mode, old_oid, new_oid, status = metadata.decode("ascii").split()
        if not old_mode.startswith(":"):
            raise ValueError("malformed mode in Git diff")
        path = raw_path.decode("utf-8")
        result.append({
            "path": path, "status": status, "old_mode": old_mode[1:],
            "new_mode": new_mode, "old_oid": old_oid, "new_oid": new_oid,
        })
    return raw, result


def tracked(repo, tree):
    result = {}
    for field in git(repo, "ls-tree", "-r", "-z", tree).split(b"\0"):
        if not field:
            continue
        prefix, p = field.split(b"\t", 1)
        mode, kind, oid = prefix.decode("ascii").split()
        result[p.decode("utf-8")] = (mode, kind, oid)
    return result


def module_name(path):
    parts = path[:-3].split("/")
    if parts[0] == "src":
        parts = parts[1:]
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def inspect_tree(repo, tree):
    """Conservative graph: all non-allowlisted Python is a potential physical root."""
    files = tracked(repo, tree)
    py = {p: r for p, r in files.items() if p.endswith(".py")}
    names = {}
    packages = {}
    for p in py:
        name = module_name(p)
        for n in {name, name.rsplit(".", 1)[-1]}:
            names.setdefault(n, set()).add(p)
        if p.endswith("/__init__.py"):
            packages[name] = p
    top = {name.split(".")[0] for name in names}
    allowed_external = set(sys.stdlib_module_names) | KNOWN_EXTERNAL
    graph = {}
    hazards = set()
    parse_cache = {}
    for path, (mode, kind, oid) in sorted(py.items()):
        if mode not in {"100644", "100755"} or kind != "blob":
            hazards.add(f"nonregular Python: {path}")
            continue
        try:
            if oid not in parse_cache:
                parse_cache[oid] = ast.parse(git(repo, "cat-file", "blob", oid))
            syntax = parse_cache[oid]
        except (SyntaxError, ValueError) as exc:
            hazards.add(f"parse failure: {path}: {type(exc).__name__}")
            continue
        edges = graph.setdefault(path, set())
        module = module_name(path)
        package = module if path.endswith("/__init__.py") else module.rpartition(".")[0]

        def bind(name, path=path, edges=edges):
            if not name:
                hazards.add(f"unresolved relative import: {path}")
                return
            for i in range(1, len(name.split(".")) + 1):
                prefix = ".".join(name.split(".")[:i])
                edges.update(names.get(prefix, set()))
            root = name.split(".")[0]
            if root not in top and root not in allowed_external:
                hazards.add(f"unreviewed external/unresolved import: {path}: {name}")

        # Python always executes parent package initializers.
        for i in range(1, len(package.split(".")) + 1):
            init = packages.get(".".join(package.split(".")[:i]))
            if init:
                edges.add(init)

        for node in ast.walk(syntax):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    bind(alias.name)
                    if alias.name.split(".")[0] in HAZARD_NAMES:
                        hazards.add(f"dynamic/resource import: {path}: {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                prefix = node.module or ""
                if node.level:
                    parts = package.split(".") if package else []
                    if node.level > len(parts):
                        hazards.add(f"unresolved relative import: {path}")
                        continue
                    prefix = ".".join(parts[:len(parts) - node.level + 1] +
                                      ([prefix] if prefix else []))
                bind(prefix)
                for alias in node.names:
                    if alias.name == "*":
                        hazards.add(f"wildcard import: {path}: {prefix}")
                    else:
                        bind(prefix + "." + alias.name)
                    if alias.name in HAZARD_NAMES or prefix.split(".")[0] in HAZARD_NAMES:
                        hazards.add(f"dynamic/resource import: {path}: {prefix}.{alias.name}")
            elif isinstance(node, ast.Name) and node.id in HAZARD_NAMES:
                hazards.add(f"dynamic/resource symbol: {path}: {node.id}")
            elif isinstance(node, ast.Attribute) and node.attr in HAZARD_NAMES:
                hazards.add(f"dynamic/resource attribute: {path}: {node.attr}")

    permitted = {p for p, r in ROLES.items() if r in {"profile", "wrapper", "test"}}
    reach = []
    # Treat every other Python entrypoint as potentially physical; over-approximate.
    for origin in sorted(set(graph) - permitted):
        visited = set()
        pending = [origin]
        while pending:
            current = pending.pop()
            if current in visited:
                continue
            visited.add(current)
            pending.extend(graph.get(current, set()) - visited)
        for target in sorted(visited & permitted):
            reach.append([origin, target])
    return {
        "python_files": len(py),
        "graph_sha256": digest(canonical({k: sorted(v) for k, v in graph.items()})),
        "hazards": sorted(hazards),
        "nonisolated_edges": reach,
    }


def classify(repo, base, head, *, manual=False):
    policy = {
        "version": POLICY_VERSION, "roles": ROLES, "physical_groups": PHYSICAL,
        "known_external": sorted(KNOWN_EXTERNAL), "hazard_names": sorted(HAZARD_NAMES),
        "mode": "shadow_no_skip",
        "evaluator_sha256": digest(Path(__file__).read_bytes()),
        "stdlib_names_sha256": digest(canonical(sorted(sys.stdlib_module_names))),
    }
    report = {
        "schema": 1, "mode": "shadow_no_skip", "skip_authorized": False,
        "physical_acceptance": "not_evaluated", "policy_sha256": digest(canonical(policy)),
        "base_object": base, "head_object": head, "reasons": [],
    }
    reasons = report["reasons"]
    try:
        base_kind, base_tree = exact_object(repo, base)
        head_kind, head_tree = exact_object(repo, head)
        report["base_tree"] = base_tree
        report["head_tree"] = head_tree
        raw, changes = raw_changes(repo, base_tree, head_tree)
        report["diff_sha256"] = digest(raw)
        report["changes"] = changes
        if base_kind != "commit" or head_kind != "commit":
            reasons.append("tree snapshot only: commit ancestry cannot be established")
        elif subprocess.run(
            ["git", "-C", str(repo), "merge-base", "--is-ancestor", base, head],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120,
        ).returncode != 0:
            reasons.append("nonancestor or unresolved comparison")
        if manual:
            reasons.append("manual full replay")
        if not changes:
            reasons.append("empty diff: no isolated research change")
        for change in changes:
            path = change["path"]
            if path not in ROLES:
                reasons.append(f"unreviewed changed path: {path}")
            if change["status"] not in {"A", "M"} or change["new_mode"] != "100644":
                reasons.append(f"deletion/rename/type/mode or executable change: {path}")
            if change["status"] == "M" and change["old_mode"] != change["new_mode"]:
                reasons.append(f"mode change: {path}")
        # Even isolated additions deserve both-tree dependency scans.
        if not reasons:
            audits = {label: inspect_tree(repo, tree) for label, tree in
                      (("base", base_tree), ("head", head_tree))}
            report["dependency_audits"] = audits
            for label, audit in audits.items():
                if audit["hazards"]:
                    reasons.append(f"{label}: unresolved dynamic/resource/import/parse hazards")
                if audit["nonisolated_edges"]:
                    reasons.append(f"{label}: non-isolated Python reachability")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        reasons.append(f"unresolved Git/tree inspection: {type(exc).__name__}")
    decision = "FULL" if reasons else "ISOLATED_CANDIDATE_SHADOW"
    report["shadow_decision"] = decision
    report["groups"] = {name: {"decision": decision, "physical_pass": None} for name in PHYSICAL}
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--manual", action="store_true")
    args = parser.parse_args(argv)
    print(json.dumps(classify(args.repo, args.base, args.head, manual=args.manual),
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
