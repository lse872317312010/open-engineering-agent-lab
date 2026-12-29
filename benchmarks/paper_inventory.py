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
CLASSIC_ROSTER = ROOT / "docs" / "classic-paper-roster.json"
FOLLOWUP_LEDGER = ROOT / "docs" / "fixed24-followup-ledger.json"
CLASSIC_IDS = frozenset(
    f"{section}.{index}"
    for section, indices in (
        (1, (1, 2, 3, 4)), (2, (1, 3, 4)), (3, (1, 2, 3)),
        (4, (1, 2, 3, 4)), (5, (1, 2, 3, 4, 5)),
        (6, (1, 2, 3, 4)), (7, (1, 2, 3, 4, 5)),
        (8, (1, 2, 3, 5, 6, 7)), (9, (1, 2)),
    )
    for index in indices
)
# Independent reviewed identity binding. The inventory document is not its own authority.
# Source SHA is the exact raw PDF; model names bind the reviewed derived transcriptions.
# Promoting a pending source requires a deliberate reviewed change here and in the roster.
CLASSIC_REVIEWED_BINDINGS = {
    "2.3": (
        "c0c5c00c4618ad30c16d5a1b217e4089aa1a1176638a82ed44c5e1821b1ee030",
        ("gao_bandwidth",),
    ),
    "2.4": (
        "998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51",
        ("han_eso",),
    ),
    "3.2": (
        "e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5",
        ("liu_adaline",),
    ),
    "3.3": (
        "3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998",
        ("ichikawa",),
    ),
    "4.2": (
        "b3bd83b4040d0365fec30c6e0639ee3ff6f18f476f517ad80fe70dc6a874221d",
        ("zmood", "zmood_half"),
    ),
    "4.4": (
        "0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db",
        ("zhu_cogging",),
    ),
    "5.1": (
        "4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10",
        ("briz",),
    ),
    "5.5": (
        "a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34",
        ("jansen",),
    ),
    "6.1": (
        "f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a",
        ("lugre",),
    ),
    "6.2": (
        "bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313",
        ("gao",),
    ),
    "6.3": (
        "b132990f09161b9caa83f6066db9834ff670de3232b7027c015d6f5c12b86105",
        ("armstrong_delay",),
    ),
    "6.4": (
        "1e30d6505df0dcaf8c68d7fefc80a8f96ff0a5275c1636b6f4a429b9a044646f",
        ("letien",),
    ),
    "7.4": (
        "8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6",
        ("kircanski_literal", "kircanski_ports"),
    ),
    "8.1": (
        "9c77965309d17cb2e4c1a5ae9b6975af47e539fdd86141886f20ea551dcf7d7f",
        ("haddadin",),
    ),
    "8.2": (
        "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4",
        ("wensing",),
    ),
    "8.3": (
        "be6bf4780645b138c1a32fda45fb207ce1546ded4b8f7e6d3d7f326ea47ad8d1",
        ("katz_old", "katz_new"),
    ),
    "8.5": (
        "af39f2424cf90ab87cebc397d0f8c6c6954b5feb2f98eac0bb3d4f08b3f424db",
        ("deluca",),
    ),
    "8.7": (
        "7d49a321b762d768ce32530d3a62813fcbbdb9b18e31ae7631dbcf0d050c0ee2",
        ("colgate", "colgate_slow"),
    ),
    "9.1": (
        "4f4ac5ba2c9c5b22d7607039f34188729837f42bd90939309a33fd998c294006",
        ("wallscheid",),
    ),
    "9.2": (
        "6ae2b3747513e57b13c220f65058351ff282827a772127233e70502bdc87e30c",
        ("boglietti",),
    ),
}

