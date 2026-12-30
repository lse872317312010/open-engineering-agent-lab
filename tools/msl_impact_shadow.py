"""Read-only MSL impact diagnostic; never changes, skips or dispatches a job."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

from tools.research_impact_shadow import (
    canonical,
    digest,
    exact_object,
    git,
    raw_changes,
    tracked,
)

MANIFEST = Path(__file__).with_name("msl_impact_shadow_review.json")
GAZ = "benchmarks/frontier_gaz_panda_identification.py"
BRANCHES = {"main", "codex/msl-identification"}
WORKFLOW = ".github/workflows/msl-identification.yml"


def current_path(path):
    """Observed MSL path predicates at the reviewed workflow, not GitHub's server diff."""
    return (
        path in {"src/oeal/thermal_identification.py", "reports/msl-identification.html", WORKFLOW}
        or bool(re.fullmatch(r"benchmarks/[^/]*identification[^/]*", path))
        or bool(re.fullmatch(r"tests/test_thermal_identification[^/]*", path))
    )


def classify(changes, *, branch, event, identity_ok, exact_review_ok, manifest):
    """Pure fixture decision; all output is counterfactual, not a skip receipt."""
    paths = [x["path"] for x in changes]
    matched = sorted(p for p in paths if current_path(p))
    current = event == "workflow_dispatch" or (
        event == "push" and branch in BRANCHES and bool(matched)
    )
    expanded = sorted(set(paths) & (set(manifest["closure"]) | set(manifest["resources"])))
    reasons = []
    if event != "push" or branch not in BRANCHES:
        reasons.append("manual-or-out-of-scope-event")
    if not identity_ok:
        reasons.append("unverified-commit-range")
    if not exact_review_ok:
        reasons.append("unverified-or-changed-review-pins")
    if not paths or len(set(paths)) != len(paths):
        reasons.append("empty-or-duplicate-paths")
    if any(p != GAZ for p in paths):
        reasons.append("unknown-or-physical-path")
    if expanded:
        reasons.append("physical-dependency-or-resource")
    for row in changes:
        if row["status"] not in {"A", "M"} or row["new_mode"] != "100644":
            reasons.append("unsupported-change-kind-or-mode")
        elif row["old_mode"] not in ({"000000"} if row["status"] == "A" else {"100644"}):
            reasons.append("unsupported-old-mode")
    # Even the positive case means merely an exact-binary reviewed example;
    # no general dependency-rich regression parity has been established.
    return {
        "current_path_model_matches": matched,
        "current_workflow_model_trigger": current,
        "current_tidy_model_trigger": current and event == "push" and branch == "main",
        "expanded_physical_matches": expanded,
        "proposed_shadow": "REVIEWED_GAZ_ONLY" if not reasons else "FULL",
        "reasons": sorted(set(reasons)),
        "skip_authorized": False,
        "actual_workflow_changed": False,
        "general_dependency_rich_test_parity": "NOT_ESTABLISHED",
        "physical_gate_result": "NOT_RUN",
    }


def load_review():
    raw = MANIFEST.read_bytes()
    review = json.loads(raw)
    if len(review["closure"]) != 18 or set(review["reviewed_gaz"]) != {GAZ}:
        raise ValueError("unexpected MSL review manifest structure")
    return review, digest(raw)


def pinned_file(repo, tree, path, expected, entries):
    rec = entries.get(path)
    if not rec or rec[:2] != ("100644", "blob"):
        return False
    return digest(git(repo, "cat-file", "blob", rec[2])) == expected


def inspect(repo, base, head, branch, event):
    review, manifest_sha = load_review()
    base_type, base_tree = exact_object(repo, base)
    head_type, head_tree = exact_object(repo, head)
    raw, changes = raw_changes(repo, base_tree, head_tree)
    identity_ok = base_type == head_type == "commit" and subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", base, head],
        check=False, capture_output=True, timeout=30,
    ).returncode == 0
    # Require reviewed executable/resource bytes on BOTH sides; diff absence
    # alone does not prove that an earlier unreviewed dependency edit was safe.
    pins = review["closure"] | review["resources"]
    old, new = tracked(repo, base_tree), tracked(repo, head_tree)
    mismatches = sorted(
        p for p, sha in pins.items()
        if not (pinned_file(repo, base_tree, p, sha, old)
                and pinned_file(repo, head_tree, p, sha, new))
    )
    # Exact hash restricts this to reviewed Gaz bytes, including the reviewed
    # imports and dynamic source reads. Any edit, even a new dynamic import or
    # another source file, returns FULL pending a fresh independent review.
    if not pinned_file(repo, head_tree, GAZ, review["reviewed_gaz"][GAZ], new):
        mismatches.append(GAZ)
    out = classify(
        changes, branch=branch, event=event, identity_ok=identity_ok,
        exact_review_ok=not mismatches, manifest=review,
    )
    out.update({
        "schema": "oeal.msl-impact-shadow/1", "base": base, "head": head,
        "base_tree": base_tree, "head_tree": head_tree, "diff_sha256": digest(raw),
        "review_manifest_sha256": manifest_sha, "review_base": review["review_base"],
        "pinned_closure_count": len(review["closure"]),
        "pinned_resource_count": len(review["resources"]),
        "pin_mismatches": mismatches, "changes": changes,
        "event": event, "branch": branch,
    })
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--branch", default="main")
    parser.add_argument("--event", choices=["push", "workflow_dispatch"], default="push")
    args = parser.parse_args()
    try:
        report = inspect(args.repo, args.base, args.head, args.branch, args.event)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        report = {
            "schema": "oeal.msl-impact-shadow/1", "proposed_shadow": "FULL",
            "skip_authorized": False, "actual_workflow_changed": False,
            "general_dependency_rich_test_parity": "NOT_ESTABLISHED",
            "physical_gate_result": "NOT_RUN", "error_type": type(exc).__name__,
        }
    print(canonical(report).decode())


if __name__ == "__main__":
    main()
