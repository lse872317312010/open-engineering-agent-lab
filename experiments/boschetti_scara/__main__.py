"""Offline OEAL replay with a read-only, byte-for-byte verification mode."""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from benchmarks import paper_replay_evidence as ev
from oeal.ir import document_hash
from oeal.paper_source import read_json

from . import cases, model
from .reference import require

BASE = "83b1d5979d25245c1b502a1c8b1b190599795238"
HERE = model.HERE
ROOT = HERE.parents[1]
CORE = "2bc60a72bca51e0c671b116f33280724bad55c09ddc2db21dac404e14804f8a9"
GAPS = [
    "The printed map and Eq. 42 disagree. Need encoder units, reducer "
    "direction, joint 3 coordinate and measured 3+4 currents.",
    "Table 7 lacks tails and predicts three near-zero sign failures. Need actual "
    "low-speed implementation and thermal calibration.",
    "Resolve Appendix A, rotor units, PLC filter and update timing. Need raw "
    "trajectories, channel definitions and control limits.",
    "Publisher figure readings mix markers and curves. Archive terms are "
    "unconfirmed. No hardware or end-to-end claims.",
]


def identity(owner):
    native = [
        "src/oeal/" + n + ".py"
        for n in (
            "algorithm_model",
            "paper_pipeline",
            "paper_source",
            "agent_tools",
            "ir",
            "studies",
            "model_view",
            "cli",
        )
    ]
    native.append("benchmarks/paper_replay_evidence.py")
    local = (
        "model.py reference.py cases.py __main__.py source.md figures.json Work.lean view.html"
    ).split()

    def hashes(paths):
        require(all(p.resolve() == p and p.is_file() for p in paths), "linked/missing source")
        return {str(p.relative_to(ROOT)): ev.digest(p) for p in paths}

    core = hashes([ROOT / n for n in native])
    for n in native:
        module = n.removeprefix("src/").removesuffix(".py").replace("/", ".")
        require(Path(sys.modules[module].__file__).resolve() == ROOT / n, "unexpected import")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    require(owner in (None, head, BASE), "different replay producer")
    if (owner or head) == BASE:
        require(document_hash(core) == CORE, "reviewed source dependency changed")
    return dict(
        reviewed_base=BASE,
        reviewed_core_sha256=CORE,
        matches_reviewed_core=document_hash(core) == CORE,
        producer=owner or head,
        native=core,
        source=hashes([HERE / n for n in local]),
    )


def render(root):
    """Embed the exact raw and reference tables. Browser code cannot score runs."""
    report = read_json(root / "view.json")
    evidence = read_json(root / "evidence.json")
    require(report["ledger_object_sha256"] == evidence["ledger_object_sha256"], "ledger binding")
    data = {}

    def bind(name, filename, sha):
        path = root / filename
        require(ev.digest(path) == sha, "unbound CSV")
        data[name] = dict(path=filename, sha256=sha, csv=path.read_bytes().decode())

    for key, s in evidence["streams"].items():
        bind(key, s["csv"], s["csv_sha256"])
    for key, r in evidence["runs"].items():
        bind(key, key + "/run/trace.csv", r["receipt"]["trace_sha256"])
        bind(key + "_si", key + "/independent.csv", r["independent_sha256"])
    payload = dict(
        tables=data,
        evidence_text=(root / "evidence.json").read_text(encoding="utf-8"),
        signals=report["signals"],
    )
    template = (HERE / "view.html").read_text(encoding="utf-8")
    require(template.count("@DATA@") == 1, "invalid projection")
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    with (root / "index.html").open("x", encoding="utf-8") as f:
        f.write(template.replace("@DATA@", raw.replace("<", "\\u003c")))


def produce(root, owner=None):
    provenance = identity(owner)
    root.mkdir()
    runs = {v: cases.port_run(root, v) for v in model.VARIANTS}
    chart, streams = cases.charts()
    axes = {}
    for i in range(1, 5):
        axes[str(i)], tr = cases.angular(i)
        streams.update(tr)
    payload, streams["payload"] = cases.payload()
    streams["placement"] = cases.coupled()
    streams["cancellation"] = cases.cancellation()
    archived = {
        k: ev.archive_stream(root, k, cols, rows, "solver_samples")
        for k, (cols, rows) in streams.items()
    }
    controls = cases.numeric_controls()
    settings = dict(
        provenance=provenance,
        parameters=dict(model.P),
        ports_si=cases.PORTS,
        probes="Independent static inputs. Only port CSV has a nominal 1 ms index. No trajectory.",
        chart=chart,
        axes=axes,
        payload=payload,
        controls=controls,
        source_data=dict(
            archive_used=False,
            archive_redistributed=False,
            master="71e0632fd225c4e1e32acc80864fb93e3aeaa4cc",
            lfs_oid_sha256="4cb10064db16e021a86015c84883590c0d052bfa840eb477ab1223761996b549",
            lfs_size=154774544,
            license="unconfirmed",
        ),
        gates=dict(
            source="reviewed_with_conflicts",
            implementation="static_components_only",
            plant="blocked_no_validated_coupled_plant",
            experiment="author_replay_blocked",
        ),
        hardware=False,
        author_reproduction=False,
        formal_scope="Optional Work.lean checked separately. This command does not invoke Lean.",
    )
    checks = dict(
        port_errors_bounded=all(max(r["errors_by_signal"].values()) < 5e-14 for r in runs.values()),
        gravity_discriminates=runs["reciprocal"]["matches_42_43"]
        and not runs["printed"]["matches_42_43"],
        decimal_comparison=max(a["decimal_max_nm"] for a in axes.values()) < 5e-14,
        negative_power_preserved=[i for i, a in axes.items() if a["t7_min_probe_w"] < 0]
        == ["1", "2", "4"],
        readings_bound=chart["fig8_4"]["second_negative"] == 8,
        offset_boundary=payload["pure_spin_offset_misuse_w"][0] < 0,
        dropped_reaction_detected=all(r["missing_cross_max_w"] > 0 for r in runs.values()),
    )
    result = ev.publish(root, __file__, model.DOI, runs, archived, settings, GAPS, checks)
    require(result == 0, "component check failed")
    render(root)


def inventory(root):
    result = {}
    for p in root.rglob("*"):
        require(not p.is_symlink() and (p.is_file() or p.is_dir()), "linked/special artifact")
        result[str(p.relative_to(root))] = None if p.is_dir() else ev.digest(p)
    return result


def study(root, verify=False):
    root = Path(root).absolute()
    require(root.resolve() == root, "linked path or traversal")
    if verify:
        actual = inventory(root)
        owner = read_json(root / "evidence.json")["settings"]["provenance"]["producer"]
        with tempfile.TemporaryDirectory() as temp:
            other = Path(temp) / "replay"
            produce(other, owner)
            require(inventory(other) == actual, "evidence differs from independent replay")
    else:
        produce(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--verify", action="store_true", help="replay in scratch and match every file"
    )
    args = parser.parse_args()
    study(args.output, args.verify)
    print("Verified" if args.verify else "Written", args.output)
