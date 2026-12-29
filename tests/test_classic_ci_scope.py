"""Classic isolated paper specs use normal CI, not unrelated physical evidence."""

import re
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
NAMES = (
    "coupling-evidence", "energy-evidence", "p1-evidence",
    "p6-evidence", "refined-models", "unified-design",
)


def path_lists(name):
    text = (WORKFLOWS / f"{name}.yml").read_text()
    blocks = re.findall(r"    paths:\n((?:      - [^\n]+\n)+)", text)
    return [re.findall(r"      - '([^']+)'", block) for block in blocks]


def match(pattern, path):
    # Only the *, ** subset used by these workflow path fixtures.
    glob = "".join(
        ".*" if token == "**" else "[^/]*" if token == "*" else re.escape(token)
        for token in re.split(r"(\*\*|\*)", pattern)
    )
    return bool(re.fullmatch(glob, path)) or (
        pattern.startswith("**/") and match(pattern[3:], path)
    )


def selected(patterns, paths):
    for path in paths:
        included = False
        for pattern in patterns:
            if match(pattern.lstrip("!"), path):
                included = not pattern.startswith("!")
        if included:
            return True
    return False


class TestClassicCIScope(unittest.TestCase):
    def test_only_classic_standalone_specs_skip_unrelated_evidence(self):
        classic = ["examples/paper/classic_armstrong_delay.json"]
        coupled = [
            "src/oeal/models/pmsm.py",
            "pyproject.toml",
            "tests/conftest.py",
            "examples/ir/foc-experiment.json",
            "examples/p6-joint.json",
            "examples/paper/cd_choi.json",
        ]
        for name in NAMES:
            paths = path_lists(name)
            self.assertEqual(len(paths), 2, name)
            for patterns in paths:
                self.assertFalse(selected(patterns, classic), name)
                for path in coupled:
                    self.assertTrue(selected(patterns, [path]), (name, path))
                    self.assertTrue(selected(patterns, classic + [path]), (name, path))
        generic = path_lists("ci")
        self.assertEqual(len(generic), 2)
        for patterns in generic:
            self.assertTrue(selected(patterns, classic))
            self.assertTrue(selected(patterns, ["tests/test_classic_ci_scope.py"]))

    def test_isolated_thermal_clock_benchmark_does_not_trigger_physical_evidence(self):
        standalone = ["benchmarks/ab8_thermal_clock_alias.py"]
        physical = ["src/oeal/models/pmsm.py"]
        for name in ("coupling-evidence", "energy-evidence", "p6-evidence",
                     "refined-models", "thermal-endurance", "unified-design"):
            for patterns in path_lists(name):
                self.assertFalse(selected(patterns, standalone), name)
                self.assertTrue(selected(patterns, physical), name)
                self.assertTrue(selected(patterns, standalone + physical), name)
        for patterns in path_lists("ci"):
            self.assertTrue(selected(patterns, standalone))
