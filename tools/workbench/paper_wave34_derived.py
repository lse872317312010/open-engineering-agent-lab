"""Private derived-only helpers for two reviewed Wave34 panels."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require


def exact_result(path, digest, expected, *, indent):
    require(digest == expected, "reviewed aggregate digest required")
    p = Path(path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == expected, "aggregate bytes differ")

    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate aggregate JSON key")
            out[k] = v
        return out

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, sort_keys=True, indent=indent, allow_nan=False) + "\n").encode() == raw,
        "noncanonical aggregate JSON",
    )
    return r


def pins(root, expected):
    for relative, digest in expected.items():
        require(
            _digest(_file(root, relative).read_bytes()) == digest,
            "reviewed implementation or fixture bytes differ",
        )


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def near(a, b, *, atol=1e-12):
    return number(a) and number(b) and math.isclose(a, b, rel_tol=1e-12, abs_tol=atol)


def bars(title, pairs, unit):
    """A bounded, zero-based SVG bar chart of actual aggregate magnitudes."""
    require(pairs and all(number(v) and v >= 0 for _, v in pairs), "invalid bar data")
    maximum = max(v for _, v in pairs) or 1.0
    height = 30 * len(pairs) + 38
    parts = [
        f'<svg viewBox="0 0 640 {height}" role="img" aria-label="{_h(title)}">',
        f'<text x="8" y="15" font-size="13">{_h(title)} ({_h(unit)})</text>',
    ]
    for i, (label, value) in enumerate(pairs):
        y = 32 + 30 * i
        width = 280 * value / maximum
        parts.append(
            f'<text x="4" y="{y + 11}" font-size="11">{_h(label)}</text>'
            f'<rect x="245" y="{y}" width="{width:.4f}" height="14" fill="#3577a5"/>'
            f'<text x="{250 + width:.4f}" y="{y + 11}" font-size="11">{value:.6g}</text>'
        )
    return "".join(parts) + "</svg>"
