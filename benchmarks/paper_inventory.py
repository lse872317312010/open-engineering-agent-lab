"""Join the published round-two evidence table to the four recorded discovery batches."""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

from oeal.ir import document_hash
from oeal.paper_metadata import normalize_doi
from oeal.paper_pipeline import _write_json
from oeal.paper_queue import build_queue, load_batches

ROOT = Path(__file__).resolve().parents[1]
ROUND = "docs/paper-round2-20261228.md"
FIXTURES = [
    ROOT / "examples" / "paper" / f"{topic}-discovery.json"
    for topic in ("hu", "motor-control", "drive-control", "drive-observers")
]
SYRM = "10.1109/tia.2015.2495288"
# A path means an expected artifact after that command, never a claim it ran.
# Shared group commands run once each. Keep blocked work distinct from experiments.
COMMANDS = {
    "10.3390/en17112649": ("fang_timing_limits fang", "fang/summary.json"),
    "10.1109/tie.2025.3567673": ("yuan_pin_probe yuan-pin", "yuan-pin/evidence.json"),
    "10.1109/tte.2025.3619989": ("hu_full_delay hu", "hu/summary.json"),
    "10.1631/fitee.1601390": (
        "wang_disturbance_probe wang-disturbance",
        "wang-disturbance/summary.json",
    ),
    "10.3390/en18164306": ("lan_adc lan-adc", "lan-adc/evidence.json"),
    "10.15938/j.emc.2024.09.014": ("huo_paper_binding huo", "huo/result.json"),
    "10.3390/machines13110995": ("jiang_inverse_binding jiang", "jiang/evidence.json"),
    "10.3390/en17010147": ("round2_b b", "b/dong.json"),
    "10.3390/wevj14030064": ("wang_pwm_split wang-pwm.json", "wang-pwm.json"),
    "10.3390/s26031072": ("he_delta he-delta", "he-delta/evidence.json"),
    "10.3390/en17236096": ("", "requires_two_publisher_supplements"),
    "10.3390/electronics15122722": ("", "blocked_training_data_holdout_and_weights"),
    "10.1016/j.isatra.2024.12.037": (
        "zwerger_stationary_witness --output zwerger",
        "zwerger/zwerger_results.json",
    ),
    "10.1038/s41598-024-77701-2": ("choi_sign_witness --output choi", "choi/choi_results.json"),
    "10.1109/tie.2025.3552258": ("", "blocked_authorized_full_text"),
    "10.1109/access.2021.3072959": ("", "review_only"),
    "10.3390/machines13070573": ("track_e e", "e/results.json"),
    "10.3390/en17122974": ("track_e e", "e/results.json"),
    "10.3390/app15105476": ("track_e e", "e/results.json"),
    "10.3390/en18081914": ("track_e e", "e/results.json"),
    "10.1016/j.engappai.2022.105537": ("track_f_synthetic f", "f/summary.json"),
    "10.3390/en18236113": ("track_f_synthetic f", "f/summary.json"),
    "10.3390/electronics13040699": ("track_f_synthetic f", "f/summary.json"),
    "10.3390/ai6080173": ("track_f_synthetic f", "f/summary.json"),
}


def _fixed():
    """Preserve all four evidence dimensions verbatim, joining by DOI and never by row."""
    original = (ROOT / ROUND).read_text(encoding="utf-8")
    next_steps = {}
    for match in re.finditer(r"^- \[(10\.[^\]]+)\].*\n(?:  - .*\n)+", original, re.M):
        key = normalize_doi(match[1])
        gate = re.search(r"^  - 下一门槛：(.+)$", match[0], re.M)
        if key in next_steps or not gate:
            raise ValueError("missing or duplicate round-two gate")
        next_steps[key] = gate[1]
    rows = {}
    for line in original.splitlines():
        if not line.startswith("| ["):
            continue
        heading, algorithm, integration, paper, hardware = (
            s.strip() for s in line.split("|")[1:-1]
        )
        name, doi, group = re.search(
            r"\[(.*?)\]\((https://doi.org/[^)]+)\).*#group-([a-f])", heading
        ).groups()
        key = normalize_doi(doi)
        if key in rows or key not in COMMANDS:
            raise ValueError("unexpected or duplicate fixed DOI")
        task, path = COMMANDS[key]
        command = ""
        if task:
            prefix, folder = task.rsplit(" ", 1)
            command = f"python -m benchmarks.{prefix} outputs/fixed/{folder}"
        elif key == "10.3390/en17236096":
            command = (
                'python -m benchmarks.gier_fem_reference "$OEAL_GIERCZYNSKI_FEM_SUPPLEMENT" '
                '"$OEAL_GIERCZYNSKI_SUPPLEMENT" outputs/fixed/gier.json'
            )
        rows[key] = dict(
            group=group.upper(),
            label=name,
            scope=("synthetic_only" if group == "f" else "bounded_probe") if task else path,
            algorithm=algorithm,
            integration=integration,
            publication=paper,
            hardware=hardware,
            next_gate=next_steps[key],
            source_note=f"{ROUND}#group-{group}",
            command=command,
            evidence=f"fixed/{path}" if task else "",
        )
    if set(rows) != set(COMMANDS) or set(rows) != set(next_steps):
        raise ValueError("pinned round-two DOI roster changed")
    return rows


