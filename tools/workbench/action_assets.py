"""Restore immutable inputs and certified magnetic solutions on GitHub Actions."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zipfile import ZipFile

from catalog import CACHE, HERE, REPO, ROOT, restore, verify
from site_snapshot import recover_site

BUILD = "d3c5f8ff10a6bdbf576d7f0373120751bd2f9e9e"
WORK = ROOT / "outputs/workbench-analysis/replay"
PROOF = ROOT / "outputs/workbench-native"
SOLUTIONS = HERE / "data/replay-magnetic.json"
SOURCES = "OEAL-workbench-inputs"
WORKFLOW = ".github/workflows/workbench-assets.yml"
NATIVE_FILES = ("replay-magnetic.json", "browser-check.json", "build.json", "origin.json")


def output(key, value):
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf8") as stream:
        print(f"{key}={value}", file=stream)


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/actions/{path}"]))


def previous(name):
    """Only consume artifacts from this repository's own trusted build workflow."""
    items = api(f"artifacts?per_page=100&name={name}")["artifacts"]
    for item in sorted(items, key=lambda a: a["id"], reverse=True):
        if item["expired"] or item["name"] != name:
            continue
        ref = item.get("workflow_run") or {}
        if ref.get("head_branch") not in {"main", "feature/oeal-workbench"}:
            continue
        run = api(f"runs/{ref['id']}")
        if (
            run["path"] == WORKFLOW
            and run["event"] in {"push", "workflow_dispatch"}
            and run["head_repository"]["full_name"] == REPO
            and run["head_sha"] == ref["head_sha"]
        ):
            print(f"Using {name} from {run['html_url']}, expires {item['expires_at']}")
            return item
    return None


def download(item, path, *, release=False):
    digest = item["digest"]
    if not digest or not digest.startswith("sha256:"):
        raise ValueError("Missing GitHub archive digest")
    asset = int(item["id"])
    if release:
        args = [f"repos/{REPO}/releases/assets/{asset}", "-H", "Accept: application/octet-stream"]
    else:
        args = [f"repos/{REPO}/actions/artifacts/{asset}/zip"]
    with path.open("xb") as stream:
        subprocess.run(["gh", "api", *args], stdout=stream, check=True)
    verify(path, {"sha256": digest[7:]})


def recover(item, files, *, release=False):
    """Copy only explicitly requested members. Never extract arbitrary paths."""
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "artifact.zip"
        download(item, path, release=release)
        with ZipFile(path) as archive:
            names = archive.namelist()
            for name, dest in files.items():
                if not re.fullmatch(r"[\w.-]+\.(zip|json)", name) or names.count(name) != 1:
                    raise ValueError(f"Missing or duplicate asset {name}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as src, dest.open("xb") as dst:
                    shutil.copyfileobj(src, dst)


def from_release(locked):
    """Restore only identical versions. New inputs still need their own source IDs."""
    release = json.loads((HERE / "input_release.json").read_bytes())
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "sources.json"
        download(release["manifest"], path, release=True)
        old = json.loads(path.read_bytes())
    files = {
        k + ".zip": CACHE / (k + ".zip")
        for k, meta in locked.items()
        if k in old and old[k]["api"].startswith("actions/") and old[k]["sha256"] == meta["sha256"]
    }
    if files:
        recover(release["archive"], files, release=True)
    print(f"Restored {len(files)}/{len(locked)} pinned ZIPs from {release['url']}")
    return len(files)


def inputs():
    sources = json.loads((HERE / "sources.json").read_bytes())
    if any(not re.fullmatch(r"[a-zA-Z0-9_-]+", key) for key in sources):
        raise ValueError("Invalid source ZIP name")
    locked = {k: v for k, v in sources.items() if v["api"].startswith("actions/")}
    # The two permanent release assets are always fetched from their original IDs.
    name = SOURCES + "-" + hashlib.sha256(json.dumps(locked, sort_keys=True).encode()).hexdigest()
    item = previous(name)
    if item and os.getenv("VERIFY_RELEASE") != "true":
        recover(item, {k + ".zip": CACHE / (k + ".zip") for k in locked})
        output("source", "GitHub Actions")
    else:
        restored = from_release(locked)
        output("source", f"GitHub Release ({restored}/{len(locked)})")
    renew = not item
    if item:
        expiry = datetime.fromisoformat(item["expires_at"].replace("Z", "+00:00"))
        renew = expiry < datetime.now(timezone.utc) + timedelta(days=30)
    for key, meta in sources.items():
        restore(key, meta, True)
    print(f"Verified {len(sources)} input digests, including {len(locked)} expiring archives")
    output("name", name)
    output("renew", str(renew).lower())


def fetch():
    from prepare_control import RUNS
    from prepare_motor import REVISION

    refs = [r[0] for r in RUNS.values()] + [REVISION]
    subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", *refs], check=True)
    for ref in refs:
        subprocess.run(["git", "cat-file", "-e", ref + "^{commit}"], check=True)


def build_solver():
    """Export the registered builder and exactly the evidence its contract pins."""
    src = Path(os.environ["RUNNER_TEMP"]) / "registered"
    builder = "experiments/hu_period_work/"

    # The research branch also contains gigabytes of unrelated studies. Fetch its tree
    # and only materialize the files checked by period_scope, on native builds only.
    def git(*args):
        subprocess.run(["git", "-C", src, *args], check=True)

    src.mkdir()
    git("init", "-q")
    git("remote", "add", "origin", f"https://github.com/{REPO}.git")
    git("config", "remote.origin.promisor", "true")
    git("config", "remote.origin.partialclonefilter", "blob:none")
    git("fetch", "--filter=blob:none", "--no-tags", "--depth=1", "origin", BUILD)
    git("checkout", BUILD, "--", builder + "contract.json")
    contract = json.loads((src / builder / "contract.json").read_bytes())
    script = src / builder / "build_solver.py"
    git(
        "checkout",
        BUILD,
        "--",
        builder + "build_solver.py",
        builder + "period_scope.py",
        *contract["pins"],
    )
    target = src.parent / "native"
    subprocess.run(["python", script, target, "--download", "--jobs", "4"], check=True)
    output("solver", target / "xfemm/cfemm/bin/femmcli")


def recipe():
    digest = hashlib.sha256(BUILD.encode())
    for file in (
        HERE / "prepare_motor.py",
        HERE / "replay_inputs.py",
        HERE / "solve_replay.py",
        HERE / "compress_replay.py",
        HERE / "prepare_replay.py",
        HERE / "verify_replay_data.cjs",
        HERE / "replay_data.js",
        HERE / "requirements.txt",
        HERE / "sources.json",
        ROOT / "src/oeal/transforms.py",
    ):
        digest.update(hashlib.sha256(file.read_bytes().replace(b"\r\n", b"\n")).digest())
    return digest


def native_key():
    digest = recipe()
    for file in (WORK / "requests.json", WORK / "motor.fem"):
        digest.update(hashlib.sha256(file.read_bytes()).digest())
    return "OEAL-workbench-native-" + digest.hexdigest()


def audit():
    report = json.loads((PROOF / "browser-check.json").read_bytes())
    expected = {"runs": 52, "frames": 14820, "distinct_inputs": 13657, "elements": 562130310}
    if any(report[k] != v for k, v in expected.items()) or not (
        0 <= report["max_vector_error_t"] <= 1e-4 and 0 <= report["rms_vector_error_t"] <= 1e-4
    ):
        raise ValueError("Native replay failed the full field audit")
    origin = json.loads((PROOF / "origin.json").read_bytes())
    if origin["name"] != native_key():
        raise ValueError("Native input fingerprint differs")
    verify(PROOF / SOLUTIONS.name, origin)


def native():
    key = native_key()
    approved = (
        os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.environ.get("RECOMPUTE") == "true"
    )
    item = None if approved else previous(key)
    if not approved:
        if item:
            recover(item, {name: PROOF / name for name in NATIVE_FILES})
        elif os.environ.get("RESTORE_VERIFIED_SITE") == "true":
            recover_site(PROOF, WORK, recipe().hexdigest(), key)
        else:
            raise SystemExit(
                "::error::No certified magnetic solution for these inputs. No solver was started. "
                "Only use manual recompute after reserving a full build window."
            )
        audit()
        SOLUTIONS.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PROOF / SOLUTIONS.name, SOLUTIONS)
    output("name", key)
    output("hit", str(not approved).lower())