CLASSIC_PUBLICATION_GATES = frozenset({
    "not_evaluated_as_full_original_experiment",
    "analytical_figure_points_matched_experiment_open",
    "conditional_sparse_figure_features_matched",
    "printed_simulation_plot_matched_experiment_open",
})
# Scoped follow-up commands do not replace the original four scientific gates.
SUPPLEMENTAL = {
    "10.3390/en18164306": (
        "ab8_lan_filter_delay --output-dir", "lan-filter-delay",
        ("sweep.json", "native.json", "tuning.json"),
        "conditional sensor-filter and transport-delay decomposition",
    ),
    "10.3390/en18236113": (
        'ab8_wrobel_intersample --source-pdf "$OEAL_WROBEL_PDF" --output-dir',
        "wrobel-intersample",
        ("witnesses.csv", "horizon.csv", "summary.json", "execution-provenance.json"),
        "conditional intersample shaft constraints and horizon ranking",
    ),
    "10.1109/tie.2025.3567673": (
        'ab8_yuan_speed_epoch --source-pdf "$OEAL_YUAN_PDF" --output-dir',
        "yuan-speed-epoch", ("result.json", "provenance.json"),
        "source-scaled severe mismatch and conditional angle epoch geometry",
    ),
    "10.1016/j.engappai.2022.105537": (
        "ab8_thermal_clock_alias --output-dir", "thermal-clock-alias",
        ("summary.json",), "shared conditional thermal clock/input aggregation witness",
    ),
    "10.3390/ai6080173": (
        "ab8_thermal_clock_alias --output-dir", "thermal-clock-alias",
        ("summary.json",), "shared conditional thermal clock/input aggregation witness",
    ),
    "10.3390/en17236096": (
        'ab8_gier_flux_differential --fem-supplement "$OEAL_GIERCZYNSKI_FEM_SUPPLEMENT" '
        "--output-dir",
        "gier-flux-differential", ("summary.json", "refinement.json"),
        "exact companion FEM interpolation and differential consistency",
    ),
    "10.3390/machines13110995": (
        "ab8_jiang_load_constraint --output-dir", "jiang-load",
        ("result.json", "feasibility.json"), "conditional load step and voltage feasibility",
    ),
    "10.3390/en17010147": (
        "ab8_dong_rotating_switching --output-dir", "dong-switching",
        ("result.json", "switch-audit.json"), "conditional dual-vector cost and switching effort",
    ),
    "10.15938/j.emc.2024.09.014": (
        "ab8_huo_lift --output-dir", "huo-lift", ("grid.json", "fits.json", "native.json"),
        "conditional dual-update sample-phase and bandwidth identifiability",
    ),
    "10.3390/en17112649": (
        "ab8_fang_pwm_epoch --output-dir", "fang-epoch",
        ("result.json", "extra.json"), "conditional PWM epoch and stationary-hold voltage",
    ),
    "10.3390/electronics15122722": (
        "cd5_xiang_voltage_identifiability", "xiang-voltage",
        ("results.json", "supplement.json"),
        "conditional winding resistance versus inverter voltage identifiability",
    ),
    "10.1038/s41598-024-77701-2": (
        "cd5_choi_recovery", "choi-recovery", ("results.json",), "bounded sag and recovery",
    ),
    "10.1109/tie.2025.3552258": (
        'ab8_sun_source_math --source-pdf "$OEAL_SUN_PDF" --output-dir',
        "sun-source-math", ("scoped-witness.json",),
        "exact source verified; scoped mathematical compiler only",
    ),
    "10.3390/s26031072": (
        "cd5_he_zero_gate", "he-zero-gate", ("results.json",), "conditional polarity and FFRLS",
    ),
    "10.1016/j.isatra.2024.12.037": (
        "cd5_zwerger_observability", "zwerger-observability", ("results.json",),
        "conditional physical observability versus posterior covariance",
    ),
}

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
    "10.1109/tie.2025.3552258": (
        'ab8_sun_source_math --source-pdf "$OEAL_SUN_PDF" --output-dir sun-source-math',
        "sun-source-math/scoped-witness.json",
    ),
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


def fixed_followups(fixed, ledger=FOLLOWUP_LEDGER):
    """Read supplemental checked receipts without replacing original four gates."""
    document = json.loads(Path(ledger).read_text(encoding="utf-8"))
    if document.get("schema") != "oeal.fixed-cohort-followup-ledger/1":
        raise ValueError("invalid fixed-cohort followup ledger")
    receipts = {}
    for row in document["receipts"]:
        doi = normalize_doi(row["doi"])
        if doi not in fixed or doi in receipts:
            raise ValueError("followup must identify one fixed-cohort target")
        if not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) or not row["scope"]:
            raise ValueError("followup requires exact fingerprint and bounded scope")
        if (row["scientific_acceptance"] != "not_evaluated"
                or row["hardware_acceptance"] != "not_evaluated"):
            raise ValueError("followup ledger cannot grant scientific acceptance")
        native_hash = row.get("native_conditional_receipt_sha256")
        native_scope = row.get("native_conditional_scope")
        if "native_conditional_receipt_sha256" in row or "native_conditional_scope" in row:
            if (doi != "10.1109/tie.2025.3552258"
                    or not isinstance(native_hash, str)
                    or not re.fullmatch(r"[0-9a-f]{64}", native_hash)
                    or native_hash == row["sha256"]
                    or not isinstance(native_scope, str) or not native_scope.strip()):
                raise ValueError("conditional native followup requires a distinct fingerprint")
        receipts[doi] = row
    return receipts