def _next(candidate):
    if "software_doi" in candidate["signals"]:
        return "Check software release, archive license, model assumptions and benchmark inputs."
    title = candidate["title"].lower()
    if "machine-learning" in title:
        return "Check full text, trained weights, acquisition clocks and independent holdout data."
    if any(word in title for word in ("sensorless", "observer", "estimation", "identification")):
        return "Check source, observability, initialization, sample epochs and measured holdout."
    if any(word in title for word in ("mtpa", "flux-weakening", "torque")):
        return "Check source, flux map, voltage and current constraints and reference torque data."
    return "Check authorized full text, equations, motor parameters, timing and comparison data."


def inventory():
    fixed = _fixed()
    first = load_batches(FIXTURES[:2])
    more = load_batches(FIXTURES[2:])
    original, expansion, all_batches = (
        build_queue(batches) for batches in (first, more, first + more)
    )
    old, new = ({item["doi"] for item in q["candidates"]} for q in (original, expansion))
    candidates = {item["doi"]: item for item in all_batches["candidates"]}
    if all_batches["rejected_count"] or any(
        batch["status"] != "ok" for batch in all_batches["provenance"]
    ):
        raise ValueError("expected reviewed successful fixtures")
    result = []
    for key in [*fixed, *[k for k in candidates if k not in fixed]]:
        item = candidates.get(key)
        provenance = (
            [all_batches["provenance"][o["batch"]] for o in item["observations"]] if item else []
        )
        lookup = f"python -m benchmarks.paper_inventory --doi {key}"
        row = dict(
            doi=key,
            doi_url=f"https://doi.org/{key}",
            in_fixed_24=int(key in fixed),
            in_first_17=int(key in old),
            in_expansion_26=int(key in new),
            group="",
            label="",
            title=item["title"] if item else "",
            year=item["year"] if item else "",
            scope="metadata_only",
            algorithm="unreviewed",
            integration="unverified",
            publication="unverified",
            hardware="unverified",
            scientific_acceptance="not_evaluated",
            next_gate="",
            source_note="queue.json",
            command="",
            evidence="",
            lookup=lookup,
            observations=" | ".join(b["observed_via"] for b in provenance),
            observed_on=" | ".join(b["observed_on"] for b in provenance),
            source_url=" | ".join(b["url"] for b in provenance),
            query=" | ".join(b["query"] for b in provenance),
            queue_batches=" ".join(str(o["batch"]) for o in item["observations"]) if item else "",
        )
        if key in fixed:
            row.update(fixed[key])
            if key == "10.3390/electronics15122722":
                row.update(
                    command="python -m benchmarks.xiang_dft outputs/xiang",
                    evidence="xiang/evidence.json",
                    source_note=row["source_note"] + " | examples/paper/xiang_dft.md",
                )
        elif key == SYRM:
            row.update(
                scope="native_simulation",
                algorithm="Eq. 24 with Eq. 30/33 or printed gains",
                integration="Fixed speed SyRM. No saturation or hardware.",
                publication="Check D4 and D2 separately. D2 Appendix B discrepancy unresolved.",
                next_gate="Resolve voltage input matrix. Obtain waveforms and saturation data.",
                source_note="docs/reproduce-hinkkanen.md",
                command="python -m benchmarks.hinkkanen_stability outputs/stability && "
                + " && ".join(
                    f"python -m benchmarks.reproduce_hinkkanen outputs/d{d} "
                    f"--design {d} --queue outputs/queue.json"
                    for d in (4, 2)
                ),
                evidence="d4/evidence.json | d2/evidence.json | stability/evidence.json",
            )
        else:
            row.update(next_gate=_next(item))
        result.append(row)
    summary = {
        "fixed": len(fixed),
        "first": len(old),
        "first_overlap": sorted(old & fixed.keys()),
        "first_additions": len(old - fixed.keys()),
        "expansion": len(new),
        "expansion_overlap_fixed": sorted(new & fixed.keys()),
        "expansion_overlap_first": sorted(new & old),
        "expansion_additions": len(new - old - fixed.keys()),
        "distinct_discovery": len(candidates),
        "outside_fixed": len(candidates.keys() - fixed.keys()),
        "union": len(result),
        "queue_document_sha256": document_hash(all_batches),
        "published_table_file_sha256": hashlib.sha256((ROOT / ROUND).read_bytes()).hexdigest(),
        "scope": "Command index only. Verify each result within its original scope.",
    }
    return result, summary


def export(folder):
    rows, summary = inventory()
    folder.mkdir(parents=True, exist_ok=False)
    for name, records in (
        ("inventory", rows),
        ("candidates", [row for row in rows if not row["in_fixed_24"]]),
    ):
        with (folder / f"{name}.csv").open("x", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(records)
    _write_json(folder / "summary.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--output", type=Path)
    target.add_argument("--doi")
    args = parser.parse_args()
    if args.output:
        data = export(args.output)
    else:
        data = next((r for r in inventory()[0] if r["doi"] == normalize_doi(args.doi)), None)
        if not data:
            parser.error("DOI absent from inventory")
    print(json.dumps(data, ensure_ascii=False, indent=2))
