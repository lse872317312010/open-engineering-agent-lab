"""Project the source-bound supplemental summaries into a single per-DOI index."""

import argparse
import json

from package_check import DOIS, REV, ROOT, digest, need

DATA = {
    "zhang": (
        "2075-1702/13/7/573",
        "zhang/output/summary.json",
        ["zhang/output"],
        ["zhang/rounding.json", "zhang/output/coverage.json", "zhang/output/lean.json"],
        ["continuous_runs", "digital_runs", "whole_raw_sha256", "ledger_by_case", "cases"],
        "Ideal-torque study only. The rig delay, angle feedback, "
        "damping and physical current loop are unidentified.",
    ),
    "liu": (
        "1996-1073/17/12/2974",
        "liu/evidence/summary.json",
        ["liu/native"],
        ["liu/evidence/ledger.json.xz", "liu/evidence/result.json", "liu/lean.json"],
        [
            "trajectories",
            "ticks",
            "gate_intervals",
            "native_substeps",
            "ledger_object_sha256",
            "exact_windows",
            "exact_ticks",
            "retained_streams_sha256",
            "max_abs_load_deltas",
            "load_windows_s",
            "full_windows_s",
            "comparisons",
            "panel_d",
        ],
        "Backward differences are conditional. Only selected states, "
        "gate intervals and diagnostics are retained at full resolution.",
    ),
    "wang": (
        "2076-3417/15/10/5476",
        "wang/evidence/summary.json",
        ["wang/evidence", "wang/observer/evidence"],
        ["wang/observer/evidence/result.json", "wang/evidence/wang/result.json"],
        ["runs", "stored_rows", "ledger_object_sha256", "sensitivity", "direct_max_abs"],
        "Packet and balanced-input studies cannot establish author gains, "
        "Eq. 28 wiring or the vibration response of the six-axis platform.",
    ),
    "kahsay": (
        "1996-1073/18/8/1914",
        "kahsay/output/result.json",
        ["kahsay/output"],
        [
            "kahsay/output/bounds.json",
            "kahsay/output/calibration.json",
            "kahsay/output/separated.npz",
        ],
        [
            "native_runs",
            "rows",
            "ledger",
            "max_native_vs_oracle_pu",
            "fig9b_area_s",
            "conditional_tau_s",
            "eq25_gap_bounds_motor_speed",
        ],
        "Command derived from Fig. 9b. This panel is excluded from held-out comparisons. "
        "The observer and comparator gains are hypotheses.",
    ),
}


def count_rows(path):
    with path.open("rb") as f:
        return sum(1 for _ in f) - 1


def create():
    papers = {}
    for name, (url, summary, dirs, related, keys, limits) in DATA.items():
        data = json.loads((ROOT / summary).read_bytes())
        doi = data["doi"]
        need(data.get("scientific_acceptance", data.get("acceptance")) == "not_evaluated", doi)
        files = sorted(f for directory in dirs for f in (ROOT / directory).rglob("*.csv"))
        extra = dict()
        if name == "wang":
            observer = json.loads((ROOT / related[0]).read_bytes())
            extra["observer"] = {k: observer[k] for k in ("ledger", "cases", "scope", "conclusion")}
        papers[doi] = dict(
            doi=doi,
            name=name,
            url="https://www.mdpi.com/" + url,
            readme=f"{name}/README.md",
            verify_from_checkout=f'python "$A/verify.py" --paper {name}',
            scope=data["scope"],
            limits=limits,
            evidence_level="model_simulated",
            author_reproduction=False,
            hardware_experiment=False,
            scientific_acceptance="not_evaluated",
            closed_loop_admission="blocked_experimental_binding_only",
            summary=summary,
            summary_sha256=digest(ROOT / summary),
            attachments={p: digest(ROOT / p) for p in related},
            csv_directories=dirs,
            csv_files=len(files),
            csv_rows=sum(map(count_rows, files)),
            measures={k: data[k] for k in keys},
            **extra,
        )
    need(set(papers) == DOIS, "no full DOI set")
    return dict(
        main=REV,
        source="https://github.com/lse872317312010/open-engineering-agent-lab",
        note="Retained CSV counts exclude the legacy direct-speed comparator. "
        "Supplementary evidence only. No production admission change.",
        csv_files=sum(p["csv_files"] for p in papers.values()),
        csv_rows=sum(p["csv_rows"] for p in papers.values()),
        papers=papers,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = create()
    content = (json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()
    target = ROOT / "results.json"
    if args.verify:
        need(content == target.read_bytes(), "supplementary results mismatch")
    else:
        with target.open("xb") as stream:
            stream.write(content)
    print(digest(target), target.name, result["csv_files"], result["csv_rows"])
