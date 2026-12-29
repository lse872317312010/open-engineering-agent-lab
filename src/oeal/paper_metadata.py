"""Bounded bibliographic metadata only. No paper content or access claims."""

import json
import re
import time
from datetime import datetime, timezone
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import __version__
from .paper_source import _constant, _decode, _float, _object

MAX_RESPONSE_BYTES = 2 * 1024**2


def normalize_doi(value):
    """Conservative DOI matching. Only decode escapes in resolver URLs."""
    if not isinstance(value, str):
        return None
    value = re.sub(r"^doi:\s*", "", value.strip(), flags=re.I)
    if re.search(r"[\x00-\x20\x7f]", value):
        return None
    if re.match(r"^https?://(?:dx\.)?doi\.org/", value, re.I):
        try:
            value = unquote(urlsplit(value).path[1:], errors="strict")
        except ValueError:
            return None
    # Avoid ambiguous unescaped URL query/fragment delimiters in identifiers.
    if "?" in value or "#" in value:
        return None
    if re.fullmatch(r"10\.[0-9]{4,9}/[!-~]+", value):
        return value.lower()
    return None


def _crossref_year(item):
    for key in ("issued", "published", "published-print", "published-online"):
        try:
            year = item[key]["date-parts"][0][0]
        except (KeyError, IndexError, TypeError):
            continue
        if type(year) is int:
            return year


def project_record(doi, title, year):
    """Store only normalized bibliographic fields, including for manual observations."""
    title = " ".join(title.split()) if isinstance(title, str) else ""
    if any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in title):
        title = ""
    return {
        "doi": normalize_doi(doi),
        "title": title,
        "year": year if type(year) is int and 1000 <= year <= 9999 else None,
    }


def parse_records(source, payload):
    """Project a provider response onto a common schema without guessing missing data."""
    if not isinstance(payload, dict):
        raise ValueError("expected a metadata response object")
    if source == "crossref":
        message = payload.get("message")
        if payload.get("status", "ok") != "ok" or not isinstance(message, dict):
            raise ValueError("invalid Crossref response")
        items = message.get("items")
    elif source == "openalex":
        items = payload.get("results")
    else:
        raise ValueError("unsupported metadata source")
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ValueError("expected a list of metadata objects")
    records = []
    for item in items:
        if source == "crossref":
            doi = item.get("DOI")
            titles = item.get("title")
            title = titles[0] if isinstance(titles, list) and titles else ""
            year = _crossref_year(item)
        else:
            doi = item.get("doi")
            title = item.get("title") or item.get("display_name")
            year = item.get("publication_year")
        records.append(project_record(doi, title, year))
    return records


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _crossref_url(query, limit):
    if not isinstance(query, str) or not query.strip() or len(query) > 512:
        raise ValueError("expected a nonempty query of at most 512 characters")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    return "https://api.crossref.org/works?" + urlencode(
        {
            "query.bibliographic": query,
            "rows": limit,
            "select": "DOI,title,issued",
        }
    )


def fetch_crossref(query, limit):
    """One keyless first-page request. Keep failures distinct from empty results."""
    url = _crossref_url(query, limit)
    result = dict(
        source="crossref",
        query=query,
        url=url,
        status="error",
        records=[],
        observed_via="api",
        observed_on=datetime.now(timezone.utc).date().isoformat(),
    )
    request = Request(url, headers={"User-Agent": f"OpenEngineeringAgentLab/{__version__}"})
    try:
        with build_opener(_NoRedirect()).open(request, timeout=10) as response:
            data = response.read(MAX_RESPONSE_BYTES + 1)
        if len(data) > MAX_RESPONSE_BYTES:
            raise ValueError("oversized response")
        # Use paper_source's strict JSON rules without changing its pinned bytes.
        payload = json.loads(
            _decode(data), object_pairs_hook=_object, parse_float=_float, parse_constant=_constant
        )
        records = parse_records("crossref", payload)
        if len(records) > limit:
            raise ValueError("unexpected record count")
        result.update(status="ok", records=records)
    except HTTPError as exc:
        result["error"] = f"HTTP {exc.code}"
        exc.close()
    except (OSError, HTTPException, ValueError, RecursionError) as exc:
        result["error"] = type(exc).__name__
    return result


def search_crossref(queries, limit):
    """Validate the entire request before going online and stop after a source failure."""
    if not 1 <= len(queries) <= 8:
        raise ValueError("expected 1 to 8 Crossref queries")
    urls = {query: _crossref_url(query, limit) for query in queries}
    batches = []
    for query, url in urls.items():
        if batches and batches[-1]["status"] != "ok":
            batches.append(
                dict(source="crossref", query=query, url=url, status="skipped", records=[])
            )
            continue
        if batches:
            # Public query pool: one concurrent request and one query per second.
            time.sleep(1)
        batches.append(fetch_crossref(query, limit))
    return batches
