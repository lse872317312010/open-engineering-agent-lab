"""Bind the two external indexes and source-only mirror to the E workbench."""
import hashlib
import json
import os
import re
import struct
import zipfile
from contextlib import contextmanager
from pathlib import Path

from benchmarks.track_e.swarm import checkout

from . import archive_audit as audit

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source"
CROSS = "OEAL-E-Crosschecks"
CLOSED = "OEAL-E-Closed"
SUFFIXES = (".py", ".lean", ".patch")
LOCK = "75a311b51ca665a139514fef040f85e1b14c0efa849b6898bb835124bfed09b3"


def original_bytes(relative):
    data = (SOURCE / relative).read_bytes()
    if str(relative) == "liu/feedback.patch":
        # Git's suppress-blank-empty form avoids trailing spaces in the outer diff.
        # Reinstate the six blank context markers before comparing or using the patch.
        data = b"".join(b" \n" if line == b"\n" else line for line in data.splitlines(True))
    if str(relative) == "wang/wang_figures.py":
        # The archived script's final blank line is part of its ledger hash.
        data += b"\n"
    return data


def stage_sources(directory):
    for rel in inputs():
        if rel.endswith(SUFFIXES):
            dest = directory / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(original_bytes(rel))


_RUFF_MARKERS = {
    ".gitignore": b"# Automatically created by ruff.\n*\n",
    "CACHEDIR.TAG": b"Signature: 8a477f597d28d172789f06886806bc55",
}


def _ruff_entry(rel, files):
    # Only the three archived local Ruff configs can emit a nested cache.
    if len(rel.parts) not in (3, 4) or rel.parts[1] != ".ruff_cache":
        return False
    paper = rel.parts[0]
    if paper not in ("kahsay", "liu", "wang"):
        return False
    cache = Path(paper) / ".ruff_cache"
    if any(files.get(cache / key) != value for key, value in _RUFF_MARKERS.items()):
        return False
    if len(rel.parts) == 3:
        return rel.name in _RUFF_MARKERS
    version, key = rel.parts[2:]
    if not (re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version)
            and re.fullmatch(r"[1-9][0-9]{0,19}", key) and int(key) < 2**64):
        return False
    # Fail closed on unknown cache layouts. Ruff 0.17.8 serializes the absolute
    # package path first, then file records and a relative pointer back to byte 0.
    raw = files[rel]
    if len(raw) < 52 or len(raw) % 4 or not raw.startswith(os.fsencode(SOURCE / paper)):
        return False
    offset, table, count, capacity = struct.unpack_from("<iiII", raw, len(raw) - 16)
    return (offset == 20 - len(raw) and table == -40 and 1 <= count <= 6
            and capacity == count + 1 and b".py" in raw)


def inputs():
    audit.require(SOURCE.resolve() == SOURCE, "redirected source folder")
    entries = {}
    for p in checkout.files(SOURCE):  # reject links before considering any exception
        audit.require(p.is_file(), "non-file in crosscheck source")
        entries[p.relative_to(SOURCE)] = p.read_bytes()
    return {rel.as_posix(): audit.digest(raw) for rel, raw in entries.items()
            if not _ruff_entry(rel, entries)}


def locked():
    path = HERE / "archive.json"
    audit.require(path.resolve() == path, "linked E archive catalog")
    data = path.read_bytes()
    audit.require(audit.digest(data) == LOCK, "E archive catalog changed")
    meta = json.loads(data)
    audit.require(checkout.seal(inputs()) == meta["source_sha256"], "crosscheck source changed")
    for name, sha in meta["files"].items():
        p = HERE / name
        audit.require(p.resolve() == p and audit.digest(p.read_bytes()) == sha, name)
    original = (HERE / "original.sha256").read_text(encoding="utf-8").splitlines()
    for line in original:
        sha, name = line.split("  ", 1)
        path = checkout.ROOT / name
        audit.require(path.resolve() == path and audit.digest(path.read_bytes()) == sha, name)
    audit.require(meta["main"] == audit.PIN == checkout.PINS[0], "E source base")
    audit.require(audit.SHA == {s: a["sha256"] for s, a in meta["archives"].items()},
                  "inconsistent archive pins")
    return meta


