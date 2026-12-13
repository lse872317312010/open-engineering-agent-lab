"""Verify or assemble the 104-record study without an external service."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from bind_replay import materialize
from isolates import require, sha
from release import APP, DEST, PLAN, PREV, ROOT, controls, pack


def read(path):
    return json.loads(path.read_bytes())


def encode(data):
    return (json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n").encode()


def link(src, dst):
    require(not dst.exists(), "duplicate path " + dst.name)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def flat(review):
    return {k: v for k, v in review.items() if k not in ("summary", "blocks")}


def checked_files(data):
    old = read(PREV / "evidence/index.json")
    require(old["review_sha256"] == PLAN["parent_review_sha256"], "source index mismatch")
    reused = old["files"]
    require(len(reused) == 32 and len(data["records"]) == 104, "wrong coverage")
    names = {}
    for item in data["records"]:
        row, aux = item["row"], item["aux"]
        key = row["key"]
        for ext, field, name in ((".npz", row, row["trace"]), (".aux.npz", aux, aux["file"])):
            require(
                name == key + ext and Path(name).name == name and name not in names,
                "duplicate or malformed filename",
            )
            parent = name in reused
            require(parent == (field is row and "origin" not in row), "mislabelled source")
            rel = reused[name]["path"] if parent else "hu_replay/evidence/waves/" + name
            path = Path(rel)
            require(
                len(path.parts) in (3, 4)
                and path.parts[0] in ("hu_angle", "hu_margin", "hu_refinement", "hu_replay")
                and path.parts[1] == "evidence"
                and ".." not in path.parts
                and path.suffix == ".npz",
                "invalid path in source index",
            )
            names[name] = dict(path=rel, sha256=field["sha256"])
    require(len(names) == 208 and set(reused) <= names.keys(), "coverage")
    return names


def join(parts, target):
    """Use all four independent reviews, followed by a full single-pass rescore."""
    combined = None
    blocks = []
    counts = {k: Counter() for k in ("closed", "pwm", "rails")}
    screens = Counter()
    windows = 0
    substeps = 0
    require(len(parts) == 4, "four blocks required")
    for i, folder in enumerate(parts):
        d = read(folder / "review.json")
        require(flat(d) == read(folder / "report.json"), "report/review mismatch")
        records = d.pop("records")
        b = d.pop("blocks")
        s = d.pop("summary")
        require(d.pop("settings") == {"block": i} and d["pair"] is None, "block order")
        require(len(b) == 1 and len(records) == 26, "incomplete block")
        require(not s["raw_control_drift"], "parent drift in strict archive")
        if combined is None:
            combined = dict(d, settings={}, records=[])
        require(d == {k: combined[k] for k in d}, "incompatible registrations")
        blocks.extend(b)
        for category, count in counts.items():
            count.update(s["counts"][category])
        screens.update(s["screen"])
        windows += s["windows"]
        substeps += s["substeps"]
        combined["records"].extend(records)
        for entry in records:
            for name in (entry["row"]["trace"], entry["aux"]["file"]):
                require(name == Path(name).name and name.endswith(".npz"), "filename")
                link(folder / name, target / name)
    summary = dict(
        counts={k: dict(v) for k, v in counts.items()},
        screen=dict(screens),
        raw_control_drift={},
        windows=windows,
        substeps=substeps,
    )
    combined.update(blocks=blocks, summary=summary)
    (target / "report.json").write_bytes(encode(flat(combined)))
    (target / "review.json").write_bytes(encode(combined))
    return combined


def verify_waves(folder, controls_on):
    subprocess.run(
        [sys.executable, "-B", str(APP), "--verify", "--sweep", "--out", str(folder)],
        check=True,
    )
    if controls_on:
        controls(folder)


def event_table(folder, test=False):
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        materialize(APP, tree)
        for filename in ("timeline.py", "test_timeline.py"):
            shutil.copyfile(ROOT / filename, tree / filename)
        env = os.environ | dict(
            PYTHONPATH=str(tree / "src"), OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1"
        )
        if test:
            subprocess.run(
                [sys.executable, "-B", "test_timeline.py"], cwd=tree, env=env, check=True
            )
        target = tree / "timeline.json"
        subprocess.run(
            [sys.executable, "-B", "timeline.py", str(folder.resolve()), str(target)],
            cwd=tree,
            env=env,
            check=True,
        )
        return target.read_bytes()


def catalog(review, folder, times):
    files = checked_files(review)
    for name, item in files.items():
        src = folder / name
        b = src.read_bytes()
        require(0 < len(b) < 12000000 and sha(b) == item["sha256"], "hash " + name)
        item["size"] = len(b)
        if not item["path"].startswith("hu_replay/"):
            original = ROOT.parent / item["path"]
            require(original.read_bytes() == b, "cannot reuse " + name)
    return dict(
        schema="oeal.hu.replay.index.v1",
        review_sha256=sha((folder / "review.json").read_bytes()),
        app_sha256=sha(APP.read_bytes()),
        timeline_sha256=sha(times),
        files=files,
    )


def publish(parts, dest):
    require(not dest.exists(), "output already exists")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)
        review = join(parts, work)
        verify_waves(work, False)
        times = event_table(work)
        index = catalog(review, work, times)
        release = work / "evidence"
        (release / "waves").mkdir(parents=True)
        for name, item in index["files"].items():
            if item["path"].startswith("hu_replay/"):
                shutil.copyfile(work / name, release / "waves" / name)
        (release / "index.json").write_text(json.dumps(index, indent=2) + "\n")
        shutil.copyfile(work / "review.json", release / "review.json")
        (release / "timeline.json").write_bytes(times)
        release.rename(dest)


def verify(dest):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        link(dest / "review.json", work / "review.json")
        review = read(work / "review.json")
        (work / "report.json").write_bytes(encode(flat(review)))
        expected = set()
        for name, item in checked_files(review).items():
            if item["path"].startswith("hu_replay/"):
                src = dest / "waves" / name
                expected.add(src)
            else:
                src = ROOT.parent / item["path"]
            link(src, work / name)
        require(set((dest / "waves").iterdir()) == expected, "missing or unexpected local files")
        times = (dest / "timeline.json").read_bytes()
        require(catalog(review, work, times) == read(dest / "index.json"), "stale manifest")
        verify_waves(work, True)
        require(event_table(work, True) == times, "stale timeline")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-blocks", nargs=4, type=Path, metavar="BLOCK")
    parser.add_argument("--dest", type=Path, default=DEST)
    opts = parser.parse_args()
    require(APP.read_bytes() == pack(), "solver drift")
    if opts.from_blocks:
        publish(opts.from_blocks, opts.dest)
    verify(opts.dest)
