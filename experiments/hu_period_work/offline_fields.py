"""Embed all nine registered ANS files for an interactive report without network requests."""

import argparse
import base64
import json
from pathlib import Path

from period_scope import HERE, pinned, read, require, sha
from run_case import ATTACH, PAGE, PAGE_SHA, preserve
from verify_period import archived


def embed(page, answers):
    require(page.count(ATTACH) == 1 and 'id="native-archive"' not in page, "wrong offline template")
    require(len(answers) == 9, "expected nine complete fields")
    source = json.dumps(answers, allow_nan=False, separators=(",", ":"), sort_keys=True)
    require("<" not in source and ">" not in source, "unexpected archive content")
    section = '<script id="native-archive" type="application/json">' + source + "</script>"
    return page.replace(ATTACH, section + ATTACH).encode("utf-8")


def build(output, folder):
    pinned(PAGE, PAGE_SHA)
    archived(folder)
    h = read(folder / "manifest.json")
    ans = {
        r["key"]: base64.b64encode(
            (folder / "answers" / (r["key"] + ".ans.gz")).read_bytes()
        ).decode("ascii")
        for r in h["rows"]
        if "answer_gz" in r
    }
    content = embed(PAGE.read_text(encoding="utf-8"), ans)
    preserve(output, content)
    print(output, len(content), sha(output))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--evidence", type=Path, default=HERE / "evidence")
    a = p.parse_args()
    build(a.output, a.evidence)