def inventory():
    fixed = _fixed()
    followups = fixed_followups(fixed)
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
            supplemental_command="",
            supplemental_evidence="",
            supplemental_scope="",
            latest_scoped_receipt_sha256="",
            latest_scoped_followup="",
            native_conditional_receipt_sha256="",
            native_conditional_scope="",
            native_conditional_command="",
            native_conditional_evidence="",
            observations=" | ".join(b["observed_via"] for b in provenance),
            observed_on=" | ".join(b["observed_on"] for b in provenance),
            source_url=" | ".join(b["url"] for b in provenance),
            query=" | ".join(b["query"] for b in provenance),
            queue_batches=" ".join(str(o["batch"]) for o in item["observations"]) if item else "",
        )
        if key in fixed:
            row.update(fixed[key])
            if key in followups:
                row.update(
                    latest_scoped_receipt_sha256=followups[key]["sha256"],
                    latest_scoped_followup=followups[key]["scope"],
                    native_conditional_receipt_sha256=followups[key].get(
                        "native_conditional_receipt_sha256", ""
                    ),
                    native_conditional_scope=followups[key].get("native_conditional_scope", ""),
                )
            if key in SUPPLEMENTAL:
                module, output, files, scope = SUPPLEMENTAL[key]
                row.update(
                    supplemental_command=f"python -m benchmarks.{module} outputs/{output}",
                    supplemental_evidence=" | ".join(f"{output}/{name}" for name in files),
                    supplemental_scope=scope,
                )
            if key == "10.1109/tie.2025.3552258":
                # Keep the Round-2 four fields as verbatim historical observations.
                # Current source and narrow compiler status are a separate layer.
                row.update(
                    scope="exact_source_verified_scoped_math_compiled_only",
                    next_gate=(
                        "Resolve Eq14 vs Fig2 voltage sign, Eq20 frame and one-step port "
                        "epochs, Eq26 normalization and Eq31 singular denominator, LPF, "
                        "Eq32 applied compensation sign/limits; then independently "
                        "validate full controller and author raw experiment."
                    ),
                    source_note=row["source_note"] + " | docs/paper-sun-source-math.md",
                )
                if row["native_conditional_receipt_sha256"]:
                    row.update(
                        scope="exact_source_verified_scoped_math_and_conditional_native_witness",
                        native_conditional_command=(
                            'python -m benchmarks.ab8_sun_native_conditional '
                            '--source-pdf "$OEAL_SUN_PDF" '
                            '--output-dir outputs/sun-native-conditional'
                        ),
                        native_conditional_evidence=(
                            "sun-native-conditional/summary.json | "
                            "sun-native-conditional/execution-provenance.json"
                        ),
                    )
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
        "fixed_with_incremental_receipts": len(followups),
        "distinct_incremental_receipts": len({r["sha256"] for r in followups.values()}),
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


def classic_inventory(roster=CLASSIC_ROSTER):
    """Validate the independent classic roster without inventing scientific admission."""
    document = json.loads(Path(roster).read_text(encoding="utf-8"))
    rows = document.get("rows")
    if document.get("schema") != "oeal.classic-paper-roster/1" or not isinstance(rows, list):
        raise ValueError("invalid classic paper roster")
    if len(rows) != len(CLASSIC_IDS) or {r.get("id") for r in rows} != CLASSIC_IDS:
        raise ValueError("classic roster must retain all 36 unique source identities")
    from benchmarks.classic_paper_components import source_name_for

    mapped = set()
    for row in rows:
        if row["publication_gate"] not in CLASSIC_PUBLICATION_GATES:
            raise ValueError("unknown classic publication evidence level")
        if (row["scientific_acceptance"] != "not_evaluated"
                or row["hardware_gate"] != "not_evaluated"):
            raise ValueError("classic roster is not a scientific or hardware acceptance authority")
        status = row["source_status"]
        names = row["model_specs"]
        if not isinstance(names, list) or not all(isinstance(p, str) for p in names):
            raise ValueError("invalid classic model list")
        reviewed = CLASSIC_REVIEWED_BINDINGS.get(row["id"])
        if status == "exact_pdf_verified":
            if reviewed is None or row["source_artifact_sha256"] != reviewed[0]:
                raise ValueError("classic raw source identity lacks a reviewed binding")
            expected = {f"examples/paper/classic_{name}.json" for name in reviewed[1]}
            if set(names) != expected or len(names) != len(expected):
                raise ValueError("classic model paths differ from reviewed paper identity")
        elif status == "exact_source_pending":
            if (reviewed is not None or row["source_artifact_sha256"] or names
                    or row["publication_gate"] != "not_evaluated_as_full_original_experiment"):
                raise ValueError("blocked exact source cannot have an admitted model or comparison")
        else:
            raise ValueError("invalid exact source status")
        if names:
            if (row["algorithm_gate"] != "bounded_projection_verified"
                    or row["native_gate"] != "scoped_native_validation"
                    or not re.fullmatch(r"[0-9a-f]{64}", row["scoped_evidence_fingerprint"])):
                raise ValueError("generated component lacks scoped evidence")
        elif (row["algorithm_gate"] != "not_evaluated" or row["native_gate"] != "not_evaluated"
              or row["publication_gate"] != "not_evaluated_as_full_original_experiment"):
            raise ValueError("unbound classic model must not advertise a passed gate or comparison")
        for path in names:
            if not re.fullmatch(r"examples/paper/classic_[a-z0-9_]+\.json", path):
                raise ValueError("invalid classic model path")
            if path in mapped or not (ROOT / path).is_file():
                raise ValueError("missing or duplicate classic model")
            name = Path(path).stem.removeprefix("classic_")
            source_path = ROOT / "examples/paper" / f"classic_{source_name_for(name)}.md"
            transcription = source_path.read_bytes()
            raw_sha = row["source_artifact_sha256"].encode("ascii")
            if not re.search(rb"(?<![0-9a-fA-F])" + raw_sha + rb"(?![0-9a-fA-F])", transcription):
                raise ValueError("classic transcription lacks the reviewed raw source digest token")
            spec = json.loads((ROOT / path).read_text(encoding="utf-8"))
            if spec.get("source_sha256") != hashlib.sha256(transcription).hexdigest():
                raise ValueError("classic spec differs from its derived transcription digest")
            mapped.add(path)
        for related in row["related_evidence"]:
            if (related["type"] != "related_patent_not_target_paper"
                    or not re.fullmatch(r"[0-9a-f]{64}", related["sha256"])):
                raise ValueError("related source is not an exact target paper")
    actual = {
        p.relative_to(ROOT).as_posix()
        for p in (ROOT / "examples/paper").glob("classic_*.json")
    }
    if mapped != actual:
        raise ValueError("classic model roster differs from source-bound specs")
    summary = dict(
        total=len(rows),
        exact_sources=sum(r["source_status"] == "exact_pdf_verified" for r in rows),
        source_pending=sum(r["source_status"] == "exact_source_pending" for r in rows),
        scoped_model_papers=sum(bool(r["model_specs"]) for r in rows),
        specs=len(mapped),
        full_scientific_acceptance=0,
        hardware_acceptance=0,
        roster_sha256=hashlib.sha256(Path(roster).read_bytes()).hexdigest(),
        command="python -m benchmarks.classic_paper_components outputs/classic",
        scope=document["scope"],
    )
    return rows, summary


