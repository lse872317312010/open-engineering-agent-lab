"""Read-only physical-workflow review diagnostic; no dispatch or skip authority."""

from __future__ import annotations

import argparse
import json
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

MANIFEST = Path(__file__).with_name("physical_impact_shadow_review.json")
MANIFEST_SHA = "eb2228bd69d57b7c4e6c3ba095126269bf4cff6a23179eb749f05bae96c54c66"
ENV_REGRESSION_POTENTIAL = ("coupling-evidence", "energy-evidence", "refined-models")


def load_review():
    raw = MANIFEST.read_bytes()
    if digest(raw) != MANIFEST_SHA:
        raise ValueError("review manifest byte identity differs")
    review = json.loads(raw)
    if review["schema"] != "oeal.physical-impact-review/1":
        raise ValueError("unknown manifest schema")
    return review


def path_model(review, paths, event, branch):
    """Reuse the existing offline ordered GitHub glob-policy matcher."""
    from tools.check_ci_dispatch import selected

    rows = {}
    for name, workflow in sorted(review["workflows"].items()):
        ev = workflow["triggers"]
        conf = ev.get(event) or {}
        if conf.get("paths-ignore") or conf.get("branches-ignore"):
            raise ValueError("unsupported filter")
        matched = sorted(p for p in paths if selected(p, conf.get("paths", [])))
        trigger = event in ev and (
            not conf.get("branches") or selected(branch, conf["branches"])
        ) and (not conf.get("paths") or bool(matched))
        rows[name] = {
            "matched": matched,
            "current_path_model_trigger": bool(trigger),
            "environment_group": workflow["environment_group"],
            "separate_lifecycle_jobs": workflow["separate_lifecycle_jobs"],
        }
    return rows


def classify(review, changes, *, event, branch, exact_range, pin_mismatches):
    paths = [x["path"] for x in changes]
    reasons = []
    if event not in {"push", "pull_request"} or branch != "main":
        reasons.append("manual-or-out-of-scope-event")
    if not exact_range:
        reasons.append("unverified-or-unreviewed-commit-range")
    if not paths or len(set(paths)) != len(paths):
        reasons.append("empty-or-duplicate-paths")
    if any(p not in review["reviewed_paper_pins"] for p in paths):
        reasons.append("unknown-mixed-or-shared-path")
    if set(paths) & (set(review["closure_pins"]) | set(review["resource_pins"])):
        reasons.append("physical-dependency-or-resource")
    if pin_mismatches:
        reasons.append("review-pin-mismatch")
    for row in changes:
        if row["status"] not in {"A", "M"} or row["new_mode"] != "100644":
            reasons.append("unsupported-change-kind-or-mode")
        elif row["old_mode"] not in ({"000000"} if row["status"] == "A" else {"100644"}):
            reasons.append("unsupported-old-mode")
    try:
        rows = path_model(review, paths, event, branch)
    except (ImportError, KeyError, ValueError, TypeError):
        rows = None
        reasons.append("path-model-unavailable")
    classification = "REVIEWED_PAPER_ONLY" if not reasons else "FULL"
    return {
        "proposed_shadow": classification,
        "reasons": sorted(set(reasons)),
        "workflow_path_model": rows,
        "skip_authorized": False,
        "actual_workflow_changed": False,
        "physical_gate_result": "NOT_RUN",
        "general_dependency_rich_test_parity": "NOT_ESTABLISHED",
        "identical_environment_review_candidates": list(ENV_REGRESSION_POTENTIAL),
    }


def pinned_file(repo, path, expected, entries):
    record = entries.get(path)
    if expected is None:
        return record is None
    if not record or record[1] != "blob" or record[0] not in {"100644", "100755"}:
        return False
    return digest(git(repo, "cat-file", "blob", record[2])) == expected


def inspect(repo, base, head, event, branch):
    review = load_review()
    base_kind, base_tree = exact_object(repo, base)
    head_kind, head_tree = exact_object(repo, head)
    raw, changes = raw_changes(repo, base_tree, head_tree)
    exact_range = (
        base == review["review_base"]
        and base_kind == head_kind == "commit"
        and subprocess.run(
            ["git", "-C", str(repo), "merge-base", "--is-ancestor", base, head],
            check=False, capture_output=True, timeout=30,
        ).returncode == 0
    )
    before, after = tracked(repo, base_tree), tracked(repo, head_tree)
    pins = review["closure_pins"] | review["resource_pins"]
    mismatches = sorted(
        p for p, sha in pins.items()
        if not (
            pinned_file(repo, p, sha, before) and pinned_file(repo, p, sha, after)
            and before.get(p) == after.get(p)
        )
    )
    # Exact reviewed paper bytes, not a path-name exemption. Any edit to the
    # source, import/reflection/resource access or tests needs a new review.
    for row in changes:
        path = row["path"]
        if path in review["reviewed_paper_pins"] and not pinned_file(
            repo, path, review["reviewed_paper_pins"][path], after
        ):
            mismatches.append(path)
    result = classify(
        review, changes, event=event, branch=branch, exact_range=exact_range,
        pin_mismatches=mismatches,
    )
    result.update({
        "schema": "oeal.physical-impact-shadow/1",
        "base": base, "head": head, "base_tree": base_tree, "head_tree": head_tree,
        "diff_sha256": digest(raw), "review_manifest_sha256": MANIFEST_SHA,
        "review_base": review["review_base"], "event": event, "branch": branch,
        "pinned_closure_count": len(review["closure_pins"]),
        "pinned_resource_count": len(review["resource_pins"]),
        "pin_mismatches": sorted(set(mismatches)), "changes": changes,
    })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--event", choices=["push", "pull_request", "workflow_dispatch"],
                        default="push")
    parser.add_argument("--branch", default="main")
    args = parser.parse_args()
    try:
        report = inspect(args.repo, args.base, args.head, args.event, args.branch)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        report = {
            "schema": "oeal.physical-impact-shadow/1", "proposed_shadow": "FULL",
            "skip_authorized": False, "actual_workflow_changed": False,
            "general_dependency_rich_test_parity": "NOT_ESTABLISHED",
            "physical_gate_result": "NOT_RUN", "error_type": type(exc).__name__,
        }
    print(canonical(report).decode())


if __name__ == "__main__":
    main()
