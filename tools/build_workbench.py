"""Build a portable, offline OEAL workbench. Use --refresh for GitHub data."""

import argparse
import csv
import json
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tools" / "workbench"
FMU = ROOT / "evidence/reviews/2026-12-13/fmu"
REPO = "lse872317312010/open-engineering-agent-lab"


def run(*args):
    return subprocess.check_output(args, cwd=ROOT, encoding="utf8", timeout=120).strip()


def github(path):
    return json.loads(run("gh", "api", f"repos/{REPO}/{path}"))


def pages(path):
    return sum(json.loads(run("gh", "api", "--paginate", "--slurp", f"repos/{REPO}/{path}")), [])


def snapshot():
    heads = {b["name"]: b["commit"]["sha"] for b in pages("branches?per_page=100")}
    opened = pages("pulls?per_page=100")
    closed = pages("pulls?state=closed&per_page=100")
    parents = {p["head"]["ref"]: p["number"] for p in opened}

    def detail(p):
        n = p["number"]
        a = github(f"pulls/{n}")
        h, b = a["head"], a["base"]
        if (
            a["state"] != "open"
            or h["sha"] != p["head"]["sha"]
            or heads.get(h["ref"], h["sha"]) != h["sha"]
        ):
            raise ValueError(f"PR #{n} changed during collection. Retry.")
        merge = subprocess.run(
            ["git", "merge-tree", "--write-tree", "--name-only", heads[b["ref"]], h["sha"]],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf8",
            timeout=60,
        )
        if merge.returncode not in (0, 1):
            raise RuntimeError(merge.stderr)
        conflicts = merge.stdout.split("\n\n")[0].splitlines()[1:]
        checks = github(f"commits/{h['sha']}/check-runs?per_page=100")
        jobs = checks["check_runs"]
        if len(jobs) != checks["total_count"]:
            raise ValueError(f"Incomplete checks for #{n}")
        ok = sum(j["conclusion"] == "success" for j in jobs)
        skip = sum(j["conclusion"] == "skipped" for j in jobs)
        other = [
            j["name"] + " / " + str(j["conclusion"] or j["status"])
            for j in jobs
            if j["conclusion"] not in ("success", "skipped")
        ]
        return dict(
            n=n,
            title=a["title"],
            branch=h["ref"],
            sha=h["sha"],
            base=b["ref"],
            parent=parents.get(b["ref"]),
            conflicts=conflicts,
            draft=a["draft"],
            ok=ok,
            skip=skip,
            other=other,
            files=a["changed_files"],
            plus=a["additions"],
            minus=a["deletions"],
            updated=a["updated_at"],
        )

    with ThreadPoolExecutor(4) as pool:
        prs = list(pool.map(detail, reversed(opened)))
    branches = []
    for name, sha in sorted(heads.items()):
        if name == "main" or name in parents:
            continue
        related = [p for p in closed if p["head"]["ref"] == name]
        title = run("git", "show", "-s", "--format=%s", sha)
        counts = run(
            "git", "rev-list", "--left-right", "--count", heads["main"] + "..." + sha
        ).split()
        branches.append(
            dict(
                name=name,
                sha=sha,
                title=title,
                behind=int(counts[0]),
                ahead=int(counts[1]),
                history=[
                    [p["number"], bool(p["merged_at"]), p["head"]["sha"] == sha] for p in related
                ],
            )
        )
    return dict(
        time=datetime.now().astimezone().isoformat(timespec="minutes"),
        main=heads["main"],
        prs=prs,
        branches=branches,
        closed=[[p["number"], p["title"]] for p in closed if not p["merged_at"]],
    )


def waves():
    fixture = json.loads((FMU / "shared/fixture.json").read_text())
    result = {}
    for host in ("fmpy", "simulink"):
        for suffix in ("", "-delayed"):
            name = host + suffix
            with (FMU / "shared" / f"{name}.csv").open() as f:
                rows = csv.reader(f)
                if next(rows) != ["time_s", "vq_v", "id_a", "iq_a", "shaft_nm"]:
                    raise ValueError(name)
                data = [[float(v) for v in row] for row in rows]
            if len(data) != fixture["ticks"] + 1 or any(
                len(r) != 5
                or not all(map(math.isfinite, r))
                or abs(r[0] - i * fixture["dt_s"]) > 1e-14
                for i, r in enumerate(data)
            ):
                raise ValueError(f"Invalid time axis or sample in {name}")
            result[name] = data
    return result


def analysis_code():
    """Inline the offline dependencies. No fetch() or ES modules over file://."""
    src = (HERE / "analysis.js").read_text("utf8")
    license_text = (HERE / "vendor/fft.LICENSE").read_text("utf8")
    kernel = (HERE / "vendor/fft.js").read_text("utf8")
    src = src.replace("/*FFT_KERNEL*/", "/* fft.js 4.0.4\n" + license_text + "*/\n" + kernel)
    for marker, filename in [
        ("PLOTS", "plot"),
        ("TIME_VIEWS", "time"),
        ("BODE_VIEW", "bode"),
        ("FIELD_VIEWS", "fields"),
        ("MAP_VIEW", "map"),
        ("REPLAY_VIEW", "replay"),
        ("REPLAY_DATA", "replay_data"),
        ("REPLAY_PLOTS", "replay_plots"),
        ("REPLAY_EXPORT", "replay_export"),
    ]:
        src = src.replace("/*" + marker + "*/", (HERE / (filename + ".js")).read_text("utf8"))
    components = [
        "numerics",
        "compare-data",
        "compare-sim",
        "compare-model",
        "compare-plot",
        "compare-ui",
    ]
    return "\n;\n".join([(HERE / f"{part}.js").read_text("utf8") for part in components] + [src])


