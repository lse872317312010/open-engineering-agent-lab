"""Deterministic bibliographic triage. Signals only order manual review."""

import re
from collections import defaultdict
from datetime import date
from urllib.parse import parse_qs, urlsplit

from .ir import canonical, document_hash
from .paper_metadata import normalize_doi, parse_records, project_record
from .paper_source import MAX_JSON_BYTES, ingest_source, read_json, verify_source

_SIGNALS = {
    "motor": r"\b(?:i?pmsms?|spmsms?|bldc|motors?|servo|drives?|actuators?)\b",
    "control": r"\b(?:foc|mpc|dtc|control(?:lers?|led|ling)?|sensorless|observers?)\b",
    "reproducibility": (
        r"\b(?:reproduc(?:ib\w*|e[ds]?|ing)|open[- ]source|benchmarks?|datasets?|code)\b"
    ),
}
_FIELDS = {"source", "query", "status", "url", "error", "observed_via", "observed_on"}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _observation(batch):
    if not isinstance(batch, dict) or batch.get("source") not in (
        "crossref",
        "openalex",
        "repository",
        "publisher",
    ):
        raise ValueError("unsupported batch source")
    if not _text(batch.get("url")) or not _text(batch.get("query")):
        raise ValueError("source URL and query required")
    url = urlsplit(batch["url"])
    sensitive = {"apikey", "key", "token", "accesstoken", "mailto", "authorization", "signature"}
    keys = {re.sub("[-_]", "", k.lower()) for k in parse_qs(url.query, keep_blank_values=True)}
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.fragment
        or any(c.isspace() for c in batch["url"])
        or sensitive & keys
    ):
        raise ValueError("provide a public HTTPS URL without credentials or contact data")
    if batch.get("status") not in ("ok", "error", "skipped"):
        raise ValueError("expected ok/error/skipped status")
    if "error" in batch and (not _text(batch["error"]) or batch["status"] != "error"):
        raise ValueError("error must describe a failed source")
    if "observed_via" in batch and batch["observed_via"] not in ("api", "index", "landing_page"):
        raise ValueError("unknown metadata observation method")
    if "observed_on" in batch:
        day = batch["observed_on"]
        if not _text(day) or date.fromisoformat(day).isoformat() != day:
            raise ValueError("expected YYYY-MM-DD observation date")
    return {key: value for key, value in batch.items() if key in _FIELDS}


def _record(row):
    if not isinstance(row, dict) or row.keys() - {"doi", "title", "year", "software_doi"}:
        raise ValueError("expected projected bibliographic records")
    record = project_record(row.get("doi"), row.get("title"), row.get("year"))
    if "software_doi" in row:
        software = normalize_doi(row["software_doi"])
        if not software or software == record["doi"]:
            raise ValueError("expected a distinct software DOI")
        record["software_doi"] = software
    # Preserve the reported casing of bare DOIs in evidence, never resolver URL parameters.
    if record["doi"] and row["doi"].lower() == record["doi"]:
        record["doi"] = row["doi"]
    return record


def _project(batch):
    """Snapshot a provider response or projected records without arbitrary extra fields."""
    info = _observation(batch)
    if batch.keys() - _FIELDS == {"response"} and info["status"] == "ok":
        records = parse_records(info["source"], batch["response"])
    elif batch.keys() - _FIELDS == {"records"} and isinstance(batch["records"], list):
        records = [_record(row) for row in batch["records"]]
    else:
        raise ValueError("expected one response or records list")
    if info["status"] != "ok" and records:
        raise ValueError("failed or skipped source cannot contribute records")
    return {**info, "records": records}


def _candidate(doi, observations):
    # Cite one intact observation. Keep other titles and years available for inspection.
    best = min(observations, key=lambda r: (r["year"] is None, r["title"], r["year"]))
    title = best["title"]
    signals = [
        key
        for key, pattern in _SIGNALS.items()
        if any(re.search(pattern, row["title"], re.I) for row in observations)
    ]
    if any("software_doi" in row for row in observations):
        signals.append("software_doi")
    return {
        "doi": doi,
        "title": title,
        "year": best["year"],
        "citation": f"{title}. doi:{doi}",
        "priority": len(signals),
        "signals": signals,
        "evidence_level": "metadata_only",
        "observations": observations,
    }


