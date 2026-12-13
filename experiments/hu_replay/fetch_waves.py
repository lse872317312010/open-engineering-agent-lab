"""Restore one registered pair, block, or the full study from authenticated NPZ files.

Only uses the standard library. No remote files are executed. Restart the same
command after an interrupted transfer. Existing mismatched files are never replaced.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "https://raw.githubusercontent.com/lse872317312010/open-engineering-agent-lab/"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def subset(data, block, pair):
    check(len(data["records"]) == 104 and len(data["blocks"]) == 4, "incomplete registration")
    check(data["settings"] == {} and data["pair"] is None, "expected whole matrix")
    if block is None and pair is None:
        return data
    blocks = []
    keys = set()
    screen = Counter()
    for i, b in enumerate(data["blocks"]):
        if block is not None and block != i:
            continue
        parts = [p for p in b["pairs"] if pair is None or p["grids"][0] == pair]
        check(len(parts) == (3 if pair is None else 1), "pair coverage")
        for p in parts:
            for arm in ("pi", "hu_dual"):
                keys.update(p["arms"][arm]["cases"].values())
            screen[p["metrics"]["worst_rms_rad_s"]["screen"]] += 1
        blocks.append(dict(b, pairs=parts))
    entries = [e for e in data["records"] if e["row"]["key"] in keys]
    check(len(keys) == len(entries) == (10 if pair else 26) * len(blocks), "incorrect coverage")
    counts = {k: dict(total=0, joint_passes=0) for k in ("closed", "rails", "pwm")}
    for e in entries:
        r = e["row"]
        c = counts["closed" if "origin" not in r else "rails" if r["lock"] else "pwm"]
        c["total"] += 1
        c["joint_passes"] += int(r["joint_pass"])
    summary = dict(
        counts=counts,
        screen=dict(screen),
        raw_control_drift={},
        windows=sum(e["row"]["windows"] for e in entries),
        substeps=sum(e["row"]["edge_count"] for e in entries),
    )
    return dict(
        data,
        settings={} if block is None else dict(block=block),
        pair=pair,
        records=entries,
        blocks=blocks,
        summary=summary,
    )


def revision():
    pin = HERE / "SOURCE_REVISION"
    if pin.is_file():
        return pin.read_text().strip()
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()


def download(url, maximum):
    error = None
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "OEAL-pwm-replay/1"})
            with urllib.request.urlopen(req, timeout=90) as response:
                return response.read(maximum + 1)
        except (OSError, urllib.error.URLError) as e:
            error = e
    raise RuntimeError(f"Could not fetch {url}. Retry to resume.") from error


def write_new(path, payload):
    if path.exists():
        check(path.read_bytes() == payload, "different local file " + path.name)
        return
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(payload)
        os.link(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def run(args):
    folder = HERE / "evidence"
    index = json.loads((folder / "index.json").read_bytes())
    raw = (folder / "review.json").read_bytes()
    check(index["schema"] == "oeal.hu.replay.index.v1", "index version")
    check(sha(raw) == index["review_sha256"], "review digest")
    check(sha((HERE / "fixed-pwm.zip").read_bytes()) == index["app_sha256"], "application digest")
    study = subset(json.loads(raw), args.block, args.pair)
    pin = "local" if args.checkout else (args.revision or revision())
    check(args.checkout or re.fullmatch("[0-9a-f]{40}", pin), "expected a full commit SHA")
    out = args.out
    files = []
    for item in study["records"]:
        for kind, key in (("row", "trace"), ("aux", "file")):
            obj = item[kind]
            name = obj[key]
            check(re.fullmatch(r"[A-Za-z0-9_-]+(\.aux)?\.npz", name), "filename")
            spec = index["files"][name]
            check(spec["sha256"] == obj["sha256"], "index fingerprint " + name)
            check(0 < spec["size"] <= 12000000, "size limit")
            check(
                re.fullmatch(
                    r"hu_(angle|margin|refinement|replay)/evidence/(waves/)?[A-Za-z0-9_-]+(\.aux)?\.npz",
                    spec["path"],
                ),
                "unrecognized path",
            )
            files.append((name, spec))
    check(len({k for k, v in files}) == len(files), "duplicate filenames")
    total = sum(v["size"] for k, v in files)
    print(f"{len(files)} files, {total} bytes, {pin}", flush=True)
    if args.count:
        return
    out.mkdir(parents=True, exist_ok=True)
    wanted = {k for k, v in files} | {"review.json", "report.json"}
    check(all(p.name in wanted and not p.is_symlink() for p in out.iterdir()), "unrelated files")

    def fetch(item):
        name, spec = item
        dest = out / name
        rel = "experiments/" + spec["path"]
        if dest.exists():
            data = dest.read_bytes()
        elif args.checkout:
            data = (args.checkout / rel).read_bytes()
        else:
            data = download(SOURCE + pin + "/" + rel, spec["size"])
        check(len(data) == spec["size"] and sha(data) == spec["sha256"], "bad file " + name)
        if not dest.exists():
            write_new(dest, data)
        return name

    with ThreadPoolExecutor(args.jobs) as executor:
        for i, name in enumerate(executor.map(fetch, files), start=1):
            print(i, name, flush=True)

    def save(name, doc):
        write_new(out / name, (json.dumps(doc, separators=(",", ":")) + "\n").encode())

    save("report.json", {k: v for k, v in study.items() if k not in ("blocks", "summary")})
    save("review.json", study)
    select = "--sweep" if args.block is None else f"--block {args.block}"
    if args.pair:
        select += f" --pair {args.pair}"
    print(f'python fixed-pwm.zip --verify {select} --out "{out}" --expect evidence/review.json')


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    src = cli.add_mutually_exclusive_group()
    src.add_argument("--checkout", type=Path, help="local repository root, no network")
    src.add_argument("--revision", help="pinned commit SHA instead of SOURCE_REVISION or Git HEAD")
    cli.add_argument("--block", type=int, choices=range(4), help="default is all four")
    cli.add_argument("--pair", type=int, choices=(1, 2, 4), help="default is all adjacent pairs")
    cli.add_argument("--out", type=Path, default=Path("waves"))
    cli.add_argument("--jobs", type=int, default=3, choices=range(1, 5))
    cli.add_argument("--count", action="store_true", help="dry run, print exact download size")
    run(cli.parse_args())
