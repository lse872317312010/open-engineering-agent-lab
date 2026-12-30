"""Exercise the actual CI detector with a disposable Git index and no network."""

import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = "src/oeal/data/paper-experiments.json"
SHA = "a" * 40

# Use the workflow's actual Bash, replacing only Git base resolution/fetch.
# The diff itself uses real Git pathspec semantics against a disposable index.
SHELL_GIT = r"""
git() {
  printf '%s\n' "$1" >&2
  case "$1" in
    cat-file) [[ "$TEST_BASE_AVAILABLE" == yes ]];;
    fetch) [[ "$TEST_FETCH_OK" == yes ]];;
    diff)
      [[ "$2" == --quiet && "$3" == "$BASE_SHA" && "$4" == HEAD && "$5" == -- ]] ||
        return 2
      [[ "$TEST_DIFF_OK" == yes ]] || return 2
      shift 5
      command git diff --quiet -- "$@"
      ;;
    *) return 2;;
  esac
}
"""


def detector():
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    step = text.split("        id: native_view_changes\n", 1)[1]
    return textwrap.dedent(step.split("        run: |\n", 1)[1].split("\n      - name:", 1)[0])


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "Git and Bash required")
class CICatalogDispatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.pop("BASH_ENV", None)
        self.env["GIT_CONFIG_NOSYSTEM"] = "1"
        self.env["GIT_CONFIG_GLOBAL"] = os.devnull
        self.git("init", "-q")
        for path in (
            CATALOG,
            "src/oeal/foc.py",
            "pyproject.toml",
            ".github/workflows/ci.yml",
            "docs/historical-validation.md",
            "docs/unrelated.md",
        ):
            self.write(path, "before\n")
        self.git("add", "--", ".")

    def git(self, *args):
        subprocess.run(
            ["git", *args], cwd=self.root, env=self.env, check=True, capture_output=True,
        )

    def write(self, path, text="changed\n"):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def flags(self, *, event="push", base=SHA, available=True, fetch=False, diff=True):
        output = self.root / "result.txt"
        output.unlink(missing_ok=True)
        env = self.env | {
            "GITHUB_EVENT_NAME": event,
            "BASE_SHA": base,
            "GITHUB_OUTPUT": str(output),
            "TEST_BASE_AVAILABLE": "yes" if available else "no",
            "TEST_FETCH_OK": "yes" if fetch else "no",
            "TEST_DIFF_OK": "yes" if diff else "no",
        }
        run = subprocess.run(
            ["bash", "--noprofile", "--norc", "-c", SHELL_GIT + detector()],
            cwd=self.root, env=env, check=True, capture_output=True, text=True,
        )
        self.assertEqual(run.stdout, "")
        # cat-file stderr is already redirected by the workflow itself.
        return output.read_text(encoding="utf-8").splitlines(), run.stderr.splitlines()

    def test_catalog_only_and_mixed_core(self):
        self.write(CATALOG)
        self.assertEqual(self.flags()[0], ["run=false", "historical=false"])
        self.write("src/oeal/foc.py")
        self.assertEqual(self.flags()[0], ["run=true", "historical=true"])

    def test_catalog_deleted_and_renamed_unknown_source(self):
        (self.root / CATALOG).unlink()
        self.assertEqual(self.flags()[0], ["run=false", "historical=false"])
        new = "src/oeal/data/other-new.json"
        self.write(new)
        self.git("add", "-N", "--", new)
        self.assertEqual(self.flags()[0], ["run=true", "historical=true"])

    def test_catalog_with_dependency_or_workflow_edit(self):
        self.write(CATALOG)
        for path in ("pyproject.toml", ".github/workflows/ci.yml"):
            with self.subTest(path=path):
                self.write(path)
                self.assertEqual(self.flags()[0], ["run=true", "historical=true"])
                self.write(path, "before\n")

    def test_unrelated_docs_and_historical_fixture(self):
        self.write("docs/unrelated.md")
        self.assertEqual(self.flags()[0], ["run=false", "historical=false"])
        self.write("docs/historical-validation.md")
        self.assertEqual(self.flags()[0], ["run=false", "historical=true"])

    def test_manual_invalid_missing_or_zero_base_remains_fail_closed(self):
        self.write(CATALOG)
        for event, base in (
            ("workflow_dispatch", SHA), ("push", ""), ("push", "bad"), ("push", "0" * 40)
        ):
            with self.subTest(event=event, base=base):
                self.assertEqual(
                    self.flags(event=event, base=base),
                    (["run=true", "historical=true"], []),
                )

    def test_failed_base_fetch_and_failed_diff_remain_fail_closed(self):
        self.write(CATALOG)
        self.assertEqual(
            self.flags(available=False),
            (["run=true", "historical=true"], ["fetch"]),
        )
        self.assertEqual(
            self.flags(available=False, fetch=True),
            (["run=false", "historical=false"], ["fetch", "diff", "diff"]),
        )
        self.assertEqual(
            self.flags(diff=False),
            (["run=true", "historical=true"], ["diff", "diff"]),
        )


if __name__ == "__main__":
    unittest.main()