def build_queue(batches):
    """Merge ordered batches once per normalized snapshot, preserving distinct queries."""
    if not isinstance(batches, list) or not batches:
        raise ValueError("expected a nonempty list of metadata batches")
    groups = defaultdict(list)
    snapshots = {}
    provenance = []
    for raw in batches:
        batch = _project(raw)
        digest = document_hash(batch)
        if digest in snapshots:
            continue
        index = len(snapshots)
        snapshots[digest] = batch
        records = batch["records"]
        rejected = 0
        for row in records:
            doi, title = row["doi"], row["title"]
            # Reserve space for the queue digest within paper_source's 4096-byte bound.
            if not doi or not title or len(f"{title}. doi:{doi}".encode()) > 4000:
                rejected += 1
                continue
            groups[doi.lower()].append(
                {"batch": index, **{k: v for k, v in row.items() if k != "doi"}}
            )
        info = {key: value for key, value in batch.items() if key != "records"}
        provenance.append(
            dict(info, batch_sha256=digest, record_count=len(records), rejected_count=rejected)
        )
    candidates = [_candidate(doi, rows) for doi, rows in groups.items()]
    candidates.sort(key=lambda item: (-item["priority"], item["doi"]))
    return {
        "schema": "oeal.paper-queue/1",
        "batches": list(snapshots.values()),
        "provenance": provenance,
        "rejected_count": sum(entry["rejected_count"] for entry in provenance),
        "candidates": candidates,
    }


def _verified_queue(document):
    if not isinstance(document, dict) or document.get("schema") != "oeal.paper-queue/1":
        raise ValueError("expected a paper queue")
    queue = build_queue(document.get("batches"))
    if document_hash(document) != document_hash(queue):
        raise ValueError("queue differs from recorded batches")
    return queue


def load_batches(paths):
    if sum(path.stat().st_size for path in paths) > MAX_JSON_BYTES:
        raise ValueError("combined input exceeds replay limit")
    batches = []
    for path in paths:
        document = read_json(path)
        if isinstance(document, list):
            batches.extend(document)
        else:
            batches.extend(_verified_queue(document)["batches"])
    return batches


def write_queue(path, batches):
    queue = build_queue(batches)
    payload = (canonical(queue) + "\n").encode("ascii")
    if len(payload) > MAX_JSON_BYTES:
        raise ValueError("queue exceeds replay limit")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(payload)
    return queue


def candidate_citation(path, doi):
    queue = _verified_queue(read_json(path))
    key = normalize_doi(doi)
    for candidate in queue["candidates"]:
        if candidate["doi"] == key:
            return f"{candidate['citation']} [queue sha256={document_hash(queue)}]"
    raise ValueError("DOI absent from queue")


def ingest_candidate(paper, queue, doi, *, kind, match=None):
    """Associate operator-selected metadata. Only a supplied manifest pins an edition."""
    citation = candidate_citation(queue, doi)
    source = ingest_source(paper, citation=citation, source_kind=kind)
    key = normalize_doi(doi)
    if match is not None:
        prior = verify_source(read_json(match))
        # A bare DOI can be bound to a new queue. A prior queue citation pins that queue.
        if prior["citation"].lower() != key and prior["citation"] != citation:
            raise ValueError("candidate differs from prior DOI or queue citation")
        if (prior | {"citation": citation}) != source:
            raise ValueError("local edition, extraction or source kind differs from prior manifest")

    # Reject contradictions for the two transcriptions already pinned by scoped profiles.
    # No DOI inference from arbitrary text, bibliographies, titles or filenames.
    from .hinkkanen_confirmation import SOURCE as syrm
    from .paper_confirmation import SOURCE as mfcc

    expected = {syrm: "10.1109/tia.2015.2495288", mfcc: "10.3390/en17112649"}
    pinned = expected.get(source["source_sha256"])
    if pinned is not None and (key != pinned or kind != "transcription"):
        raise ValueError("candidate DOI or source kind contradicts reviewed transcription")
    return source
