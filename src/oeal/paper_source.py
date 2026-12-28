"""Bounded local paper intake and source-bound character anchors.

Intake records extracted text, not a verified reading of mathematics, tables,
edition or authorship. It neither fetches documents nor performs OCR.
"""

import hashlib
import json
import math
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from pathlib import Path

SCHEMA = "oeal.paper-source/1"
MAX_SOURCE_BYTES = 20 * 1024**2
MAX_TEXT_BYTES = 8 * 1024**2
MAX_JSON_BYTES = 64 * 1024**2
MAX_PAGES = 300
PDF_TIMEOUT_S = 30


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _utf8(text):
    try:
        return text.encode("utf-8")
    except UnicodeError as exc:
        raise ValueError("invalid Unicode source text") from exc


def _digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _read_bytes(path, limit):
    path = Path(path)
    if not path.is_file():
        raise ValueError("source must be an existing local regular file")
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("empty or oversized input")
    return data


def _decode(data):
    try:
        return data.decode("utf-8")
    except UnicodeError as exc:
        raise ValueError("source must contain valid UTF-8 text") from exc


def _object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON field")
        out[key] = value
    return out


def _float(text):
    result = float(text)
    if not math.isfinite(result):
        raise ValueError("nonfinite JSON number")
    return result


def _constant(_text):
    raise ValueError("nonfinite JSON number")


def read_json(path):
    """Load bounded UTF-8 JSON with duplicate fields and nonfinite numbers rejected."""
    return json.loads(
        _decode(_read_bytes(path, MAX_JSON_BYTES)),
        object_pairs_hook=_object,
        parse_float=_float,
        parse_constant=_constant,
    )


def _check_text(text):
    if (
        not isinstance(text, str)
        or not text.strip()
        or any(ord(char) < 32 and char not in "\r\n\t" for char in text)
    ):
        raise ValueError("empty or invalid page text; no OCR or guess fallback")
    encoded = _utf8(text)
    if len(encoded) > MAX_TEXT_BYTES:
        raise ValueError("extracted text too large")
    return encoded


def _check_identity(citation, source_kind):
    if not isinstance(citation, str) or not citation.strip() or len(_utf8(citation)) > 4096:
        raise ValueError("nonempty bounded citation required")
    if source_kind not in ("paper", "transcription"):
        raise ValueError("source_kind must be paper or transcription")


def _extract_pdf(raw):
    if not raw.startswith(b"%PDF-"):
        raise ValueError("invalid PDF signature")
    executable = shutil.which("pdftotext")
    if executable is None:
        raise ValueError("local PDF intake requires pdftotext; no fallback")
    try:
        version = subprocess.run(
            [executable, "-v"], capture_output=True, timeout=5, check=True
        )
        match = re.search(rb"pdftotext version ([0-9.]+)", version.stderr + version.stdout)
        if not match:
            raise ValueError("unable to determine pdftotext version")
        # Extract from the already hashed bytes, not a path that could change
        # between reading the source and invoking the extractor. Reading at
        # most limit+1 from stdout and killing on timeout/oversize bounds memory.
        with tempfile.TemporaryFile() as snapshot:
            snapshot.write(raw)
            snapshot.seek(0)
            with subprocess.Popen(
                [executable, "-enc", "UTF-8", "-", "-"],
                stdin=snapshot,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            ) as process:
                with ThreadPoolExecutor(max_workers=2) as executor:
                    future = executor.submit(process.stdout.read, MAX_TEXT_BYTES + 1)
                    diagnostics = executor.submit(process.stderr.read, 32769)
                    try:
                        extracted = future.result(timeout=PDF_TIMEOUT_S)
                        if len(extracted) > MAX_TEXT_BYTES:
                            raise ValueError("extracted PDF text too large")
                        warning = diagnostics.result(timeout=5)
                        if process.wait(timeout=5) or warning:
                            raise ValueError("PDF text extraction failed or warned")
                    finally:
                        if process.poll() is None:
                            process.kill()
                            process.wait()
    except (OSError, subprocess.SubprocessError, TimeoutError) as exc:
        raise ValueError("PDF text extraction unavailable or timed out") from exc

    text = _decode(extracted)
    if not text.endswith("\f"):
        raise ValueError("PDF extractor did not return explicit page boundaries")
    pages = text[:-1].split("\f")
    return "pdftotext:" + match.group(1).decode("ascii"), pages