def export_classic(folder):
    rows, summary = classic_inventory()
    folder.mkdir(parents=True, exist_ok=False)
    _write_json(folder / "classic-roster.json", {"rows": rows, "summary": summary})
    return summary


def generate_classic(paper_id, folder):
    """Compile only the selected reviewed variants; never implies an experiment ran."""
    from benchmarks.classic_paper_components import load

    rows, summary = classic_inventory()
    row = next((r for r in rows if r["id"] == paper_id), None)
    if row is None:
        raise ValueError("classic paper ID absent from the pinned roster")
    if not row["model_specs"]:
        raise ValueError("classic paper is source/model blocked; no generation performed")
    # Complete every source/anchor/clock check before creating any output.
    models = {}
    for path in row["model_specs"]:
        name = Path(path).stem.removeprefix("classic_")
        models[name] = load(name).description
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    fingerprints = {}
    for name, desc in models.items():
        path = folder / f"{name}.json"
        path.write_text(json.dumps(desc, indent=2) + "\n", encoding="utf-8", newline="\n")
        fingerprints[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    receipt = dict(
        schema="oeal.classic-targeted-generation/1",
        paper_id=paper_id,
        source_file_sha256=row["source_artifact_sha256"],
        roster_sha256=summary["roster_sha256"],
        generated_models=fingerprints,
        operation="reviewed_spec_generation_only",
        native_run="not_executed",
        publication_comparison="not_executed",
        hardware="not_evaluated",
        scientific_acceptance="not_evaluated",
        full_regression_command=summary["command"],
    )
    _write_json(folder / "generation-receipt.json", receipt)
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--output", type=Path)
    target.add_argument("--doi")
    target.add_argument("--classic-output", type=Path)
    target.add_argument("--classic-id")
    target.add_argument("--classic-generate", nargs=2, metavar=("ID", "OUTPUT"))
    args = parser.parse_args()
    if args.output:
        data = export(args.output)
    elif args.classic_output:
        data = export_classic(args.classic_output)
    elif args.classic_generate:
        try:
            data = generate_classic(*args.classic_generate)
        except ValueError as exc:
            parser.error(str(exc))
    elif args.classic_id:
        data = next((r for r in classic_inventory()[0] if r["id"] == args.classic_id), None)
        if not data:
            parser.error("classic ID absent from pinned roster")
    else:
        data = next((r for r in inventory()[0] if r["doi"] == normalize_doi(args.doi)), None)
        if not data:
            parser.error("DOI absent from inventory")
    print(json.dumps(data, ensure_ascii=False, indent=2))
