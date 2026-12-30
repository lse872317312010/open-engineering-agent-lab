"""Explicit review-only PDF control-glyph audit, never a paper-source manifest.

Reuse the strict intake extractor and its source/page/size/warning limits. The
derived view escapes, rather than removes, otherwise forbidden C0 characters.
It cannot be passed to the algorithm compiler as a verified source.
"""

import hashlib
import json
import re
from pathlib import Path

from oeal import paper_source as source

SCHEMA = "oeal.pdf-extraction-audit/1"
# Match the strict paper-source C0 rule (TAB, LF, CR permitted). Formfeeds
# are consumed only as the extractor's explicit page boundaries.
CONTROL = re.compile(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]")
MAX_CONTROLS = 4096
TOKEN = re.compile(r"\\(?:\\|u([0-9A-F]{4}))")


def recover_page(escaped: str) -> str:
    """Reverse the explicit display escaping; never interpret missing glyphs."""
    if not isinstance(escaped, str) or CONTROL.search(escaped):
        raise ValueError("Escaped page must be a string without raw forbidden controls")
    if len(source._utf8(escaped)) > 2 * source.MAX_TEXT_BYTES:
        raise ValueError("Escaped page exceeds supported size")
    parts = []
    cursor = 0
    while True:
        start = escaped.find("\\", cursor)
        if start == -1:
            parts.append(escaped[cursor:])
            break
        parts.append(escaped[cursor:start])
        match = TOKEN.match(escaped, start)
        if not match:
            raise ValueError("Invalid display escape")
        if match.group(1) is None:
            parts.append("\\")
        else:
            ch = chr(int(match.group(1), 16))
            if CONTROL.fullmatch(ch) is None or ch == "\f":
                raise ValueError("Unexpected escaped control")
            parts.append(ch)
        cursor = match.end()
    return "".join(parts)


def _page(text, number, global_byte, remaining):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Blank extracted page; no OCR or content guess")
    if "\f" in text:
        raise ValueError("Ambiguous page boundary")
    raw = source._utf8(text)
    if len(raw) > source.MAX_TEXT_BYTES:
        raise ValueError("Extracted page too large")
    # A page containing only whitespace and invalid glyphs is not readable.
    if not any(not ch.isspace() and ord(ch) >= 32 for ch in text):
        raise ValueError("No readable characters on extracted page")
    raw_offset = view_offset = cursor = 0
    controls = []
    parts = []
    for match in CONTROL.finditer(text):
        if len(controls) >= remaining:
            raise ValueError("Control-glyph evidence limit exceeded")
        prefix = text[cursor : match.start()]
        raw_offset += len(source._utf8(prefix))
        escaped_prefix = prefix.replace("\\", "\\\\")
        parts.append(escaped_prefix)
        view_offset += len(escaped_prefix)
        ch = match.group()
        token = f"\\u{ord(ch):04X}"
        controls.append(
            {
                "page": number,
                "codepoint": f"U+{ord(ch):04X}",
                "page_codepoint_offset": match.start(),
                "page_utf8_byte_offset": raw_offset,
                "extraction_utf8_byte_offset": global_byte + raw_offset,
                "escaped_codepoint_offset": view_offset,
                "escaped_token": token,
            }
        )
        parts.append(token)
        view_offset += len(token)
        raw_offset += len(source._utf8(ch))
        cursor = match.end()
    parts.append(text[cursor:].replace("\\", "\\\\"))
    view = "".join(parts)
    view_bytes = source._utf8(view)
    # A lossless check independent of the transformation above. Raw PDF
    # stdout must round-trip exactly, including literal backslashes.
    if source._utf8(recover_page(view)) != raw:
        raise ValueError("Escaped view did not round-trip")
    return {
        "page": number,
        "raw_utf8_bytes": len(raw),
        "raw_utf8_sha256": source._hash(raw),
        "extraction_start_byte_offset": global_byte,
        "escaped_utf8_bytes": len(view_bytes),
        "escaped_utf8_sha256": source._hash(view_bytes),
        "escaped_text": view,
        "control_count": len(controls),
        "controls": controls,
    }, raw


