"""Offline dispatch policy witness; requires PyYAML, never starts Actions."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml


def pattern_regex(pattern: str) -> str:
    """Translate the limited GitHub glob subset used by the checked workflows."""
    parts = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            parts.append("(?:.*/)?")
            i += 3
            continue
        if pattern.startswith("**", i):
            parts.append(".*")
            i += 2
            continue
        char = pattern[i]
        if char == "*":
            parts.append("[^/]*")
        elif char == "?":
            parts.append("[^/]")
        elif char == "[":
            end = pattern.index("]", i)
            parts.append(pattern[i:end + 1])
            i = end
        elif char in "+\\":  # Fail closed for another GitHub glob operator/escape.
            raise ValueError(f"Unsupported pattern: {pattern}")
        else:
            parts.append(re.escape(char))
        i += 1
    return "^" + "".join(parts) + "$"


def selected(value: str, patterns: list[str]) -> bool:
    allow = False
    for pattern in patterns:
        negative = pattern.startswith("!")
        if re.match(pattern_regex(pattern[1:] if negative else pattern), value):
            allow = not negative
    return allow


def load(root: Path) -> dict:
    files = root.joinpath(".github/workflows").glob("*.yml")
    return {file.name: yaml.load(file.read_text(), Loader=yaml.BaseLoader) for file in files}


def runs(workflows: dict, event: str, branch: str, paths: list[str]) -> set[str]:
    result = set()
    for name, doc in workflows.items():
        trigger = doc["on"]
        if not isinstance(trigger, dict):
            raise ValueError(f"Unsupported event config: {name}")
        if event not in trigger:
            continue
        config = trigger[event] or {}
        if config.get("branches") and not selected(branch, config["branches"]):
            continue
        if config.get("branches-ignore") or config.get("paths-ignore"):
            raise ValueError(f"Unsupported ignore syntax: {name}")
        if config.get("paths") and not any(selected(p, config["paths"]) for p in paths):
            continue
        result.add(name)
    return result


def check(workflows: dict) -> None:
    scope = {"ci.yml", "thermal-observation.yml", "msl-identification-robustness.yml"}
    # Existing specialized PR/manual workflows are not dual-trigger campaigns.
    exceptions = {
        "joint-fmi.yml", "openmodelica-interop.yml",
        "t3-current-loop-evidence.yml", "hu-fscd-formal.yml",
    }
    assert workflows, "No workflows"
    for name, doc in workflows.items():
        ev = doc["on"]
        for event in ("push", "pull_request"):
            if event in ev:
                assert ev[event] and ev[event].get("paths"), (name, event)
        if "push" in ev and "pull_request" in ev:
            assert ev["push"].get("branches") == ["main"], name
            assert "workflow_dispatch" in ev, name
        if any(event in ev for event in ("push", "pull_request")):
            job_scoped = name == "workbench-assets.yml" and all(
                "concurrency" in job for job in doc.get("jobs", {}).values()
            ) and bool(doc.get("jobs"))
            assert "concurrency" in doc or name in exceptions or job_scoped, name
    for event in ("push", "pull_request"):
        assert runs(workflows, event, "main", ["src/oeal/thermal_observation.py"]) == scope
    catalog = "src/oeal/data/paper-experiments.json"
    physical = {
        "coupling-evidence.yml", "cyclic-mismatch.yml", "energy-evidence.yml",
        "fmi-host.yml", "fmi-servo.yml", "joint-robustness.yml", "p6-evidence.yml",
        "refined-models.yml", "thermal-endurance.yml", "unified-design.yml",
    }
    for event in ("push", "pull_request"):
        assert runs(workflows, event, "main", [catalog]) == {"ci.yml"}
        for dependency in ("src/oeal/foc.py", "src/oeal/transforms.py",
                           "src/oeal/data/unknown-new.json", "src/oeal/unknown-new.py",
                           "pyproject.toml"):
            required = runs(workflows, event, "main", [dependency])
            assert physical <= required, (event, dependency, required)
            assert required == runs(workflows, event, "main", [catalog, dependency])
    assert not runs(workflows, "push", "dot/ci-scope-check", ["src/oeal/foc.py"])
    core = runs(workflows, "pull_request", "main", ["src/oeal/foc.py"])
    assert {"ci.yml", "p1-evidence.yml", "p6-evidence.yml"} <= core
    assert not runs(workflows, "push", "main", ["docs/non-architecture-note.md"])
    for label, event, branch, paths in (
        ("thermal source", "push", "main", ["src/oeal/thermal_observation.py"]),
        ("thermal PR", "pull_request", "main", ["src/oeal/thermal_observation.py"]),
        ("feature push", "push", "dot/ci-scope-check", ["src/oeal/foc.py"]),
        ("feature PR", "pull_request", "main", ["src/oeal/foc.py"]),
        ("FMI pin", "push", "main", ["src/oeal/backends/fmi_joint.py"]),
        ("shared dependency", "push", "main", ["pyproject.toml"]),
    ):
        print(f"{label}: {len(runs(workflows, event, branch, paths))}")
    print("Offline dispatch assertions passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path("."))
    check(load(parser.parse_args().root))
