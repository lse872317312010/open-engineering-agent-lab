"""Thin typed link contract shared by verified paper-specific adapters.

The adapter remains responsible for source, model, ledger and stream verification.
This module handles only typed display references and static local navigation.
"""

import re
from dataclasses import dataclass
from html import escape
from html.parser import HTMLParser

from tools.workbench.paper_lc_evidence import SHA, require


def _h(value):
    return escape(str(value), quote=True)


@dataclass(frozen=True)
class StreamRef:
    id: str
    case: str
    digest: str
    units: tuple
    rows: int
    period: float
    terminal: str  # observation / interval_end / digital_execution


@dataclass(frozen=True)
class PortRef:
    symbol: str
    stream: str
    column: str
    unit: str
    epoch: str
    offset: int
    role: str


@dataclass(frozen=True)
class CaseRef:
    case: str
    model: str
    source_manifest: str
    ledger: str
    confirmation: str | None
    streams: tuple
    ports: tuple


def validate_case(ref, expected, symbols):
    """Compare only to adapter-verified scope; no self-certified mapping."""
    require(isinstance(ref, CaseRef) and ref == expected, "case/model/stream/role identity differs")
    require(
        all(
            isinstance(x, str) and SHA.fullmatch(x)
            for x in (ref.model, ref.source_manifest, ref.ledger)
        )
        and (ref.confirmation is None or SHA.fullmatch(ref.confirmation)),
        "invalid case digest",
    )
    streams = {s.id: s for s in ref.streams}
    require(len(streams) == len(ref.streams), "duplicate stream")
    for s in ref.streams:
        require(
            s.case == ref.case
            and SHA.fullmatch(s.digest)
            and type(s.rows) is int
            and s.rows > 0
            and s.period > 0
            and s.terminal in ("observation", "interval_end", "digital_execution")
            and len(dict(s.units)) == len(s.units),
            "stream case/digest/terminal/column identity differs",
        )
    names = {p.symbol for p in ref.ports}
    require(len(names) == len(ref.ports) and names == set(symbols), "duplicate/dangling symbol")
    for p in ref.ports:
        s = streams.get(p.stream)
        require(s is not None, "dangling stream")
        require(
            dict(s.units).get(p.column) == symbols[p.symbol] == p.unit,
            "port column or unit differs",
        )
        require(
            (p.role, p.epoch, p.offset, s.terminal)
            in {
                ("native", "k", 0, "observation"),
                ("native", "k", 0, "interval_end"),
                ("issued", "k", 0, "observation"),
                ("issued", "k", 0, "interval_end"),
                ("next_observed", "k+1", 1, "observation"),
                ("digital_before", "before_execution", 0, "digital_execution"),
                ("digital_after", "after_execution", 0, "digital_execution"),
                ("digital_equation", "execution", 0, "digital_execution"),
            },
            "port epoch/offset/recording role differs",
        )
    return ref


def model_sections(desc, target, param):
    """Shared exact equation/parameter markup; existing Hinkkanen byte layout."""
    out = ["<h6>1. 已确认方程 · 来源锚点与依赖端口</h6>"]
    for q in desc["equations"]:
        a = q["anchor"]
        require(
            q["name"] in target and set(q["dependencies"]) <= target.keys(),
            "dangling equation link",
        )
        links = " · ".join(f'<a href="#{target[k]}">{_h(k)}</a>' for k in q["dependencies"])
        out.append(
            f'<p><a href="#{target[q["name"]]}"><code>{_h(q["name"])}</code></a> = '
            f"<code>{_h(q['expr'])}</code> ({_h(q['unit'])})<br>"
            f"转写页 {a['page']} / [{a['start']},{a['end']}) / SHA256 "
            f"<code>{_h(a['sha256'])}</code><br>依赖：{links}</p>"
        )
    out.append("<h6>2. 参数 · 生成模型的实际值与单位</h6><dl>")
    for k, v in desc["parameters"].items():
        out.append(f'<dt id="{param[k]}">{_h(k)}</dt><dd>{_h(v["value"])} {_h(v["unit"])}</dd>')
    return out


def validate_local_html(html):
    """Ensure navigation only uses unique local anchors; no executable or foreign content."""

    class Scan(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids, self.links = [], []

        def handle_starttag(self, tag, attrs):
            require(tag not in ("script", "iframe", "img", "foreignobject"), "unsafe UI content")
            for key, value in attrs:
                require(not key.startswith("on") and key != "src", "unsafe UI attribute")
                if key == "id":
                    require(re.fullmatch(r"[A-Za-z0-9_-]+", value), "invalid anchor ID")
                    self.ids.append(value)
                elif key == "href":
                    require(re.fullmatch(r"#[A-Za-z0-9_-]+", value), "non-local link")
                    self.links.append(value[1:])

    scanner = Scan()
    scanner.feed(html)
    require(len(scanner.ids) == len(set(scanner.ids)), "duplicate HTML anchor")
    require(set(scanner.links) <= set(scanner.ids), "dangling HTML anchor")
    return html