def _read_pdf(path):
    path = Path(path)
    if path.suffix.lower() != ".pdf" or path.is_symlink():
        raise ValueError("Audit requires an explicitly selected regular PDF")
    raw = source._read_bytes(path, source.MAX_SOURCE_BYTES)
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF signature")
    return raw


def audit_pdf(path: Path, *, citation: str) -> dict:
    """Produce a bounded, reversible local audit, not an accepted source."""
    source._check_identity(citation, "paper")
    return _audit_raw(_read_pdf(path), citation)


def _audit_raw(raw_pdf, citation):
    extractor, texts = source._extract_pdf(raw_pdf)
    if not 1 <= len(texts) <= source.MAX_PAGES:
        raise ValueError("Page count exceeds supported limit")

    extracted_digest = hashlib.sha256()
    pages = []
    total_controls = 0
    total_raw = 0
    total_view = 0
    for number, text in enumerate(texts, 1):
        reviewed, raw_page = _page(text, number, total_raw, MAX_CONTROLS - total_controls)
        # _extract_pdf strictly decodes UTF-8 stdout, verifies trailing FF,
        # and splits it into pages. Re-encoding exact Unicode and adding
        # one FF per page reconstructs those stdout bytes, not PDF bytes.
        extracted_digest.update(raw_page)
        extracted_digest.update(b"\f")
        total_raw += len(raw_page) + 1
        total_view += reviewed["escaped_utf8_bytes"]
        total_controls += reviewed["control_count"]
        if total_raw > source.MAX_TEXT_BYTES or total_view > 2 * source.MAX_TEXT_BYTES:
            raise ValueError("Raw/escaped extraction exceeds supported limit")
        pages.append(reviewed)
    if total_controls == 0:
        raise ValueError("No invalid C0 controls found; use ordinary paper-ingest")
    return {
        "schema": SCHEMA,
        "citation": citation,
        "source_pdf_sha256": source._hash(raw_pdf),
        "source_pdf_bytes": len(raw_pdf),
        "extractor": extractor,
        "extraction_utf8_sha256": extracted_digest.hexdigest(),
        "extraction_utf8_bytes": total_raw,
        "extraction_page_separator": "U+000C (includes final separator)",
        "offset_semantics": "All offsets zero-based: Unicode codepoints or UTF-8 bytes as named",
        "display_policy": "Backslashes doubled; invalid C0 represented as literal \\uXXXX",
        "control_count": total_controls,
        "pages": pages,
        "source_manifest": False,
        "scientific_acceptance": "not_evaluated",
        "required_next_step": (
            "Visually review original PDF and explicitly transcribe/model the equations; "
            "ordinary source and independent model-confirmation gates still apply."
        ),
    }


def _encoded(audit):
    raw = (
        json.dumps(audit, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode("utf-8")
    if len(raw) > source.MAX_JSON_BYTES:
        raise ValueError("Audit output exceeds supported size")
    return raw


def audit_file(path: Path, output: Path, *, citation: str, verify_only=False) -> dict:
    """Create once, or verify exact audit bytes by fresh extraction of original."""
    output = Path(output)
    if output.is_symlink():
        raise ValueError("Linked audit output is not supported")
    if not verify_only and output.exists():
        raise FileExistsError(output)
    if verify_only and not output.is_file():
        raise ValueError("Missing audit output")
    source._check_identity(citation, "paper")
    raw_pdf = _read_pdf(path)
    if verify_only:
        actual = source._read_bytes(output, source.MAX_JSON_BYTES)
        # Check original bytes and audit identity before invoking Poppler.
        # Parse the same immutable snapshot subsequently compared byte-for-byte.
        prior = json.loads(
            source._decode(actual),
            object_pairs_hook=source._object,
            parse_float=source._float,
            parse_constant=source._constant,
        )
        if (
            not isinstance(prior, dict)
            or prior.get("schema") != SCHEMA
            or prior.get("citation") != citation
            or prior.get("source_pdf_sha256") != source._hash(raw_pdf)
            or prior.get("source_pdf_bytes") != len(raw_pdf)
        ):
            raise ValueError("Audit does not match selected original PDF/citation")
    audit = _audit_raw(raw_pdf, citation)
    expected = _encoded(audit)
    if verify_only:
        if actual != expected:
            raise ValueError("Audit differs from freshly extracted original or canonical view")
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as handle:
            handle.write(expected)
    return audit