def ingest_source(path: Path, *, citation: str, source_kind: str = "paper") -> dict:
    """Read a caller-selected .txt, .md or text-bearing .pdf without network use."""
    _check_identity(citation, source_kind)
    path = Path(path)
    raw = _read_bytes(path, MAX_SOURCE_BYTES)
    if path.suffix.lower() == ".pdf":
        extractor, texts = _extract_pdf(raw)
    elif path.suffix.lower() in (".txt", ".md"):
        extractor, texts = "utf8", [_decode(raw)]
    else:
        raise ValueError("unsupported local source format; use .txt, .md or .pdf")
    if not 1 <= len(texts) <= MAX_PAGES:
        raise ValueError("page count exceeds supported limit")
    pages = [
        {"page": number, "text": text, "sha256": _hash(_check_text(text))}
        for number, text in enumerate(texts, start=1)
    ]
    return verify_source({
        "schema": SCHEMA,
        "citation": citation,
        "source_kind": source_kind,
        "source_sha256": _hash(raw),
        "extractor": extractor,
        "pages": pages,
    })


def verify_source(source, source_path=None):
    """Validate the manifest; optionally re-extract the original file independently."""
    fields = {"schema", "citation", "source_kind", "source_sha256", "extractor", "pages"}
    if not isinstance(source, dict) or set(source) != fields or source["schema"] != SCHEMA:
        raise ValueError("unknown or incomplete paper source manifest")
    _check_identity(source["citation"], source["source_kind"])
    if not _digest(source["source_sha256"]):
        raise ValueError("invalid raw source SHA-256")
    extractor = source["extractor"]
    if not isinstance(extractor, str) or (
        extractor != "utf8" and re.fullmatch(r"pdftotext:[0-9.]+", extractor) is None
    ):
        raise ValueError("unknown source extractor")
    pages = source["pages"]
    if (
        not isinstance(pages, list) or not 1 <= len(pages) <= MAX_PAGES
        or (extractor == "utf8" and len(pages) != 1)
    ):
        raise ValueError("invalid page list")
    total = 0
    for number, page in enumerate(pages, start=1):
        if (
            not isinstance(page, dict) or set(page) != {"page", "text", "sha256"}
            or type(page["page"]) is not int or page["page"] != number
            or not _digest(page["sha256"])
        ):
            raise ValueError("invalid, duplicate or missing page")
        encoded = _check_text(page["text"])
        total += len(encoded)
        if total > MAX_TEXT_BYTES or _hash(encoded) != page["sha256"]:
            raise ValueError("extracted page digest mismatch or total text too large")
    if extractor == "utf8" and pages[0]["sha256"] != source["source_sha256"]:
        raise ValueError("UTF-8 raw and page SHA-256 must agree")
    if source_path is not None:
        actual = ingest_source(
            source_path, citation=source["citation"], source_kind=source["source_kind"]
        )
        if source != actual:
            raise ValueError("manifest differs from independently extracted original")
    return source


def _validated_anchor(source, anchor):
    if not isinstance(anchor, dict) or set(anchor) != {"page", "start", "end", "sha256"}:
        raise ValueError("invalid source anchor")
    page, start, end = (anchor[key] for key in ("page", "start", "end"))
    if (
        any(type(value) is not int for value in (page, start, end))
        or not 1 <= page <= len(source["pages"])
        or not _digest(anchor["sha256"])
    ):
        raise ValueError("invalid source anchor location or digest")
    text = source["pages"][page - 1]["text"]
    if not 0 <= start < end <= len(text):
        raise ValueError("source anchor out of bounds or empty")
    excerpt = text[start:end]
    if not excerpt.strip() or _hash(_utf8(excerpt)) != anchor["sha256"]:
        raise ValueError("source anchor digest mismatch or empty excerpt")
    return excerpt


def validate_anchors(source, anchors):
    """Verify the source once, then match each supplied half-open codepoint span."""
    verify_source(source)
    return [_validated_anchor(source, anchor) for anchor in anchors]


def validate_anchor(source, anchor):
    """Return the exact matched excerpt from a verified source."""
    return validate_anchors(source, [anchor])[0]
