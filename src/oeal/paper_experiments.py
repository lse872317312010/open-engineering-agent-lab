"""Read-only catalog of reviewed paper experiment entrypoints.

The catalog joins a validated paper queue by DOI without changing its evidence
level. It does not execute commands, load operator data, or grant acceptance.
The manifest identifies a reviewed checkout's entrypoint bytes, not the entire
environment and not a receipt for an experiment that ran.
"""

from __future__ import annotations

import copy
import json
import re
from importlib.resources import files

from oeal.ir import document_hash
from oeal.paper_metadata import normalize_doi
from oeal.paper_queue import _verified_queue

_SCHEMA = "oeal.paper-experiment-manifest/1"
_FIELDS = {
    "doi", "label", "source_status", "input_policy", "rights", "scope",
    "remaining_gate", "entrypoint", "expected_artifacts", "documentation",
    "pipeline_stages", "cohort_ref", "source_url", "intake_cohort",
}
_SOURCE_STATUS = {
    "source_equations_transcription", "author_manuscript_and_data_required",
    "indexed_exact_text_transcription", "publisher_text_and_data_required",
    "metadata_only", "author_code_and_data_required",
    "author_preprint_and_data_required", "author_text_and_data_required",
    "preprint_equations_transcription", "exact_source_pdf_required",
    "exact_source_pdf_and_data_required", "indexed_exact_text_verified",
    "exact_online_source_scoped_archive",
}
_STAGES = {
    "paper-ingest", "generate-algorithm", "run-algorithm",
    "native-model", "evidence-ledger", "source-pinned-diagnostic",
}
_POLICIES = {"bundled", "operator_local", "blocked"}
_GATES = dict.fromkeys(("algorithm", "native", "publication", "hardware"),
                      "not_evaluated_by_catalog")
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_MODULE = re.compile(r"(?:benchmarks|experiments)\.[a-z][a-z0-9_]*\Z")
_TOKEN = re.compile(r"(?:--)?[a-zA-Z0-9_.=+-]+|\{[a-z][a-z0-9_]*\}\Z")
_DOC = re.compile(r"(?:docs|benchmarks|experiments)/[a-zA-Z0-9_./-]+\Z")


def _fields(value, expected, label):
    if type(value) is not dict or set(value) != expected:
        raise ValueError(f"unexpected fields in {label}")