def certify():
    PROOF.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SOLUTIONS, PROOF / SOLUTIONS.name)
    shutil.copyfile(WORK / "browser-check.json", PROOF / "browser-check.json")
    shutil.copyfile(Path(os.environ["RUNNER_TEMP"]) / "native/build.json", PROOF / "build.json")
    origin = {
        "name": native_key(),
        "sha256": hashlib.sha256(SOLUTIONS.read_bytes()).hexdigest(),
        "commit": os.environ["GITHUB_SHA"],
        "run": os.environ["GITHUB_RUN_ID"],
        "builder": BUILD,
    }
    (PROOF / "origin.json").write_text(json.dumps(origin, indent=2) + "\n", encoding="utf8")
    audit()


def summary():
    report = json.loads((PROOF / "browser-check.json").read_bytes())
    origin = json.loads((PROOF / "origin.json").read_bytes())
    release = json.loads((HERE / "input_release.json").read_bytes())
    reuse = "复用已校验场解" if os.environ["NATIVE_HIT"] == "true" else "重新求解"
    if "site_version" in origin:
        reuse = f"复用 Site 第 {origin['site_version']} 版的已验收场解"
        source = origin["url"]
    else:
        source = f"https://github.com/{REPO}/actions/runs/{origin['run']}"
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf8") as stream:
        print("## OEAL 工作台资产验收\n", file=stream)
        print(
            f"[离线工作台与图集]({os.environ['OFFLINE_URL']}) · "
            f"[站点更新包]({os.environ['SITE_URL']}) · "
            f"[重建数据]({os.environ['DATA_URL']}) · "
            f"[长期实验源包]({release['url']})\n",
            file=stream,
        )
        print("| 校验项 | 结果 |\n| --- | --- |", file=stream)
        print(
            f"| 实验输入 | {os.environ['INPUT_SOURCE']} 和原始 Release，52 份 SHA-256 通过 |",
            file=stream,
        )
        print("| 站点 | 8 个模块、41 份专题报告、13 组补充实验、681 张原始表 |", file=stream)
        print(
            f"| 联动回放 | {report['runs']} 组，共 {report['frames']:,} 帧，间隔 50 µs |",
            file=stream,
        )
        print(
            f"| 磁场核对 | [{reuse}]({source})，完整校验 {report['elements']:,} 个单元 |",
            file=stream,
        )
        print(f"| 磁密矢量最大误差 | {report['max_vector_error_t'] * 1e6:.6f} µT |", file=stream)
        print(f"| 磁密矢量均方根误差 | {report['rms_vector_error_t'] * 1e6:.6f} µT |", file=stream)
        print("\n误差参照原生 xFEMM 数值解。站点更新包尚未部署。", file=stream)


if __name__ == "__main__":
    commands = {
        "inputs": inputs,
        "fetch": fetch,
        "solver": build_solver,
        "native": native,
        "certify": certify,
        "summary": summary,
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=commands)
    commands[parser.parse_args().step]()
