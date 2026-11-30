"""Check the GitHub Actions workflow policy for this repository."""

import re
from pathlib import Path

import yaml

PIN = re.compile(r"[\w.-]+/[\w.-]+(?:/[\w./-]+)?@[0-9a-f]{40}")


def check_nodes(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "uses" and (not isinstance(value, str) or not PIN.fullmatch(value)):
                yield f"uses must reference a full commit SHA: {value!r}"
            yield from check_nodes(value)
    elif isinstance(node, list):
        for item in node:
            yield from check_nodes(item)
    elif isinstance(node, str) and "ubuntu-latest" in node:
        yield "replace ubuntu-latest with ubuntu-24.04"


def main():
    root = Path(__file__).resolve().parents[1] / ".github" / "workflows"
    paths = sorted([*root.glob("*.yml"), *root.glob("*.yaml")])
    if not paths:
        raise SystemExit("No workflows found")
    errors = []
    for path in paths:
        try:
            workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (UnicodeError, yaml.YAMLError) as exc:
            errors.append(f"{path.name}: {exc}")
            continue
        if not isinstance(workflow, dict):
            errors.append(f"{path.name}: expected a workflow mapping")
            continue
        if not isinstance(workflow.get("permissions"), dict):
            errors.append(f"{path.name}: expected a top-level permissions mapping")
        errors.extend(f"{path.name}: {message}" for message in check_nodes(workflow))
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Validated {len(paths)} workflows")


if __name__ == "__main__":
    main()
