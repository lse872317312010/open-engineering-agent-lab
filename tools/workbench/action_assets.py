"""Restore immutable inputs and certified magnetic solutions on GitHub Actions."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zipfile import ZipFile

from catalog import CACHE, HERE, REPO, ROOT, restore, verify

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


def recover(item, files):
    """Copy only explicitly requested members. Never extract arbitrary paths."""
    digest = item["digest"]
    if not digest or not digest.startswith("sha256:"):
        raise ValueError("Missing GitHub archive digest")
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "artifact.zip"
        with path.open("wb") as stream:
            url = f"repos/{REPO}/actions/artifacts/{int(item['id'])}/zip"
            subprocess.run(["gh", "api", url], stdout=stream, check=True)
        verify(path, {"sha256": digest[7:]})
        with ZipFile(path) as archive:
            names = archive.namelist()
            for name, dest in files.items():
                if names.count(name) != 1:
                    raise ValueError(f"Missing or duplicate asset {name}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as src, dest.open("xb") as dst:
                    shutil.copyfileobj(src, dst)


def inputs():
    sources = json.loads((HERE / "sources.json").read_bytes())
    locked = {k: v for k, v in sources.items() if v["api"].startswith("actions/")}
    # The two permanent release assets are always fetched from their original IDs.
    name = SOURCES + "-" + hashlib.sha256(json.dumps(locked, sort_keys=True).encode()).hexdigest()
    item = previous(name)
    renew = True
    if item:
        recover(item, {k + ".zip": CACHE / (k + ".zip") for k in locked})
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

    refs = [r[0] for r in RUNS.values()] + [REVISION, BUILD]
    subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", *refs], check=True)
    for ref in refs:
        subprocess.run(["git", "cat-file", "-e", ref + "^{commit}"], check=True)


def build_solver():
    """Export the registered builder and exactly the evidence its contract pins."""
    src = Path(os.environ["RUNNER_TEMP"]) / "registered"
    builder = "experiments/hu_period_work/"

    def export(name):
        file = src / name
        file.parent.mkdir(exist_ok=True, parents=True)
        with file.open("wb") as stream:
            subprocess.run(["git", "show", f"{BUILD}:{name}"], check=True, stdout=stream)
        return file

    contract = json.loads(export(builder + "contract.json").read_bytes())
    for name in contract["pins"]:
        export(name)
    export(builder + "period_scope.py")
    script = export(builder + "build_solver.py")
    target = src.parent / "native"
    subprocess.run(["python", script, target, "--download", "--jobs", "4"], check=True)
    output("solver", target / "xfemm/cfemm/bin/femmcli")


def native_key():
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
        WORK / "requests.json",
        WORK / "motor.fem",
    ):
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
    item = None if os.environ.get("RECOMPUTE") == "true" else previous(key)
    if item:
        recover(item, {name: PROOF / name for name in NATIVE_FILES})
        audit()
        shutil.copyfile(PROOF / SOLUTIONS.name, SOLUTIONS)
    output("name", key)
    output("hit", str(bool(item)).lower())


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


if __name__ == "__main__":
    commands = {
        "inputs": inputs,
        "fetch": fetch,
        "solver": build_solver,
        "native": native,
        "certify": certify,
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=commands)
    commands[parser.parse_args().step]()