def _text(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 2048


def _argv(value, module):
    if (type(value) is not list or not 3 <= len(value) <= 32
            or value[:3] != ["python", "-m", module]
            or any(not isinstance(token, str) or not _TOKEN.fullmatch(token)
                   for token in value[3:])):
        raise ValueError("invalid documented command identity")
    return value


def validate_manifest(document):
    """Validate only bundled, reviewed catalog metadata; no caller command runner."""
    _fields(document, {"schema", "reviewed_base", "entries"}, "manifest")
    if (document["schema"] != _SCHEMA or not isinstance(document["reviewed_base"], str)
            or not re.fullmatch(r"[0-9a-f]{40}", document["reviewed_base"])):
        raise ValueError("invalid manifest schema or reviewed commit")
    rows = document["entries"]
    if type(rows) is not list or not 1 <= len(rows) <= 128:
        raise ValueError("invalid manifest row count")
    seen = set()
    cohort_seen = set()
    for row in rows:
        _fields(row, _FIELDS, "entry")
        doi = normalize_doi(row["doi"])
        if not doi or doi != row["doi"] or doi in seen:
            raise ValueError("noncanonical or duplicate DOI")
        seen.add(doi)
        if row["source_url"] != f"https://doi.org/{doi}":
            raise ValueError("source URL must match canonical DOI")
        if (not isinstance(row["source_status"], str)
                or row["source_status"] not in _SOURCE_STATUS
                or not isinstance(row["input_policy"], str)
                or row["input_policy"] not in _POLICIES
                or not all(_text(row[k]) for k in ("label", "rights", "scope", "remaining_gate"))):
            raise ValueError("invalid entry scope")
        path = row["documentation"]
        if (not isinstance(path, str) or not _DOC.fullmatch(path)
                or any(part in ("", ".", "..") for part in path.split("/"))):
            raise ValueError("invalid documentation pointer")
        artifacts, stages = row["expected_artifacts"], row["pipeline_stages"]
        if (type(artifacts) is not list or len(artifacts) > 16
                or any(not _text(v) for v in artifacts)
                or type(stages) is not list or len(stages) > len(_STAGES)
                or any(not isinstance(v, str) or v not in _STAGES for v in stages)
                or len(stages) != len(set(stages))):
            raise ValueError("invalid artifact or pipeline stage description")
        command = row["entrypoint"]
        if row["input_policy"] == "blocked":
            if command is not None or artifacts or stages:
                raise ValueError("blocked entry must not expose a command or expected evidence")
        else:
            if row["source_status"] == "metadata_only" or not artifacts or not stages:
                raise ValueError("metadata alone cannot describe executable evidence")
            _fields(command, {"module", "path", "sha256", "argv", "verify_argv"}, "entrypoint")
            module = command["module"]
            if not isinstance(module, str) or not _MODULE.fullmatch(module):
                raise ValueError("entrypoint must be a reviewed in-repo module")
            stem = module.replace(".", "/")
            if command["path"] not in (stem + ".py", stem + "/__main__.py"):
                raise ValueError("entrypoint path differs from module")
            if not isinstance(command["sha256"], str) or not _SHA.fullmatch(command["sha256"]):
                raise ValueError("entrypoint byte hash required")
            _argv(command["argv"], module)
            if command["verify_argv"] is not None:
                _argv(command["verify_argv"], module)
            if row["input_policy"] == "operator_local" and not any(
                token.startswith("{source_") for token in command["argv"]
            ):
                raise ValueError("operator-local command must expose its source prerequisite")
        ref = row["cohort_ref"]
        if ref is None:
            if row["intake_cohort"] != "frontier_dec30":
                raise ValueError("invalid unbound intake cohort")
        else:
            _fields(ref, {"group", "id", "inventory_argv"}, "cohort reference")
            group, key = ref["group"], ref["id"]
            if group == "fixed24" and key == doi and row["intake_cohort"] == "fixed24":
                flag = "--doi"
            elif (group == "classic" and row["intake_cohort"] == "classic36"
                  and isinstance(key, str) and re.fullmatch(r"[1-9]\.[1-7]", key)):
                flag = "--classic-id"
            else:
                raise ValueError("invalid canonical cohort reference")
            if ((group, key) in cohort_seen or ref["inventory_argv"]
                    != ["python", "-m", "benchmarks.paper_inventory", flag, key]):
                raise ValueError("duplicate or invalid cohort pointer")
            cohort_seen.add((group, key))
    return copy.deepcopy(document)


def load_manifest():
    data = files("oeal").joinpath("data", "paper-experiments.json").read_text("utf-8")
    return validate_manifest(json.loads(data))


def catalog(*, queue=None, doi=None):
    """Return deterministic metadata, optionally enriched by exact verified queue identity."""
    manifest = load_manifest()
    verified = _verified_queue(queue) if queue is not None else None
    candidates = {row["doi"]: row for row in verified["candidates"]} if verified else {}
    if doi is not None:
        doi = normalize_doi(doi)
        if not doi or doi not in {row["doi"] for row in manifest["entries"]}:
            raise ValueError("DOI not in reviewed experiment catalog")
    entries = []
    for row in sorted(manifest["entries"], key=lambda x: x["doi"]):
        if doi is not None and row["doi"] != doi:
            continue
        candidate = candidates.get(row["doi"])
        entry = copy.deepcopy(row)
        entry["queue_match"] = (
            "not_requested" if verified is None else "matched" if candidate else "not_in_queue"
        )
        entry["queue_metadata"] = (
            {key: candidate[key] for key in ("doi", "title", "year", "evidence_level")}
            if candidate else None
        )
        entry["entrypoint_sha256"] = (
            document_hash(row["entrypoint"]) if row["entrypoint"] else None
        )
        entry["availability"] = {
            "bundled": "documented_checkout_entrypoint",
            "operator_local": "operator_inputs_not_checked",
            "blocked": "blocked_no_entrypoint",
        }[row["input_policy"]]
        entry["receipt_state"] = "not_loaded_or_verified"
        entry["gates"] = dict(_GATES)
        entry["scientific_acceptance"] = "not_evaluated"
        entries.append(entry)
    return {
        "schema": "oeal.paper-experiment-catalog/1",
        "reviewed_base": manifest["reviewed_base"],
        "manifest_sha256": document_hash(manifest),
        "queue_sha256": document_hash(verified) if verified is not None else None,
        "scope": ("Reviewed entrypoint pointers only; not evidence, permissions, "
                  "or a coverage count."),
        "entries": entries,
    }