def validate_replay(data):
    """Reject partial field batches, mismatched clocks and broken offline references."""
    motor, replay, induction = data["motor"], data["replay"], data["induction"]
    tracks = [t for t in motor["traces"] if t["kind"] == "motion"]
    cases, fields = replay["cases"], induction["runs"]
    if (
        len(tracks) != 52
        or len(cases) != len(tracks)
        or set(fields) != set(map(str, range(len(tracks))))
    ):
        raise ValueError("Expected paired control, magnetic and thermal data for all 52 runs")
    if (replay["n"], replay["dt"]) != (285, 50e-6):
        raise ValueError("Unexpected linked replay clock")
    if (
        replay["table"] != motor["map"]["sha256"]
        or induction["model"] != motor["map"]["model_sha256"]
    ):
        raise ValueError("The replay and motor map must use the same model and sample table")
    required = {replay["spline"], replay["thermal"]["data"], replay["thermal"]["mesh"]}
    if not induction["meshes"]:
        raise ValueError("Missing magnetic mesh")
    for mesh in induction["meshes"]:
        if not 0 <= mesh["max_error_t"] <= 1e-4:
            raise ValueError("Magnetic field exceeds the 0.1 mT error limit")
        required.update([mesh["id"], mesh["basis"]])
    for i, (track, case) in enumerate(zip(tracks, cases, strict=True)):
        field = fields[str(i)]
        if (
            track["n"] != replay["n"]
            or track["sha256"] != case["trace"]
            or track["sha256"] != field["trace"]
            or track["joint_pass"] != case["gate"]["joint_pass"]
        ):
            raise ValueError(f"Unmatched field and trace {i}")
        required.update([track["data"], case["data"], field["data"]])
    missing = required.difference(data["embedded"])
    if missing:
        raise ValueError(f"Missing replay assets: {sorted(missing)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--refresh", action="store_true")
    mode.add_argument(
        "--check", action="store_true", help="Check the offline build without writing"
    )
    args = parser.parse_args()
    required = ("control", "fields", "embedded", "motor", "traces", "replay", "replay-magnetic")
    missing = [name for name in required if not (HERE / "data" / (name + ".json")).is_file()]
    if missing:
        raise SystemExit(
            "Missing workbench data: "
            + ", ".join(missing)
            + ". Download OEAL-workbench-data from a verified workbench-assets run "
            "and extract it at the repository root. See tools/workbench/README.md."
        )
    source = HERE / "snapshot.json"
    if args.refresh:
        run("git", "fetch", "--no-tags", "origin")
        data = snapshot()
        source.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    data = json.loads(source.read_text("utf8"))
    data["guide"] = (HERE / "README.md").read_text("utf8")
    data["waves"] = waves()
    data["catalog"] = json.loads((HERE / "catalog.json").read_text("utf8"))
    data["control"] = json.loads((HERE / "data/control.json").read_text("utf8"))
    data["science"] = json.loads((HERE / "data/fields.json").read_text("utf8"))
    data["embedded"] = json.loads((HERE / "data/embedded.json").read_text("ascii"))
    data["motor"] = json.loads((HERE / "data/motor.json").read_text("utf8"))
    data["embedded"].update(data["motor"].pop("embedded"))
    data["traces"] = json.loads((HERE / "data/traces.json").read_text("utf8"))
    data["embedded"].update(data["traces"].pop("embedded"))
    for name, source_file in (("replay", "replay"), ("induction", "replay-magnetic")):
        data[name] = json.loads((HERE / f"data/{source_file}.json").read_text("ascii"))
        data["embedded"].update(data[name].pop("embedded"))
    validate_replay(data)
    html = (HERE / "index.html").read_text("utf8")
    html = html.replace("/*EXPERIMENTS*/", (HERE / "experiments.js").read_text("utf8"))
    html = html.replace("/*ANALYSIS*/", analysis_code())
    css = "\n".join(
        (HERE / name).read_text("utf8")
        for name in (
            "analysis.css",
            "replay.css",
            "compare-ui.css",
            "compare-plot.css",
            "compare-model.css",
        )
    )
    html = html.replace("/*ANALYSIS_CSS*/", css)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    result = html.replace("/*DATA*/", payload)
    target = ROOT / "reports/workbench.html"
    if args.check:
        if not target.is_file() or target.read_text("utf8") != result:
            raise SystemExit("Stale workbench. Run python tools/build_workbench.py")
        print("Offline workbench is current.")
    else:
        target.write_text(result, "utf8", newline="\n")


if __name__ == "__main__":
    main()