def project(doi, row, stem):
    audit.require(row["doi"] == doi and row["scientific_acceptance"] == "not_evaluated"
                  and row["evidence_level"] == "model_simulated"
                  and row["closed_loop_admission"] == "blocked_experimental_binding_only"
                  and row["author_reproduction"] is False and row["hardware_experiment"] is False,
                  "unexpected evidence claim for " + doi)
    if stem == CROSS:
        fields = ("readme", "summary", "summary_sha256", "csv_files", "csv_rows",
                  "scope", "limits")
        return {k: row[k] for k in fields}
    audit.require(stem == CLOSED and row["execution"] == "synthetic_sampled_closed_loop"
                  and not row["paper_figure_claims"], "synthetic scope")
    fields = ("report", "report_sha256", "cli", "case_count", "scope")
    return {k: row[k] for k in fields} | {
        "outcomes": {n: v["limit_outcome"] for n, v in row["runs"].items()}}


def bind(index, meta, stem):
    papers = meta["by_doi"]
    audit.require(index["main"] == meta["main"] and index["papers"].keys() == papers.keys(),
                  "wrong paper set or evidence base")
    for doi, row in index["papers"].items():
        item = papers[doi]
        key, url = ("crosscheck", "url") if stem == CROSS else ("synthetic", "source")
        audit.require(item["name"] == row["name"] and item["url"] == row[url]
                      and item[key] == project(doi, row, stem), "wrong E link " + doi)


def check_zip(z, meta, stem):
    prefix = stem + "/"
    count = audit.inventory(z, prefix)
    pin = meta["archives"][stem]
    raw = z.read(prefix + pin["index"])
    audit.require(count == pin["members"] and audit.digest(raw) == pin["index_sha256"],
                  "index or inventory mismatch")
    bind(json.loads(raw), meta, stem)
    if stem == CROSS:
        scripts = [n for n in z.namelist() if n.endswith(SUFFIXES)]
        sources = {n.removeprefix(prefix): audit.digest(z.read(n)) for n in scripts}
        audit.require(sources == {n: audit.digest(original_bytes(n)) for n in inputs()
                                  if n.endswith(SUFFIXES)}, "code differs from ZIP")
        audit.require(z.read(prefix + "logs/original.sha256") ==
                      (HERE / "original.sha256").read_bytes(), "different E dependencies")
    return count


@contextmanager
def checked_zip(path, meta, stem):
    # Read the digest and members from the same open file, even after a rename.
    with path.open("rb") as source:
        audit.require(hashlib.file_digest(source, "sha256").hexdigest() == audit.SHA[stem],
                      "wrong external SHA-256 for " + stem)
        with zipfile.ZipFile(source) as z:
            yield z, check_zip(z, meta, stem)


def compare(z, name, sample):
    """Match only actually regenerated rows, including header and line endings."""
    csv = sample["csv_prefixes"]
    audit.require(len(csv) == {"zhang": 2, "liu": 2, "wang": 4, "kahsay": 1}[name],
                  "missing sample streams")
    rows = 0
    for path, spec in csv.items():
        audit.require(path.startswith(name + "/") and spec["rows"] > 0, "wrong stream")
        with z.open(CROSS + "/" + path) as stream:
            block = [stream.readline() for _ in range(1 + spec["rows"])]
        audit.require(all(block) and audit.digest(b"".join(block)) == spec["sha256"],
                      "CSV prefix differs from original " + path)
        rows += spec["rows"]
    receipts = 0
    if "lean" in sample:
        files = {
            "zhang": ["zhang/output/lean.json"],
            "liu": ["liu/lean.json"],
            "wang": ["wang/evidence/wang/result.json", "wang/observer/evidence/result.json"],
            "kahsay": ["kahsay/output/study/kahsay/result.json"],
        }
        proof = sample["lean"]
        checks = [proof["timing"], proof["observer"]] if name == "wang" else [proof]
        for path, check in zip(files[name], checks, strict=True):
            stored = json.loads(z.read(CROSS + "/" + path))
            audit.require(check == stored.get("lean", stored), "different Lean receipt " + path)
            receipts += 1
    return dict(csv_files=len(csv), exact_rows=rows, identical_lean_receipts=receipts)
