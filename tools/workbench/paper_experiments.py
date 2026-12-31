"""Offline, read-only HTML projection of the reviewed paper experiment catalog.

The input is the public catalog JSON, never a source or result directory. This
renderer does not execute its documented commands and does not load receipts.
It checks the catalog against the bundled manifest and presents queue metadata
as metadata only. The input's queue digest is not a new verification of its
underlying provider responses.
"""

from __future__ import annotations

import argparse
import re
from collections import Counter
from html import escape
from pathlib import Path
from typing import Literal, NamedTuple
from urllib.parse import urlsplit

from oeal.paper_experiments import catalog
from oeal.paper_metadata import normalize_doi
from oeal.paper_source import read_json

SCHEMA = "oeal.paper-experiment-catalog/1"
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
JOIN_FIELDS = {"queue_match", "queue_metadata"}
COHORTS = (
    ("frontier_dec30", "前沿论文 · Frontier intake"),
    ("classic36", "经典论文 · Classic supplements"),
    ("fixed24", "固定论文 · Fixed-cohort supplements"),
)
GATE_NAMES = {
    "algorithm": "算法模型",
    "native": "原生仿真",
    "publication": "原论文数值",
    "hardware": "独立硬件",
}
STYLE = """
:root{color-scheme:light;--ink:#142425;--muted:#455c60;--line:#c7d8d7;
--paper:#fff;--wash:#f0f6f5;--accent:#175f59}
*{box-sizing:border-box}
body{margin:0;background:var(--wash);color:var(--ink);font:16px/1.55
system-ui,-apple-system,sans-serif}
main{margin:auto;max-width:1180px;padding:clamp(14px,3vw,38px)}
h1{font-size:clamp(1.65rem,4vw,2.5rem);line-height:1.15;margin:0 0 0.8rem}
h2{margin:2rem 0 .8rem;font-size:1.4rem}
h3{font-size:1.1rem;margin:0 0 .45rem;overflow-wrap:anywhere}
p{margin:.45rem 0}.muted{color:var(--muted)}
.panel,article{background:var(--paper);border:1px solid var(--line);
border-radius:12px;padding:1rem;margin:.7rem 0}
.panel{border-left:4px solid var(--accent)}
summary{cursor:pointer;font-weight:650;color:var(--accent)}
.metrics,.gates{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
gap:.5rem;margin:.75rem 0}.metric,.gate{padding:.6rem;border:1px solid var(--line);
border-radius:8px;background:#f8faf9}
.badge{display:inline-block;border:1px solid #a3beb8;border-radius:.4rem;
padding:.12rem .45rem;font-size:.82rem;margin:.1rem .2rem .1rem 0;
overflow-wrap:anywhere}
code{font:0.85em ui-monospace,SFMono-Regular,Consolas,monospace;
overflow-wrap:anywhere}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#edf3f2;
padding:.7rem;border-radius:6px;margin:.35rem 0}
dl{display:grid;grid-template-columns:minmax(110px,22%) 1fr;gap:.3rem .7rem}
dt{color:var(--muted);font-weight:600}dd{margin:0;overflow-wrap:anywhere}
ul{padding-left:1.25rem}li{overflow-wrap:anywhere}
a{color:var(--accent)}nav a{display:inline-block;margin:.2rem .65rem .2rem 0}
@media(max-width:500px){dl{grid-template-columns:1fr}dt{margin-top:.4rem}}
"""


def _h(value):
    return escape(str(value), quote=True)


def _match_manifest(document):
    """Reject noncatalog content, scope/gate mutations, and unsupported joins.

    The canonical generator is the only authority for capability fields.
    A saved catalog from a different reviewed manifest needs that checkout.
    The optional queue join is display-only; do not claim its digest is an
    independently verified source or an experiment receipt.
    """
    reference = catalog()
    if type(document) is not dict or set(document) != set(reference):
        raise ValueError("expected canonical paper experiment catalog fields")
    if document["schema"] != SCHEMA:
        raise ValueError("unsupported catalog schema")
    if any(
        document[key] != reference[key] for key in ("reviewed_base", "manifest_sha256", "scope")
    ):
        raise ValueError("catalog does not match the reviewed bundled manifest")
    queue_hash = document["queue_sha256"]
    if queue_hash is not None and (
        not isinstance(queue_hash, str) or not SHA256.fullmatch(queue_hash)
    ):
        raise ValueError("invalid queue fingerprint")
    entries = document["entries"]
    expected = {row["doi"]: row for row in reference["entries"]}
    if type(entries) is not list or len(entries) not in (1, len(expected)):
        raise ValueError("catalog must be full or an exact single-DOI selection")
    seen = []
    for row in entries:
        if type(row) is not dict or not isinstance(row.get("doi"), str):
            raise ValueError("invalid catalog row")
        doi = row["doi"]
        current = expected.get(doi)
        if (
            current is None
            or set(row) != set(current)
            or any(row[k] != current[k] for k in current.keys() - JOIN_FIELDS)
        ):
            raise ValueError("entry differs from reviewed capability or evidence scope")
        if doi in seen:
            raise ValueError("duplicate catalog DOI")
        seen.append(doi)
        if row["intake_cohort"] not in dict(COHORTS):
            raise ValueError("unknown intake cohort")
        if row["source_url"] != "https://doi.org/" + doi:
            raise ValueError("unexpected source URL")
        join, meta = row["queue_match"], row["queue_metadata"]
        if queue_hash is None:
            if join != "not_requested" or meta is not None:
                raise ValueError("queue join without queue digest")
        elif join == "not_in_queue":
            if meta is not None:
                raise ValueError("unmatched row contains metadata")
        elif join == "matched":
            if (
                type(meta) is not dict
                or set(meta) != {"doi", "title", "year", "evidence_level"}
                or meta["doi"] != doi
                or meta["evidence_level"] != "metadata_only"
                or not isinstance(meta["title"], str)
                or not meta["title"].strip()
                or len(meta["title"]) > 4096
                or (meta["year"] is not None and type(meta["year"]) is not int)
            ):
                raise ValueError("invalid metadata-only queue join")
        else:
            raise ValueError("invalid queue join state")
    if seen != sorted(seen):
        raise ValueError("catalog DOI order differs from canonical ordering")
    return entries


def _paper_anchor(cohort, identity):
    """Stable ASCII, injective within the canonical row key space.

    Full hex avoids lossy slug collisions or truncated hash collisions. The
    classic roster ID is independent of corrigible DOI/source metadata.
    No position-based alias is published: an old ambiguous bookmark cannot
    safely identify a paper after the underlying list has changed.
    """
    if cohort == "classic36":
        if not isinstance(identity, str) or not re.fullmatch(r"[1-9]\.[1-7]", identity):
            raise ValueError("invalid classic roster anchor identity")
        return "paper-classic36-roster-" + identity.replace(".", "-")
    if cohort not in ("fixed24", "frontier_dec30"):
        raise ValueError("unknown paper anchor cohort")
    doi = normalize_doi(identity)
    if doi is None:
        raise ValueError("invalid paper DOI anchor identity")
    return f"paper-{cohort}-doi-{doi.encode('ascii').hex()}"


def _catalog_anchor(row):
    cohort = row["intake_cohort"]
    ref = row["cohort_ref"]
    if cohort == "classic36":
        if ref is None or ref["group"] != "classic":
            raise ValueError("classic catalog anchor requires canonical roster reference")
        return _paper_anchor(cohort, ref["id"])
    if cohort == "fixed24":
        if ref is None or ref["group"] != "fixed24" or ref["id"] != row["doi"]:
            raise ValueError("fixed catalog anchor requires canonical DOI reference")
    elif ref is not None:
        raise ValueError("unexpected frontier supplemental reference")
    return _paper_anchor(cohort, row["doi"])


def _item(name, value):
    return f"<dt>{_h(name)}</dt><dd>{_h(value)}</dd>"


def _code_item(name, value):
    return f"<dt>{_h(name)}</dt><dd><code>{_h(value)}</code></dd>"


def _argv(value):
    return "<pre><code>" + _h(" ".join(value)) + "</code></pre>"


def _row(row, *, embedded=False, local_lc_panel=None):
    entry = row["entrypoint"]
    queue_meta = row["queue_metadata"]
    cohort = row["cohort_ref"]
    opener = (
        '<div class="panel" data-supplement="catalog-pointer"><h4>目录补充证据与入口</h4>'
        if embedded
        else (
            f'<article id="{_h(_catalog_anchor(row))}" data-cohort="{_h(row["intake_cohort"])}"'
            f' data-doi="{_h(row["doi"])}" data-availability="{_h(row["availability"])}">'
        )
    )
    parts = [
        opener,
        f"<h3>{_h(row['label'])}</h3>",
        '<p class="muted"><code>' + _h(row["doi"]) + "</code></p>",
        '<div><span class="badge">' + _h(row["source_status"]) + "</span>",
        '<span class="badge">' + _h(row["availability"]) + "</span>",
        '<span class="badge">' + _h(row["queue_match"]) + "</span></div>",
        "<dl>",
        _code_item("公开 DOI", row["source_url"]),
        _item("来源权限", row["rights"]),
        _item("输入策略", row["input_policy"]),
        _item("限定范围", row["scope"]),
        _item("下一门槛", row["remaining_gate"]),
        _code_item("仓库文档", row["documentation"]),
    ]
    if queue_meta is not None:
        parts.extend(
            [
                _item("检索标题（仅元数据）", queue_meta["title"]),
                _item("检索年份", queue_meta["year"] if queue_meta["year"] is not None else "未知"),
                _item("检索证据等级", queue_meta["evidence_level"]),
            ]
        )
    if cohort is not None:
        parts.append(_item("原清单身份", cohort["group"] + " · " + cohort["id"]))
    parts.extend(["</dl>", '<div class="gates">'])
    for gate, label in GATE_NAMES.items():
        parts.append(
            f'<div class="gate"><strong>{_h(label)}</strong><br>'
            f"<code>{_h(row['gates'][gate])}</code></div>"
        )
    parts.extend(
        [
            "</div>",
            "<p>科学验收：<code>" + _h(row["scientific_acceptance"]) + "</code>；",
            "凭证：<code>" + _h(row["receipt_state"]) + "</code>。</p>",
            "<details><summary>复现实验入口及预期产物（不执行）</summary>",
        ]
    )
    if entry is None:
        parts.append(
            "<p>无当前受审核的可调用入口。可能是已保留归档实验或尚缺源；"
            "请依据限定范围与下一门槛，不据此推断实验是否完成。</p>"
        )
    else:
        parts.extend(
            [
                "<p>人工在授权环境运行：</p>",
                _argv(entry["argv"]),
            ]
        )
        if entry["verify_argv"]:
            parts.extend(["<p>可选人工复核：</p>", _argv(entry["verify_argv"])])
        parts.extend(
            [
                "<p>本地模块：<code>" + _h(entry["path"]) + "</code></p>",
                "<p>入口文件摘要（不是运行凭证）：<code>" + _h(entry["sha256"]) + "</code></p>",
                "<p>限定管线：" + _h(" → ".join(row["pipeline_stages"])) + "</p>",
                "<p>预期产物（未读取、不可下载）：</p><ul>",
            ]
        )
        parts.extend(f"<li><code>{_h(item)}</code></li>" for item in row["expected_artifacts"])
        parts.append("</ul>")
        if any(token in row["expected_artifacts"] for token in ("view.json", "evidence.json")):
            parts.append(
                "<p>已有模型视图或证据接口：需要操作者验证同次运行的本地文件后"
                "才可展开结构、参数和波形；此处不绘制推断的模型图。</p>"
            )
    if cohort is not None:
        parts.extend(
            ["<p>原清单核查（仅命令文本，未读取旧门槛）：</p>", _argv(cohort["inventory_argv"])]
        )
    parts.append("</details>")
    if local_lc_panel is not None:
        parts.append(local_lc_panel)
    parts.append("</div>" if embedded else "</article>")
    return "".join(parts)


def _historical_card(row, cohort, supplement, *, local_panel=None):
    """Project only canonical inventory fields, never its raw receipts or paths."""
    fixed = cohort == "fixed24"
    paper_id = row["doi"] if fixed else row["id"]
    anchor = _paper_anchor(cohort, paper_id)
    if supplement is not None and _catalog_anchor(supplement) != anchor:
        raise ValueError("historical supplement does not match canonical row anchor")
    if fixed:
        title = row["title"] or row["label"]
        doi = row["doi"]
        source = row["doi_url"]
        fields = (
            _item("固定组", row["group"]),
            _item("原清单标签", row["label"]),
            _code_item("公开来源", source),
            _code_item("原清单来源说明", row["source_note"]),
            _item("原清单限定范围", row["scope"]),
        )
        old = tuple(row[key] for key in ("algorithm", "integration", "publication", "hardware"))
    else:
        title = row["title"]
        source = row["source_pointer"]
        # DOI is only supplied from the canonical public pointer or reviewed
        # supplemental row; never guessed from title or file name.
        doi = (
            supplement["doi"]
            if supplement
            else normalize_doi(source)
            if source.startswith("https://doi.org/")
            else None
        )
        fields = (
            _item("经典清单编号", paper_id),
            _item("原清单引文", row["citation_label"]),
            _item("优先级", row["priority"]),
            _item("原清单 PDF 来源状态", row["source_status"]),
            _item("原清单来源版本", row["source_edition"]),
            _code_item("公开来源指针", source),
            _item("限定原生范围", row["native_scope"] or "原清单未提供"),
        )
        old = tuple(
            row[key]
            for key in ("algorithm_gate", "native_gate", "publication_gate", "hardware_gate")
        )
    url = urlsplit(source)
    if url.scheme != "https" or not url.hostname or url.username or url.password:
        raise ValueError("historical source must be a public HTTPS pointer")
    # The source pointer is shown as text only; no navigation or fetch.
    parts = [
        f'<article id="{_h(anchor)}" data-cohort="{_h(cohort)}"'
        f' data-paper-id="{_h(paper_id)}"' + (f' data-doi="{_h(doi)}"' if doi else "") + ">",
        f"<h3>{_h(title)}</h3>",
        '<p class="muted"><code>' + _h(doi or "原清单未提供 DOI") + "</code></p>",
        "<dl>",
        *fields,
        _item("原清单下一门槛", row["next_gate"]),
        "</dl>",
        "<p><strong>历史原始四门槛（逐字保留）</strong></p>",
        '<div class="gates">',
    ]
    for (gate, label), value in zip(GATE_NAMES.items(), old, strict=True):
        parts.append(
            f'<div class="gate" data-historical-gate="{_h(gate)}">'
            f"<strong>{_h(label)}</strong><br><code>{_h(value)}</code></div>"
        )
    parts.extend(
        [
            "</div>",
            "<p>原清单科学验收：<code>" + _h(row["scientific_acceptance"]) + "</code>。</p>",
        ]
    )
    if supplement is not None:
        parts.append(
            '<p class="muted">以下是另行审核的目录补充范围，不替换上方历史门槛、'
            "原始 PDF 状态或本次运行凭证。</p>"
        )
        parts.append(_row(supplement, embedded=True))
    if local_panel is not None:
        parts.append(local_panel)
    parts.append("</article>")
    return "".join(parts)


def frontier_fixture_paths(root):
    """Canonical curated frontier batches; subsequent waves preserve earlier ones."""
    directory = root / "research/paper-intake"
    return [
        root / "examples/paper/frontier-dec30-discovery.json",
        *sorted(directory.glob("frontier-dec30-wave*-discovery.json")),
    ]


def _portfolio_data(document, entries):
    """Read the two existing verified inventory projections, not another registry."""
    from benchmarks.paper_inventory import FIXTURES, ROOT, classic_inventory, inventory
    from oeal.ir import document_hash
    from oeal.paper_queue import build_queue, load_batches

    historical, _ = inventory()
    fixed = [row for row in historical if row["in_fixed_24"]]
    classic, _ = classic_inventory()
    if len(fixed) != 24 or len(classic) != 36:
        raise ValueError("historical portfolio must retain its pinned 24+36 identities")
    frontier = [row for row in entries if row["intake_cohort"] == "frontier_dec30"]
    newest = build_queue(load_batches(frontier_fixture_paths(ROOT)))
    if ({row["doi"] for row in frontier} != {row["doi"] for row in newest["candidates"]}
            or len(entries) != len(catalog()["entries"])):
        raise ValueError("historical portfolio requires the full current catalog")
    records = {("fixed24", row["doi"]): row for row in fixed} | {
        ("classic", row["id"]): row for row in classic
    }
    if len(records) != 60:
        raise ValueError("duplicate historical identity")
    supplements = {}
    for row in entries:
        ref = row["cohort_ref"]
        if ref:
            key = (ref["group"], ref["id"])
            if key not in records or key in supplements:
                raise ValueError("invalid or duplicate historical supplement")
            supplements[key] = row
        elif row not in frontier:
            raise ValueError("unbound non-frontier catalog row")
    # Separate, verified local metadata count, not a portfolio count.
    paths = [*FIXTURES, *frontier_fixture_paths(ROOT)]
    queue = build_queue(load_batches(paths))
    count = None
    if document["queue_sha256"] == document_hash(queue):
        if document != catalog(queue=queue):
            raise ValueError("catalog queue join differs from verified local fixture queue")
        count = len(queue["candidates"])
    return fixed, classic, frontier, supplements, count


def _pipeline_overview(entries, portfolio, local_panels):
    """Read-only navigation by declared capabilities; never infer scientific gates."""
    groups = (
        ("blocked", "无可调用入口",
         lambda r: r["entrypoint"] is None),
        ("native", "目录声明原生模型入口",
         lambda r: r["entrypoint"] is not None and "native-model" in r["pipeline_stages"]),
        ("bounded", "其他限定入口（未声明原生模型阶段）",
         lambda r: r["entrypoint"] is not None and "native-model" not in r["pipeline_stages"]),
    )
    out = [
        '<section class="panel" aria-label="管线入口分布">',
        "<h2>推进索引 · 按可调用范围定位</h2>",
        "<p>以下按目录声明分组，不代表论文已经复现或从未仿真。"
        "原生模型入口可能只是组件、静态或条件性实验；历史原清单与本次凭证独立。</p>",
        '<div class="metrics">',
    ]
    for group, label, predicate in groups:
        rows = [r for r in entries if predicate(r)]
        out.append(
            f'<div class="metric" data-portfolio-availability="{_h(group)}" '
            f'data-count="{len(rows)}"><strong>{len(rows)}</strong><br>{_h(label)}</div>'
        )
    out.append(
        f'<div class="metric" data-portfolio-availability="local-evidence" '
        f'data-count="{len(local_panels)}"><strong>{len(local_panels)}</strong>'
        "<br>本次另行核对的操作者证据面板</div></div>"
    )
    for _group, label, predicate in groups:
        rows = [r for r in entries if predicate(r)]
        if not rows:
            continue
        out.append(f"<details><summary>{_h(label)} · {len(rows)}</summary><ul>")
        out.extend(
            f'<li><a href="#{_h(_catalog_anchor(r))}">{_h(r["label"])}</a></li>' for r in rows
        )
        out.append("</ul></details>")
    if portfolio:
        fixed, classic, _, supplements, _ = portfolio
        pending = [r for r in classic if r["source_status"] == "exact_source_pending"]
        missing = len(fixed) + len(classic) - len(supplements)
        out.append(
            f"<p>历史原清单 {missing} 篇没有独立补充目录入口，"
            "不等于没有既有模型或历史实验。</p>"
        )
        out.append(
            f'<details><summary>经典原清单精确 PDF 待核 · {len(pending)}</summary><ul>'
        )
        for r in pending:
            note = "（原清单待核，另有补充目录）" if ("classic", r["id"]) in supplements else ""
            out.append(
                f'<li><a href="#{_h(_paper_anchor("classic36", r["id"]))}">'
                f'{_h(r["title"])}</a>{_h(note)}</li>'
            )
        out.append("</ul></details>")
    out.append("</section>")
    return "".join(out)


class _FrontierObservation(NamedTuple):
    """A request-local scope from a successful existing loader, never a gate pass."""

    dimension: Literal["source", "algorithm", "native", "publication", "hardware", "diagnostic"]
    scope: str
    identities: tuple[tuple[str, str], ...] = ()


def _frontier_evidence_index(entries, checked):
    unknown = "本次未加载相应核验凭证"
    columns = (("source", "原始来源身份"), *GATE_NAMES.items(), ("diagnostic", "限定诊断与反例"))
    frontier = [r for r in entries if r["intake_cohort"] == "frontier_dec30"]
    parts = [
        '<section class="panel" aria-label="前沿按论文核验范围" data-frontier-evidence-index="1">',
        "<h2>前沿逐篇证据 · 本次加载范围</h2>",
        "<p>入口、来源前提和既有目录状态不是运行凭证。仅列本次指定且通过既有加载器核验的限定证据；"
        "未加载或尚未分类不代表未做、失败或通过，不改原四级门槛。"
        "一篇论文可有多个独立范围，不汇总为通过率；完整论文和硬件不能由局部诊断推定。</p>",
        '<div style="overflow-x:auto"><table><thead><tr><th>前沿论文／声明入口</th>',
    ]
    parts.extend(f"<th>{_h(label)}</th>" for _, label in columns)
    parts.append("</tr></thead><tbody>")
    for row in frontier:
        doi = row["doi"]
        observations = checked.get(doi, ())
        parts.append(
            f'<tr data-frontier-index-doi="{_h(doi)}"><td>'
            f'<a href="#{_h(_catalog_anchor(row))}">{_h(row["label"])}</a>'
            f'<br><code>{_h(row["availability"])}</code>'
            f'<br>声明来源：{_h(row["source_status"])}'
            f'<br>下一门槛：{_h(row["remaining_gate"])}</td>'
        )
        for dimension, _ in columns:
            items = [o for o in observations if o.dimension == dimension]
            parts.append(f'<td data-frontier-dimension="{dimension}">')
            if not items:
                parts.append(f'<span data-frontier-unknown="1">{unknown}</span>')
            else:
                for item in items:
                    parts.append(f'<p data-frontier-scoped="1">{_h(item.scope)}</p>')
                    parts.extend(
                        f'<p>{_h(label)} <code>{_h(digest)}</code></p>'
                        for label, digest in item.identities
                    )
            parts.append("</td>")
        parts.append("</tr>")
    parts.append("</tbody></table></div></section>")
    return "".join(parts)


def render_catalog(
    document, *, include_historical=False, lc_evidence=None, scara_evidence=None, fcs_evidence=None,
    lc_port_links=False, frontier_evidence_index=False,
    neuralactuator_command_evidence=None,
    ferkl_lowfreq_evidence=None,
    sun_evidence=None,
    openmct_sampled_evidence=None,
    zhang_evidence=None, gier_evidence=None, kang_evidence=None, liu_evidence=None,
    yepes_evidence=None, yepes_continuous_evidence=None, yepes_voltage_evidence=None,
    zezula_evidence=None, liu_cta_evidence=None, wu_evidence=None,
    liu_cta_test234_evidence=None,
    liu_cta_test4_evidence=None,
    liu_cta_test2_evidence=None,
    liu_pwm_epoch_evidence=None,
    liu_test3_archived_evidence=None,
    wang_vfs_fig13_evidence=None,
    wang_vfs_ripple_evidence=None,
    lan_source_bode_evidence=None,
    jakobeit_evidence=None, jakobeit_stratified_evidence=None,
    lugre_evidence=None, wrobel_evidence=None, mare_evidence=None,
    wensing_evidence=None, mtpa_evidence=None, long_evidence=None,
    han_evidence=None, zezula_dtm_evidence=None, wang_rst_evidence=None,
    han_simultaneous_evidence=None,
    colgate_unilateral_evidence=None, bassani_avc_evidence=None, gier_fig16_evidence=None,
    bauer_validation_evidence=None,
    bauer_input_attribution_evidence=None,
    bauer_direction_evidence=None,
    bauer_held365922_evidence=None,
    bam_holdout_evidence=None,
    bam_erob_evidence=None,
    bam_reversal_evidence=None,
    gao_paired_evidence=None, hinkkanen_design4_evidence=None, hinkkanen_design2_evidence=None,
    hinkkanen_port_case=None, hinkkanen_frequency_evidence=None,
    mai_mixed_holonomy_evidence=None,
    mai_current_angle_evidence=None,
    tulupov_cross_machine_evidence=None,
    tulupov_span_evidence=None,
    tulupov_table7_firmware_evidence=None,
    zhang_confirmation=None, lc_confirmation=None, zezula_confirmation=None,
    he_confirmation=None, wang_rst_confirmation=None,
    lugre_confirmation=None, briz_confirmation=None,
    han_confirmation=None, zwerger_confirmation=None, zwerger_port_links=None,
    katz_thermal_evidence=None,
    tnn_reciprocity_evidence=None,
    liu_series_evidence=None,
    deluca_passivity_evidence=None,
    laksar_evidence=None,
    laksar_holdout_evidence=None,
    hsu_experimental_tables_evidence=None,
    brescia_voltage_bounds_evidence=None,
    wang_joint_source_evidence=None,
    jansen_pwm_evidence=None,
    lisinski_fig6_evidence=None,
    lisinski_fig4_evidence=None,
    lisinski_evidence=None,
    yuan_ramp_evidence=None, kircanski_current_evidence=None, yu_hao_rv_evidence=None,
    yu_hao_calibration_display_evidence=None,
    wohlleben_family_evidence=None,
    wohlleben_evidence=None,
    wohlleben_table2_evidence=None,
    katz_cross_evidence=None,
    hu_fig13_evidence=None,
    zhu_pole_arc_evidence=None,
    sorrentino_evidence=None,
    sorrentino_reversal_evidence=None,
    zhu_measured_evidence=None, zwerger_hil_evidence=None,
    wensing_force_evidence=None,
    liu_lptn_evidence=None,
    liu_lptn_holdout_evidence=None,
    wolf_iskandar_evidence=None,
    briz_sensitivity_evidence=None,
    oltem_fingerprint_evidence=None,
    giovannitti_evidence=None,
    giovannitti_noise_evidence=None,
    giovannitti_clean_evidence=None,
    wallscheid_best_fit_evidence=None,
    turlapati_evidence=None,
    ma_arr_evidence=None,
    hebala_period_evidence=None,
    singer_shaping_evidence=None,
    leggate_common_evidence=None,
    armstrong_delay_evidence=None,
    albu_coordinate_evidence=None,
    lugre_breakaway_evidence=None,
    zhang_hall_evidence=None,
    zhang_hall_dynamic_evidence=None,
    marchal_evidence=None,
    marchal_time_evidence=None,
    bach_delay_evidence=None,
    lin_hybrid_evidence=None,
    franzese_evidence=None,
    franzese_pose_evidence=None,
    bassani_multiband_evidence=None,
    kircanski_stiffness_evidence=None,
    kahsay_difference_evidence=None,
    teler_evidence=None,
    teler_commissioning_evidence=None,
    indy7_evidence=None,
    indy7_temperature_evidence=None,
    chen_dclink_evidence=None,
    chen_display_evidence=None,
    cui_harmonics_evidence=None,
    sarigiannidis_unit_evidence=None,
    bacha_calibration_evidence=None,
    kozovsky_scope_evidence=None,
    lizarraga_firmware_evidence=None,
    lizarraga_validation_labels_evidence=None,
    wan_step_evidence=None,
    cui_inverter_evidence=None,
    fang_fig13_evidence=None,
    fang_source_plateaus_evidence=None,
    fang_frf_evidence=None,
    jiang_fig7_evidence=None,
    jiang_ab7_archived_evidence=None,
    dong_dynamic_evidence=None,
    wolfrom_evidence=None,
    wolfrom_impedance_evidence=None,
    qu_evidence=None,
    qu_feedforward_evidence=None,
    shi_evidence=None,
    hu_mfpdsc_evidence=None,
    sun_presync_evidence=None,
    sun_hfi_carrier_loop_evidence=None,
    kim_single_shunt_evidence=None,
    kim_carrier_sequence_evidence=None,
    kim_fig21_evidence=None,
    gu_adaptive_gain_evidence=None,
    gu_virtual_evidence=None,
    wang_fps_evidence=None,
    xiang_dual_evidence=None, xiang_step_evidence=None, xiang_decel_coordinate_evidence=None,
    zhang_idpcc_evidence=None,
    wang_rst_locus_evidence=None,
    wang_fig10_signed_evidence=None,
    wang_fig10_dcv_evidence=None,
    lisinski_pvvs_evidence=None,
    ortatepe_srls_evidence=None,
    ortatepe_display_evidence=None,
    alzayed_direct_voltage_evidence=None,
    ichikawa_ipm_evidence=None,
    ichikawa_fig5_evidence=None,
    ichikawa_gain_coordinate_evidence=None,
    sun_active_delay_aam_evidence=None,
    wang_iasmo_sampled_evidence=None,
    chen_affrls_evidence=None,
    chen_idv_evidence=None,
    chen_table3_evidence=None,
    zhou_variable_flux_evidence=None,
    zhou_if_load_evidence=None,
    ju_flexible_evidence=None,
    ju_fuzzy_evidence=None,
    lu_composite_evidence=None,
    lu_display_evidence=None,
    liu_mdz_moving_evidence=None,
    liu_angle_evidence=None,
    yu_lns_evidence=None,
    yu_coherent_evidence=None,
    kovbasa_gan_evidence=None,
    skarolek_gan_evidence=None,
    skarolek_fig1112_evidence=None,
    zhu_prediction_evidence=None,
    wu_ddcpll_evidence=None,
    zhou_czd_evidence=None,
    zhou_czd_fig17_evidence=None,
    kircanski_contact_evidence=None,
    zhu_slot_evidence=None,
    zhu_slot_opening_evidence=None,
    gao_metric_evidence=None,
    gao_fig3a_temperature_evidence=None,
    kahsay_fitness_evidence=None,
    deluca_balloon_evidence=None,
    colgate_fig3_evidence=None,
    yuan_spectrum_evidence=None,
    sun_metric_evidence=None,
    sun_fig9_speed_impulse_evidence=None,
    sun_fft_display_evidence=None,
    sun_vsinc_native_evidence=None,
    sun_frame_evidence=None,
    briz_fig21_evidence=None,
    oltem_comparator_evidence=None,
    lugre_pid_fig8_evidence=None,
    zezula_fig5_transients_evidence=None,
    zezula_effective_residual_evidence=None,
    zhao_hold_display_evidence=None,
    zhao_observer_epoch_evidence=None,
    gao_pid_scaling_evidence=None,
    tnn_holdout_evidence=None,
    kircanski_friction_fig13_evidence=None,
    letien_fig12_evidence=None,
    tnn_protocol_evidence=None,
    gier_transfer_evidence=None,
    gier_s8_s9_evidence=None,
    gier_s7_evidence=None,
    zhu_observed_ports_evidence=None,
    gier_s6_evidence=None,
    briz_fig20_evidence=None,
    briz_fig17_flux_epoch_evidence=None,
    lisinski_pvvs_step_evidence=None,
    kang_svs_dynamic_evidence=None,
    wang_foqr_observer_evidence=None,
    zhu_harmonic_channel_evidence=None,
    li_acsmdo_load_evidence=None,
    khorshidi_clock_evidence=None,
    li_acsmdo_mismatch_evidence=None,
    frikha_dq_evidence=None,
    frikha_modal_ports_evidence=None,
    wen_fcs_staged_evidence=None,
    wen_display_evidence=None,
    wu_hrpwm_display_evidence=None,
    liu_rank_fig2_evidence=None,
    liu_fig10_evidence=None,
    huo_bode_evidence=None,
    huo_halfslot_evidence=None,
    wensing_fig11_evidence=None,
    haddadin_fig6_momentum_evidence=None,
    haddadin_perturbation_evidence=None,
    wensing_sea_forced_evidence=None,
    wensing_geometry_evidence=None,
    wensing_fig4_evidence=None,
    wensing_imf_evidence=None,
    hu_budget_evidence=None,
    hu_fig15_vector_evidence=None,
    hu_fig11_evidence=None,
    zmood_fig12_evidence=None,
    zmood_historic_audits_evidence=None,
    mtpa_motor2_evidence=None,
    mtpa_motor2_fig16_rotation_evidence=None,
    mtpa_motor1_law_evidence=None, mtpa_differential_evidence=None,
    lugre_fig3_evidence=None,
    boglietti_fig12_evidence=None,
    wrobel_metric_evidence=None,
    wrobel_fig7_source_metrics_evidence=None, wrobel_observer_noise_evidence=None,
    he_table4_evidence=None,
    he_common_aperture_evidence=None,
    he_fig6_compensation_evidence=None,
    he_sweep_evidence=None,
    jansen_fig13_evidence=None,
    jansen_fig8_evidence=None,
    xiang_vector_evidence=None,
    xiang_mean_pair_evidence=None,
    wang_ssfm_evidence=None,
    wang_ssfm_current_evidence=None,
    choi_source_display_evidence=None,
    zhang_ipf_source_lock_evidence=None,
    zhang_ipf_sampled_gain_evidence=None,
    lo_dpcc_source_lock_evidence=None,
    st_mfcc_adaptation_evidence=None,
    pozo_clock_bound_evidence=None,
):
    """Return deterministic self-contained HTML; no output/source writes."""
    entries = _match_manifest(document)
    local_panels = {}
    checked_scopes = {}
    if type(frontier_evidence_index) is not bool:
        raise ValueError("frontier evidence index flag must be boolean")
    if zwerger_port_links is not None:
        if (
            not isinstance(zwerger_port_links, (tuple, list)) or len(zwerger_port_links) != 2
            or any(
                not isinstance(v, (str, Path)) or not str(v).strip() for v in zwerger_port_links
            )
        ):
            raise ValueError("Zwerger port links require exact PDF and case")
        if zwerger_confirmation is None:
            raise ValueError("Zwerger port links require exact confirmation archive")
    if type(lc_port_links) is not bool:
        raise ValueError("LC port links flag must be boolean")
    if lc_port_links and (lc_evidence is None or lc_confirmation is None):
        raise ValueError("LC port links require matching verified source and confirmation archives")
    if lc_evidence is not None:
        from tools.workbench.paper_lc_evidence import DOI, load_lc_projection, render_local_lc

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("LC local evidence requires its canonical paper in the catalog")
        root, ledger_sha, case = lc_evidence
        projection = load_lc_projection(
            root, ledger_sha, case, matches[0],
            port_confirmation=lc_confirmation if lc_port_links else None,
        )
        local_panels[DOI] = render_local_lc(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation("source", "本次核对来源转写及编译绑定；非原始 PDF 核验。"),
                _FrontierObservation(
                    "native", f"条件仿真记录：{projection['case']} / {projection['status']}；"
                    f"{projection['count']} 拍，Ts={projection['period']:g} s。"
                    "完整闭环与论文不准入；保护停止不算完成。",
                    (("模型", projection["model_sha"]), ("账本", projection["ledger_sha"]),
                     ("原生时序", projection["native_stream_sha"]),
                     ("数字递推记录", projection["controller_trace_sha"])),
                ),
            ))
    if ferkl_lowfreq_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_ferkl_lowfreq_evidence import (
            DOI,
            load_ferkl_lowfreq_projection,
            render_local_ferkl_lowfreq,
        )
        option = ferkl_lowfreq_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Ferkl lowfreq requires reviewed JSON and SHA256")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Ferkl lowfreq requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_ferkl_lowfreq_projection(*option, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_ferkl_lowfreq(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "核验Table1–3/Fig6出版版本转写和冻结数值；"
                    "本次未核验PDF原件字节或原始日志。",
                    (("来源转写", projection["source_transcription_sha256"]),
                     ("结果摘要", option[1])),
                ),
                _FrontierObservation(
                    "diagnostic", "惯量预算守恒，低频1/2 Hz不落入全色显示带，5 Hz重叠不辨识；"
                    "端口/单位反例、时钟/滤波未知。30局部代数点非新时域仿真或完整复现。",
                    (("运行器", projection["runner_sha256"]),),
                ),
            ))
    if neuralactuator_command_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_neuralactuator_command_evidence import (
            DOI,
            load_neuralactuator_command_projection,
            render_local_neuralactuator_command,
        )
        option = neuralactuator_command_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("NAD command matching requires reviewed JSON, SHA256 and ZIP")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("NAD command matching requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_neuralactuator_command_projection(*option, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_neuralactuator_command(
            projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "核验MIT作者数据子集ZIP、五源文件字节/Git身份与冻结结果；"
                    "会议PDF原件和权重未核验，不执行作者源码。",
                    (("源归档", projection["archive_sha256"]), ("结果摘要", option[1])),
                ),
                _FrontierObservation(
                    "diagnostic", "542同指令行367多候选、3958候选对；独立记录非同步，"
                    "参考−999无测量标签。无拟合、力/扭矩估计、原生闭环或硬件结论。",
                    (("运行器", projection["runner_sha256"]),),
                ),
            ))
    if scara_evidence is not None:
        from tools.workbench.paper_scara_evidence import (
            DOI,
            load_scara_projection,
            render_local_scara,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("SCARA local evidence requires its canonical paper in the catalog")
        root, ledger_sha, case = scara_evidence
        local_panels[DOI] = render_local_scara(
            load_scara_projection(root, ledger_sha, case, matches[0])
        )

    if fcs_evidence is not None:
        from tools.workbench.paper_fcs_evidence import DOI, load_fcs_projection, render_local_fcs

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("FCS local evidence requires its canonical paper in the catalog")
        root, receipt_sha, case = fcs_evidence
        local_panels[DOI] = render_local_fcs(
            load_fcs_projection(root, receipt_sha, case, matches[0])
        )

    if openmct_sampled_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_openmct_sampled_evidence import (
            CODE_SHA,
            DOI,
            SOURCE_SHA,
            load_openmct_sampled_projection,
            render_local_openmct_sampled,
        )
        option = openmct_sampled_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("OpenMCT sampled requires exact reviewed result and SHA256")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("OpenMCT sampled requires canonical blocked paper")
        # _match_manifest authenticated all non-queue fields before this optional scope.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha = option
        projection = load_openmct_sampled_projection(path, result_sha, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_openmct_sampled(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "algorithm", "已索引正式版Table6/7独立数值转写，"
                    "4组PI、3组z⁻¹控制器，打印离散/精确ZOH与条件时钟。"
                    "核对冻结编译递推及归一化标量参考，非原始PDF字节、物理DC/PMSM闭环。"
                    "5,220保持及128,640标量RK4子步，当前仅核聚合/代码。",
                    (("数值转写", SOURCE_SHA), ("运行器", CODE_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "31分支25完成/6谱守卫；5ms用错辨识周期3s有限后缀2%时间.29→.865s，"
                    "Table7 B额外保持超调24.32→47.20%，符号错误A/B稳定却跟踪失败。"
                    "无原始14份日志、真实固件时钟、完整作者性能或硬件。",
                ),
            ))

    if sun_evidence is not None:
        from tools.workbench.paper_sun_evidence import DOI, load_sun_projection, render_local_sun

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "fixed24"
        ]
        if len(matches) != 1:
            raise ValueError(
                "Sun local evidence requires its canonical fixed24 paper in the catalog"
            )
        archive, case = sun_evidence
        local_panels[DOI] = render_local_sun(load_sun_projection(archive, case, matches[0]))

    if zhang_evidence is not None:
        from tools.workbench.paper_zhang_evidence import (
            DOI,
            load_zhang_projection,
            render_local_zhang,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("Zhang local evidence requires its canonical paper in the catalog")
        root, receipt_sha, case = zhang_evidence
        local_panels[DOI] = render_local_zhang(
            load_zhang_projection(root, receipt_sha, case, matches[0])
        )

    if gier_evidence is not None:
        from tools.workbench.paper_gier_evidence import DOI, load_gier_projection, render_gier_panel

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "fixed24"
        ]
        if len(matches) != 1:
            raise ValueError("Gier evidence requires its canonical fixed24 paper in the catalog")
        local_panels[DOI] = render_gier_panel(load_gier_projection(gier_evidence, matches[0]))

    if kang_evidence is not None:
        from tools.workbench.paper_kang_evidence import DOI, load_kang_projection, render_local_kang

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("Kang evidence requires its canonical paper in the catalog")
        root, receipt_sha, case = kang_evidence
        local_panels[DOI] = render_local_kang(
            load_kang_projection(root, receipt_sha, case, matches[0])
        )

    if liu_evidence is not None:
        from tools.workbench.paper_liu_evidence import DOI, load_liu_projection, render_local_liu

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("Liu evidence requires its canonical paper in the catalog")
        path, result_sha, case = liu_evidence
        local_panels[DOI] = render_local_liu(
            load_liu_projection(path, result_sha, case, matches[0])
        )

    if yepes_evidence is not None:
        from tools.workbench.paper_yepes_evidence import (
            DOI,
            load_yepes_projection,
            render_local_yepes,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("Yepes evidence requires its canonical paper in the catalog")
        path, result_sha, source_root = yepes_evidence
        local_panels[DOI] = render_local_yepes(
            load_yepes_projection(path, result_sha, source_root, matches[0])
        )

    if yepes_continuous_evidence is not None:
        from tools.workbench.paper_yepes_continuous_evidence import (
            DOI,
            load_yepes_continuous_projection,
            render_local_yepes_continuous,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("Yepes continuous evidence requires canonical paper")
        path, result_sha, source_root = yepes_continuous_evidence
        # The manifest has already authenticated all non-join fields.
        # Queue metadata is display-only; the source-bound loader sees the exact unjoined row.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_yepes_continuous_projection(path, result_sha, source_root, row)
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_yepes_continuous(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对五份作者 CC BY 4.0 数据文件；未取得 IEEE 原始 PDF。",
                    (("结果摘要", projection["result_sha"]),),
                ),
                _FrontierObservation(
                    "diagnostic", f"静态连续全角度电流包络：{projection['selected']} 个选中节点；"
                    "选定节点两阈值均 0 个未判定；精确阈值等号的合成反例未判定。"
                    "保留浮点裕量，不是动态六相闭环或硬件证据。",
                    (("运行器", projection["runner_sha"]), ("解码器", projection["decoder_sha"])),
                ),
            ))

    if yepes_voltage_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_yepes_voltage_evidence import (
            DOI,
            load_yepes_voltage_projection,
            render_local_yepes_voltage,
        )
        option = yepes_voltage_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 4
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Yepes voltage requires result, SHA256, source root and prior result")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Yepes voltage requires canonical frontier paper")
        # _match_manifest authenticated all non-queue fields.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha, source_root, prior = option
        projection = load_yepes_voltage_projection(
            path, result_sha, source_root, prior, row, raw[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_yepes_voltage(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对五份作者CC BY 4.0数据和既有离散约束摘要，"
                    "未取得IEEE原始PDF；未执行作者代码。",
                    (("结果摘要", result_sha), ("既有摘要", projection["prior_aggregate_sha256"])),
                ),
                _FrontierObservation(
                    "algorithm", "H9谐波RL与分段线性反电势、750移位折点区间，"
                    "二阶导数插值界加数值裕量；独立VSD参考，仅静态数学范围、非六相动态闭环。",
                    (("运行器", projection["code_sha256"]),),
                ),
                _FrontierObservation(
                    "diagnostic", f"{projection['selected_nodes']}个选中源有效节点，"
                    "290及290.001V两阈值94超/89不超/0未定；50角点漏46对相/2全线对。"
                    "75例全线对下界高于对相上界。拓扑限制、有限选点及浮点裕量保留，"
                    "当前仅核对既有摘要、不重跑、不推断原文整体或硬件验收。",
                ),
            ))

    if zezula_evidence is not None:
        from tools.workbench.paper_zezula_evidence import (
            DOI,
            load_zezula_projection,
            render_local_zezula,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("Zezula evidence requires its canonical paper in the catalog")
        path, result_sha, source_root = zezula_evidence
        local_panels[DOI] = render_local_zezula(
            load_zezula_projection(path, result_sha, source_root, matches[0])
        )

    if liu_cta_evidence is not None:
        from tools.workbench.paper_liu_cta_evidence import (
            DOI,
            load_liu_cta_projection,
            render_local_liu_cta,
            source,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "fixed24"
        ]
        if len(matches) != 1:
            raise ValueError("Liu CTA evidence requires its canonical fixed24 paper in the catalog")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/liu_source_test1.py"
                or source.sha(Path(source.__file__).read_bytes()) != entry["sha256"]):
            raise ValueError("Liu CTA reviewed entrypoint differs")
        root, receipt_sha = liu_cta_evidence
        local_panels[DOI] = render_local_liu_cta(load_liu_cta_projection(root, receipt_sha))

    if liu_cta_test234_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from tools.workbench.paper_liu_source_test234_metrics_evidence import (
            DOI,
            load_liu_source_test234_metrics_projection,
            render_local_liu_source_test234_metrics,
        )
        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "fixed24"
        ]
        canonical = canonical_catalog(doi=DOI)["entries"]
        if len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Liu CTA Test2–4 requires canonical fixed24 paper")
        path, receipt, pdf, result_sha = liu_cta_test234_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_liu_source_test234_metrics(
            load_liu_source_test234_metrics_projection(path, receipt, pdf, result_sha, canonical[0])
        )

    if liu_cta_test4_evidence is not None:
        from tools.workbench.paper_liu_source_test4_evidence import (
            DOI,
            load_liu_source_test4_projection,
            render_local_liu_source_test4,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Liu CTA Test4 requires canonical fixed24 paper")
        cta, cta_sha, standard, standard_sha, modified, modified_sha, pdf = liu_cta_test4_evidence
        paths = dict(cta=cta, standard=standard, modified=modified)
        digests = dict(cta=cta_sha, standard=standard_sha, modified=modified_sha)
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_liu_source_test4(
            load_liu_source_test4_projection(paths, digests, pdf, matches[0])
        )

    if liu_cta_test2_evidence is not None:
        from benchmarks.paper_inventory import inventory
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_liu_source_test2_evidence import (
            DOI,
            load_liu_source_test2_projection,
            render_local_liu_source_test2,
        )
        if not include_historical:
            raise ValueError("Liu CTA Test2 requires historical inventory")
        fixed_rows, _ = inventory()
        historical = [r for r in fixed_rows if r["doi"] == DOI and r["in_fixed_24"]]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        canonical = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Liu CTA Test2 requires canonical fixed24 paper")
        option = liu_cta_test2_evidence
        if (not isinstance(option,(tuple,list)) or len(option) != 9
                or any(not isinstance(v,(str,Path)) or not str(v).strip() for v in option)):
            raise ValueError("Liu CTA Test2 requires three reviewed JSONs, PDF and display receipt")
        cta, cta_sha, standard, standard_sha, modified, modified_sha, pdf, prior, receipt = option
        paths = dict(cta=cta,standard=standard,modified=modified)
        shas = dict(cta=cta_sha,standard=standard_sha,modified=modified_sha)
        row = dict(matches[0],queue_match="not_requested",queue_metadata=None)
        projection = load_liu_source_test2_projection(
            paths,shas,pdf,prior,receipt,row,canonical[0],historical[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_liu_source_test2(projection)

    if liu_pwm_epoch_evidence is not None:
        from benchmarks.paper_inventory import inventory
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_liu_test2_pwm_epoch_evidence import (
            DOI,
            load_liu_pwm_epoch_projection,
            render_local_liu_pwm_epoch,
        )
        if not include_historical:
            raise ValueError("Liu PWM epoch requires historical inventory")
        option = liu_pwm_epoch_evidence
        if (not isinstance(option,(tuple,list)) or len(option) != 3
                or any(not isinstance(v,(str,Path)) or not str(v).strip() for v in option)):
            raise ValueError("Liu PWM epoch requires reviewed JSON, SHA256 and PDF")
        fixed_rows, _ = inventory()
        historical = [r for r in fixed_rows if r["doi"] == DOI and r["in_fixed_24"]]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(raw) != 1:
            raise ValueError("Liu PWM epoch requires canonical fixed24 paper")
        row = dict(matches[0],queue_match="not_requested",queue_metadata=None)
        projection = load_liu_pwm_epoch_projection(*option,row,raw[0],historical[0])
        local_panels[DOI] = local_panels.get(DOI,"") + render_local_liu_pwm_epoch(projection)

    if liu_test3_archived_evidence is not None:
        from benchmarks.paper_inventory import inventory
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_liu_test3_archived_evidence import (
            DOI,
            load_liu_test3_archived_projection,
            render_local_liu_test3_archived,
        )
        option = liu_test3_archived_evidence
        if not include_historical:
            raise ValueError("Liu Test3 archive requires historical inventory")
        if (not isinstance(option, (tuple, list)) or len(option) != 5
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Liu Test3 requires reviewed JSON, SHA256 and three archives")
        fixed_rows, _ = inventory()
        historical = [r for r in fixed_rows if r["doi"] == DOI and r["in_fixed_24"]]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(raw) != 1:
            raise ValueError("Liu Test3 archive requires canonical fixed24 paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_liu_test3_archived_projection(*option, row, raw[0], historical[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_liu_test3_archived(projection)

    if wang_vfs_fig13_evidence is not None:
        from tools.workbench.paper_wang_vfs_fig13_evidence import (
            DOI,
            load_wang_vfs_fig13_projection,
            render_local_wang_vfs_fig13,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wang VFS Fig13 requires canonical fixed24 paper")
        path, receipt, pdf, pages, result_sha = wang_vfs_fig13_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wang_vfs_fig13(
            load_wang_vfs_fig13_projection(path, receipt, pdf, pages, result_sha, matches[0])
        )

    if wang_vfs_ripple_evidence is not None:
        from benchmarks.paper_inventory import inventory
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_wang_vfs_ripple_evidence import (
            DOI,
            load_wang_vfs_ripple_projection,
            render_local_wang_vfs_ripple,
        )
        if not include_historical:
            raise ValueError("Wang VFS ripple requires historical inventory")
        option = wang_vfs_ripple_evidence
        if (not isinstance(option,(tuple,list)) or len(option) != 2
                or any(not isinstance(v,(str,Path)) or not str(v).strip() for v in option)):
            raise ValueError("Wang VFS ripple requires reviewed JSON and SHA256")
        fixed_rows, _ = inventory()
        historical = [r for r in fixed_rows if r["doi"] == DOI and r["in_fixed_24"]]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(raw) != 1:
            raise ValueError("Wang VFS ripple requires canonical fixed24 paper")
        row = dict(matches[0],queue_match="not_requested",queue_metadata=None)
        projection = load_wang_vfs_ripple_projection(*option,row,raw[0],historical[0])
        local_panels[DOI] = local_panels.get(DOI,"") + render_local_wang_vfs_ripple(projection)

    if lan_source_bode_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from tools.workbench.paper_lan_source_bode_evidence import (
            DOI,
            load_lan_source_bode_projection,
            render_local_lan_source_bode,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        canonical = canonical_catalog(doi=DOI)["entries"]
        if len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Lan source Bode requires canonical fixed24 paper")
        path, receipt, pdf, result_sha = lan_source_bode_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_lan_source_bode(
            load_lan_source_bode_projection(path, receipt, pdf, result_sha, canonical[0])
        )

    if wu_evidence is not None:
        from tools.workbench.paper_wu_hrpwm_evidence import (
            DOI,
            load_wu_hrpwm_projection,
            render_local_wu_hrpwm,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("Wu evidence requires its canonical paper in the catalog")
        path, result_sha, pdf = wu_evidence
        local_panels[DOI] = render_local_wu_hrpwm(
            load_wu_hrpwm_projection(path, result_sha, pdf, matches[0])
        )

    if jakobeit_evidence is not None:
        from tools.workbench.paper_jakobeit_mrl_evidence import (
            DOI,
            load_jakobeit_mrl_projection,
            render_local_jakobeit_mrl,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("Jakobeit evidence requires its canonical paper in the catalog")
        path, result_sha, source_root = jakobeit_evidence
        local_panels[DOI] = render_local_jakobeit_mrl(
            load_jakobeit_mrl_projection(path, result_sha, source_root, matches[0])
        )

    if jakobeit_stratified_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_jakobeit_stratified_evidence import (
            CODE_SHA,
            DOI,
            j,
            load_jakobeit_stratified_projection,
            render_local_jakobeit_stratified,
        )
        option = jakobeit_stratified_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Jakobeit stratified requires result, SHA256 and source root")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Jakobeit stratified requires canonical original paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source_root = option
        projection = load_jakobeit_stratified_projection(
            result, result_sha, source_root, row, raw[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_jakobeit_stratified(projection)
        if frontier_evidence_index:
            summary = projection["summary"]
            paired = projection["paired"]["rl_am"]
            episodes = sum(v["episodes"] for v in summary.values())
            ticks = sum(v["ticks"] for v in summary.values())
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对作者 GPL-3.0 固定版本、原始 DESSCA 样本、"
                    "保存的 actor 与上下文及已审核结果；未取得 IEEE VOR PDF。",
                    (("作者提交", j.COMMIT), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", f"源电机归一化系数最大差 {projection['coefficient_error']:.3e}；"
                    f"冻结 actor 首拍独立标量累积最大差 {projection['actor_error']:.3e}。"
                    "非训练算法或完整随机控制器确认。",
                    (("运行器", CODE_SHA),),
                ),
                _FrontierObservation(
                    "native", f"已审核汇总记录 16 分层×50 电机×4 分支，{episodes} 回合、"
                    f"{ticks} 个原生 Euler 步，100µs、固定参考与初相0；"
                    f"逐步独立归一化对照最大差 {projection['native_error']:.3e} pu。"
                    "本次核对聚合/源/代码，未重跑或直接核验原生逐拍记录与账本。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic", "MRL/RL-AM/零上下文/稿件顺序电流圆越限 "
                    + "/".join(str(summary[m]["stops"]["current_circle"]) for m in (
                        "mrl", "rl_am", "mrl_zero_context", "mrl_paper_order"
                    ))
                    + f"；MRL 对 RL-AM 配对奖励改善/恶化 {paired['reward'][0]}/"
                    f"{paired['reward'][2]}，MRL 停止而 RL-AM 完成 {paired['completion'][2]} 次。"
                    "固定50拍奖励分母，等分层权重；未取得原 Wiener 轨迹，不是 Table VI "
                    "完整随机实验、原生硬件验证或硬件安全证明。",
                ),
            ))

    if lugre_evidence is not None:
        from tools.workbench.paper_lugre_velocity_evidence import (
            DOI,
            load_lugre_velocity_projection,
            render_local_lugre_velocity,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "classic36"
        ]
        if len(matches) != 1:
            raise ValueError("LuGre evidence requires its canonical classic36 paper in the catalog")
        path, result_sha, pdf = lugre_evidence
        local_panels[DOI] = render_local_lugre_velocity(
            load_lugre_velocity_projection(path, result_sha, pdf, matches[0])
        )

    if wrobel_evidence is not None:
        from tools.workbench.paper_wrobel_evidence import (
            ENTRY,
            ENTRY_SHA,
            load_wrobel_projection,
            render_local_wrobel,
            source,
        )

        doi = source.DOI
        matches = [
            row for row in entries if row["doi"] == doi and row["intake_cohort"] == "fixed24"
        ]
        if len(matches) != 1:
            raise ValueError("Wrobel evidence requires its canonical fixed24 paper in the catalog")
        entry = matches[0]["entrypoint"]
        if entry is None or entry["path"] != ENTRY or entry["sha256"] != ENTRY_SHA:
            raise ValueError("Wrobel reviewed entrypoint differs")
        root, receipt_sha = wrobel_evidence
        local_panels[doi] = render_local_wrobel(load_wrobel_projection(root, receipt_sha))

    if mare_evidence is not None:
        from tools.workbench.paper_mare_evidence import (
            DOI,
            load_mare_projection,
            render_local_mare,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("Mare evidence requires its canonical paper in the catalog")
        path, result_sha, pdf = mare_evidence
        local_panels[DOI] = render_local_mare(
            load_mare_projection(path, result_sha, pdf, matches[0])
        )

    if wensing_evidence is not None:
        from tools.workbench.paper_wensing_unilateral_evidence import (
            DOI,
            load_wensing_unilateral_projection,
            render_local_wensing_unilateral,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "classic36"
        ]
        if len(matches) != 1:
            raise ValueError(
                "Wensing evidence requires its canonical classic36 paper in the catalog"
            )
        path, result_sha, pdf = wensing_evidence
        local_panels[DOI] = render_local_wensing_unilateral(
            load_wensing_unilateral_projection(path, result_sha, pdf, matches[0])
        )

    if mtpa_evidence is not None:
        from tools.workbench.paper_mtpa_standstill_evidence import (
            ENTRY,
            ENTRY_SHA,
            load_mtpa_standstill_projection,
            render_local_mtpa_standstill,
            source,
        )

        doi = source.DOI
        matches = [
            row for row in entries if row["doi"] == doi and row["intake_cohort"] == "fixed24"
        ]
        if len(matches) != 1:
            raise ValueError("MTPA evidence requires its canonical fixed24 paper in the catalog")
        entry = matches[0]["entrypoint"]
        if entry is None or entry["path"] != ENTRY or entry["sha256"] != ENTRY_SHA:
            raise ValueError("MTPA reviewed entrypoint differs")
        root, receipt_sha = mtpa_evidence
        local_panels[doi] = render_local_mtpa_standstill(
            load_mtpa_standstill_projection(root, receipt_sha)
        )

    if long_evidence is not None:
        from tools.workbench.paper_long_regen_evidence import (
            DOI,
            load_long_regen_projection,
            render_local_long_regen,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("Long evidence requires its canonical paper in the catalog")
        path, result_sha, source_root = long_evidence
        projection = load_long_regen_projection(path, result_sha, source_root, matches[0])
        local_panels[DOI] = render_local_long_regen(projection)
        if frontier_evidence_index:
            failures = projection["surface"]["outside_domain_fixed_deceleration_sign_failures"]
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对出版社 VOR、补充材料及 Zenodo v5 共 13 个原始文件；"
                    "数据 CC BY 4.0、分析脚本 MIT，不执行作者代码。",
                    (("原文", projection["source_hashes"]["paper.pdf"]),
                     ("结果摘要", projection["result_sha"])),
                ),
                _FrontierObservation(
                    "diagnostic", f"静态损耗辨识秩 {projection['rank']['rank']}/5；"
                    f"{projection['surface']['declared_points']} 个声明表面网格点；"
                    f"域外固定减速度符号失败 {failures['0.3']}/{failures['0.4']}/"
                    f"{failures['0.45']}。"
                    "原始台架数据、拟合与滑行对照仅限定静态模型，非完整原生动态闭环或硬件验收。",
                    (("运行器", projection["code_sha"]),),
                ),
            ))

    if han_evidence is not None:
        from tools.workbench.paper_han_full_adrc_evidence import (
            DOI,
            load_han_full_adrc_projection,
            render_local_han_full_adrc,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "classic36"
        ]
        if len(matches) != 1:
            raise ValueError("Han evidence requires its canonical classic36 paper in the catalog")
        path, result_sha, pdf = han_evidence
        local_panels[DOI] = render_local_han_full_adrc(
            load_han_full_adrc_projection(path, result_sha, pdf, matches[0])
        )

    if han_simultaneous_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_han_simultaneous_evidence import (
            DOI,
            load_han_simultaneous_projection,
            render_local_han_simultaneous,
        )
        option = han_simultaneous_evidence
        if (not isinstance(option,(tuple,list)) or len(option) != 2
                or any(not isinstance(v,(str,Path)) or not str(v).strip() for v in option)):
            raise ValueError("Han simultaneous requires reviewed JSON and SHA256")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "classic36"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Han simultaneous requires canonical classic 2.4")
        row = dict(matches[0],queue_match="not_requested",queue_metadata=None)
        projection = load_han_simultaneous_projection(*option,row,raw[0])
        local_panels[DOI] = local_panels.get(DOI,"")+render_local_han_simultaneous(projection)

    if zezula_dtm_evidence is not None:
        from tools.workbench.paper_zezula_isc_dtm_evidence import (
            DOI,
            load_zezula_isc_dtm_projection,
            render_local_zezula_isc_dtm,
        )

        matches = [
            row for row in entries if row["doi"] == DOI and row["intake_cohort"] == "frontier_dec30"
        ]
        if len(matches) != 1:
            raise ValueError("Zezula DTM evidence requires its canonical paper in the catalog")
        path, result_sha, source_root = zezula_dtm_evidence
        local_panels[DOI] = render_local_zezula_isc_dtm(
            load_zezula_isc_dtm_projection(path, result_sha, source_root, matches[0])
        )

    if zezula_fig5_transients_evidence is not None:
        from tools.workbench.paper_zezula_fig5_transients_evidence import (
            DOI,
            load_zezula_fig5_transients_projection,
            render_local_zezula_fig5_transients,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Zezula Fig5 transients require canonical source paper")
        path, result_sha, pdf = zezula_fig5_transients_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zezula_fig5_transients(
            load_zezula_fig5_transients_projection(path, result_sha, pdf, matches[0])
        )

    if zezula_effective_residual_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_zezula_effective_residual_evidence import (
            DOI,
            load_zezula_effective_residual_projection,
            render_local_zezula_effective_residual,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        canonical = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Zezula effective evidence requires canonical source paper")
        path, result_sha, source_root = zezula_effective_residual_evidence
        projection = load_zezula_effective_residual_projection(
            path, result_sha, source_root, canonical[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zezula_effective_residual(
            projection
        )
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对 arXiv v1 原文及作者成对 MAT/MLX 数据；"
                    "非 IEEE VOR，不执行作者代码。",
                    (("结果摘要", result_sha), ("原文", projection["source_pins"]["paper.pdf"][1])),
                ),
                _FrontierObservation(
                    "diagnostic", f"有效仿射拟合，{projection['compiled']['probes']} 个编译探针；"
                    "训练选择滞后分支，留出反例保留。发出电压非端子实测，"
                    "不辨识真实 Rsc、PWM 延迟或原控制器；不准入硬件。",
                    (("运行器", projection["runner_sha256"]),),
                ),
            ))

    if wang_rst_evidence is not None:
        from tools.workbench.paper_wang_rst_fig15_evidence import (
            ENTRY,
            ENTRY_SHA,
            load_wang_rst_fig15_projection,
            render_local_wang_rst_fig15,
            source,
        )

        doi = source.DOI.lower()
        matches = [
            row for row in entries if row["doi"] == doi and row["intake_cohort"] == "fixed24"
        ]
        if len(matches) != 1:
            raise ValueError(
                "Wang RST evidence requires its canonical fixed24 paper in the catalog"
            )
        entry = matches[0]["entrypoint"]
        if entry is None or entry["path"] != ENTRY or entry["sha256"] != ENTRY_SHA:
            raise ValueError("Wang RST reviewed entrypoint differs")
        root, receipt_sha = wang_rst_evidence
        local_panels[doi] = render_local_wang_rst_fig15(
            load_wang_rst_fig15_projection(root, receipt_sha)
        )

    if colgate_unilateral_evidence is not None:
        from tools.workbench.paper_colgate_unilateral_evidence import (
            DOI,
            load_colgate_unilateral_projection,
            render_local_colgate_unilateral,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Colgate evidence requires its canonical Figure4 paper")
        path, result_sha = colgate_unilateral_evidence
        local_panels[DOI] = render_local_colgate_unilateral(
            load_colgate_unilateral_projection(path, result_sha, matches[0])
        )

    if colgate_fig3_evidence is not None:
        from tools.workbench.paper_colgate_figure3_evidence import (
            DOI,
            load_colgate_figure3_projection,
            render_local_colgate_figure3,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Colgate Fig3 requires canonical classic 8.7")
        path, result_sha, pdf = colgate_fig3_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_colgate_figure3(
            load_colgate_figure3_projection(path, result_sha, pdf, matches[0])
        )

    if bassani_avc_evidence is not None:
        from tools.workbench.paper_bassani_avc_evidence import (
            DOI,
            load_bassani_avc_projection,
            render_local_bassani_avc,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Bassani evidence requires its canonical paper")
        path, result_sha = bassani_avc_evidence
        local_panels[DOI] = render_local_bassani_avc(
            load_bassani_avc_projection(path, result_sha, matches[0])
        )

    if gier_fig16_evidence is not None:
        from tools.workbench.paper_gier_evidence import DOI
        from tools.workbench.paper_gier_fig16_evidence import (
            load_gier_fig16_projection,
            render_local_gier_fig16,
        )

        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "fixed24"]
        if len(matches) != 1:
            raise ValueError("Gier Fig16 evidence requires its canonical fixed24 paper")
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_gier_fig16(
            load_gier_fig16_projection(gier_fig16_evidence)
        )

    if bam_erob_evidence is not None:
        from tools.workbench.paper_bam_erob_evidence import (
            DOI,
            load_bam_erob_projection,
            render_local_bam_erob,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("BAM eRob evidence requires its canonical paper")
        path, result_sha, source_root = bam_erob_evidence
        local_panels[DOI] = render_local_bam_erob(
            load_bam_erob_projection(path, result_sha, source_root, matches[0])
        )

    if bam_holdout_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_bam_momentum_holdout_evidence import (
            DOI,
            load_bam_momentum_holdout_projection,
            render_local_bam_momentum_holdout,
        )
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("BAM momentum holdout requires canonical source paper")
        path, result_sha, source_root = bam_holdout_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_bam_momentum_holdout(
            load_bam_momentum_holdout_projection(path, result_sha, source_root, manifest_matches[0])
        )

    if bam_reversal_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from oeal.paper_experiments import load_manifest as canonical_manifest
        from tools.workbench.paper_bam_reversal_evidence import (
            ASSETS,
            DOI,
            RUNNER_SHA,
            load_bam_reversal_projection,
            render_local_bam_reversal,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in canonical_manifest()["entries"] if row["doi"] == DOI]
        canonical = canonical_catalog(doi=DOI)["entries"]
        if not all(len(rows) == 1 for rows in (matches, raw, canonical)):
            raise ValueError("BAM reversal requires canonical source paper")
        # _match_manifest has already authenticated all non-queue fields.
        path, result_sha, source_root = bam_reversal_evidence
        projection = load_bam_reversal_projection(
            path, result_sha, source_root, raw[0], canonical[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_bam_reversal(projection)
        if frontier_evidence_index:
            pair = projection["paired"]["M1_measured_vs_M6_measured"]["reversal"]
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对作者 arXiv v1 稿、已插值实测记录档案与 M1/M6 参数；"
                    "非会议 VOR，数据独立再分发许可未确认，仅操作者本地研究。",
                    (("原文", ASSETS["manuscript.pdf"]), ("记录档案", ASSETS["erob80_100.tgz"]),
                     ("结果摘要", projection["result_sha"])),
                ),
                _FrontierObservation(
                    "diagnostic", "留出 8 条日志、66 次实测换向，49 个配对对照、17 个未匹配；"
                    "M1/M6 命中 61/65 次，共同命中 "
                    f"{pair['common_hits']} 次延时 MAE "
                    f"{pair['a_common_hit_delay_MAE_ms']:.3f}→"
                    f"{pair['b_common_hit_delay_MAE_ms']:.3f} ms。"
                    "错误需求量端口反而改善部分指标；各分支条件对照 0/49 假事件，"
                    "非总体特异性。使用后续已记录反馈电流作回顾性输入，不是在线预测、"
                    "重新拟合、原始算法验收或独立硬件验证。",
                    (("运行器", RUNNER_SHA),),
                ),
            ))

    if bauer_validation_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_bauer_validation_evidence import (
            DOI,
            load_bauer_validation_projection,
            render_local_bauer_validation,
        )
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Bauer validation requires canonical source paper")
        path, result_sha, source_root = bauer_validation_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_bauer_validation(
            load_bauer_validation_projection(path, result_sha, source_root, manifest_matches[0])
        )

    if bauer_input_attribution_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_bauer_input_attribution_evidence import (
            CODE_SHA,
            DOI,
            SOURCE_SHA,
            load_bauer_input_attribution_projection,
            render_local_bauer_input_attribution,
        )
        option = bauer_input_attribution_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Bauer attribution requires aggregate, SHA256 and archive")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Bauer attribution requires canonical lubricant paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha, archive = option
        projection = load_bauer_input_attribution_projection(path,result_sha,archive,row,raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_bauer_input_attribution(
            projection
        )
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "DaRUS5015 v1.0 CC BY4，381729/381730原CSV+registry身份；"
                    "作者arXiv文字，非会议VOR字节或独立硬件。",
                    (("来源说明", SOURCE_SHA),),
                ),
                _FrontierObservation(
                    "algorithm", "相对初始环境温度分量线性叠加，"
                    "实测壳温是Luenberger反馈输入，不是独立物理热功率。",
                    (("代码", CODE_SHA),("结果",result_sha)),
                ),
                _FrontierObservation(
                    "native", "仅两升温记录172800实际区间，1209600原生仿射分量推进、"
                    "691200独立ZOH完整/省热对照和128实际状态原生探针；非逐步RK4。",
                ),
                _FrontierObservation(
                    "diagnostic", "省热对照保持同一实测壳温、环境、初值，不是假设真实停机。"
                    "开环误差增幅较大，观测器也恶化；不确认摩擦律、原TableII/Kalman或硬件。",
                ),
            ))

    if bauer_direction_evidence is not None:
        from oeal.paper_experiments import load_manifest as canonical_manifest
        from tools.workbench.paper_bauer_direction_transfer_evidence import (
            DOI,
            load_bauer_direction_transfer_projection,
            render_local_bauer_direction_transfer,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in canonical_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Bauer direction transfer requires canonical source paper")
        path, result_sha, source_root = bauer_direction_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_bauer_direction_transfer(
            load_bauer_direction_transfer_projection(
                path, result_sha, source_root, manifest_matches[0]
            )
        )

    if gao_paired_evidence is not None:
        from tools.workbench.paper_gao_paired_evidence import (
            DOI,
            load_gao_paired_projection,
            render_local_gao_paired,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Gao evidence requires its canonical Fig2 paper")
        path, result_sha, pdf = gao_paired_evidence
        local_panels[DOI] = render_local_gao_paired(
            load_gao_paired_projection(path, result_sha, pdf, matches[0])
        )

    if hinkkanen_port_case is not None:
        if not isinstance(hinkkanen_port_case, (tuple, list)) or len(hinkkanen_port_case) != 2:
            raise ValueError("Hinkkanen port links require a design and case")
        selected, _ = hinkkanen_port_case
        if selected not in ("design4", "design2"):
            raise ValueError("unknown Hinkkanen link design")
        if (
            hinkkanen_design4_evidence if selected == "design4" else hinkkanen_design2_evidence
        ) is None:
            raise ValueError("Hinkkanen port links require matching verified archive")

    if hinkkanen_design4_evidence is not None or hinkkanen_design2_evidence is not None:
        from tools.workbench.paper_hinkkanen_evidence import (
            DOI,
            load_hinkkanen_projection,
            render_local_hinkkanen,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Hinkkanen evidence requires its canonical paper")
        fragments = []
        for design, option in (
            ("design4", hinkkanen_design4_evidence), ("design2", hinkkanen_design2_evidence)
        ):
            if option is not None:
                root, ledger_sha = option
                projection = load_hinkkanen_projection(
                    root, ledger_sha, design, matches[0],
                    port_case=(
                        hinkkanen_port_case[1]
                        if hinkkanen_port_case and hinkkanen_port_case[0] == design
                        else None
                    ),
                )
                fragments.append(render_local_hinkkanen(projection))
                if frontier_evidence_index:
                    summary = projection["summary"]
                    observations = checked_scopes.setdefault(DOI, [])
                    if not any(o.dimension == "source" for o in observations):
                        observations.append(_FrontierObservation(
                            "source", "本次核对已审核 Aalto 手稿转写及来源队列；"
                            "非原始 PDF 字节核验。",
                            (("来源转写", projection["source_sha"]),
                             ("来源队列", projection["source_queue_sha"])),
                        ))
                    confirmations = tuple(
                        (f"{design} {label} 模型", item["model_sha256"])
                        for label, item in summary["confirmations"].items()
                    ) + tuple(
                        (f"{design} {label} 确认账本", item["ledger_object_sha256"])
                        for label, item in summary["confirmations"].items()
                    )
                    case_ids = tuple(
                        (f"{design} {case['case']} {label}", case[key])
                        for case in summary["cases"]
                        for label, key in (
                            ("控制器轨迹", "controller_trace_sha256"),
                            ("原生记录", "native_stream_sha256"),
                        )
                    )
                    observations.extend((
                        _FrontierObservation(
                            "algorithm", f"{design} Eq24 标称及附录参数的限定数字递推确认；"
                            "旧积分状态、下一拍电压加载；不等于完整控制器准入。",
                            confirmations,
                        ),
                        _FrontierObservation(
                            "native", f"{design} 已存档的 {summary['actual_case_count']} 个"
                            f"主工况、每组 321 个采样／共 {summary['native_interval_count']} 个"
                            "原生区间；0–160ms，0.5ms，末行无后续区间。"
                            "固定速未饱和 SyRM，200Hz 电气、零永磁磁链；"
                            "无母线限幅/PWM、自由机械动态或独立硬件。"
                            f"局部检查状态 {summary['status']}；非正式闭环准入。",
                            ((f"{design} 原生账本", projection["ledger_sha"]),) + case_ids,
                        ),
                    ))
                    if design == "design4":
                        faults = summary["timing_negative_streams"]
                        observations.append(_FrontierObservation(
                            "diagnostic", "design4 旧角度／无延迟错误时序各 45 个采样"
                            "（0–22ms 预设截断，非保护停机），独立 Eq32 电流误差分别 "
                            f"{faults[0]['independent_eq32_error_a']:.6f}/"
                            f"{faults[1]['independent_eq32_error_a']:.6f} A；"
                            "Eq32 解析目标 321 个采样不是额外原生工况。"
                            f"附录 B 最大偏差 {summary['appendix_b_max_discrepancy_pu']:.9f} pu。",
                            tuple(
                                (f"{item['case']} 负例记录", item["native_stream_sha256"])
                                for item in faults
                            ),
                        ))
                    else:
                        observations.append(_FrontierObservation(
                            "diagnostic", "design2 保留失败 appendix_b；"
                            f"附录 B 最大偏差 {summary['appendix_b_max_discrepancy_pu']:.9f} pu。"
                            "限定递推确认及已存档运行不代表附录数值匹配或论文通过；"
                            "无作者原始采样记录或饱和实验。",
                            (("失败账本", projection["ledger_sha"]),),
                        ))
        local_panels[DOI] = "".join(fragments)

    if hinkkanen_frequency_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_hinkkanen_frequency_evidence import (
            CODE_SHA,
            DOI,
            SOURCE_SHA,
            load_hinkkanen_frequency_projection,
            render_local_hinkkanen_frequency,
        )

        option = hinkkanen_frequency_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Hinkkanen frequency requires reviewed aggregate and SHA256")
        matches = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Hinkkanen frequency requires canonical frontier paper")
        normalized = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha = option
        projection = load_hinkkanen_frequency_projection(path, result_sha, raw[0], normalized)
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_hinkkanen_frequency(
            projection)
        if frontier_evidence_index:
            observations = checked_scopes.setdefault(DOI, [])
            if not any(o.dimension == "source" for o in observations):
                observations.append(_FrontierObservation(
                    "source", "既有已审核 Aalto 手稿转写，本次未取得新 PDF；非原件字节核验。",
                    (("来源转写", SOURCE_SHA),),
                ))
            observations.extend((
                _FrontierObservation(
                    "algorithm", "Eq32 两拍延时的100Hz对角复增益、独立磁链基响应与复平衡；"
                    "非原论文扫频或正式控制器准入。",
                    (("运行器", CODE_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "native", "额定线性 SyRM 理想无幅限、解析周期稳态初始化；"
                    "6分支×2轴×20拍，共240原生保持/15360 RK4子步，"
                    "已存档聚合而非本次重跑，无原始轨迹或启动收敛验证。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic", "D2印刷增益及端点假设均存在交叉轴响应，D4旧角度负例；"
                    "既有附录失败保留。非一般稳定性或实测频响结论。",
                    (("结果摘要", result_sha),),
                ),
            ))

    if mai_mixed_holonomy_evidence is not None:
        from tools.workbench.paper_mai_mixed_holonomy_evidence import (
            DOI,
            load_mai_mixed_holonomy_projection,
            render_local_mai_mixed_holonomy,
        )

        option = mai_mixed_holonomy_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Mai mixed evidence requires result, SHA256 and exact source root")
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Mai mixed evidence requires its canonical paper")
        result, result_sha, source_root = option
        # The manifest already authenticated every non-join field. Queue metadata
        # is display-only; pass the exact unjoined row to the source-bound loader.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_mai_mixed_holonomy_projection(result, result_sha, source_root, row)
        local_panels[DOI] = render_local_mai_mixed_holonomy(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对四份原始 FEM 数据身份；非作者实测。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic", "540 个电流/角度混合矩形数值诊断；"
                    "保留经验求积非零范围；非保守性、原生模型与硬件未获准入。",
                    (("运行器", projection["code_sha256"]),),
                ),
            ))

    if mai_current_angle_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_mai_current_angle_evidence import (
            CODE_SHA,
            DOI,
            load_mai_current_angle_projection,
            render_local_mai_current_angle,
        )
        option = mai_current_angle_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Mai holdout requires result, SHA256 and private data root")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Mai holdout requires canonical paper")
        # The shared manifest already authenticated every non-join field.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source_root = option
        projection = load_mai_current_angle_projection(result, result_sha, source_root, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_mai_current_angle(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "精确四份原始FEM文件，非物理实测；本次仅核摘要与原始文件身份。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "algorithm", "9180次留出固定速度Eq3/4静态算术；"
                    "非原生物理动力学，独立角导数和原始电压真值缺失。",
                    (("运行器", CODE_SHA),),
                ),
                _FrontierObservation(
                    "diagnostic", "342原始训练行/324不同物理坐标、306留出坐标；"
                    "谐波逐点恶化19/36/94，接缝邻接34与内部272分别统计；"
                    "不准入保守势能或整篇论文、硬件。",
                ),
            ))

    if tulupov_cross_machine_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_tulupov_cross_machine_evidence import (
            CODE_SHA,
            DOI,
            load_tulupov_cross_machine_projection,
            render_local_tulupov_cross_machine,
        )
        option = tulupov_cross_machine_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError(
                "Tulupov cross-machine requires result, SHA256 and private source root")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Tulupov cross-machine requires canonical paper")
        # Manifest authentication precedes normalization of display-only queue metadata.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source_root = option
        projection = load_tulupov_cross_machine_projection(
            result, result_sha, source_root, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_tulupov_cross_machine(
            projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "精确v1预印本及v2.0.0原始补充包，双向关联；"
                    "Motor-CAD模拟轴转矩及MathWorks处理参考数据，源时间记录非新硬件实测。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "algorithm", "5个机型训练专用识别，Gen1.1冻结系数独立速度/离网；"
                    "937次静态编译算术含重复和在样本，非原生动力学。",
                    (("运行器", CODE_SHA),),
                ),
                _FrontierObservation(
                    "diagnostic", "Table5测试跨度30/35字段吻合，四全保留跨度补充吻合；"
                    "MathWorks NRMSE未解、行留出非分箱留出。Table6 25/25，Table8 15/15；"
                    "错误√2、LUT负拟合截距和6000转速缺失保留，无WCET或硬件验收。",
                ),
            ))

    if tulupov_span_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_tulupov_span_evidence import (
            DOI,
            load_tulupov_span_projection,
            render_local_tulupov_span,
        )
        option = tulupov_span_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 4
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Tulupov span requires result, SHA256, source root and prior result")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Tulupov span requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source, previous = option
        projection = load_tulupov_span_projection(
            result, result_sha, source, previous, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_tulupov_span(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核验精确预印本、作者补充包、原冻结聚合及新增Decimal行定义聚合；"
                    "不重解码/拟合。",
                    (("结果摘要", result_sha), ("前次结果", projection["prior_result_sha256"])),
                ),
                _FrontierObservation(
                    "diagnostic", "MathWorks八种原范围均未复现0.696，"
                    "仅原始正转矩925行替代范围数值相容，非源已确认；"
                    "保留201测试与原失败，不重跑原生动态。",
                    (("运行器", projection["runner_sha256"]),),
                ),
            ))

    if tulupov_table7_firmware_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_tulupov_table7_firmware_evidence import (
            DOI,
            load_tulupov_table7_firmware_projection,
            render_local_tulupov_table7_firmware,
        )
        option = tulupov_table7_firmware_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Tulupov Table7/Fig15 requires result, SHA256 and source root")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Tulupov Table7/Fig15 requires canonical frontier paper")
        # Common _match_manifest has authenticated non-queue fields.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source = option
        projection = load_tulupov_table7_firmware_projection(
            result, result_sha, source, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_tulupov_table7_firmware(
            projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "精确预印本、补充包、原静态训练/留出记录和22+22实测固件记录；"
                    "只核验冻结聚合，不执行作者代码。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic", "Table7 34/35，常参数dq跨速RMSE低于印刷下界；"
                    "Fig15共同命令22点6/6印刷相容，非新硬件，独立门槛；"
                    "不改变历史论文/原生闭环/硬件验收。",
                    (("运行器", projection["runner_sha256"]),),
                ),
            ))

    if bauer_held365922_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_bauer_held365922_evidence import (
            CODE_SHA,
            DOI,
            load_bauer_held_projection,
            render_local_bauer_held,
        )
        option = bauer_held365922_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 4
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Bauer held trial requires result, SHA256, private data and freeze")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Bauer held trial requires canonical paper")
        # Shared manifest authentication precedes display-only join normalization.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source_root, frozen = option
        projection = load_bauer_held_projection(
            result, result_sha, source_root, frozen, row, raw[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_bauer_held(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "DaRUS v1.1原始365922单独验证文件及12训练文件冻结记录身份；"
                    "224/19总源范围，非新实测。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic", "凸域内13/276阶负幅值，一工况拒绝、零合格原生输出；"
                    "离线分量算术及周期/完整RMSE仅诊断，不应用偏置，不重拟合，不动态验收。",
                    (("运行器", CODE_SHA),),
                ),
            ))

    confirmation_options = (
        ("zhang", zhang_confirmation), ("lc", lc_confirmation), ("zezula", zezula_confirmation)
    )
    if any(option is not None for _, option in confirmation_options):
        from tools.workbench.paper_confirmation_evidence import (
            PROFILES,
            load_confirmation_projection,
            render_local_confirmation,
        )

        for profile, option in confirmation_options:
            if option is None:
                continue
            doi = PROFILES[profile]["doi"]
            matches = [row for row in entries if row["doi"] == doi]
            if len(matches) != 1:
                raise ValueError("confirmation evidence requires its canonical paper")
            root, ledger_sha = option
            projection = load_confirmation_projection(root, ledger_sha, profile, matches[0])
            local_panels[doi] = local_panels.get(doi, "") + render_local_confirmation(projection)
            if frontier_evidence_index:
                checked_scopes.setdefault(doi, []).extend((
                    _FrontierObservation(
                        "source", "历史包装器核验过来源身份；本次核对既有凭证，未重新读取 PDF。",
                        (("历史来源", projection["source_sha"]),),
                    ),
                    _FrontierObservation(
                        "algorithm", f"限定递推确认：{projection['scope']} "
                        f"{projection['ticks']} 拍；{projection['cases']} 个独立状态检查。"
                        "仅数字递推，不含物理被控对象。",
                        (("模型", projection["model_sha"]), ("账本", projection["ledger_sha"])),
                    ),
                    _FrontierObservation("diagnostic", projection["negative"]),
                ))

    if tnn_reciprocity_evidence is not None:
        from tools.workbench.paper_tnn_reciprocity_evidence import (
            ENTRY_SHA,
            load_tnn_reciprocity_projection,
            render_local_tnn_reciprocity,
            source,
        )

        doi = source.DOI.lower()
        matches = [row for row in entries if row["doi"] == doi
                   and row["intake_cohort"] == "fixed24"]
        if len(matches) != 1:
            raise ValueError("TNN evidence requires canonical fixed24 paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/tnn_reciprocal_rates.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("TNN reviewed evidence entrypoint differs")
        local_panels[doi] = render_local_tnn_reciprocity(
            load_tnn_reciprocity_projection(tnn_reciprocity_evidence)
        )

    if liu_series_evidence is not None:
        from tools.workbench.paper_liu_series_resistor_evidence import (
            DOI,
            load_liu_series_resistor_projection,
            render_local_liu_series_resistor,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Liu evidence requires canonical classic3.2 paper")
        path, result_sha, pdf = liu_series_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_liu_series_resistor(
            load_liu_series_resistor_projection(path, result_sha, pdf, matches[0])
        )

    if laksar_evidence is not None:
        from tools.workbench.paper_laksar_fivephase_evidence import (
            DOI,
            load_laksar_fivephase_projection,
            render_local_laksar_fivephase,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Laksar evidence requires its canonical paper")
        path, result_sha, source_root = laksar_evidence
        projection = load_laksar_fivephase_projection(path, result_sha, source_root, matches[0])
        local_panels[DOI] = render_local_laksar_fivephase(projection)
        if frontier_evidence_index:
            m = projection["map"]
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对 12 个作者 Git 与 CC BY 4.0 数据资产；"
                    "软件许可未确认；已核对接受稿索引文本，未取得最终 VOR PDF。",
                    (("结果摘要", projection["result_sha"]),),
                ),
                _FrontierObservation(
                    "diagnostic", f"静态地图 {m['total_nodes']} 节点、{m['feasible_nodes']} 有效；"
                    f"{m['compiler_probes']} 编译探针，{m['selector_mismatch']} 区域选择不一致，"
                    f"{m['lookup_nodes_over_point1_A']} 节点分量误差 >0.1 A；"
                    f"同区域仍有 {m['same_region_error_over_point1_A']} 个节点。"
                    "作者拟合地图绑定未确认，不能定性为作者错误。200ns 是示波器采样非控制周期；"
                    "测点、Ch7 比例和控制时序未知，非动态原生闭环或硬件验收。",
                    (("运行器", projection["code_sha"]),),
                ),
            ))

    if brescia_voltage_bounds_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_brescia_voltage_bounds_evidence import (
            CODE_SHA,
            DOI,
            SOURCE_SHA,
            load_brescia_voltage_bounds_projection,
            render_local_brescia_voltage_bounds,
        )
        option = brescia_voltage_bounds_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Brescia voltage bounds require aggregate and SHA256")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Brescia bounds require canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha = option
        projection = load_brescia_voltage_bounds_projection(path, result_sha, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_brescia_voltage_bounds(
            projection
        )
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "algorithm", "索引Eq16条件同模型双OC电压矩形界，72有向配对、272独立角点。"
                    "68满秩，42满足0.25×名义DC R替代恒定AC R阈值；"
                    "不是完整Eq29、原始PDF、温度/AC模型或原生回放。",
                    (("数值说明", SOURCE_SHA), ("代码", CODE_SHA), ("结果", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "比例严格边界.9/1.1拒绝，忽略电压界多接纳26；"
                    "合成辅助OC ±10%R/±0.5mWb压力42中36不覆盖。"
                    "非作者55点/实际工况选择、原始波形或硬件。",
                ),
            ))

    if hsu_experimental_tables_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_hsu_experimental_tables_evidence import (
            CODE_SHA,
            DOI,
            SOURCE_SHA,
            load_hsu_experimental_tables_projection,
            render_local_hsu_experimental_tables,
        )
        option = hsu_experimental_tables_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Hsu experimental tables require reviewed JSON and SHA256")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Hsu tables require canonical frontier paper")
        # _match_manifest has authenticated the non-queue fields.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha = option
        projection = load_hsu_experimental_tables_projection(path, result_sha, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_hsu_experimental_tables(
            projection
        )
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "algorithm", "原文索引Table9–12数值转写及Eq45核验16/16印刷区间；"
                    "FFT条件bin7/9，常延迟均值与加权相位拟合不同。"
                    "复用既有工程展宽守卫，仅表格数学，非原始PDF、原生回放或作者控制器。",
                    (("转写", SOURCE_SHA), ("运行器", CODE_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "Table13/14四个表头但五列数值，40格仅位置C0–C4；"
                    "C0与之前FFT表数值相同，C2均值54.86025/19.29175μs与正文相容，"
                    "不赋物理参数标签。条件守卫7/10；图述2678与正文2768Hz保留。"
                    "无实际原始数据、图像像素或硬件验收。",
                ),
            ))

    if laksar_holdout_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_laksar_holdout_evidence import (
            DOI,
            load_laksar_holdout_projection,
            render_local_laksar_holdout,
        )
        option = laksar_holdout_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Laksar holdout requires result, SHA256 and exact source root")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Laksar holdout requires canonical frontier paper")
        # _match_manifest already authenticates all non-queue fields.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha, source_root = option
        projection = load_laksar_holdout_projection(path, result_sha, source_root, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_laksar_holdout(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对13份作者数据/源码资产及同拍CH7/CH8采样摘要。"
                    "CC BY数据、软件许可未知、未取得原始IEEE VOR。未执行源代码。",
                    (("结果摘要", result_sha), ("运行器", projection["runner_sha256"])),
                ),
                _FrontierObservation(
                    "diagnostic", "同一CH8记录前后各750,000样本时间留出，非独立试验。"
                    "训练基波最近条件电角速度地图5个近优候选均劣于训练谐波模型留出RMS；"
                    "最优第三谐波差约1.54A，错误极对与换谐波负例保留。实际测点、"
                    "增益、Machine2/转矩与控制时序未知，非源控制器算法确认或"
                    "动态原生闭环。本次只核对既有聚合与源/代码，不重跑。",
                ),
            ))

    if wang_joint_source_evidence is not None:
        from tools.workbench.paper_wang_joint_source_evidence import (
            ENTRY_SHA,
            load_wang_joint_source_projection,
            render_local_wang_joint_source,
            source,
        )

        doi = source.DOI.lower()
        matches = [row for row in entries if row["doi"] == doi
                   and row["intake_cohort"] == "fixed24"]
        if len(matches) != 1:
            raise ValueError("Wang joint source evidence requires canonical fixed24 paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/wang_joint_source_measurements.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Wang joint reviewed evidence entrypoint differs")
        local_panels[doi] = render_local_wang_joint_source(
            load_wang_joint_source_projection(wang_joint_source_evidence)
        )

    if jansen_pwm_evidence is not None:
        from tools.workbench.paper_jansen_pwm_clock_evidence import (
            DOI,
            load_jansen_pwm_clock_projection,
            render_local_jansen_pwm_clock,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Jansen evidence requires canonical classic5.5 paper")
        path, result_sha, pdf = jansen_pwm_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_jansen_pwm_clock(
            load_jansen_pwm_clock_projection(path, result_sha, pdf, matches[0])
        )

    if lisinski_evidence is not None:
        from tools.workbench.paper_lisinski_mppc_evidence import (
            DOI,
            load_lisinski_mppc_projection,
            render_local_lisinski_mppc,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Lisiński evidence requires its canonical paper")
        path, result_sha, pdf = lisinski_evidence
        local_panels[DOI] = render_local_lisinski_mppc(
            load_lisinski_mppc_projection(path, result_sha, pdf, matches[0])
        )

    if lisinski_fig6_evidence is not None:
        from tools.workbench.paper_lisinski_fig6_load_evidence import (
            DOI,
            load_lisinski_fig6_load_projection,
            render_local_lisinski_fig6_load,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Lisiński Fig6 requires canonical source paper")
        path, receipt, source_root, result_sha = lisinski_fig6_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_lisinski_fig6_load(
            load_lisinski_fig6_load_projection(path, receipt, source_root, result_sha, matches[0])
        )

    if lisinski_fig4_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_lisinski_fig4_evidence import (
            DOI,
            load_lisinski_fig4_projection,
            render_local_lisinski_fig4,
        )
        option = lisinski_fig4_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Lisiński Fig4 requires result, SHA256 and VOR PDF")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Lisiński Fig4 requires canonical paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_lisinski_fig4_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_lisinski_fig4(projection)
        if frontier_evidence_index:
            runs = projection["rows"]
            ticks = sum(r["controller_ticks"] for r in runs)
            steps = sum(r["native_rk4_steps"] for r in runs)
            nominal = [r for r in runs if (
                r["J"] == .0177 and r["amplitude_case"] == "display_speed_bound"
                and r["feedforward"] and r["epoch"] == "held_k1"
                and r["phase"] == "cos_offset" and r["substeps"] == 1
                and (r["mode"] != "full_CCS" or r["current_gain_scale"] == 100)
            )]
            full, hybrid = (next(r for r in nominal if r["mode"] == mode)
                            for mode in ("full_CCS", "hybrid_CCS"))
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对 CC BY 4.0 VOR PDF、Fig.4 页11的0–6s、"
                    "Table 5；文本振幅0.5未注明单位，显示末端速度约4rad/s，"
                    "未知原扫频轨迹、相位、前馈增益、纹波窗口及原始测量。",
                    (("原文", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "限定 Table 1/4 级联 PI 与既有 PVVS 因果端口；"
                    "0.5rad 字面与4/(2π·10)rad显示速度限定假设，不是恢复作者命令。"
                    "同一固定时钟下比较无前馈、名义逆模型、增益/端口、相位与细分；"
                    "非作者完整 FGM/观测器确认。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "native", f"已审核汇总记录 {len(runs)} 个条件工况、{ticks} 个控制周期、"
                    f"{steps} 个原生 RK4 步；独立局部细分与候选代价对照，"
                    "参考电流/速度限制与实际越限分别记录。"
                    "本次仅核对聚合/源/代码，未重跑或直接核验原生逐拍记录与账本。",
                    (("原生核心", projection["core_pins"]["src/oeal/models/pmsm.py"]),
                     ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "名义显示限定完整/混合 ISE "
                    f"{full['conditional_metrics'][0]:.6e}/{hybrid['conditional_metrics'][0]:.6e}"
                    " rad²s，排序与 Table 5 相反；字面振幅速度参考限幅与实际 iq>5A "
                    "见证，实际速度未超过50rad/s且未触发条件保护停机。"
                    "原始纹波窗口、单位与 Eq29 鲁棒灵敏度未复现；"
                    "数值锚点不是原论文通过或独立硬件验证。",
                ),
            ))

    if yuan_ramp_evidence is not None:
        from tools.workbench.paper_yuan_source_ramp_evidence import (
            ENTRY_SHA,
            load_yuan_source_ramp_projection,
            render_local_yuan_source_ramp,
            source,
        )

        doi = source.DOI.lower()
        matches = [row for row in entries if row["doi"] == doi
                   and row["intake_cohort"] == "fixed24"]
        if len(matches) != 1:
            raise ValueError("Yuan source evidence requires canonical fixed24 paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/yuan_source_speed_ramp.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Yuan reviewed evidence entrypoint differs")
        local_panels[doi] = render_local_yuan_source_ramp(
            load_yuan_source_ramp_projection(yuan_ramp_evidence)
        )

    if kircanski_current_evidence is not None:
        from tools.workbench.paper_kircanski_free_current_evidence import (
            DOI,
            load_kircanski_free_current_projection,
            render_local_kircanski_free_current,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Kircanski evidence requires canonical classic7.4 paper")
        path, result_sha, pdf = kircanski_current_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_kircanski_free_current(
            load_kircanski_free_current_projection(path, result_sha, pdf, matches[0])
        )

    if yu_hao_rv_evidence is not None:
        from tools.workbench.paper_yu_hao_rv_evidence import (
            DOI,
            load_yu_hao_rv_projection,
            render_local_yu_hao_rv,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Yu/Hao evidence requires canonical source paper")
        path, result_sha = yu_hao_rv_evidence
        local_panels[DOI] = render_local_yu_hao_rv(
            load_yu_hao_rv_projection(path, result_sha, matches[0])
        )

    if yu_hao_calibration_display_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_yu_hao_calibration_display_evidence import (
            DOI,
            load_yu_hao_calibration_display_projection,
            render_local_yu_hao_calibration_display,
        )
        opt = yu_hao_calibration_display_evidence
        if (not isinstance(opt, (tuple, list)) or len(opt) != 3
                or any(not isinstance(x, (str, Path)) or not str(x).strip() for x in opt)):
            raise ValueError("Yu/Hao display requires reviewed JSON, SHA and source")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Yu/Hao display requires canonical frontier identity")
        # _match_manifest authenticated all non-queue fields before normalization.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_yu_hao_calibration_display_projection(*opt, row, raw[0])
        local_panels[DOI] = (
            local_panels.get(DOI, "") + render_local_yu_hao_calibration_display(projection)
        )
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "核验作者CC BY4.0官方Fig13/14/15 PNG、聚合与代码，"
                    "校准装置残差展示非减速器实际变形或完整源PDF、原始实验数据。",
                    (("结果摘要", opt[1]), ("运行器", projection["runner_sha256"])),
                ),
                _FrontierObservation(
                    "diagnostic", "三色阈值与窄宽轴保护：MSIS±1″显示歧义，"
                    "MSOS覆盖宽外缘1.724–1.903″，B样条8.620–9.427、多项式15.341–16.237。"
                    "15共同列显示比较及形态相近非原样本相同。无真实测量误差/硬件验收。",
                ),
            ))

    if wohlleben_evidence is not None:
        from tools.workbench.paper_wohlleben_fourbar_evidence import (
            DOI,
            load_wohlleben_fourbar_projection,
            render_local_wohlleben_fourbar,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wohlleben evidence requires canonical source paper")
        path, result_sha, source_root = wohlleben_evidence
        local_panels[DOI] = render_local_wohlleben_fourbar(
            load_wohlleben_fourbar_projection(path, result_sha, source_root, matches[0])
        )

    if wohlleben_family_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_wohlleben_stair_family_evidence import (
            DOI,
            load_wohlleben_stair_family_projection,
            render_local_wohlleben_stair_family,
        )
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Wohlleben Stair1 requires canonical source paper")
        path, result_sha, source_root, prior = wohlleben_family_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wohlleben_stair_family(
            load_wohlleben_stair_family_projection(
                path, result_sha, source_root, prior, manifest_matches[0]
            )
        )

    if wohlleben_table2_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_wohlleben_table2_evidence import (
            DOI,
            load_wohlleben_table2_projection,
            render_local_wohlleben_table2,
        )
        option = wohlleben_table2_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Wohlleben Table2 requires result, SHA256 and private source root")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Wohlleben Table2 requires canonical paper")
        # _match_manifest authenticated every non-join field.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source_root = option
        projection = load_wohlleben_table2_projection(result, result_sha, source_root, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wohlleben_table2(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "精确VOR及DaRUS 12份原始记录/2份计划，149,963行；"
                    "角度源图和同工况记录，实际4ms中位采样，作者预处理与训练成员未核。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic", "8项原图逐记录RMSE均值与Table2最大差0.000283rad，"
                    "pooled口径和末端绝对值定义分歧保留；共同窗口无外推、"
                    "empty/未解包负例。仅源显示和实测比较，不重跑作者模型。",
                ),
            ))

    if hu_fig13_evidence is not None:
        from tools.workbench.paper_hu_fig13_evidence import (
            ENTRY_SHA,
            load_hu_fig13_projection,
            render_local_hu_fig13,
            source,
        )

        doi = source.DOI.lower()
        matches = [row for row in entries if row["doi"] == doi
                   and row["intake_cohort"] == "fixed24"]
        if len(matches) != 1:
            raise ValueError("Hu evidence requires canonical fixed24 paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/hu_fig13_source_holdout.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Hu reviewed evidence entrypoint differs")
        local_panels[doi] = render_local_hu_fig13(load_hu_fig13_projection(hu_fig13_evidence))

    if zhu_pole_arc_evidence is not None:
        from tools.workbench.paper_zhu_pole_arc_evidence import (
            DOI,
            load_zhu_pole_arc_projection,
            render_local_zhu_pole_arc,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Zhu pole-arc evidence requires canonical classic4.4 paper")
        path, result_sha, pdf = zhu_pole_arc_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhu_pole_arc(
            load_zhu_pole_arc_projection(path, result_sha, pdf, matches[0])
        )

    if sorrentino_evidence is not None:
        from tools.workbench.paper_sorrentino_friction_evidence import (
            DOI,
            load_sorrentino_friction_projection,
            render_local_sorrentino_friction,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Sorrentino evidence requires canonical source paper")
        path, result_sha, source_root = sorrentino_evidence
        local_panels[DOI] = render_local_sorrentino_friction(
            load_sorrentino_friction_projection(path, result_sha, source_root, matches[0])
        )

    if sorrentino_reversal_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_sorrentino_reversal_evidence import (
            DOI,
            load_sorrentino_reversal_projection,
            render_local_sorrentino_reversal,
        )
        option = sorrentino_reversal_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Sorrentino reversal requires result, SHA256 and exact source root")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Sorrentino reversal requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source_root = option
        projection = load_sorrentino_reversal_projection(
            result, result_sha, source_root, row, raw[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_sorrentino_reversal(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对作者arXiv V1（非VOR）与BSD标记作者数据、代码版本、"
                    "确切正弦及斜坡文件字节和已审核聚合，未解码原始记录。",
                    (("原文", projection["source_sha256"]["article.pdf"]),
                     ("正弦记录", projection["source_sha256"]["sinusoid.mat"]),
                     ("斜坡记录", projection["source_sha256"]["ramp.mat"]),
                     ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "固定CV/SCV/作者辅助模型，无重新拟合；"
                    "SCV编译静态组件与独立等式最大差8.88e−16Nm，不是动力学或完整PINN确认。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "diagnostic", "同块同位置/速率反向配对：正弦严格/宽松2410/7692对，"
                    "3340/5333合格未匹配；斜坡32571/40384合格却0合法配对，迁移0共同箱。"
                    "SCV缩小签名努力奇分量，但非摩擦真值；错误电机速度及齿比扩大残差，"
                    "无跨块补样或动力学/原论文/硬件验收。",
                ),
            ))

    if zhu_measured_evidence is not None:
        from tools.workbench.paper_zhu_measured_fig2_evidence import (
            DOI,
            load_zhu_measured_fig2_projection,
            render_local_zhu_measured_fig2,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Zhu measured evidence requires canonical classic4.4 paper")
        path, result_sha, pdf = zhu_measured_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhu_measured_fig2(
            load_zhu_measured_fig2_projection(path, result_sha, pdf, matches[0])
        )

    if zwerger_hil_evidence is not None:
        from tools.workbench.paper_zwerger_hil_source_evidence import (
            ENTRY_SHA,
            load_zwerger_hil_source_projection,
            render_local_zwerger_hil_source,
            source,
        )

        doi = source.DOI.lower()
        matches = [row for row in entries if row["doi"] == doi
                   and row["intake_cohort"] == "fixed24"]
        if len(matches) != 1:
            raise ValueError("Zwerger HIL evidence requires canonical fixed24 paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/zwerger_hil_source_plateaus.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Zwerger HIL reviewed evidence entrypoint differs")
        local_panels[doi] = render_local_zwerger_hil_source(
            load_zwerger_hil_source_projection(zwerger_hil_evidence)
        )

    if wensing_force_evidence is not None:
        from tools.workbench.paper_wensing_force_tracking_evidence import (
            DOI,
            load_wensing_force_tracking_projection,
            render_local_wensing_force_tracking,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wensing evidence requires canonical classic8.2 paper")
        path, result_sha, pdf = wensing_force_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wensing_force_tracking(
            load_wensing_force_tracking_projection(path, result_sha, pdf, matches[0])
        )

    if liu_lptn_evidence is not None:
        from tools.workbench.paper_liu_lptn_evidence import (
            DOI,
            load_liu_lptn_projection,
            render_local_liu_lptn,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Liu LPTN evidence requires canonical source paper")
        path, result_sha, source_root = liu_lptn_evidence
        local_panels[DOI] = render_local_liu_lptn(
            load_liu_lptn_projection(path, result_sha, source_root, matches[0])
        )

    if liu_lptn_holdout_evidence is not None:
        from oeal.paper_experiments import load_manifest as canonical_manifest
        from tools.workbench.paper_liu_lptn_holdout_evidence import (
            DOI,
            load_liu_lptn_holdout_projection,
            render_local_liu_lptn_holdout,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in canonical_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Liu LPTN holdout requires canonical source paper")
        path, result_sha, source_root, prior = liu_lptn_holdout_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_liu_lptn_holdout(
            load_liu_lptn_holdout_projection(
                path, result_sha, source_root, prior, manifest_matches[0]
            )
        )

    if wolf_iskandar_evidence is not None:
        from tools.workbench.paper_wolf_iskandar_evidence import (
            DOI,
            load_wolf_iskandar_projection,
            render_local_wolf_iskandar,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wolf evidence requires canonical source paper")
        path, result_sha = wolf_iskandar_evidence
        local_panels[DOI] = render_local_wolf_iskandar(
            load_wolf_iskandar_projection(path, result_sha, matches[0])
        )

    if oltem_fingerprint_evidence is not None:
        from tools.workbench.paper_oltem_source_fingerprint_evidence import (
            ENTRY_SHA,
            load_oltem_source_fingerprint_projection,
            render_local_oltem_source_fingerprint,
        )

        doi = "10.3390/ai6080173"
        matches = [row for row in entries if row["doi"] == doi
                   and row["intake_cohort"] == "fixed24"]
        if len(matches) != 1:
            raise ValueError("OL TEM evidence requires canonical fixed24 paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/oltem_source_profile_fingerprint.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("OL TEM reviewed evidence entrypoint differs")
        local_panels[doi] = render_local_oltem_source_fingerprint(
            load_oltem_source_fingerprint_projection(oltem_fingerprint_evidence)
        )

    if giovannitti_evidence is not None:
        from tools.workbench.paper_giovannitti_evidence import (
            DOI,
            load_giovannitti_projection,
            render_local_giovannitti,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Giovannitti evidence requires canonical source paper")
        path, result_sha, source_root = giovannitti_evidence
        local_panels[DOI] = render_local_giovannitti(
            load_giovannitti_projection(path, result_sha, source_root, matches[0])
        )

    if giovannitti_noise_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from oeal.paper_experiments import load_manifest as canonical_manifest
        from tools.workbench.paper_giovannitti_noise_evidence import (
            COMMIT,
            DOI,
            RUNNER_SHA,
            TREE,
            load_giovannitti_noise_projection,
            render_local_giovannitti_noise,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in canonical_manifest()["entries"] if row["doi"] == DOI]
        canonical = canonical_catalog(doi=DOI)["entries"]
        if not all(len(rows) == 1 for rows in (matches, raw, canonical)):
            raise ValueError("Giovannitti noisy evidence requires canonical source paper")
        # _match_manifest has authenticated every non-queue field before this normalization.
        path, result_sha, source_root = giovannitti_noise_evidence
        projection = load_giovannitti_noise_projection(
            path, result_sha, source_root, raw[0], canonical[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_giovannitti_noise(projection)
        if frontier_evidence_index:
            n = projection["noise"]
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对 EUPL-1.2 作者 Git 仓库、15 个带噪仿真数据 ZIP "
                    "及选定成员、洁净记录和固定拟合聚合；非物理测量，非原始 PDF 字节核验。",
                    (("作者 Git commit", COMMIT), ("作者 Git tree", TREE),
                     ("结果摘要", projection["result_sha"])),
                ),
                _FrontierObservation(
                    "diagnostic", "30 组洁净拟合参数冻结；15 文件仅 "
                    f"{n['exact_unique_count']} 份不同残差、"
                    f"{n['proportional_family_count']} 个正比例族，不等于独立工况或独立噪声。"
                    "16/17 残差相同，均为低噪声3的1.5倍；错误论文时钟 450/450 项评分变差。"
                    "去重/族等权无严格成对排序反转，并列容差下最佳集合略变。"
                    "缺带噪背隙真值标签和 Eq.10 单位确认，未重拟合、"
                    "未执行原生动态闭环或独立硬件验收。",
                    (("运行器", RUNNER_SHA),),
                ),
            ))

    if giovannitti_clean_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_giovannitti_clean_configurations_evidence import (
            DOI,
            load_giovannitti_clean_projection,
            render_local_giovannitti_clean,
        )
        opt = giovannitti_clean_evidence
        if (not isinstance(opt, (tuple, list)) or len(opt) != 3
                or any(not isinstance(x, (str, Path)) or not str(x).strip() for x in opt)):
            raise ValueError(
                "Giovannitti clean configurations require reviewed JSON, SHA and source"
            )
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Giovannitti clean requires canonical frontier identity")
        # _match_manifest authenticated all non-queue fields before normalization.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_giovannitti_clean_projection(*opt, row, raw[0])
        local_panels[DOI] = (
            local_panels.get(DOI, "") + render_local_giovannitti_clean(projection)
        )
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "核验作者EUPL-1.2精确commit的11洁净仿真工作簿，"
                    "10新记录及此前12号锚点；正背隙10水平另有纯噪声零背隙评价，"
                    "逐文件工况/δ映射未知；本次只核源字节、聚合、代码。",
                    (("结果摘要", opt[1]), ("运行器", projection["runner_sha256"])),
                ),
                _FrontierObservation(
                    "diagnostic", "6种样本幅值定义与Table2正理论A无刊印相容；"
                    "11份共同2197对固定时钟比较全支持归档.2/.4s优于.204/.408s。"
                    "固定2400点单位DFT谱距拒绝仅比例/有限循环移位精确解释，"
                    "不证明实际参数变化、背隙标签或原生动力学。",
                ),
            ))

    if wallscheid_best_fit_evidence is not None:
        from tools.workbench.paper_wallscheid_best_fit_evidence import (
            DOI,
            load_wallscheid_best_fit_projection,
            render_local_wallscheid_best_fit,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wallscheid best-fit evidence requires canonical classic9.1")
        path, result_sha, pdf = wallscheid_best_fit_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wallscheid_best_fit(
            load_wallscheid_best_fit_projection(path, result_sha, pdf, matches[0])
        )

    if turlapati_evidence is not None:
        from tools.workbench.paper_turlapati_torque_basis_evidence import (
            DOI,
            load_turlapati_projection,
            render_local_turlapati,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Turlapati evidence requires canonical source paper")
        path, result_sha = turlapati_evidence
        local_panels[DOI] = render_local_turlapati(
            load_turlapati_projection(path, result_sha, matches[0])
        )

    if ma_arr_evidence is not None:
        from tools.workbench.paper_ma_arr_evidence import (
            DOI,
            load_ma_arr_projection,
            render_local_ma_arr,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Ma ARR evidence requires canonical source paper")
        path, result_sha = ma_arr_evidence
        local_panels[DOI] = render_local_ma_arr(
            load_ma_arr_projection(path, result_sha, matches[0])
        )

    if hebala_period_evidence is not None:
        from tools.workbench.paper_hebala_mechanical_period_evidence import (
            ENTRY_SHA,
            load_hebala_mechanical_period_projection,
            render_local_hebala_mechanical_period,
        )

        doi = "10.3390/data11120327"
        matches = [row for row in entries if row["doi"] == doi
                   and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Hebala evidence requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/hebala_mechanical_period_guard.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Hebala original display evidence entrypoint differs")
        local_panels[doi] = render_local_hebala_mechanical_period(
            load_hebala_mechanical_period_projection(hebala_period_evidence)
        )

    if lugre_breakaway_evidence is not None:
        from tools.workbench.paper_lugre_breakaway_evidence import (
            DOI,
            load_lugre_breakaway_projection,
            render_local_lugre_breakaway,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("LuGre breakaway evidence requires canonical classic6.1")
        path, result_sha, pdf = lugre_breakaway_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_lugre_breakaway(
            load_lugre_breakaway_projection(path, result_sha, pdf, matches[0])
        )

    if zhang_hall_evidence is not None:
        from tools.workbench.paper_zhang_hall_evidence import (
            DOI,
            load_zhang_hall_projection,
            render_local_zhang_hall,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Zhang Hall evidence requires canonical source paper")
        path, result_sha, pdf = zhang_hall_evidence
        local_panels[DOI] = render_local_zhang_hall(
            load_zhang_hall_projection(path, result_sha, pdf, matches[0])
        )

    if zhang_hall_dynamic_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_zhang_hall_dynamic_evidence import (
            DOI,
            load_zhang_hall_dynamic_projection,
            render_local_zhang_hall_dynamic,
        )
        option = zhang_hall_dynamic_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError(
                "Zhang Hall Fig24 requires result, SHA256 and exact accepted manuscript")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Zhang Hall Fig24 requires canonical frontier paper")
        # Common _match_manifest authenticates all non-queue fields first.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_zhang_hall_dynamic_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhang_hall_dynamic(projection)
        if frontier_evidence_index:
            variants = projection["conditional_native"]
            valid = sum(r["methods"]["causal_temporal_fit"]["computed_samples"] for r in variants)
            rejected = sum(r["rejected_temporal_windows"] for r in variants)
            parity = max(r["source_inverse_reference_max_a"] for r in variants)
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对 Bath 接收稿（非VOR）及 Fig.24 精确源图派生汇总；"
                    "游标 q/d 4.60544/4.82220ms 与印刷4.6/4.8ms 显示区间重合。"
                    "90%指令/终值判据均未独立分辨；非原始测量。",
                    (("接收稿", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", f"已审核 {len(variants)} 个已知角度条件 Hall 信号阶跃，"
                    f"原生 Clarke/Park 和编译 Eq10/11/23 逆映射参考差 {parity:.3e} A；"
                    "因果时间拟合与独立去直流中心化2×2参考核对。"
                    "本次仅核对源/聚合/代码，未重跑；非完整 MCCF/PLL/FOC 算法确认。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "diagnostic", "46/48名义样本为响应时间导出的条件孔径，"
                    f"{valid} 个有效时间拟合、{rejected} 个零速秩1窗口拒绝。"
                    "理想时间拟合首90%更快但峰值197.0%/185.7%，误差14.775/11.141A；"
                    "仅反相通道上一拍角度错误，共同相位偏移相消。"
                    "原生坐标变换是生成 Hall 信号组件实验，不是物理电机原生仿真；"
                    "实际作者采样/滤波/闭环/原始数据/硬件未核。",
                    (("变换核心", projection["core_sha256"]["src/oeal/transforms.py"]),),
                ),
            ))

    if marchal_evidence is not None:
        from tools.workbench.paper_marchal_load_torque_evidence import (
            DOI,
            load_marchal_projection,
            render_local_marchal,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Marchal evidence requires canonical source paper")
        path, result_sha, source_root = marchal_evidence
        local_panels[DOI] = render_local_marchal(
            load_marchal_projection(path, result_sha, source_root, matches[0])
        )

    if marchal_time_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_marchal_time_evidence import (
            ANALYSIS_SHA,
            CODE_SHA,
            COMMIT,
            DOI,
            load_marchal_time_projection,
            render_local_marchal_time,
        )
        option = marchal_time_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Marchal timing requires result, SHA256 and private source root")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Marchal timing requires canonical paper")
        # _match_manifest authenticated non-join fields before normalization.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source_root = option
        projection = load_marchal_time_projection(result, result_sha, source_root, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_marchal_time(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "精确作者提交、19项私有代码/日志输入哈希；"
                    "8实验152212真实执行器与运动学记录，数据许可未明；"
                    "原机构论文PDF字节未核，无原始负载真值。",
                    (("作者提交", COMMIT), ("分析脚本", ANALYSIS_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "条件静态负载估计算式464422次编译求值（原始、"
                    "离线平滑和插值端口）；共同t0/独立时钟、配对L1与三次插值，"
                    "非作者全部分析包装、动力学或在线控制器。"
                    "本次核对聚合/源/代码，不重跑。",
                    (("运行器", CODE_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "79999配对查询，816确切并列；159998关节查询中"
                    "78686未来样值、24733与各自最近点索引不同。"
                    "离线499样点窗未来半窗达1.947s，最大处理差22.771088Nm；"
                    "两5<t<55时窗16个成员差。无真实负载或源仿真记录/NRMSE，"
                    "不认定作者错误、动态原生或硬件验收。",
                ),
            ))

    if bach_delay_evidence is not None:
        from tools.workbench.paper_bach_delay_current_evidence import (
            ENTRY_SHA,
            load_bach_delay_current_projection,
            render_local_bach_delay_current,
        )
        doi = "10.48084/etasr.17634"
        matches = [row for row in entries if row["doi"] == doi
                   and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Bach evidence requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/bach_delay_current_compensation.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Bach reviewed entrypoint differs")
        local_panels[doi] = render_local_bach_delay_current(
            load_bach_delay_current_projection(bach_delay_evidence)
        )

    if lin_hybrid_evidence is not None:
        from tools.workbench.paper_lin_hybrid_observer_evidence import (
            DOI,
            load_lin_hybrid_projection,
            render_local_lin_hybrid,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Lin hybrid evidence requires canonical source paper")
        path, result_sha = lin_hybrid_evidence
        local_panels[DOI] = render_local_lin_hybrid(
            load_lin_hybrid_projection(path, result_sha, matches[0])
        )

    if franzese_evidence is not None:
        from tools.workbench.paper_franzese_mukca_evidence import (
            DOI,
            load_franzese_projection,
            render_local_franzese,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Franzese evidence requires canonical source paper")
        path, result_sha, source_root = franzese_evidence
        local_panels[DOI] = render_local_franzese(
            load_franzese_projection(path, result_sha, source_root, matches[0])
        )

    if franzese_pose_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_franzese_pose_evidence import (
            CODE_SHA,
            COMMIT,
            DOI,
            load_franzese_pose_projection,
            render_local_franzese_pose,
        )
        option = franzese_pose_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Franzese pose requires result, SHA256 and private source root")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Franzese pose requires canonical paper")
        # _match_manifest has already authenticated every non-join field.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source_root = option
        projection = load_franzese_pose_projection(result, result_sha, source_root, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_franzese_pose(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "原作者MIT仓库提交与20项私有输入身份：既有12项、"
                    "6 pose-like文件及2项许可/说明。199关节记录、204 pose-like记录，"
                    "无原始时间戳、生产框架说明或独立外部pose真值，原论文PDF字节未核。",
                    (("作者提交", COMMIT), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "限定两种URDF、四个静态前缀与两种四元数顺序，"
                    "4378原生静态变换乘积和独立SE(3)比较，"
                    "不是原生机器人动力学或校准优化器重跑；本次仅核聚合/源/代码。",
                    (("运行器", CODE_SHA),),
                ),
                _FrontierObservation(
                    "diagnostic", "主阈值0.1mm/0.001rad下名义TCP/wxyz 181个唯一"
                    "几何匹配，严格阈值82；18关节/23 pose未匹配，其他90组合0匹配。"
                    "同名义选中配对上标定模型差异不等于外部真值或校准恶化。",
                ),
            ))

    if bassani_multiband_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_bassani_multiband_evidence import (
            CODE_SHA,
            DOI,
            load_bassani_multiband_projection,
            render_local_bassani_multiband,
        )
        option = bassani_multiband_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Bassani multiband requires result, SHA256 and private source root")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Bassani multiband requires canonical paper")
        # _match_manifest has already authenticated every non-join field.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source_root = option
        projection = load_bassani_multiband_projection(result, result_sha, source_root, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_bassani_multiband(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "精确论文PDF及650rpm工作簿：25组网格配对、75个处理单元；"
                    "未核侧带独立记录编号、共同原始基线、原始WAV及800rpm工作簿。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "algorithm", "条件频带功率混合与5,775次原生静态算术，"
                    "非机械动力学；本次仅核冻结聚合、来源及代码。",
                    (("运行器", CODE_SHA),),
                ),
                _FrontierObservation(
                    "diagnostic", "中心/等权最佳38与最小最坏频带39不同；"
                    "Fig11 650rpm分别峰值差不包含印刷目标，固定off峰频率区间包含；"
                    "显示敏感度非统计不确定性，绝对谱标度及真实基线份额未识别。",
                ),
            ))

    if kircanski_stiffness_evidence is not None:
        from tools.workbench.paper_kircanski_stiffness_display_evidence import (
            DOI,
            load_kircanski_stiffness_display_projection,
            render_local_kircanski_stiffness_display,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Kircanski stiffness evidence requires canonical classic7.4")
        path, result_sha, pdf = kircanski_stiffness_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_kircanski_stiffness_display(
            load_kircanski_stiffness_display_projection(path, result_sha, pdf, matches[0])
        )

    if kahsay_difference_evidence is not None:
        from tools.workbench.paper_kahsay_sim_difference_evidence import (
            DOI,
            load_kahsay_sim_difference_projection,
            render_local_kahsay_sim_difference,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Kahsay difference evidence requires canonical fixed24 paper")
        path, result_sha, pdf = kahsay_difference_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_kahsay_sim_difference(
            load_kahsay_sim_difference_projection(path, result_sha, pdf, matches[0])
        )

    if teler_evidence is not None:
        from tools.workbench.paper_teler_current_estimators_evidence import (
            DOI,
            load_teler_current_projection,
            render_local_teler_current,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Teler evidence requires canonical source paper")
        path, result_sha, pdf = teler_evidence
        local_panels[DOI] = render_local_teler_current(
            load_teler_current_projection(path, result_sha, pdf, matches[0])
        )

    if teler_commissioning_evidence is not None:
        from tools.workbench.paper_teler_inverter_commissioning_evidence import (
            DOI,
            load_teler_inverter_commissioning_projection,
            render_local_teler_inverter_commissioning,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Teler commissioning requires canonical source paper")
        path, receipt, source_root, result_sha = teler_commissioning_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_teler_inverter_commissioning(
            load_teler_inverter_commissioning_projection(
                path, receipt, source_root, result_sha, matches[0]
            )
        )

    if indy7_evidence is not None:
        from tools.workbench.paper_indy7_friction_audit_evidence import (
            DOI,
            load_indy7_projection,
            render_local_indy7,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Indy7 evidence requires canonical source paper")
        path, result_sha, pdf = indy7_evidence
        local_panels[DOI] = render_local_indy7(
            load_indy7_projection(path, result_sha, pdf, matches[0])
        )

    if indy7_temperature_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_indy7_temperature_evidence import (
            CODE_SHA,
            DOI,
            PDF_SHA,
            load_indy7_temperature_projection,
            render_local_indy7_temperature,
        )
        option = indy7_temperature_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Indy7 temperature requires result, SHA256 and VOR PDF")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Indy7 temperature requires canonical paper")
        # _match_manifest has authenticated non-join fields.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_indy7_temperature_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_indy7_temperature(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "精确出版PDF图4拟合参数/标记与图5彩色模型拟合线；"
                    "21/21与42/42中心在独立窄颜色栅格范围，宽阈值2个分离匹配不采用；"
                    "没有原始实测轨迹。",
                    (("原文", PDF_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "图4两端仿射系数的Eq14/15条件摩擦幅值、"
                    "同符号速度温差且假设Stribeck项共用；比较字面偶、条件奇与标记奇。"
                    "无Fc/Fs/vs或作者程序确认。",
                    (("运行器", CODE_SHA),),
                ),
                _FrontierObservation(
                    "native", "冻结84组条件、4200个编译bristle保持与4200个归一化理想"
                    "扭矩端口RK4区间，速度外部规定，g=10Nm假设；"
                    "本次仅核对聚合/源/代码，不重跑或直接验证原生逐拍账本。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic", "36个温差配对保守盒8/36、12/36重叠，"
                    "共同g条件残值22/42负；偶/奇条件稳态功率负值18/42与0/42。"
                    "不认定作者错误、全机器人动力学或硬件验收。",
                ),
            ))

    if wang_ssfm_evidence is not None:
        from tools.workbench.paper_wang_ssfm_evidence import (
            DOI,
            load_wang_ssfm_projection,
            render_local_wang_ssfm,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wang SSFM evidence requires canonical source paper")
        path, result_sha, pdf = wang_ssfm_evidence
        local_panels[DOI] = render_local_wang_ssfm(
            load_wang_ssfm_projection(path, result_sha, pdf, matches[0])
        )

    if wang_ssfm_current_evidence is not None:
        from tools.workbench.paper_wang_ssfm_current_evidence import (
            DOI,
            load_wang_ssfm_current_projection,
            render_local_wang_ssfm_current,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wang Fig4 evidence requires canonical source paper")
        option = wang_ssfm_current_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 4
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Wang Fig4 evidence requires result, SHA256, PDF and prior aggregate")
        path, result_sha, pdf, prior = option
        # Shared manifest is validated before display-only queue normalization.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_wang_ssfm_current_projection(path, result_sha, pdf, prior, row)
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wang_ssfm_current(projection)
        if frontier_evidence_index:
            rows = projection["reviews"]
            broad = next(b for b in rows if b["law"] == "literal_table_angular_numeric"
                         and b["current_bound_kind"] == "visible_ink_bound_A")
            held = broad["rows"][-1]
            probes = sum(v.get("native_torque_port_probes", 0)
                         for b in rows for v in b["rows"])
            ratio = held["source_current_ratio"]
            model_ratio = held["model_torque_ratio"][0]
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对 CC BY-ND 4.0 原文 PDF、Fig.4源显示区间、"
                    "既有 Fig.5 精确聚合及已审核结果；非原始波形或真实样本平均，"
                    "不分发原图或衍生图。",
                    (("原文", projection["source_sha256"]),
                     ("先前 Fig.5", projection["prior_fig5_aggregate_sha256"]),
                     ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "仅 .1rad/s 条件校准Kt，训练相关性使自身比值1、残差0；"
                    f"1rad/s字面力矩比 {model_ratio:.6f} 超出源宽电流比"
                    f"[{ratio[0]:.6f},{ratio[1]:.6f}]。"
                    "字面模型中心/宽界留出分别0/3与2/3重叠；"
                    "既有Fig.5尾段外推与直接红色区间分开，.3直接值缺失。"
                    "m/s与rad/s、N与Nm、速度坐标及电流/Kt单位未知，"
                    f"{probes} 个理想零应变静态机械端口探针，无积分或动态仿真；"
                    "Fig.4/5可能共用数据，不推定作者错误或独立硬件。",
                    (("运行器", projection["runner_sha256"]),),
                ),
            ))

    if chen_dclink_evidence is not None:
        from tools.workbench.paper_chen_dclink_deadtime_evidence import (
            ENTRY_SHA,
            load_chen_dclink_deadtime_projection,
            render_local_chen_dclink_deadtime,
        )
        doi = "10.3390/app16105087"
        matches = [row for row in entries if row["doi"] == doi
                   and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Chen DC-link evidence requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/chen_dclink_deadtime.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Chen reviewed evidence entrypoint differs")
        local_panels[doi] = render_local_chen_dclink_deadtime(
            load_chen_dclink_deadtime_projection(chen_dclink_evidence)
        )

    if chen_display_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_chen_dclink_display_evidence import (
            DOI,
            load_chen_display_projection,
            render_local_chen_display,
        )
        option = chen_display_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Chen display requires reviewed JSON, SHA256 and exact PDF")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Chen display requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_chen_display_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_chen_display(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对正式版PDF及Fig.16–19已审核显示数值聚合；"
                    "未解码原图、未重建原始采样或重跑先前PWM。",
                    (("原文", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "三速3µs蓝/传统红各21个可读离散标记，"
                    "蓝可读上界均<3%；1.5µs黑仅源标签，1000rpm为2.33%非2.04%。"
                    "近零9/11可读、2歧义，不能认证全±2%。"
                    "参考电流选定锚点0可读，同名义扭矩分图非同步，"
                    "条件签名分母与绝对值分母在负电流不同；实际分母/零电流未知。",
                    (("运行器", projection["runner_sha256"]),),
                ),
            ))


    if sarigiannidis_unit_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_sarigiannidis_unit_evidence import (
            DOI,
            load_sarigiannidis_unit_projection,
            render_local_sarigiannidis_unit,
        )
        option = sarigiannidis_unit_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Sarigiannidis unit display requires reviewed JSON, SHA256 and ROOT")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Sarigiannidis unit display requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source = option
        projection = load_sarigiannidis_unit_projection(result, result_sha, source, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_sarigiannidis_unit(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核验8张CC BY原版JPEG及冻结索引Table1/Eq4/15聚合；"
                    "非PDF或实测原始波形，不重解码。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic", "Ke线RMS及6/6峰值dq平台相容，静态电磁端点窄5/6宽6/6"
                    "非轴扭矩；Fig10/11不同负载时序，40mΩ条件跨图相容非确认Rs；"
                    "字面40µΩ反例保留，无原生动态/完整论文/独立硬件核验。",
                    (("运行器", projection["runner_sha256"]),),
                ),
            ))

    if bacha_calibration_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_bacha_calibration_evidence import (
            DOI,
            load_bacha_calibration_projection,
            render_local_bacha_calibration,
        )
        option = bacha_calibration_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Bacha calibration requires reviewed JSON, SHA256 and archive")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Bacha calibration requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source = option
        projection = load_bacha_calibration_projection(result, result_sha, source, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_bacha_calibration(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核验CC BY作者精确归档、7校准/3元数据转换成员与冻结聚合；"
                    "排除两个重复文件，非文章PDF或独立硬件测量。",
                    (("数据归档", projection["archive_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "四唯一校准记录3067点整组留出，候选仅另3记录拟合，"
                    "范围内/外、记录明确10k，1k仅假设反例，旧元数据误读纠正；同类故障整记录留出不可行"
                    "（9/9类训练未见），无分类、物理真温或原生动态确认。",
                    (("运行器", projection["runner_sha256"]),),
                ),
            ))

    if kozovsky_scope_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_kozovsky_scope_evidence import (
            DOI,
            load_kozovsky_scope_projection,
            render_local_kozovsky_scope,
        )
        option = kozovsky_scope_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Kaufmann scope requires reviewed JSON, SHA256 and PDF")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Kaufmann scope requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_kozovsky_scope_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_kozovsky_scope(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核验CC BY正式PDF及Table4/Algorithm2/3冻结聚合；"
                    "Zenodo限流，无MAT或旧两健康记录凭证加载。",
                    (("原文", projection["paper_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "96显示准确率、32同目标对比；含/不含正常候选集不同，"
                    "匝→相可用相同行，实际分母未知；阈值/测试独立性与实际泄漏未知。10ms触发"
                    "对18/22ms假设串行服务，非实际硬件积压；无分类重训/原生动态。",
                    (("运行器", projection["runner_sha256"]),),
                ),
            ))

    if lizarraga_firmware_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_lizarraga_firmware_evidence import (
            DOI,
            load_lizarraga_firmware_projection,
            render_local_lizarraga_firmware,
        )
        option = lizarraga_firmware_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Lizarraga firmware requires reviewed JSON, SHA256 and source root")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Lizarraga firmware requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, source = option
        projection = load_lizarraga_firmware_projection(result, result_sha, source, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_lizarraga_firmware(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "核验作者MIT Git精确commit及43个blob、冻结聚合；"
                    "论文60×8批次未绑定，不执行作者代码或解码MAT。",
                    (("源树", projection["source_tree_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "已审核Python binary32与主机C++命令递推"
                    "3388条一致、3360实际更新，同一实测输入，非实际历史固件二进制。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "diagnostic", "四月138处Policy前后差异；仅Policy后finish前"
                    "代码推断，3000ms终止无后续保持；初始零强制日志标记。"
                    "采集标记非成功，原生动态闭环/原论文/硬件未知。",
                    (),
                ),
            ))

    if lizarraga_validation_labels_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_lizarraga_validation_labels_evidence import (
            DOI,
            load_lizarraga_validation_labels_projection,
            render_local_lizarraga_validation_labels,
        )
        opt = lizarraga_validation_labels_evidence
        if (not isinstance(opt, (tuple, list)) or len(opt) != 3
                or any(not isinstance(x, (str, Path)) or not str(x).strip() for x in opt)):
            raise ValueError("Lizarraga validation requires reviewed result, SHA and source")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Lizarraga validation requires canonical frontier identity")
        # _match_manifest authenticated all non-queue fields before normalization.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_lizarraga_validation_labels_projection(*opt, row, raw[0])
        local_panels[DOI] = (
            local_panels.get(DOI, "") + render_local_lizarraga_validation_labels(projection)
        )
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "核验作者MIT Git精确commit、验证摘要CSV及预先选定2条不同时间组"
                    "−100°日志；晚组K*和7项指标/Inf匹配eval91，早组不同K；"
                    "论文图表或其他记录未绑定。本次只核源/聚合/代码。",
                    (("结果摘要", opt[1]), ("运行器", projection["runner_sha256"])),
                ),
                _FrontierObservation(
                    "diagnostic", "201摘要行全部采集有效、均Inf及P≥1e12；"
                    "102负向divergence、正向6 divergence/93 no_settling。"
                    "晚组条件−150°签名阈值与P/J相容、+150°幅值保护不触发；"
                    "实配未确认且无末端稳定，不代表控制成功或硬件。",
                ),
            ))

    if wan_step_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_wan_step_evidence import (
            DOI,
            load_wan_step_projection,
            render_local_wan_step,
        )
        option = wan_step_evidence
        if (not isinstance(option,(tuple,list)) or len(option)!=3
                or any(not isinstance(v,(str,Path)) or not str(v).strip() for v in option)):
            raise ValueError("Wan step requires reviewed JSON, SHA256 and exact PDF")
        matches=[r for r in entries if r["doi"]==DOI and r["intake_cohort"]=="frontier_dec30"]
        raw=[r for r in load_manifest()["entries"] if r["doi"]==DOI]
        if len(matches)!=1 or len(raw)!=1:
            raise ValueError("Wan step requires canonical frontier paper")
        row=dict(matches[0],queue_match="not_requested",queue_metadata=None)
        result,result_sha,pdf=option
        projection=load_wan_step_projection(result,result_sha,pdf,row,raw[0])
        local_panels[DOI]=local_panels.get(DOI,"")+render_local_wan_step(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI,[]).extend((
                _FrontierObservation(
                    "source","本次核对CC BY VOR PDF和已审核Fig8显示区间/Table2–3聚合；"
                    "极对数与归一化未知，未解码原图。",
                    (("原文",projection["source_sha256"]),("结果摘要",result_sha)),
                ),
                _FrontierObservation(
                    "algorithm","幅值不变dq稳态转矩/电压必要界；条件T径向、M最短、"
                    "D拟合输入限制或源外外推及Ka回算，不是作者完整控制算法确认。",
                    (("运行器",projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "native","已审核汇总93条件运行/75完整/18域停止，6360保持、50880"
                    "原生RK4步；p=1固定速度dq电流环非转矩/机械闭环。"
                    "本次仅核对聚合/源/代码，未加载逐拍记录或账本、未重跑。",
                    (("结果摘要",result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic","窄/宽源电压必要界保留第三工况歧义；T/M/D工程限制"
                    "54/54未达到q90%与稳定。D严格停止仅拟合M>1域，"
                    "非电流限幅/硬件保护；源外外推d最低−53.464A，未建模电流限制。",
                    (),
                ),
            ))

    if cui_harmonics_evidence is not None:
        from tools.workbench.paper_cui_harmonics_evidence import (
            DOI,
            load_cui_harmonics_projection,
            render_local_cui_harmonics,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Cui harmonics evidence requires canonical source paper")
        path, result_sha, pdf = cui_harmonics_evidence
        local_panels[DOI] = render_local_cui_harmonics(
            load_cui_harmonics_projection(path, result_sha, pdf, matches[0])
        )

    if cui_inverter_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_cui_inverter_evidence import (
            DOI,
            load_cui_inverter_projection,
            render_local_cui_inverter,
        )
        option = cui_inverter_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Cui inverter requires result, SHA256 and VOR PDF")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Cui inverter requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_cui_inverter_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_cui_inverter(projection)
        if frontier_evidence_index:
            runs = projection["rows"]
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对 CC BY 4.0 VOR PDF、Table3/4及Fig.12–14打印标量；"
                    "源FFT窗口、原始波形、铁损及精确PI未知。",
                    (("原文", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "条件30V采样符号平均误差及固定预设PI、独立复数电气保持参考；"
                    "不是作者改进模糊PI或开关级死区模型确认。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "native", f"已审核汇总记录 {len(runs)} 个条件分支、"
                    f"{sum(v['steps'] for v in runs)} 个保持、"
                    f"{sum(v['native_rk4_substeps'] for v in runs)} 原生RK4子步。"
                    "本次仅核对聚合/源/代码，未重跑或直接核验原生逐拍记录与账本。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic", "匹配模型抵消近数值零只证明自洽；反符号23.8288%/28.1055%、"
                    "3995拍dq限幅，0.8参考倍数4245拍实际超限，混合ADC转矩THD0.850075%。"
                    "3000点相干与2800点非相干最近频点、全频点L2分开；"
                    "非原文FFT/控制器复现或独立硬件。",
                ),
            ))

    if wolfrom_evidence is not None:
        from tools.workbench.paper_wolfrom_bandwidth_evidence import (
            DOI,
            load_wolfrom_projection,
            render_local_wolfrom,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wolfrom evidence requires canonical source paper")
        path, result_sha, pdf = wolfrom_evidence
        local_panels[DOI] = render_local_wolfrom(
            load_wolfrom_projection(path, result_sha, pdf, matches[0])
        )

    if wolfrom_impedance_evidence is not None:
        from tools.workbench.paper_wolfrom_impedance_evidence import (
            DOI,
            load_wolfrom_impedance_projection,
            render_local_wolfrom_impedance,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wolfrom impedance requires canonical source paper")
        option = wolfrom_impedance_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Wolfrom impedance requires result, SHA256 and PDF")
        path, result_sha, pdf = option
        # Shared manifest verification authenticates every non-join field.
        # Queue metadata is display-only; the direct loader binds the unjoined row.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_wolfrom_impedance_projection(path, result_sha, pdf, row)
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wolfrom_impedance(projection)
        if frontier_evidence_index:
            a, f, g = projection["algebra"], projection["free_release"], projection["forced_ideal"]
            cases = f["ideal_continuous"] + [
                f["conditional_hold_net_command_1ms"], f["wrong_collision_Cd"],
            ] + g["rows"]
            steps = sum(v["steps"] for v in cases)
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对 CC BY 4.0 VOR PDF、§5.2 来源及已审核条件结果；"
                    "无作者原始测量轨迹。",
                    (("原文", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", f"{a['native_momentum_projection_probes']} 次理想刚性动量投影，"
                    f"与独立式23最大加速度差 {a['max_acceleration_difference_rad_s2']:.3e} rad/s²。"
                    "非完整 HOSM/DOB 递推确认。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "native", f"已审核汇总记录 {len(cases)} 个理想或条件工况、"
                    f"{steps} 个原生 RK4 步，1/2ms 步长，各10s。"
                    "理想刚性、已知扰动与瞬时转矩，无物理可达性证明；"
                    "本次只核对聚合摘要与代码，未重新积分，未直接核验原生逐拍记录或账本。",
                    (("原生核心", projection["native_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "错误减速比/负载符号/摩擦反射/缺扰动非零差异6/6/4/3；"
                    f"零阻尼理想周期 {f['ideal_period_s']:.8f} s，"
                    f"原文打印测量 {f['source_measured_printed_s']:.2f} s；"
                    f"差 {f['measured_minus_ideal_s'] * 1000:.3f} ms。"
                    "实际释放阻尼未知，条件保持能量增长，错误碰撞阻尼不足两次过零；"
                    "理想强迫速度超过50000 rpm，非作者固件、失稳、实测或硬件验证。",
                ),
            ))

    if qu_evidence is not None:
        from tools.workbench.paper_qu_double_position_evidence import (
            DOI,
            load_qu_double_position_projection,
            render_local_qu_double_position,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Qu evidence requires canonical source paper")
        path, result_sha, pdf = qu_evidence
        local_panels[DOI] = render_local_qu_double_position(
            load_qu_double_position_projection(path, result_sha, pdf, matches[0])
        )

    if qu_feedforward_evidence is not None:
        from tools.workbench.paper_qu_feedforward_evidence import (
            DOI,
            load_qu_feedforward_projection,
            render_local_qu_feedforward,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Qu Fig12 evidence requires canonical source paper")
        option = qu_feedforward_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Qu Fig12 evidence requires result, SHA256 and PDF")
        path, result_sha, pdf = option
        # Normalize display-only join fields only after shared manifest validation.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_qu_feedforward_projection(path, result_sha, pdf, row)
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_qu_feedforward(projection)
        if frontier_evidence_index:
            runs = [r for r in projection["rows"] if r["native_ticks"]]
            rejected = len(projection["rows"]) - len(runs)
            ticks = sum(r["native_ticks"] for r in runs)
            error = max(r["native_vs_independent_max_sample_state_abs"] for r in runs)
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对原文 PDF、Fig.12 打印前馈0.25 与已审核条件结果；"
                    "Fig.12 速度、Fig.9 归一化及负载扭矩未知，不等同第6节实验。",
                    (("原文", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "限定恒速平衡式：跟踪误差与 (1−k_eff) 成正比；"
                    "同坐标0.25 留下0.006060171 rad 负载误差，有效1才消除该项。"
                    "假设×4 归一化非来源证据，不判定作者错误或完整 LESO 确认。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "native", f"已审核汇总记录 {len(runs)} 个条件运行、{ticks} 个原生 RK4 步，"
                    f"独立矩阵指数混合状态最大差 {error:.3e}（非物理范数）。"
                    "200rpm 条件、初始刚性参考速度、未知摩擦/间隙/传动误差置零、无 LESO；"
                    "本次仅核对聚合/源/代码，未重跑或直接核验原生逐拍记录与账本。",
                    (("原生核心", projection["core_pins"]["src/oeal/multiphysics.py"]),
                     ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", f"{rejected} 个电机坐标候选连续不稳定且源步长谱半径>1，"
                    "未运行而非保护停机或作者失稳证明；有效20.25反号误差。"
                    "1Nm 独立敏感性工况不是作者负载，未复现原84.4%振动抑制；"
                    "原 Fig.6 与 LESO 输入/相对阶门槛不变。",
                ),
            ))

    if shi_evidence is not None:
        from tools.workbench.paper_shi_lptn_adaptation_evidence import (
            DOI,
            load_shi_projection,
            render_local_shi,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Shi evidence requires canonical source paper")
        path, result_sha, pdf = shi_evidence
        local_panels[DOI] = render_local_shi(
            load_shi_projection(path, result_sha, pdf, matches[0])
        )

    if hu_mfpdsc_evidence is not None:
        from tools.workbench.paper_hu_mfpdsc_evidence import (
            DOI,
            load_hu_mfpdsc_projection,
            render_local_hu_mfpdsc,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Hu MFPDSC evidence requires canonical source paper")
        path, result_sha, pdf = hu_mfpdsc_evidence
        local_panels[DOI] = render_local_hu_mfpdsc(
            load_hu_mfpdsc_projection(path, result_sha, pdf, matches[0])
        )

    if sun_presync_evidence is not None:
        from tools.workbench.paper_sun_presync_evidence import (
            DOI,
            load_sun_presync_projection,
            render_local_sun_presync,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Sun presync evidence requires canonical source paper")
        path, result_sha, pdf = sun_presync_evidence
        local_panels[DOI] = render_local_sun_presync(
            load_sun_presync_projection(path, result_sha, pdf, matches[0])
        )

    if sun_hfi_carrier_loop_evidence is not None:
        from tools.workbench.paper_sun_hfi_carrier_loop_evidence import (
            DOI,
            load_sun_hfi_carrier_loop_projection,
            render_local_sun_hfi_carrier_loop,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Sun HFI carrier loop requires canonical source paper")
        path, result_sha, pdf = sun_hfi_carrier_loop_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_sun_hfi_carrier_loop(
            load_sun_hfi_carrier_loop_projection(path, result_sha, pdf, matches[0])
        )

    if kim_single_shunt_evidence is not None:
        from tools.workbench.paper_kim_single_shunt_hfi_evidence import (
            DOI,
            ENTRY_SHA,
            load_kim_single_shunt_hfi_projection,
            render_local_kim_single_shunt_hfi,
        )
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Kim single-shunt evidence requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/kim_single_shunt_hfi.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Kim single-shunt reviewed entrypoint differs")
        local_panels[DOI] = render_local_kim_single_shunt_hfi(
            load_kim_single_shunt_hfi_projection(kim_single_shunt_evidence)
        )

    if kim_carrier_sequence_evidence is not None:
        from tools.workbench.paper_kim_carrier_sequence_evidence import (
            DOI,
            load_kim_carrier_sequence_projection,
            render_local_kim_carrier_sequence,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Kim carrier sequence requires canonical source paper")
        path, receipt, pdf, pages, result_sha = kim_carrier_sequence_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_kim_carrier_sequence(
            load_kim_carrier_sequence_projection(path, receipt, pdf, pages, result_sha, matches[0])
        )

    if kim_fig21_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_kim_fig21_evidence import (
            CODE_SHA,
            DOI,
            PDF_SHA,
            load_kim_fig21_projection,
            render_local_kim_fig21,
        )
        option = kim_fig21_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Kim Fig21 requires result, SHA256 and VOR PDF")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Kim Fig21 requires canonical paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_kim_fig21_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_kim_fig21(projection)
        if frontier_evidence_index:
            plus, minus = (next(g for g in projection["groups"] if (
                g["policy"] == "torque" and g["offset"] and g["degrees"] == d
            )) for d in (50, -50))
            over = sum(g["above"] for g in projection["groups"])
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对 CC BY 4.0 VOR PDF、Fig.21 页18的±50°/∓0.8rad "
                    "打印值及已审核聚合；无原始波形或作者采样轨迹。",
                    (("原文", PDF_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "限定 Eq.5 理想静态有限角度 −sin(2δ)/2；"
                    "±50°对应∓0.492404rad，±90°近零为磁阻歧义。"
                    "固定实际转子及基波，仅旋转注入与解调坐标，不是作者 PLL/完整估计器确认。",
                    (("运行器", CODE_SHA),),
                ),
                _FrontierObservation(
                    "native", "已审核聚合384组条件、6528载波周期、59976原生分段保持"
                    "（每段4细分），每段独立转动强迫参考最大差 "
                    f"{projection['native_error']:.3e} A；"
                    "本次仅核对聚合/源/代码，未重跑或直接核验原生逐拍记录与账本。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic", "±50°主条件重建中点均值范围 "
                    f"{plus['estimates']['rec_mid'][0]:.6f}至"
                    f"{plus['estimates']['rec_mid'][1]:.6f}/"
                    f"{minus['estimates']['rec_mid'][0]:.6f}至"
                    f"{minus['estimates']['rec_mid'][1]:.6f} rad，未复现原文∓0.8。"
                    "旧增量/反符号方向逆转、2Ts减半；"
                    f"{over} 周期超示例额定dq矢量阈值，非实测RMS过载。"
                    "实际 MVI/ADC/PLL/负载未知，不推断作者错误或硬件安全。",
                ),
            ))

    if gu_adaptive_gain_evidence is not None:
        from tools.workbench.paper_gu_adaptive_gain_evidence import (
            DOI,
            ENTRY_SHA,
            load_gu_adaptive_gain_projection,
            render_local_gu_adaptive_gain,
        )
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Gu adaptive gain evidence requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/gu_adaptive_gain.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Gu adaptive gain reviewed entrypoint differs")
        local_panels[DOI] = render_local_gu_adaptive_gain(
            load_gu_adaptive_gain_projection(gu_adaptive_gain_evidence)
        )

    if gu_virtual_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_gu_virtual_evidence import (
            DOI,
            load_gu_virtual_projection,
            render_local_gu_virtual,
        )
        option = gu_virtual_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Gu virtual-vector requires result, SHA256 and exact publisher PDF")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Gu virtual-vector requires canonical frontier paper")
        # Common _match_manifest has authenticated every non-queue field.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_gu_virtual_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_gu_virtual(projection)
        if frontier_evidence_index:
            search = projection["virtual_search"]
            runs = projection["native_virtual_holds"]
            two = [a["patterns"] for a in runs if len(a["label"]) == 2]
            sym = max(abs(a[0]["endpoint_delta_torque_nm"]) for a in two)
            patterns = sum(len(a["patterns"]) for a in runs)
            holds = sum(x["segments"] for a in runs for x in a["patterns"]) + len(runs)
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对正式版 PDF、Fig.5与Table1/2虚拟矢量、"
                    "Fig.12–14打印标量及已审核聚合；非原始波形，通用PDF摄取拒绝不变。",
                    (("原文", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", f"{search['physical_unique_vectors']} 个物理候选、"
                    f"{search['references']} 个参考实例；分层几何与全枚举独立比较，"
                    f"仿射等式最大差 {search['affine_identity_max_a']:.3e} A。"
                    "非完整 LESO/自适应控制器确认。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "native", f"已审核汇总记录 {len(runs)} 个条件固定速工况、"
                    f"{patterns} 个分段模式、{holds} 个保持（含平均矢量对照）。"
                    "600rpm/12Nm条件、一周期40µs，无完整闭环；"
                    "本次仅核对聚合/源/代码，未重跑或直接核验原生逐拍记录与账本。",
                    (("原生核心", projection["core_sha256"]["src/oeal/models/pmsm.py"]),
                     ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "等权几何/字面等权/几何2:1分别372/402/514个可判定，"
                    "完全不匹配0/138/142，字面48个部分非最优并列，6个六边形外拒绝各组保留。"
                    "字面100V/0.8A差异不推断作者错误；严格并列不擅选。"
                    f"对称两矢量末端转矩差仍非零，最大 {sym:.3e} Nm。"
                    "三矢量顺序未知；未复现原文THD、LESO或硬件结果。",
                ),
            ))

    if wang_fps_evidence is not None:
        from tools.workbench.paper_wang_fps_evidence import (
            DOI,
            load_wang_fps_projection,
            render_local_wang_fps,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wang FPS evidence requires canonical source paper")
        path, result_sha, pdf = wang_fps_evidence
        local_panels[DOI] = render_local_wang_fps(
            load_wang_fps_projection(path, result_sha, pdf, matches[0])
        )

    if xiang_dual_evidence is not None:
        from tools.workbench.paper_xiang_dual_encoder_evidence import (
            DOI,
            load_xiang_dual_encoder_projection,
            render_local_xiang_dual_encoder,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Xiang dual encoder evidence requires canonical source paper")
        path, result_sha, pdf = xiang_dual_evidence
        local_panels[DOI] = render_local_xiang_dual_encoder(
            load_xiang_dual_encoder_projection(path, result_sha, pdf, matches[0])
        )

    if xiang_step_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_xiang_step_evidence import (
            DOI,
            load_xiang_step_projection,
            render_local_xiang_step,
        )
        option = xiang_step_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Xiang Fig13 requires result, SHA256 and exact source PDF")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Xiang Fig13 requires canonical paper")
        # Shared _match_manifest authenticates non-join fields before normalization.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_xiang_step_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_xiang_step(projection)
        if frontier_evidence_index:
            runs = projection["conditions"]
            steps = sum(v["native_ticks"] for r in runs for v in r["native_runs"])
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对原文 PDF、Fig.13 双编码器300rpm阶跃矢量显示"
                    "与已审核聚合；非原始采样。原 PI 含义、Kt 单位、归一化与反射坐标未知。",
                    (("原文", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", f"{len(runs)} 个预设连续传递链及双速度权重假设，"
                    "独立矩阵与原生 RHS 基向量核对；无真实齿比/扭矩归一化或作者固件确认。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "native", f"已审核汇总记录5个条件初段、{steps} 个原生RK4步，"
                    "每条仅50ms、2/1µs，独立3s参考不等于3s原生仿真。"
                    "本次仅核对聚合/源/代码，未重跑或直接核验原生逐拍记录与账本。",
                    (("原生核心", projection["core_pins"]["src/oeal/multiphysics.py"]),
                     ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "33连续不稳定未运行、2稳定仅极点、5细分初段；"
                    "40个100µs网格数值拒绝不代表源控制器失稳，源PWM周期不是已知积分步。"
                    "原图10/50/90%显示区间与独立参考仅6/24重叠，尾段范围不能确认"
                    ".7/.3排名；Kt/PI/权重矛盾保留，未证明作者错误或硬件验收。",
                ),
            ))

    if xiang_decel_coordinate_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_xiang_decel_coordinate_evidence import (
            CODE_SHA,
            DOI,
            PDF_SHA,
            load_xiang_decel_coordinate_projection,
            render_local_xiang_decel_coordinate,
        )

        option = xiang_decel_coordinate_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Xiang deceleration requires reviewed aggregate, SHA256 and PDF")
        matches = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Xiang deceleration requires canonical frontier paper")
        normalized = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha, pdf = option
        projection = load_xiang_decel_coordinate_projection(
            path, result_sha, pdf, raw[0], normalized
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_xiang_decel_coordinate(
            projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "精确期刊PDF与Fig12两图可见矢量差面积；非源同步原始样本。"
                    "源109齿比示例不等于确定实验齿比。",
                    (("原文", PDF_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "native", "理想独立力矩端口3组×200 RK4步的既有原生机械模型聚合，"
                    "共坐标／等价输出／未折算输出参数假设。"
                    "本次仅加载源、代码及结果聚合，未重跑或逐拍账本核验；非源控制器。",
                    (("运行器", CODE_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "Fig12两个单/双图形差面积区间重叠，未严格确认降幅。"
                    "源齿比/惯量/刚度坐标歧义仍在；条件梯形不是作者轨迹。"
                    "相对角总变差不等于净扭角或实测能量。",
                    (("结果摘要", result_sha),),
                ),
            ))

    if zhang_idpcc_evidence is not None:
        from tools.workbench.paper_zhang_idpcc_qrc_evidence import (
            DOI,
            ENTRY_SHA,
            load_zhang_idpcc_qrc_projection,
            render_local_zhang_idpcc_qrc,
        )
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Zhang IDPCC requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/zhang_idpcc_qrc.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Zhang IDPCC reviewed entrypoint differs")
        local_panels[DOI] = render_local_zhang_idpcc_qrc(
            load_zhang_idpcc_qrc_projection(zhang_idpcc_evidence)
        )

    if lisinski_pvvs_evidence is not None:
        from tools.workbench.paper_lisinski_pvvs_evidence import (
            DOI,
            load_lisinski_pvvs_projection,
            render_local_lisinski_pvvs,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Lisinski PVVS evidence requires canonical source paper")
        path, result_sha, pdf = lisinski_pvvs_evidence
        local_panels[DOI] = render_local_lisinski_pvvs(
            load_lisinski_pvvs_projection(path, result_sha, pdf, matches[0])
        )

    if lisinski_pvvs_step_evidence is not None:
        from tools.workbench.paper_lisinski_pvvs_source_step_evidence import (
            CORE,
            DOI,
            load_lisinski_pvvs_source_step_projection,
            render_local_lisinski_pvvs_source_step,
        )
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("PVVS step requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/frontier_lisinski_pvvs.py"
                or entry["sha256"] != CORE["benchmarks/frontier_lisinski_pvvs.py"]):
            raise ValueError("PVVS canonical native entrypoint differs")
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_lisinski_pvvs_source_step(
            load_lisinski_pvvs_source_step_projection(lisinski_pvvs_step_evidence)
        )

    if ortatepe_srls_evidence is not None:
        from tools.workbench.paper_ortatepe_srls_evidence import (
            DOI,
            load_ortatepe_srls_projection,
            render_local_ortatepe_srls,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Ortatepe SRLS evidence requires canonical source paper")
        path, result_sha, pdf = ortatepe_srls_evidence
        local_panels[DOI] = render_local_ortatepe_srls(
            load_ortatepe_srls_projection(path, result_sha, pdf, matches[0])
        )

    if ortatepe_display_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_ortatepe_display_evidence import (
            DOI,
            load_ortatepe_display_projection,
            render_local_ortatepe_display,
        )
        option = ortatepe_display_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Ortatepe display requires result, SHA256 and exact publisher PDF")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Ortatepe display requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_ortatepe_display_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_ortatepe_display(projection)
        if frontier_evidence_index:
            runs = projection["conditional_native_rows"]
            holds = sum(x["holds"] for x in runs)
            substeps = sum(x["native_RK4_steps"] for x in runs)
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次锁定正式版PDF、Fig.4–8已审核显示聚合及Table4；"
                    "源DAC物理单位/绝对偏置/触发时序未知，未解码原图。",
                    (("原文", projection["source_pdf_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "恒定dq端点电压、电阻差及独立精确电气递推；"
                    "不是作者SRLS估计器或热模型确认。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "native", f"已审核聚合{len(runs)}个条件固定速保持工况，"
                    f"{holds}个保持/{substeps}个原生RK4子步；"
                    "仅核验源、代码、结果，不重跑或直接核验逐拍账本。",
                    (("原生核心", projection["core_pins"]["src/oeal/models/pmsm.py"]),
                     ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "Fig.8题注磁链而轴/图例为电阻；蓝6可读/6部分/330min不可见，"
                    "橙13可读，6配对中心；正文.154→.234Ω端点在区间内。"
                    "270/360min估计−参考约+.006136/−.004318Ω；"
                    "暖R旧指令4A在200/500rpm条件偏差1.28566/1.01333A。"
                    "源温度、实际RLS轨迹及硬件未知。",
                ),
            ))

    if alzayed_direct_voltage_evidence is not None:
        from tools.workbench.paper_alzayed_direct_voltage_evidence import (
            DOI,
            ENTRY_SHA,
            load_alzayed_direct_voltage_projection,
            render_local_alzayed_direct_voltage,
        )
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Alzayed direct-voltage requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/alzayed_direct_voltage.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Alzayed direct-voltage reviewed entrypoint differs")
        local_panels[DOI] = render_local_alzayed_direct_voltage(
            load_alzayed_direct_voltage_projection(alzayed_direct_voltage_evidence)
        )

    if chen_idv_evidence is not None:
        from tools.workbench.paper_chen_idv_evidence import (
            DOI,
            load_chen_idv_projection,
            render_local_chen_idv,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Chen IDV requires canonical source paper")
        path, result_sha, pdf = chen_idv_evidence
        local_panels[DOI] = render_local_chen_idv(
            load_chen_idv_projection(path, result_sha, pdf, matches[0])
        )

    if chen_affrls_evidence is not None:
        from tools.workbench.paper_chen_idv_affrls_loop_evidence import (
            DOI,
            load_chen_idv_affrls_loop_projection,
            render_local_chen_idv_affrls_loop,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Chen AFFRLS requires canonical source paper")
        path, result_sha, pdf = chen_affrls_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_chen_idv_affrls_loop(
            load_chen_idv_affrls_loop_projection(path, result_sha, pdf, matches[0])
        )

    if chen_table3_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from oeal.paper_experiments import load_manifest as canonical_manifest
        from tools.workbench.paper_chen_table3_evidence import (
            DOI,
            PDF_SHA,
            RUNNER_SHA,
            load_chen_table3_projection,
            render_local_chen_table3,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in canonical_manifest()["entries"] if row["doi"] == DOI]
        canonical = canonical_catalog(doi=DOI)["entries"]
        if not all(len(rows) == 1 for rows in (matches, raw, canonical)):
            raise ValueError("Chen Table3 requires canonical source paper")
        # _match_manifest has checked every non-queue field before normalizing the display join.
        path, result_sha, pdf = chen_table3_evidence
        projection = load_chen_table3_projection(path, result_sha, pdf, raw[0], canonical[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_chen_table3(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对出版社 VOR PDF，CC BY 4.0；未取得作者原始曲线。",
                    (("原文", PDF_SHA), ("结果摘要", projection["result_sha"])),
                ),
                _FrontierObservation(
                    "diagnostic", f"条件同策略聚合：{projection['native']['holds']} 个保持区间，"
                    "代价排序、并列最优及改变时序/权重反例；Table3 数值区间均未重合。"
                    "非同次原始原生轨迹或账本凭证，不推定原策略或硬件。",
                    (("运行器", RUNNER_SHA),),
                ),
            ))

    if zhou_variable_flux_evidence is not None:
        from tools.workbench.paper_zhou_variable_flux_evidence import (
            DOI,
            ENTRY_SHA,
            load_zhou_variable_flux_projection,
            render_local_zhou_variable_flux,
        )
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Zhou variable flux requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/zhou_variable_flux.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Zhou variable flux reviewed entrypoint differs")
        local_panels[DOI] = render_local_zhou_variable_flux(
            load_zhou_variable_flux_projection(zhou_variable_flux_evidence)
        )

    if zhou_if_load_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_zhou_if_load_evidence import (
            DOI,
            load_zhou_if_load_projection,
            render_local_zhou_if_load,
        )
        option = zhou_if_load_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Zhou I/F load requires result, SHA256 and exact oversized VOR PDF")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Zhou I/F load requires canonical frontier paper")
        # Common _match_manifest has authenticated every non-queue field.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_zhou_if_load_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhou_if_load(projection)
        if frontier_evidence_index:
            runs = projection["native"]
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对精确CC BY超大小VOR、Table10及独立派生聚合；"
                    "原通用摄取拒绝不变，非原始测量。"
                    "15A幅值、坐标及表中同时性不可默认。",
                    (("原文", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "Eq33虚拟/转子坐标36组正交及转矩对照，"
                    "独立Eq34原生局部轨迹参考、Eq35理想电流势垒。"
                    "负势垒不是失步证明，未确认作者Kc/Kω、调节器与滤波。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "native", f"已审核 {sum(a['accepted_ticks'] for a in runs)} 次"
                    f"条件原生机械自由负载阶跃、{sum(a['reference_local_checks'] for a in runs)}"
                    "次独立局部Eq34参考；固定虚拟450rpm，15A指令限幅。"
                    "三分支均条件相位滑移停止；本次未重跑或核验原生逐拍账本，非作者闭环。",
                    (("原生核心", projection["core_sha256"]["src/oeal/models/pmsm.py"]),
                     ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "Table10 13.6/10.3A同拍峰值假设排除15A，RMS换算可容纳；"
                    "转子q转矩条件不匹配，均保留约定未知。"
                    "固定10/15与预言机条件2.0525/4.0608/2.0534s滑移，"
                    "固定15实际19.5208A、1388拍>15.15A，参考限幅不等于物理限幅。"
                    "无电压限幅；后续未观察，不判作者错误或硬件。",
                ),
            ))

    if ju_flexible_evidence is not None:
        from tools.workbench.paper_ju_flexible_joint_evidence import (
            DOI,
            load_ju_flexible_joint_projection,
            render_local_ju_flexible_joint,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Ju flexible joint requires canonical source paper")
        path, result_sha, pdf = ju_flexible_evidence
        local_panels[DOI] = render_local_ju_flexible_joint(
            load_ju_flexible_joint_projection(path, result_sha, pdf, matches[0])
        )

    if ju_fuzzy_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_ju_fuzzy_evidence import (
            CODE_SHA,
            DOI,
            PDF_SHA,
            load_ju_fuzzy_projection,
            render_local_ju_fuzzy,
        )
        option = ju_fuzzy_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Ju fuzzy requires result, SHA256 and VOR PDF")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Ju fuzzy requires canonical paper")
        # _match_manifest authenticated every non-join field before normalization.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha, pdf = option
        projection = load_ju_fuzzy_projection(path, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_ju_fuzzy(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "核对精确出版PDF、表1和图8b/9a/9b/10聚合；"
                    "180dpi渲染与原始嵌入RGB并列，非原始测量或完整波形。",
                    (("原文", PDF_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "限定表1/Eq22 49个中心与169重叠条件；"
                    "高斯宽度、聚合及行列转置差异，实际归一化/物理增益/时钟未齐。",
                    (("运行器", CODE_SHA),),
                ),
                _FrontierObservation(
                    "native", "冻结条件理想扭矩模型8分支、92256新RK4细分；"
                    "另5100既有图5校准细分。独立参考接收相同原生扭矩；"
                    "本次仅核对聚合/源/代码，不重跑原生控制或账本。",
                    (("结果摘要", result_sha),),
                ),
                _FrontierObservation(
                    "diagnostic", "图10嵌入像素可能越界8.70211–8.76642s，"
                    "不同于180dpi最后可能越界.57878–.64309s；不是源收敛保证。"
                    "条件模糊峰值更高，6个正向分支4s右删失，反符号2分支1.22s域拒绝；"
                    "未复现作者恢复时间或独立硬件。",
                ),
            ))

    if lu_composite_evidence is not None:
        from tools.workbench.paper_lu_composite_evidence import (
            DOI,
            load_lu_composite_projection,
            render_local_lu_composite,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Lu composite evidence requires canonical source paper")
        path, result_sha, pdf = lu_composite_evidence
        local_panels[DOI] = render_local_lu_composite(
            load_lu_composite_projection(path, result_sha, pdf, matches[0])
        )

    if lu_display_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_lu_display_evidence import (
            DOI,
            load_lu_display_projection,
            render_local_lu_display,
        )
        option = lu_display_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Lu display requires result, SHA256 and exact publisher PDF")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Lu display requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_lu_display_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_lu_display(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对正式版PDF、Fig.7–9及Eq2已审核数值聚合；"
                    "CC BY-NC-ND 4.0，不输出原始或派生图像，不授予再利用权限。",
                    (("原文", projection["source_pdf_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "SPMSM p4/ψ=.175条件理想静态转矩组件1.05Nm/A，"
                    "Eq2首行与第二行不同，字面/理想/假设RMS均明确区分；"
                    "独立原生静态转矩差≤8.88e−16Nm，非动力学或作者控制器确认。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "diagnostic", "电流.7/.4A与峰峰值一半相容而不与峰峰值相容；"
                    "选窗转矩峰峰值复合较窄。源.6/.3s稳定判据未知；"
                    "电流与转矩分图不同步，理想静态计算不交叠不证明实际错误；"
                    "未恢复原始采样、硬件或完整论文。",
                ),
            ))

    if liu_angle_evidence is not None:
        from tools.workbench.paper_liu_angle_learning_evidence import (
            DOI,
            ENTRY_SHA,
            load_liu_angle_learning_projection,
            render_local_liu_angle_learning,
        )
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Liu angle learning requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/liu_angle_learning.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Liu angle learning reviewed entrypoint differs")
        local_panels[DOI] = render_local_liu_angle_learning(
            load_liu_angle_learning_projection(liu_angle_evidence)
        )

    if yu_lns_evidence is not None:
        from tools.workbench.paper_yu_lns_dpcc_evidence import (
            DOI,
            load_yu_lns_dpcc_projection,
            render_local_yu_lns_dpcc,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Yu LNS requires canonical source paper")
        path, result_sha, pdf = yu_lns_evidence
        local_panels[DOI] = render_local_yu_lns_dpcc(
            load_yu_lns_dpcc_projection(path, result_sha, pdf, matches[0])
        )

    if yu_coherent_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_yu_coherent_evidence import (
            DOI,
            load_yu_coherent_projection,
            render_local_yu_coherent,
        )
        option = yu_coherent_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Yu coherent THD requires result, SHA256 and exact publisher PDF")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Yu coherent THD requires canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        projection = load_yu_coherent_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_yu_coherent(projection)
        if frontier_evidence_index:
            rows = projection["rows"]
            holds = sum(x["holds"] for x in rows)
            substeps = sum(x["native_steps"] for x in rows)
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对正式版PDF及已审核Table 2/Eq22/Fig.11/13/15上下文聚合；"
                    "源FFT窗与最高谐波阶未知，不解析原图或重建原始波形。",
                    (("原文", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "既有五种字面增益、三电感比、两种电压时序；"
                    "原生指令/观测更新与独立递推、相干FFT与直接频率DFT复核；"
                    "未确认作者增益时序或完整控制器。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "native", f"已审核聚合{len(rows)}个条件0.6s固定速工况、"
                    f"{holds}个保持/{substeps}个原生RK4子步；无限幅/退出。"
                    "本次核对源/代码/聚合，未重跑或直接核对逐拍记录/账本。",
                    (("原生核心", projection["core_pins"]["src/oeal/models/pmsm.py"]),
                     ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "12个相干群组窗的2–50阶均DPCC最低/LNS2最高，"
                    "与原文实测顺序端点反向；非相干名义DPCC约3.16% vs相干约0；"
                    "错时相C保留。缺PWM、速度闭环及原始测量，未复现原文THD或硬件。",
                ),
            ))

    if zhu_prediction_evidence is not None:
        from tools.workbench.paper_zhu_deadbeat_prediction_evidence import (
            DOI,
            ENTRY_SHA,
            load_zhu_deadbeat_prediction_projection,
            render_local_zhu_deadbeat_prediction,
        )
        matches = [row for row in entries if row["doi"] == DOI
                    and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Zhu prediction requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/zhu_deadbeat_prediction.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Zhu prediction reviewed entrypoint differs")
        local_panels[DOI] = render_local_zhu_deadbeat_prediction(
            load_zhu_deadbeat_prediction_projection(zhu_prediction_evidence)
        )

    if kovbasa_gan_evidence is not None:
        from tools.workbench.paper_kovbasa_gan_evidence import (
            DOI,
            load_kovbasa_gan_projection,
            render_local_kovbasa_gan,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Kovbasa GaN requires canonical source paper")
        path, result_sha, pdf = kovbasa_gan_evidence
        local_panels[DOI] = render_local_kovbasa_gan(
            load_kovbasa_gan_projection(path, result_sha, pdf, matches[0])
        )

    if skarolek_gan_evidence is not None:
        from tools.workbench.paper_skarolek_gan_pulse_evidence import (
            DOI,
            ENTRY_SHA,
            load_skarolek_gan_pulse_projection,
            render_local_skarolek_gan_pulse,
        )
        matches = [row for row in entries if row["doi"] == DOI
                    and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Skarolek GaN requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/skarolek_gan_pulse.py"
                or entry["sha256"] != ENTRY_SHA):
            raise ValueError("Skarolek GaN reviewed entrypoint differs")
        local_panels[DOI] = render_local_skarolek_gan_pulse(
            load_skarolek_gan_pulse_projection(skarolek_gan_evidence)
        )

    if skarolek_fig1112_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_skarolek_fig1112_evidence import (
            DOI,
            load_skarolek_fig1112_projection,
            render_local_skarolek_fig1112,
        )
        opt = skarolek_fig1112_evidence
        if (not isinstance(opt, (tuple, list)) or len(opt) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in opt)):
            raise ValueError("Skarolek Fig11/12 requires result, SHA256 and exact publisher PDF")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Skarolek Fig11/12 requires canonical frontier paper")
        # Common _match_manifest has authenticated all non-queue fields.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = opt
        projection = load_skarolek_fig1112_projection(result, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_skarolek_fig1112(projection)
        if frontier_evidence_index:
            display = projection["source_display"]
            raw_count = sum(r["raw_markers"] for r in display)
            observed = sum(r["guard_4_3"]["compared_nonzero"] for r in display)
            wrong = sum(r["guard_4_3"]["wrong_shared_speed_baseline_miss_count"] for r in display)
            samples = sum(r["native_samples"] for r in projection["conditional_native"])
            rejected = sum(r["native_samples"] == 0 for r in projection["conditional_native"])
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对 CC BY 原文 PDF、Fig.11/12显示标记聚合及 Table 2；"
                    "非原始测量、非 ADC 精度或统计置信区间。",
                    (("原文", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", f"15组 Fig11 {raw_count} 标记，Fig12 {observed}/300"
                    f"非零点可见，各组原点定义[1,1]；错误共享每转速分母 {wrong}/{observed} 不符。"
                    "1500rpm Table2在宽容差仍有基线/最小值不重合，2000rpm重合；"
                    "2500rpm端点降低并不证明严格单调、唯一最优或真实 FW 轨迹。"
                    f"{samples} 个静态导数样本、{rejected} 个电压圆拒绝，"
                    "含两种错误反电势符号；不是完整算法或原生动态仿真。"
                    "100/25kHz、10Hz分属PWM/控制/LUT，不推断作者错误或硬件损耗最优。",
                    (("运行器", projection["runner_sha256"]),),
                ),
            ))

    if wu_ddcpll_evidence is not None:
        from tools.workbench.paper_wu_damped_deadbeat_pll_evidence import (
            DOI,
            ENTRY,
            load_wu_damped_deadbeat_pll_projection,
            render_local_wu_damped_deadbeat_pll,
        )
        matches = [row for row in entries if row["doi"] == DOI
                    and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Wu DDCPLL requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/wu_damped_deadbeat_pll.py"
                or entry["sha256"] != ENTRY):
            raise ValueError("Wu DDCPLL reviewed entrypoint differs")
        local_panels[DOI] = render_local_wu_damped_deadbeat_pll(
            load_wu_damped_deadbeat_pll_projection(wu_ddcpll_evidence)
        )

    if zhou_czd_evidence is not None:
        from tools.workbench.paper_zhou_dp_czd_evidence import (
            DOI,
            load_zhou_dp_czd_projection,
            render_local_zhou_dp_czd,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Zhou DP-CZD requires canonical source paper")
        path, result_sha, pdf = zhou_czd_evidence
        local_panels[DOI] = render_local_zhou_dp_czd(
            load_zhou_dp_czd_projection(path, result_sha, pdf, matches[0])
        )

    if zhou_czd_fig17_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_zhou_czd_fig17_evidence import (
            DOI,
            load_zhou_czd_fig17_projection,
            render_local_zhou_czd_fig17,
        )
        option = zhou_czd_fig17_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Zhou Fig17 requires result, SHA256 and exact publisher PDF")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Zhou Fig17 requires canonical frontier paper")
        # _match_manifest already authenticated all non-queue fields.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha, pdf = option
        projection = load_zhou_czd_fig17_projection(path, result_sha, pdf, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhou_czd_fig17(projection)
        if frontier_evidence_index:
            n = projection["native"]
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核对正式版PDF及Fig17的200rpm、q响应和四图可见区间。"
                    "原文FOC 0.30→0.95 A下降措辞保留，未知脉动定义；非原始测量。",
                    (("原文", projection["source_sha256"]), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "algorithm", "复用源Eq2/3/9/10条件代数与独立预测/命令参考，"
                    "精确12kHz为条件采样假设，源表83.3µs舍入标签不变；"
                    "无完整自适应补偿/FOC/速度环。",
                    (("运行器", projection["runner_sha256"]),),
                ),
                _FrontierObservation(
                    "native", f"既有审核聚合记录{n['holds']}个保持、"
                    f"{n['substeps']}个RK4子步，8分支固定200rpm条件电流指令阶跃；"
                    "不是实际负载/速度闭环。当前仅核验聚合/源/代码，未重跑或直接验逐拍账本。",
                    (("PMSM核心", projection["dependency_sha256"]["src/oeal/models/pmsm.py"]),
                     ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "已发命令DP的早晚RMS与2–20次THD恶化，但早期id峰峰下降；"
                    "理想实际施加电压端口显著改善却不可视为实测可用接口。过期角度同结果，"
                    "无噪声DP仍恶化；所有分支限幅与超线性圆、3A条件峰值敏感性均保留。"
                    "未推断作者错误或完整硬件。",
                ),
            ))

    if zhao_hold_display_evidence is not None:
        from tools.workbench.paper_zhao_hold_source_display_evidence import (
            CORE,
            DOI,
            load_zhao_hold_source_display_projection,
            render_local_zhao_hold_source_display,
        )
        matches = [row for row in entries if row["doi"] == DOI
                    and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Zhao HOLD display requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/frontier_zhao_voltage.py"
                or entry["sha256"] != CORE["benchmarks/frontier_zhao_voltage.py"]):
            raise ValueError("Zhao HOLD canonical native entrypoint differs")
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhao_hold_source_display(
            load_zhao_hold_source_display_projection(zhao_hold_display_evidence)
        )

    if zhao_observer_epoch_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_zhao_observer_epoch_evidence import (
            CODE_SHA,
            DOI,
            SOURCE_SHA,
            load_zhao_observer_epoch_projection,
            render_local_zhao_observer_epoch,
        )
        option = zhao_observer_epoch_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Zhao observer epoch requires reviewed aggregate and SHA256")
        matches = [r for r in entries if r["doi"] == DOI
                   and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Zhao observer epoch requires canonical paper")
        # _match_manifest has authenticated non-queue fields.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha = option
        projection = load_zhao_observer_epoch_projection(path, result_sha, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhao_observer_epoch(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "algorithm", "原文索引Eq2/7/9/10转写，22846个条件角度采样区间核验，"
                    "175点Park相位检波；冻结误差范数/积分的隐式增益及线性相位补偿。"
                    "非实际ASMO/PLL/FOC动力学，未重新取得原PDF。",
                    (("转写", SOURCE_SHA), ("运行器", CODE_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "固定一采样滞后1.8–4.5电角度，条件加减速跨度约2.7°；"
                    "旧值代入不收缩、反转及零速均为假设负例。"
                    "增益、实际时序、原始数据和完整硬件验收未知。",
                ),
            ))

    if he_confirmation is not None:
        from tools.workbench.paper_he_ffrls_confirmation_evidence import (
            DOI,
            load_he_ffrls_confirmation_projection,
            render_local_he_ffrls_confirmation,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("He confirmation requires its canonical fixed24 paper")
        root, ledger_sha = he_confirmation
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_he_ffrls_confirmation(
            load_he_ffrls_confirmation_projection(root, ledger_sha, matches[0])
        )

    if wang_rst_confirmation is not None:
        from tools.workbench.paper_wang_rst_confirmation_evidence import (
            DOI,
            load_wang_rst_confirmation_projection,
            render_local_wang_rst_confirmation,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wang RST confirmation requires its canonical fixed24 paper")
        root, ledger_sha = wang_rst_confirmation
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wang_rst_confirmation(
            load_wang_rst_confirmation_projection(root, ledger_sha, matches[0])
        )

    if lugre_confirmation is not None:
        from tools.workbench.paper_lugre_confirmation_evidence import (
            DOI,
            load_lugre_confirmation_projection,
            render_local_lugre_confirmation,
        )

        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("LuGre confirmation requires canonical classic6.1 paper")
        root, ledger_sha = lugre_confirmation
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_lugre_confirmation(
            load_lugre_confirmation_projection(root, ledger_sha, matches[0])
        )

    portfolio = _portfolio_data(document, entries) if include_historical else None
    if choi_source_display_evidence is not None:
        from tools.workbench.paper_choi_source_display_evidence import (
            DOI,
            load_choi_source_display_projection,
            render_local_choi_source_display,
        )
        if portfolio is None:
            raise ValueError("Choi evidence requires full historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Choi evidence requires canonical fixed24 paper")
        path, result_sha, source_root = choi_source_display_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_choi_source_display(
            load_choi_source_display_projection(path, result_sha, source_root, matches[0])
        )

    if zhang_ipf_source_lock_evidence is not None:
        from tools.workbench.paper_zhang_ipf_source_lock_evidence import (
            DOI,
            load_zhang_ipf_source_lock_projection,
            render_local_zhang_ipf_source_lock,
        )
        if portfolio is None:
            raise ValueError("Zhang IPF evidence requires full historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Zhang IPF evidence requires canonical fixed24 paper")
        path, result_sha, pdf, correction = zhang_ipf_source_lock_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhang_ipf_source_lock(
            load_zhang_ipf_source_lock_projection(
                path, result_sha, pdf, correction, matches[0]
            )
        )

    if zhang_ipf_sampled_gain_evidence is not None:
        from tools.workbench.paper_zhang_ipf_sampled_gain_evidence import (
            DOI,
            load_zhang_ipf_sampled_gain_projection,
            render_local_zhang_ipf_sampled_gain,
        )
        if portfolio is None:
            raise ValueError("Zhang sampled gain requires historical inventory")
        option = zhang_ipf_sampled_gain_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Zhang sampled gain requires reviewed JSON and SHA256")
        fixed_rows, _, _, _, _ = portfolio
        matches = [r for r in fixed_rows if r["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Zhang sampled gain requires canonical fixed24 paper")
        projection = load_zhang_ipf_sampled_gain_projection(*option, matches[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhang_ipf_sampled_gain(
            projection
        )

    if lo_dpcc_source_lock_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from tools.workbench.paper_lo_dpcc_source_lock_evidence import (
            DOI,
            load_lo_dpcc_source_lock_projection,
            render_local_lo_dpcc_source_lock,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        canonical = canonical_catalog(doi=DOI)["entries"]
        if len(matches) != 1 or len(canonical) != 1:
            raise ValueError("LO-DPCC evidence requires canonical frontier paper")
        path, result_sha, pdf = lo_dpcc_source_lock_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_lo_dpcc_source_lock(
            load_lo_dpcc_source_lock_projection(path, result_sha, pdf, canonical[0])
        )

    if st_mfcc_adaptation_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_st_mfcc_adaptation_source_evidence import (
            DOI,
            load_st_mfcc_adaptation_projection,
            render_local_st_mfcc_adaptation,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        canonical = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(canonical) != 1:
            raise ValueError("ST-MFCC evidence requires canonical frontier paper")
        path, result_sha, pdf = st_mfcc_adaptation_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_st_mfcc_adaptation(
            load_st_mfcc_adaptation_projection(path, result_sha, pdf, canonical[0])
        )

    if pozo_clock_bound_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_pozo_clock_bound_evidence import (
            DOI,
            load_pozo_clock_bound_projection,
            render_local_pozo_clock_bound,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        canonical = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Pozo clock evidence requires canonical frontier paper")
        path, result_sha, pdf = pozo_clock_bound_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_pozo_clock_bound(
            load_pozo_clock_bound_projection(path, result_sha, pdf, canonical[0])
        )

    if fang_fig13_evidence is not None or fang_source_plateaus_evidence is not None:
        if portfolio is None:
            raise ValueError("Fang evidence requires full historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        doi = "10.3390/en17112649"
        matches = [row for row in fixed_rows if row["doi"] == doi]
        if len(matches) != 1:
            raise ValueError("Fang evidence requires canonical fixed24 paper")
        if fang_fig13_evidence is not None:
            from tools.workbench.paper_fang_fig13_evidence import (
                load_fang_fig13_projection,
                render_local_fang_fig13,
            )
            path, result_sha, pdf = fang_fig13_evidence
            local_panels[doi] = local_panels.get(doi, "") + render_local_fang_fig13(
                load_fang_fig13_projection(path, result_sha, pdf, matches[0])
            )
        if fang_source_plateaus_evidence is not None:
            from tools.workbench.paper_fang_source_plateaus_evidence import (
                load_fang_source_plateaus_projection,
                render_local_fang_source_plateaus,
            )
            path, result_sha, pdf = fang_source_plateaus_evidence
            local_panels[doi] = local_panels.get(doi, "") + render_local_fang_source_plateaus(
                load_fang_source_plateaus_projection(path, result_sha, pdf, matches[0])
            )

    if fang_frf_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_fang_frf_evidence import (
            DOI,
            load_fang_frf_projection,
            render_local_fang_frf,
        )
        if portfolio is None:
            raise ValueError("Fang FRF requires full historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        historical = [r for r in fixed_rows if r["doi"] == DOI]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        canonical = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Fang FRF requires canonical fixed24 paper")
        option = fang_frf_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Fang FRF requires reviewed JSON, SHA256 and exact PDF")
        path, result_sha, pdf = option
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_fang_frf_projection(path,result_sha,pdf,historical[0],row,canonical[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_fang_frf(projection)

    if jiang_fig7_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_jiang_fig7_evidence import (
            DOI,
            load_jiang_fig7_projection,
            render_local_jiang_fig7,
        )
        if portfolio is None:
            raise ValueError("Jiang Fig7 requires full historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        historical = [r for r in fixed_rows if r["doi"] == DOI]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        canonical = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Jiang Fig7 requires canonical fixed24 paper")
        option = jiang_fig7_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Jiang Fig7 requires reviewed JSON, SHA256 and exact PDF")
        path, result_sha, pdf = option
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_jiang_fig7_projection(path,result_sha,pdf,historical[0],row,canonical[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_jiang_fig7(projection)

    if jiang_ab7_archived_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_jiang_ab7_archived_evidence import (
            DOI,
            load_jiang_ab7_archived_projection,
            render_local_jiang_ab7_archived,
        )
        if portfolio is None:
            raise ValueError("Jiang AB7 requires full historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        historical = [r for r in fixed_rows if r["doi"] == DOI]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        canonical = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Jiang AB7 requires canonical fixed24 paper")
        option = jiang_ab7_archived_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Jiang AB7 requires reviewed JSON, SHA256 and exact archive")
        path, result_sha, archive = option
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_jiang_ab7_archived_projection(
            path, result_sha, archive, historical[0], row, canonical[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_jiang_ab7_archived(projection)

    if dong_dynamic_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_dong_dynamic_evidence import (
            DOI,
            load_dong_dynamic_projection,
            render_local_dong_dynamic,
        )
        if portfolio is None:
            raise ValueError("Dong dynamic requires full historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        historical = [r for r in fixed_rows if r["doi"] == DOI]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        canonical = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Dong dynamic requires canonical fixed24 paper")
        option = dong_dynamic_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Dong dynamic requires reviewed JSON, SHA256 and exact PDF")
        path, result_sha, pdf = option
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_dong_dynamic_projection(
            path, result_sha, pdf, historical[0], row, canonical[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_dong_dynamic(projection)

    if wang_rst_locus_evidence is not None:
        from tools.workbench.paper_wang_rst_fig11_locus_evidence import (
            DOI,
            load_wang_rst_fig11_locus_projection,
            render_local_wang_rst_fig11_locus,
        )
        if portfolio is None:
            raise ValueError("Wang RST Fig11 evidence requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        if len(matches) != 1 or len([row for row in entries if row["doi"] == DOI]) != 1:
            raise ValueError("Wang RST Fig11 requires canonical fixed24 paper")
        path, result_sha, pdf = wang_rst_locus_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wang_rst_fig11_locus(
            load_wang_rst_fig11_locus_projection(path, result_sha, pdf, matches[0])
        )

    if wang_fig10_signed_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_wang_fig10_signed_evidence import (
            DOI,
            load_wang_fig10_signed_projection,
            render_local_wang_fig10_signed,
        )
        if portfolio is None:
            raise ValueError("Wang Fig10 requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        historical = [r for r in fixed_rows if r["doi"] == DOI]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        canonical = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if not all(len(v) == 1 for v in (historical, matches, canonical)):
            raise ValueError("Wang Fig10 requires canonical fixed24 identity")
        opt = wang_fig10_signed_evidence
        if (not isinstance(opt, (tuple, list)) or len(opt) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in opt)):
            raise ValueError("Wang Fig10 requires reviewed JSON, SHA256 and exact PDF")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_wang_fig10_signed_projection(*opt, historical[0], row, canonical[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wang_fig10_signed(projection)

    if wang_fig10_dcv_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_wang_fig10_dcv_evidence import (
            DOI,
            load_wang_fig10_dcv_projection,
            render_local_wang_fig10_dcv,
        )
        if portfolio is None:
            raise ValueError("Wang Fig10 DCV requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        historical = [r for r in fixed_rows if r["doi"] == DOI]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        canonical = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if not all(len(v) == 1 for v in (historical, matches, canonical)):
            raise ValueError("Wang Fig10 DCV requires canonical fixed24 identity")
        opt = wang_fig10_dcv_evidence
        if (not isinstance(opt, (tuple, list)) or len(opt) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in opt)):
            raise ValueError("Wang Fig10 DCV requires reviewed JSON, SHA256 and exact PDF")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_wang_fig10_dcv_projection(*opt, historical[0], row, canonical[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wang_fig10_dcv(projection)

    if hu_budget_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_hu_source_budget_evidence import (
            DOI,
            load_hu_budget_projection,
            render_local_hu_budget,
        )
        if portfolio is None:
            raise ValueError("Hu budget evidence requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Hu budget requires canonical fixed24 paper")
        path, result_sha, pdf = hu_budget_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_hu_budget(
            load_hu_budget_projection(path, result_sha, pdf, matches[0], manifest_matches[0])
        )

    if hu_fig15_vector_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_hu_fig15_vector_evidence import (
            DOI,
            load_hu_fig15_vector_projection,
            render_local_hu_fig15_vector,
        )

        option = hu_fig15_vector_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 4
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Hu Fig15 evidence requires result, SHA256, PDF and archive root")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "fixed24"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI
               and row["intake_cohort"] == "fixed24"]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Hu Fig15 evidence requires canonical fixed24 paper")
        # _match_manifest already validated the catalog row's source and capability
        # fields. Use the original manifest row, not queue/run-state projection.
        result, result_sha, pdf, archive_root = option
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_hu_fig15_vector(
            load_hu_fig15_vector_projection(result, result_sha, pdf, archive_root, raw[0])
        )

    if hu_fig11_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_hu_fig11_evidence import (
            DOI,
            load_hu_fig11_projection,
            render_local_hu_fig11,
        )
        option = hu_fig11_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Hu Fig11 requires result, SHA256 and accepted manuscript PDF")
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "fixed24"]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Hu Fig11 requires canonical fixed24 paper")
        # Only after common manifest authentication normalize display-only joins.
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        result, result_sha, pdf = option
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_hu_fig11(
            load_hu_fig11_projection(result, result_sha, pdf, row, raw[0])
        )

    if huo_bode_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_huo_source_sim_bode_evidence import (
            DOI,
            load_huo_bode_projection,
            render_local_huo_bode,
        )
        if portfolio is None:
            raise ValueError("Huo Bode evidence requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Huo Bode requires canonical fixed24 paper")
        path, result_sha, pdf = huo_bode_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_huo_bode(
            load_huo_bode_projection(path, result_sha, pdf, matches[0], manifest_matches[0])
        )

    if huo_halfslot_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_huo_halfslot_evidence import (
            DOI,
            load_huo_halfslot_projection,
            render_local_huo_halfslot,
        )
        opt = huo_halfslot_evidence
        if (portfolio is None or not isinstance(opt, (tuple, list)) or len(opt) != 2
                or any(not isinstance(x, (str, Path)) or not str(x).strip() for x in opt)):
            raise ValueError("Huo half-slot requires reviewed result, SHA and historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        hist = [r for r in fixed_rows if r["doi"] == DOI]
        current = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if not all(len(x) == 1 for x in (hist, current, raw)):
            raise ValueError("Huo half-slot requires canonical fixed24 identity")
        row = dict(current[0], queue_match="not_requested", queue_metadata=None)
        projection = load_huo_halfslot_projection(*opt, hist[0], row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_huo_halfslot(projection)

    if liu_fig10_evidence is not None:
        from tools.workbench.paper_liu_fig10_cooling_evidence import (
            DOI,
            load_liu_fig10_cooling_projection,
            render_local_liu_fig10_cooling,
        )
        if portfolio is None:
            raise ValueError("Liu Fig10 evidence requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "3.2"]
        if len(matches) != 1 or len([row for row in entries if row["doi"] == DOI.lower()]) != 1:
            raise ValueError("Liu Fig10 requires canonical classic 3.2")
        path, result_sha, pdf = liu_fig10_evidence
        key = DOI.lower()
        local_panels[key] = local_panels.get(key, "") + render_local_liu_fig10_cooling(
            load_liu_fig10_cooling_projection(path, result_sha, pdf, matches[0])
        )

    if liu_rank_fig2_evidence is not None:
        from oeal.paper_experiments import catalog
        from tools.workbench.paper_liu_rank_fig2_evidence import (
            DOI,
            load_liu_rank_fig2_projection,
            render_local_liu_rank_fig2,
        )
        key = DOI.lower()
        matches = [row for row in entries if row["doi"] == key]
        if len(matches) != 1:
            raise ValueError("Liu Fig2 requires canonical classic 3.2")
        canonical = catalog(doi=DOI)["entries"]
        if (len(canonical) != 1
                or matches[0]["queue_match"] not in {"not_requested", "not_in_queue"}
                or dict(matches[0], queue_match="not_requested") != canonical[0]):
            raise ValueError("Liu Fig2 enriched catalog identity differs")
        path, result_sha, pdf = liu_rank_fig2_evidence
        local_panels[key] = local_panels.get(key, "") + render_local_liu_rank_fig2(
            load_liu_rank_fig2_projection(path, result_sha, pdf, canonical[0])
        )

    if kircanski_contact_evidence is not None:
        from tools.workbench.paper_kircanski_contact_ramps_evidence import (
            DOI,
            load_kircanski_contact_ramps_projection,
            render_local_kircanski_contact_ramps,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Kircanski contact ramps require canonical classic 7.4")
        path, result_sha, pdf = kircanski_contact_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_kircanski_contact_ramps(
            load_kircanski_contact_ramps_projection(path, result_sha, pdf, matches[0])
        )

    if letien_fig12_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_letien_fig12_evidence import (
            DOI,
            load_letien_fig12_projection,
            render_local_letien_fig12,
        )
        option = letien_fig12_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Le Tien Fig12 requires exact reviewed ZIP and SHA256")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "classic36"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Le Tien Fig12 requires canonical classic 6.4")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_letien_fig12(
            load_letien_fig12_projection(*option, row, raw[0])
        )

    if kircanski_friction_fig13_evidence is not None:
        from oeal.paper_experiments import catalog
        from tools.workbench.paper_kircanski_friction_fig13_evidence import (
            DOI,
            load_kircanski_friction_fig13_projection,
            render_local_kircanski_friction_fig13,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Kircanski Fig13 requires canonical classic 7.4")
        canonical = catalog(doi=DOI)["entries"]
        if (len(canonical) != 1
                or matches[0]["queue_match"] not in {"not_requested", "not_in_queue"}
                or dict(matches[0], queue_match="not_requested") != canonical[0]):
            raise ValueError("Kircanski Fig13 enriched catalog identity differs")
        path, result_sha, pdf = kircanski_friction_fig13_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_kircanski_friction_fig13(
            load_kircanski_friction_fig13_projection(path, result_sha, pdf, canonical[0])
        )

    if zhu_slot_evidence is not None:
        from tools.workbench.paper_zhu_slot_factor_evidence import (
            DOI,
            load_zhu_slot_factor_projection,
            render_local_zhu_slot_factor,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Zhu slot factor requires canonical classic 4.4")
        path, result_sha, pdf = zhu_slot_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhu_slot_factor(
            load_zhu_slot_factor_projection(path, result_sha, pdf, matches[0])
        )

    if zhu_slot_opening_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_zhu_slot_opening_evidence import (
            DOI,
            load_zhu_slot_opening_projection,
            render_local_zhu_slot_opening,
        )
        if portfolio is None:
            raise ValueError("Zhu slot opening requires historical inventory")
        option = zhu_slot_opening_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Zhu slot opening requires reviewed JSON and SHA256")
        _, classic_rows, _, _, _ = portfolio
        historical = [r for r in classic_rows if r["id"] == "4.4"]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "classic36"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(raw) != 1:
            raise ValueError("Zhu slot opening requires canonical classic 4.4")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_zhu_slot_opening_projection(*option, row, raw[0], historical[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhu_slot_opening(projection)

    if gao_metric_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_gao_metrics_evidence import (
            DOI,
            load_gao_metric_projection,
            render_local_gao_metric,
        )
        if portfolio is None:
            raise ValueError("Gao metric evidence requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "6.2"]
        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Gao metric requires canonical classic 6.2")
        path, result_sha, pdf = gao_metric_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_gao_metric(
            load_gao_metric_projection(path, result_sha, pdf, matches[0], manifest_matches[0])
        )

    if gao_fig3a_temperature_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_gao_fig3a_temperature_evidence import (
            DOI,
            load_gao_fig3a_temperature_projection,
            render_local_gao_fig3a_temperature,
        )
        if portfolio is None:
            raise ValueError("Gao Fig3a evidence requires historical inventory")
        option = gao_fig3a_temperature_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Gao Fig3a requires reviewed aggregate, SHA256 and PDF")
        _, classic_rows, _, _, _ = portfolio
        historical = [r for r in classic_rows if r["id"] == "6.2"]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "classic36"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(raw) != 1:
            raise ValueError("Gao Fig3a requires canonical classic 6.2")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_gao_fig3a_temperature_projection(*option,row,raw[0],historical[0])
        local_panels[DOI] = local_panels.get(DOI,"") + render_local_gao_fig3a_temperature(
            projection
        )

    if kahsay_fitness_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_kahsay_source_fitness_evidence import (
            DOI,
            load_kahsay_fitness_projection,
            render_local_kahsay_fitness,
        )
        if portfolio is None:
            raise ValueError("Kahsay fitness evidence requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Kahsay fitness requires canonical fixed24 paper")
        path, result_sha, pdf = kahsay_fitness_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_kahsay_fitness(
            load_kahsay_fitness_projection(path, result_sha, pdf, matches[0], manifest_matches[0])
        )

    if yuan_spectrum_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_yuan_source_spectrum_evidence import (
            DOI,
            load_yuan_spectrum_projection,
            render_local_yuan_spectrum,
        )
        if portfolio is None:
            raise ValueError("Yuan spectrum requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Yuan spectrum requires canonical fixed24 paper")
        path, result_sha, pdf = yuan_spectrum_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_yuan_spectrum(
            load_yuan_spectrum_projection(path, result_sha, pdf, matches[0], manifest_matches[0])
        )

    if sun_metric_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_sun_source_metrics_evidence import (
            DOI,
            load_sun_metric_projection,
            render_local_sun_metric,
        )
        if portfolio is None:
            raise ValueError("Sun source metrics requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Sun source metrics requires canonical fixed24 paper")
        path, result_sha, pdf = sun_metric_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_sun_metric(
            load_sun_metric_projection(path, result_sha, pdf, matches[0], manifest_matches[0])
        )

    if sun_fig9_speed_impulse_evidence is not None:
        from tools.workbench.paper_sun_fig9_speed_impulse_evidence import (
            DOI,
            load_sun_fig9_speed_impulse_projection,
            render_local_sun_fig9_speed_impulse,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Sun Fig9 requires canonical fixed24 paper")
        path, receipt, pdf, pages, result_sha = sun_fig9_speed_impulse_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_sun_fig9_speed_impulse(
            load_sun_fig9_speed_impulse_projection(
                path, receipt, pdf, pages, result_sha, matches[0]
            )
        )

    if sun_fft_display_evidence is not None or sun_vsinc_native_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_sun_fft_vsinc_evidence import (
            DOI,
            load_sun_fft_display_projection,
            load_sun_vsinc_native_projection,
            render_local_sun_fft_display,
            render_local_sun_vsinc_native,
        )
        if portfolio is None:
            raise ValueError("Sun FFT/VSINC evidence requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [r for r in fixed_rows if r["doi"] == DOI]
        catalog_matches = [r for r in entries if r["doi"] == DOI]
        manifest_matches = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Sun FFT/VSINC requires canonical fixed24 paper")
        # _match_manifest has authenticated non-queue fields before this normalization.
        row = dict(catalog_matches[0], queue_match="not_requested", queue_metadata=None)
        options = (
            (sun_fft_display_evidence, load_sun_fft_display_projection,
             render_local_sun_fft_display),
            (sun_vsinc_native_evidence, load_sun_vsinc_native_projection,
             render_local_sun_vsinc_native),
        )
        for option, loader, renderer in options:
            if option is None:
                continue
            if (not isinstance(option, (tuple, list)) or len(option) != 3
                    or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
                raise ValueError("Sun FFT/VSINC requires result, SHA256 and exact PDF")
            path, result_sha, pdf = option
            projection = loader(path, result_sha, pdf, matches[0], row, manifest_matches[0])
            local_panels[DOI] = local_panels.get(DOI, "") + renderer(projection)

    if sun_frame_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_sun_fft_vsinc_evidence import DOI
        from tools.workbench.paper_sun_frame_evidence import (
            load_sun_frame_projection,
            render_local_sun_frame,
        )
        if portfolio is None:
            raise ValueError("Sun frame evidence requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [r for r in fixed_rows if r["doi"] == DOI]
        catalog_matches = [r for r in entries if r["doi"] == DOI]
        manifest_matches = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Sun frame requires canonical fixed24 paper")
        if (not isinstance(sun_frame_evidence, (tuple, list)) or len(sun_frame_evidence) != 4
                or any(not isinstance(v, (str, Path)) or not str(v).strip()
                       for v in sun_frame_evidence)):
            raise ValueError("Sun frame requires result, SHA256, exact PDF and prior")
        row = dict(catalog_matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_sun_frame_projection(
            *sun_frame_evidence, matches[0], row, manifest_matches[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_sun_frame(projection)

    if ichikawa_ipm_evidence is not None:
        from tools.workbench.paper_ichikawa_ipm_fig89_evidence import (
            DOI,
            load_ichikawa_ipm_fig89_projection,
            render_local_ichikawa_ipm_fig89,
        )
        if portfolio is None:
            raise ValueError("Ichikawa IPM evidence requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "3.3"]
        if len(matches) != 1 or len([row for row in entries if row["doi"] == DOI.lower()]) != 1:
            raise ValueError("Ichikawa IPM requires canonical classic 3.3")
        path, result_sha, pdf = ichikawa_ipm_evidence
        key = DOI.lower()
        local_panels[key] = local_panels.get(key, "") + render_local_ichikawa_ipm_fig89(
            load_ichikawa_ipm_fig89_projection(path, result_sha, pdf, matches[0])
        )

    if ichikawa_fig5_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from tools.workbench.paper_ichikawa_fig5_delay_evidence import (
            DOI,
            load_ichikawa_fig5_projection,
            render_local_ichikawa_fig5,
        )
        if portfolio is None:
            raise ValueError("Ichikawa Fig5 requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        key = DOI.lower()
        matches = [row for row in classic_rows if row["id"] == "3.3"]
        catalog_matches = [row for row in entries if row["doi"] == key]
        canonical = canonical_catalog(doi=key)["entries"]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(canonical) != 1:
            raise ValueError("Ichikawa Fig5 requires canonical classic 3.3")
        path, result_sha, pdf = ichikawa_fig5_evidence
        local_panels[key] = local_panels.get(key, "") + render_local_ichikawa_fig5(
            load_ichikawa_fig5_projection(path, result_sha, pdf, matches[0], canonical[0])
        )

    if ichikawa_gain_coordinate_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_ichikawa_gain_coordinate_evidence import (
            DOI,
            load_ichikawa_gain_coordinate_projection,
            render_local_ichikawa_gain_coordinate,
        )
        if portfolio is None:
            raise ValueError("Ichikawa gain coordinate requires historical inventory")
        option = ichikawa_gain_coordinate_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Ichikawa gain coordinate requires JSON, SHA256 and PDF")
        _, classic_rows, _, _, _ = portfolio
        historical = [r for r in classic_rows if r["id"] == "3.3"]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "classic36"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(raw) != 1:
            raise ValueError("Ichikawa gain coordinate requires canonical classic 3.3")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_ichikawa_gain_coordinate_projection(*option, row, raw[0], historical[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_ichikawa_gain_coordinate(
            projection
        )

    if sun_active_delay_aam_evidence is not None:
        from tools.workbench.paper_sun_active_delay_aam_evidence import (
            DOI,
            load_sun_active_delay_aam_projection,
            render_local_sun_active_delay_aam,
        )
        key = DOI.lower()
        matches = [row for row in entries if row["doi"] == key]
        if len(matches) != 1:
            raise ValueError("Sun AAM supplemental evidence requires canonical blocked paper")
        path, receipt, pdf, result_sha = sun_active_delay_aam_evidence
        local_panels[key] = local_panels.get(key, "") + render_local_sun_active_delay_aam(
            load_sun_active_delay_aam_projection(path, receipt, pdf, result_sha, matches[0])
        )

    if wang_iasmo_sampled_evidence is not None:
        from tools.workbench.paper_wang_iasmo_sampled_evidence import (
            DOI,
            load_wang_iasmo_sampled_projection,
            render_local_wang_iasmo_sampled,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wang IASMO requires canonical source paper")
        path, result_sha, pdf = wang_iasmo_sampled_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wang_iasmo_sampled(
            load_wang_iasmo_sampled_projection(path, result_sha, pdf, matches[0])
        )

    if wensing_fig11_evidence is not None:
        from tools.workbench.paper_wensing_fig11_response_evidence import (
            DOI,
            load_wensing_fig11_response_projection,
            render_local_wensing_fig11_response,
        )
        if portfolio is None:
            raise ValueError("Wensing Fig11 evidence requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "8.2"]
        if len(matches) != 1 or len([row for row in entries if row["doi"] == DOI.lower()]) != 1:
            raise ValueError("Wensing Fig11 requires canonical classic 8.2")
        path, result_sha, pdf = wensing_fig11_evidence
        key = DOI.lower()
        local_panels[key] = local_panels.get(key, "") + render_local_wensing_fig11_response(
            load_wensing_fig11_response_projection(path, result_sha, pdf, matches[0])
        )

    if wensing_sea_forced_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from tools.workbench.paper_wensing_sea_forced_evidence import (
            DOI,
            load_wensing_sea_forced_projection,
            render_local_wensing_sea_forced,
        )
        if portfolio is None:
            raise ValueError("Wensing SEA requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        key = DOI.lower()
        matches = [row for row in classic_rows if row["id"] == "8.2"]
        current = [row for row in entries if row["doi"] == key]
        canonical = canonical_catalog(doi=key)["entries"]
        if len(matches) != 1 or len(current) != 1 or len(canonical) != 1:
            raise ValueError("Wensing SEA requires canonical classic 8.2")
        path, result_sha, pdf = wensing_sea_forced_evidence
        local_panels[key] = local_panels.get(key, "") + render_local_wensing_sea_forced(
            load_wensing_sea_forced_projection(path, result_sha, pdf, matches[0], canonical[0])
        )

    if wensing_geometry_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from oeal.paper_experiments import load_manifest as canonical_manifest
        from tools.workbench.paper_wensing_geometry_evidence import (
            DOI,
            load_wensing_geometry_projection,
            render_local_wensing_geometry,
        )
        if portfolio is None:
            raise ValueError("Wensing Fig5 requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        key = DOI.lower()
        historical = [row for row in classic_rows if row["id"] == "8.2"]
        current = [row for row in entries if row["doi"] == key]
        raw = [row for row in canonical_manifest()["entries"] if row["doi"] == key]
        canonical = canonical_catalog(doi=key)["entries"]
        if not all(len(rows) == 1 for rows in (historical, current, raw, canonical)):
            raise ValueError("Wensing Fig5 requires canonical classic 8.2")
        # _match_manifest has already verified every non-queue field of current.
        path, result_sha, pdf = wensing_geometry_evidence
        local_panels[key] = local_panels.get(key, "") + render_local_wensing_geometry(
            load_wensing_geometry_projection(
                path, result_sha, pdf, historical[0], raw[0], canonical[0]
            )
        )

    if wensing_fig4_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from oeal.paper_experiments import load_manifest as canonical_manifest
        from tools.workbench.paper_wensing_fig4_evidence import (
            DOI,
            load_wensing_fig4_projection,
            render_local_wensing_fig4,
        )
        if portfolio is None:
            raise ValueError("Wensing Fig4 requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        key = DOI.lower()
        historical = [row for row in classic_rows if row["id"] == "8.2"]
        current = [row for row in entries if row["doi"] == key]
        raw = [row for row in canonical_manifest()["entries"] if row["doi"] == key]
        canonical = canonical_catalog(doi=key)["entries"]
        if not all(len(rows) == 1 for rows in (historical, current, raw, canonical)):
            raise ValueError("Wensing Fig4 requires canonical classic 8.2")
        # _match_manifest has already verified every non-queue field of current.
        path, result_sha, pdf = wensing_fig4_evidence
        local_panels[key] = local_panels.get(key, "") + render_local_wensing_fig4(
            load_wensing_fig4_projection(
                path, result_sha, pdf, historical[0], raw[0], canonical[0]
            )
        )

    if wensing_imf_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_wensing_imf_evidence import (
            DOI,
            load_wensing_imf_projection,
            render_local_wensing_imf,
        )
        if portfolio is None:
            raise ValueError("Wensing IMF requires historical inventory")
        option = wensing_imf_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Wensing IMF requires reviewed JSON, SHA256 and archive")
        _, classic_rows, _, _, _ = portfolio
        historical = [r for r in classic_rows if r["id"] == "8.2"]
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "classic36"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(raw) != 1:
            raise ValueError("Wensing IMF requires canonical classic 8.2")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        projection = load_wensing_imf_projection(*option, row, raw[0], historical[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wensing_imf(projection)

    if he_sweep_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_he_source_sweep_evidence import (
            DOI,
            load_he_sweep_projection,
            render_local_he_sweep,
        )
        if portfolio is None:
            raise ValueError("He sweep evidence requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("He sweep requires canonical fixed24 paper")
        path, result_sha, pdf = he_sweep_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_he_sweep(
            load_he_sweep_projection(path, result_sha, pdf, matches[0], manifest_matches[0])
        )

    if he_table4_evidence is not None:
        from tools.workbench.paper_he_table4_excitation_evidence import (
            DOI,
            load_he_table4_excitation_projection,
            render_local_he_table4_excitation,
        )
        if portfolio is None:
            raise ValueError("He Table4 requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        catalog_matches = [row for row in entries if row["doi"] == DOI
                           and row["intake_cohort"] == "fixed24"]
        if len(matches) != 1 or len(catalog_matches) != 1:
            raise ValueError("He Table4 requires canonical fixed24 paper")
        entry = catalog_matches[0]["entrypoint"]
        reviewed = "1fd88bfa53b35506fcec950729db1444403a575e4dcb31ea496655047df01aad"
        if (entry is None or entry["path"] != "benchmarks/he_source_activation.py"
                or entry["sha256"] != reviewed):
            raise ValueError("He Table4 canonical source entrypoint differs")
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_he_table4_excitation(
            load_he_table4_excitation_projection(he_table4_evidence)
        )

    if he_fig6_compensation_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from tools.workbench.paper_he_fig6_compensation_evidence import (
            DOI,
            load_he_fig6_compensation_projection,
            render_local_he_fig6_compensation,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        canonical = canonical_catalog(doi=DOI)["entries"]
        if len(matches) != 1 or len(canonical) != 1:
            raise ValueError("He Fig6 requires canonical fixed24 paper")
        path, result_sha, pdf = he_fig6_compensation_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_he_fig6_compensation(
            load_he_fig6_compensation_projection(path, result_sha, pdf, canonical[0])
        )

    if he_common_aperture_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_he_common_aperture_evidence import (
            DOI,
            load_he_common_aperture_projection,
            render_local_he_common_aperture,
        )
        opt = he_common_aperture_evidence
        if (portfolio is None or not isinstance(opt, (tuple, list)) or len(opt) != 2
                or any(not isinstance(x, (str, Path)) or not str(x).strip() for x in opt)):
            raise ValueError("He aperture requires reviewed result, SHA and historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        hist = [r for r in fixed_rows if r["doi"] == DOI]
        current = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "fixed24"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if not all(len(x) == 1 for x in (hist, current, raw)):
            raise ValueError("He aperture requires canonical fixed24 identity")
        # _match_manifest authenticated all non-queue fields before normalization.
        row = dict(current[0], queue_match="not_requested", queue_metadata=None)
        projection = load_he_common_aperture_projection(*opt, hist[0], row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_he_common_aperture(projection)

    if jansen_fig8_evidence is not None:
        from tools.workbench.paper_jansen_fig8_loading_evidence import (
            DOI,
            load_jansen_fig8_loading_projection,
            render_local_jansen_fig8_loading,
        )
        if portfolio is None:
            raise ValueError("Jansen Fig8 evidence requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "5.5"]
        if len(matches) != 1 or len([row for row in entries if row["doi"] == DOI]) != 1:
            raise ValueError("Jansen Fig8 requires canonical classic 5.5")
        path, result_sha, pdf = jansen_fig8_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_jansen_fig8_loading(
            load_jansen_fig8_loading_projection(path, result_sha, pdf, matches[0])
        )

    if jansen_fig13_evidence is not None:
        from oeal.paper_experiments import catalog
        from tools.workbench.paper_jansen_fig13_kinematics_evidence import (
            DOI,
            load_jansen_fig13_kinematics_projection,
            render_local_jansen_fig13_kinematics,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Jansen Fig13 requires canonical classic 5.5")
        canonical = catalog(doi=DOI)["entries"]
        if (len(canonical) != 1
                or matches[0]["queue_match"] not in {"not_requested", "not_in_queue"}
                or dict(matches[0], queue_match="not_requested") != canonical[0]):
            raise ValueError("Jansen Fig13 enriched catalog identity differs")
        path, result_sha, pdf = jansen_fig13_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_jansen_fig13_kinematics(
            load_jansen_fig13_kinematics_projection(path, result_sha, pdf, canonical[0])
        )

    if boglietti_fig12_evidence is not None:
        from tools.workbench.paper_boglietti_fig12_evidence import (
            load_boglietti_fig12_projection,
            render_local_boglietti_fig12,
        )
        if portfolio is None:
            raise ValueError("Boglietti Fig12 requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "9.2"]
        if len(matches) != 1:
            raise ValueError("Boglietti Fig12 requires canonical classic 9.2")
        path, result_sha, pdf = boglietti_fig12_evidence
        key = "classic:9.2"
        local_panels[key] = local_panels.get(key, "") + render_local_boglietti_fig12(
            load_boglietti_fig12_projection(path, result_sha, pdf, matches[0])
        )

    if wrobel_metric_evidence is not None:
        from tools.workbench.paper_wrobel_metric_audit_evidence import (
            DOI,
            load_wrobel_metric_projection,
            render_local_wrobel_metric,
        )
        if portfolio is None:
            raise ValueError("Wrobel metric evidence requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        from oeal.paper_experiments import load_manifest

        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Wrobel metric evidence requires canonical fixed24 paper")
        path, result_sha, pdf = wrobel_metric_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wrobel_metric(
            load_wrobel_metric_projection(path, result_sha, pdf, matches[0], manifest_matches[0])
        )

    if wrobel_fig7_source_metrics_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from tools.workbench.paper_wrobel_fig7_source_metrics_evidence import (
            DOI,
            load_wrobel_fig7_source_metrics_projection,
            render_local_wrobel_fig7_source_metrics,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        canonical = canonical_catalog(doi=DOI)["entries"]
        if len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Wrobel Fig7 requires canonical source paper")
        path, result_sha, pdf, prior = wrobel_fig7_source_metrics_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wrobel_fig7_source_metrics(
            load_wrobel_fig7_source_metrics_projection(path, result_sha, pdf, prior, canonical[0])
        )

    if wrobel_observer_noise_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_wrobel_observer_noise_evidence import (
            DOI,
            load_wrobel_observer_noise_projection,
            render_local_wrobel_observer_noise,
        )
        if portfolio is None:
            raise ValueError("Wrobel observer noise requires historical inventory")
        option = wrobel_observer_noise_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Wrobel observer noise requires reviewed aggregate, SHA256 and PDF")
        fixed_rows, _, _, _, _ = portfolio
        historical = [row for row in fixed_rows if row["doi"] == DOI]
        matches = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if not all(len(v) == 1 for v in (historical, matches, raw)):
            raise ValueError("Wrobel observer noise requires canonical fixed24 paper")
        normalized = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha, pdf = option
        projection = load_wrobel_observer_noise_projection(
            path, result_sha, pdf, raw[0], normalized, historical[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wrobel_observer_noise(
            projection)

    if lugre_fig3_evidence is not None:
        from tools.workbench.paper_lugre_fig3_lag_evidence import (
            DOI,
            load_lugre_fig3_lag_projection,
            render_local_lugre_fig3_lag,
        )
        if portfolio is None:
            raise ValueError("LuGre Fig3 evidence requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "6.1"]
        if len(matches) != 1 or len([row for row in entries if row["doi"] == DOI]) != 1:
            raise ValueError("LuGre Fig3 evidence requires canonical classic 6.1")
        path, result_sha, pdf = lugre_fig3_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_lugre_fig3_lag(
            load_lugre_fig3_lag_projection(path, result_sha, pdf, matches[0])
        )

    if lugre_pid_fig8_evidence is not None:
        from tools.workbench.paper_lugre_pid_fig8_evidence import (
            DOI,
            load_lugre_pid_fig8_projection,
            render_local_lugre_pid_fig8,
        )
        if portfolio is None:
            raise ValueError("LuGre Fig8 requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "6.1"]
        if len(matches) != 1 or len([row for row in entries if row["doi"] == DOI]) != 1:
            raise ValueError("LuGre Fig8 requires canonical classic 6.1")
        path, result_sha, pdf = lugre_pid_fig8_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_lugre_pid_fig8(
            load_lugre_pid_fig8_projection(path, result_sha, pdf, matches[0])
        )

    if oltem_comparator_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_oltem_comparator_evidence import (
            DOI,
            load_oltem_comparator_projection,
            render_local_oltem_comparator,
        )
        if portfolio is None:
            raise ValueError("OLTEM comparator requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("OLTEM comparator requires canonical fixed24 paper")
        path, result_sha, pdf, csv, prior = oltem_comparator_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_oltem_comparator(
            load_oltem_comparator_projection(
                path, result_sha, pdf, csv, prior, matches[0], manifest_matches[0]
            )
        )

    if gao_pid_scaling_evidence is not None:
        from tools.workbench.paper_gao_pid_scaling_fig22_evidence import (
            load_gao_pid_scaling_fig22_projection,
            render_local_gao_pid_scaling_fig22,
        )
        if portfolio is None:
            raise ValueError("Gao PID scaling requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "2.3"]
        if len(matches) != 1:
            raise ValueError("Gao PID scaling requires canonical classic 2.3")
        path, result_sha, pdf = gao_pid_scaling_evidence
        key = "classic:2.3"
        local_panels[key] = local_panels.get(key, "") + render_local_gao_pid_scaling_fig22(
            load_gao_pid_scaling_fig22_projection(path, result_sha, pdf, matches[0])
        )

    if tnn_protocol_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_tnn_source_protocol_evidence import (
            DOI,
            load_tnn_source_protocol_projection,
            render_local_tnn_source_protocol,
        )
        if portfolio is None:
            raise ValueError("TNN protocol requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("TNN protocol requires canonical fixed24 paper")
        path, result_sha, torch, tf, csv = tnn_protocol_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_tnn_source_protocol(
            load_tnn_source_protocol_projection(
                path, result_sha, torch, tf, csv, matches[0], manifest_matches[0]
            )
        )

    if tnn_holdout_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_tnn_article_fold_holdout_evidence import (
            DOI,
            load_tnn_article_fold_holdout_projection,
            render_local_tnn_article_fold_holdout,
        )
        if portfolio is None:
            raise ValueError("TNN holdout requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("TNN holdout requires canonical fixed24 paper")
        path, result_sha, csv, protocol, prior = tnn_holdout_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_tnn_article_fold_holdout(
            load_tnn_article_fold_holdout_projection(
                path, result_sha, csv, protocol, prior, matches[0], manifest_matches[0]
            )
        )

    if wen_display_evidence is not None:
        from tools.workbench.paper_wen_experimental_display_evidence import (
            DOI,
            load_wen_experimental_display_projection,
            render_local_wen_experimental_display,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wen display requires canonical source paper")
        path, result_sha, pdf = wen_display_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wen_experimental_display(
            load_wen_experimental_display_projection(path, result_sha, pdf, matches[0])
        )

    if wu_hrpwm_display_evidence is not None:
        from tools.workbench.paper_wu_hrpwm_source_display_evidence import (
            CORE,
            DOI,
            load_wu_hrpwm_source_display_projection,
            render_local_wu_hrpwm_source_display,
        )
        matches = [row for row in entries if row["doi"] == DOI
                   and row["intake_cohort"] == "frontier_dec30"]
        if len(matches) != 1:
            raise ValueError("Wu HRPWM display requires canonical source paper")
        entry = matches[0]["entrypoint"]
        if (entry is None or entry["path"] != "benchmarks/frontier_wu_hrpwm.py"
                or entry["sha256"] != CORE["benchmarks/frontier_wu_hrpwm.py"]):
            raise ValueError("Wu HRPWM canonical native entrypoint differs")
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wu_hrpwm_source_display(
            load_wu_hrpwm_source_display_projection(wu_hrpwm_display_evidence)
        )

    if gier_transfer_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_gier_quadrant_transfer_evidence import (
            DOI,
            load_gier_quadrant_transfer_projection,
            render_local_gier_quadrant_transfer,
        )
        if portfolio is None:
            raise ValueError("Gier transfer requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        catalog_matches = [row for row in entries if row["doi"] == DOI]
        manifest_matches = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(catalog_matches) != 1 or len(manifest_matches) != 1:
            raise ValueError("Gier transfer requires canonical fixed24 paper")
        path, result_sha, pdf, measurement, fem = gier_transfer_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_gier_quadrant_transfer(
            load_gier_quadrant_transfer_projection(
                path, result_sha, pdf, measurement, fem, matches[0], manifest_matches[0]
            )
        )

    if gier_s6_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from tools.workbench.paper_gier_s6_evidence import (
            DOI,
            load_gier_s6_projection,
            render_local_gier_s6,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        canonical = canonical_catalog(doi=DOI)["entries"]
        if len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Gier S6 requires canonical source paper")
        path, result_sha, pdf, companion = gier_s6_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_gier_s6(
            load_gier_s6_projection(path, result_sha, pdf, companion, canonical[0])
        )

    if gier_s8_s9_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_gier_s8_s9_evidence import (
            DOI,
            load_gier_s8_s9_projection,
            render_local_gier_s8_s9,
        )
        if portfolio is None:
            raise ValueError("Gier S8/S9 requires historical inventory")
        option = gier_s8_s9_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 4
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Gier S8/S9 requires result, SHA256, PDF and companion ZIP")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        current = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(current) != 1 or len(raw) != 1:
            raise ValueError("Gier S8/S9 requires canonical fixed24 paper")
        path, result_sha, pdf, companion = option
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_gier_s8_s9(
            load_gier_s8_s9_projection(path, result_sha, pdf, companion, matches[0], raw[0])
        )

    if gier_s7_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_gier_s7_evidence import (
            DOI,
            load_gier_s7_projection,
            render_local_gier_s7,
        )
        if portfolio is None:
            raise ValueError("Gier S7 requires historical inventory")
        option = gier_s7_evidence
        if (not isinstance(option, (tuple,list)) or len(option) != 3
                or any(not isinstance(v,(str,Path)) or not str(v).strip() for v in option)):
            raise ValueError("Gier S7 requires aggregate, SHA256 and companion ZIP")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        current = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(current) != 1 or len(raw) != 1:
            raise ValueError("Gier S7 requires canonical fixed24 paper")
        path, result_sha, companion = option
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_gier_s7(
            load_gier_s7_projection(path, result_sha, companion, matches[0], raw[0])
        )
        # Fixed24 typed local source/static/diagnostic panel. Do not alter the
        # frontier-only index or the historical four-gate outcomes.

    if zhu_observed_ports_evidence is not None:
        from tools.workbench.paper_zhu_observed_ports_evidence import (
            DOI,
            load_zhu_observed_ports_projection,
            render_local_zhu_observed_ports,
        )
        if portfolio is None:
            raise ValueError("Zhu review structural evidence requires historical inventory")
        option = zhu_observed_ports_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Zhu review requires aggregate and SHA256")
        fixed_rows, _, _, _, _ = portfolio
        matches = [r for r in fixed_rows if r["doi"] == DOI and r["scope"] == "review_only"]
        # The review-only DOI has no canonical executable manifest row.
        if len(matches) != 1 or any(r["doi"] == DOI for r in entries):
            raise ValueError("Zhu requires canonical fixed24 review-only paper")
        path, result_sha = option
        local_panels[DOI] = local_panels.get(DOI,"") + render_local_zhu_observed_ports(
            load_zhu_observed_ports_projection(path,result_sha,matches[0])
        )
        # Fixed24 review-only source/math/diagnostic evidence, no frontier or gate promotion.

    if wen_fcs_staged_evidence is not None:
        from tools.workbench.paper_wen_fcs_staged_evidence import (
            DOI,
            load_wen_fcs_staged_projection,
            render_local_wen_fcs_staged,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Wen staged FCS requires canonical source paper")
        path, result_sha, pdf = wen_fcs_staged_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wen_fcs_staged(
            load_wen_fcs_staged_projection(path, result_sha, pdf, matches[0])
        )

    if frikha_dq_evidence is not None:
        from tools.workbench.paper_frikha_dq_sampled_evidence import (
            DOI,
            load_frikha_dq_sampled_projection,
            render_local_frikha_dq_sampled,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Frikha sampled dq requires canonical source paper")
        path, result_sha, pdf = frikha_dq_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_frikha_dq_sampled(
            load_frikha_dq_sampled_projection(path, result_sha, pdf, matches[0])
        )

    if frikha_modal_ports_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_frikha_modal_ports_evidence import (
            CODE_SHA,
            DOI,
            SOURCE_SHA,
            load_frikha_modal_ports_projection,
            render_local_frikha_modal_ports,
        )
        option = frikha_modal_ports_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Frikha modal ports require aggregate and SHA256")
        matches = [r for r in entries if r["doi"] == DOI and r["intake_cohort"] == "frontier_dec30"]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Frikha modal ports require canonical frontier paper")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha = option
        projection = load_frikha_modal_ports_projection(path, result_sha, row, raw[0])
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_frikha_modal_ports(
            projection
        )
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "algorithm", "索引Eq3–5、表8名义R及假设印刷舍入，横向端口条件L反演。"
                    "P/2与反射y坐标为候选，不是作者变换或实测Lxy。",
                    (("数值说明", SOURCE_SHA), ("代码", CODE_SHA), ("结果", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "50µs指数延时条件PM外界不覆盖印刷值；两正定相域扩展共享dq，"
                    "横向单位电压灵敏度不同；组内线电压秩4。非原始PDF、原始测量、"
                    "原生六相闭环或硬件，无作者错误推断。",
                ),
            ))

    if kang_svs_dynamic_evidence is not None:
        from tools.workbench.paper_kang_svs_dynamic_evidence import (
            DOI,
            load_kang_svs_dynamic_projection,
            render_local_kang_svs_dynamic,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Kang SVS dynamic requires canonical source paper")
        path, receipt, source_root, result_sha = kang_svs_dynamic_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_kang_svs_dynamic(
            load_kang_svs_dynamic_projection(path, receipt, source_root, result_sha, matches[0])
        )

    if liu_mdz_moving_evidence is not None:
        from tools.workbench.paper_liu_mdz_moving_epoch_evidence import (
            DOI,
            load_liu_mdz_moving_epoch_projection,
            render_local_liu_mdz_moving_epoch,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Liu moving epoch requires canonical source paper")
        path, result_sha, pdf = liu_mdz_moving_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_liu_mdz_moving_epoch(
            load_liu_mdz_moving_epoch_projection(path, result_sha, pdf, matches[0])
        )

    if wang_foqr_observer_evidence is not None:
        from tools.workbench.paper_wang_foqr_observer_evidence import (
            DOI,
            load_wang_foqr_observer_projection,
            render_local_wang_foqr_observer,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("FOQR observer requires canonical source paper")
        path, result_sha, pdf = wang_foqr_observer_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_wang_foqr_observer(
            load_wang_foqr_observer_projection(path, result_sha, pdf, matches[0])
        )

    if zhu_harmonic_channel_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_zhu_harmonic_channel_evidence import (
            CODE_SHA,
            DOI,
            load_zhu_harmonic_channel_projection,
            render_local_zhu_harmonic_channel,
        )

        option = zhu_harmonic_channel_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 2
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Zhu harmonic channel requires reviewed aggregate and SHA256")
        matches = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Zhu harmonic channel requires canonical frontier paper")
        normalized = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha = option
        projection = load_zhu_harmonic_channel_projection(path, result_sha, raw[0], normalized)
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zhu_harmonic_channel(
            projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "algorithm", "12组冻结复数四状态谐波通道的独立标量消元；"
                    "9次单原生保持/36 RK4子步仅验证初始电流与已发电压端口。"
                    "非ADALINE在线适应或完整物理闭环。",
                    (("运行器", CODE_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "字面X含常数1，相关矩阵最大特征值≥1；"
                    "源归一化口径未确，歧义不证明失稳。低速增益实部仍正；"
                    "原文峰峰值、六次幅值与旧条件向量RMS不同，"
                    "未证明既有低速恶化机制、原始数据或硬件。",
                ),
            ))

    if khorshidi_clock_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_khorshidi_clock_evidence import (
            AAM_SHA,
            CODE_SHA,
            DOI,
            load_khorshidi_clock_projection,
            render_local_khorshidi_clock,
        )

        option = khorshidi_clock_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Khorshidi clock requires reviewed aggregate, SHA256 and source root")
        matches = [r for r in entries if r["doi"] == DOI]
        raw = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("Khorshidi clock requires canonical frontier paper")
        normalized = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha, root = option
        projection = load_khorshidi_clock_projection(path, result_sha, root, raw[0], normalized)
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_khorshidi_clock(projection)
        if frontier_evidence_index:
            checked_scopes.setdefault(DOI, []).extend((
                _FrontierObservation(
                    "source", "本次核验精确作者arXiv v2 AAM及固定提交9个作者文件；"
                    "非IEEE VOR、不含真实时间戳或作者轨迹分段归属。原始记录私有。",
                    (("作者稿", AAM_SHA), ("结果摘要", result_sha)),
                ),
                _FrontierObservation(
                    "diagnostic", "同一记录分离校准/留出、3300×12关节每块，"
                    "18个校准均选+1行；留出12个中心/梯形比较全变差、6个左端改善。"
                    "附加7.5/10Hz只是离线假设，非设备时钟或作者预处理；"
                    "接触标志不能证明连续性。未重跑旧接触投影或动态模型。",
                    (("运行器", CODE_SHA), ("结果摘要", result_sha)),
                ),
            ))

    if li_acsmdo_load_evidence is not None:
        from tools.workbench.paper_li_acsmdo_load_evidence import (
            DOI,
            load_li_acsmdo_load_projection,
            render_local_li_acsmdo_load,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Li ACSMDO source load requires canonical source paper")
        path, receipt, pdf, result_sha = li_acsmdo_load_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_li_acsmdo_load(
            load_li_acsmdo_load_projection(path, receipt, pdf, result_sha, matches[0])
        )

    if li_acsmdo_mismatch_evidence is not None:
        from tools.workbench.paper_li_acsmdo_mismatch_completion_evidence import (
            DOI,
            load_li_acsmdo_mismatch_projection,
            render_local_li_acsmdo_mismatch,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Li ACSMDO mismatch requires canonical source paper")
        path, result_sha, pdf, prior = li_acsmdo_mismatch_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_li_acsmdo_mismatch(
            load_li_acsmdo_mismatch_projection(path, result_sha, pdf, prior, matches[0])
        )

    if mtpa_motor2_evidence is not None:
        from tools.workbench.paper_mtpa_motor2_evidence import (
            DOI,
            load_mtpa_motor2_projection,
            render_local_mtpa_motor2,
        )
        if portfolio is None:
            raise ValueError("MTPA Motor2 evidence requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        if len(matches) != 1 or len([row for row in entries if row["doi"] == DOI]) != 1:
            raise ValueError("MTPA Motor2 evidence requires canonical fixed24 paper")
        path, result_sha, pdf = mtpa_motor2_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_mtpa_motor2(
            load_mtpa_motor2_projection(path, result_sha, pdf, matches[0])
        )

    if mtpa_motor2_fig16_rotation_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from tools.workbench.paper_mtpa_motor2_fig16_rotation_evidence import (
            DOI,
            load_mtpa_motor2_fig16_rotation_projection,
            render_local_mtpa_motor2_fig16_rotation,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        canonical = canonical_catalog(doi=DOI)["entries"]
        if len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Motor2 Fig16 requires canonical fixed24 paper")
        path, result_sha, pdf, prior = mtpa_motor2_fig16_rotation_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_mtpa_motor2_fig16_rotation(
            load_mtpa_motor2_fig16_rotation_projection(path, result_sha, pdf, prior, canonical[0])
        )

    if mtpa_motor1_law_evidence is not None:
        from oeal.paper_experiments import catalog as canonical_catalog
        from tools.workbench.paper_mtpa_motor1_law_evidence import (
            DOI,
            load_mtpa_motor1_law_projection,
            render_local_mtpa_motor1_law,
        )
        matches = [row for row in entries if row["doi"] == DOI]
        canonical = canonical_catalog(doi=DOI)["entries"]
        if len(matches) != 1 or len(canonical) != 1:
            raise ValueError("MTPA Motor1 source law requires canonical fixed24 paper")
        path, result_sha, pdf = mtpa_motor1_law_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_mtpa_motor1_law(
            load_mtpa_motor1_law_projection(path, result_sha, pdf, canonical[0])
        )

    if mtpa_differential_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_mtpa_differential_evidence import (
            DOI,
            load_mtpa_differential_projection,
            render_local_mtpa_differential,
        )

        option = mtpa_differential_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("MTPA differential requires reviewed aggregate, SHA256 and PDF")
        matches = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(matches) != 1 or len(raw) != 1:
            raise ValueError("MTPA differential requires canonical fixed24 paper")
        normalized = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha, pdf = option
        projection = load_mtpa_differential_projection(path, result_sha, pdf, raw[0], normalized)
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_mtpa_differential(projection)

    if zmood_fig12_evidence is not None:
        from tools.workbench.paper_zmood_fig12_detune_evidence import (
            DOI,
            load_zmood_fig12_detune_projection,
            render_local_zmood_fig12_detune,
        )
        if portfolio is None:
            raise ValueError("Zmood evidence requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "4.2"]
        if len(matches) != 1 or len([row for row in entries if row["doi"] == DOI.lower()]) != 1:
            raise ValueError("Zmood Fig12 evidence requires canonical classic 4.2")
        path, result_sha, pdf = zmood_fig12_evidence
        key = DOI.lower()
        local_panels[key] = local_panels.get(key, "") + render_local_zmood_fig12_detune(
            load_zmood_fig12_detune_projection(path, result_sha, pdf, matches[0])
        )

    if zmood_historic_audits_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_zmood_historic_audits_evidence import (
            DOI,
            load_zmood_historic_audits_projection,
            render_local_zmood_historic_audits,
        )
        option = zmood_historic_audits_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Zmood historic audit requires two exact archives and source PDF")
        if portfolio is None:
            raise ValueError("Zmood historic audit requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        historical = [row for row in classic_rows if row["id"] == "4.2"]
        matches = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in load_manifest()["entries"] if row["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(raw) != 1:
            raise ValueError("Zmood historic audit requires canonical classic 4.2")
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        bode, rl, pdf = option
        projection = load_zmood_historic_audits_projection(
            bode, rl, pdf, row, raw[0], historical[0]
        )
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zmood_historic_audits(
            projection
        )

    if xiang_vector_evidence is not None:
        from tools.workbench.paper_xiang_vector_source_evidence import (
            load_xiang_vector_source_projection,
            render_local_xiang_vector_source,
        )
        if portfolio is None:
            raise ValueError("Xiang evidence requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        doi = "10.3390/electronics15122722"
        matches = [row for row in fixed_rows if row["doi"] == doi]
        if len(matches) != 1 or len([row for row in entries if row["doi"] == doi]) != 1:
            raise ValueError("Xiang vector evidence requires canonical fixed24 paper")
        local_panels[doi] = local_panels.get(doi, "") + render_local_xiang_vector_source(
            load_xiang_vector_source_projection(xiang_vector_evidence)
        )

    if xiang_mean_pair_evidence is not None:
        from oeal.paper_experiments import load_manifest
        from tools.workbench.paper_xiang_mean_pair_evidence import (
            DOI,
            load_xiang_mean_pair_projection,
            render_local_xiang_mean_pair,
        )
        option = xiang_mean_pair_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Xiang mean pair requires reviewed aggregate, SHA256 and exact PDF")
        if portfolio is None:
            raise ValueError("Xiang mean pair requires historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        historical = [r for r in fixed_rows if r["doi"] == DOI]
        matches = [r for r in entries if r["doi"] == DOI]
        canonical = [r for r in load_manifest()["entries"] if r["doi"] == DOI]
        if len(historical) != 1 or len(matches) != 1 or len(canonical) != 1:
            raise ValueError("Xiang mean pair requires canonical fixed24 paper")
        path, result_sha, pdf = option
        row = dict(matches[0], queue_match="not_requested", queue_metadata=None)
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_xiang_mean_pair(
            load_xiang_mean_pair_projection(path, result_sha, pdf, historical[0], canonical[0], row)
        )

    if briz_confirmation is not None:
        from tools.workbench.paper_briz_confirmation_evidence import (
            load_briz_confirmation_projection,
            render_local_briz_confirmation,
        )
        if portfolio is None:
            raise ValueError("Briz confirmation requires the historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "5.1"]
        if len(matches) != 1:
            raise ValueError("Briz confirmation requires canonical classic5.1")
        root, ledger_sha = briz_confirmation
        local_panels["classic:5.1"] = local_panels.get("classic:5.1", "") + (
            render_local_briz_confirmation(
                load_briz_confirmation_projection(root, ledger_sha, matches[0])
            )
        )
    if han_confirmation is not None:
        from tools.workbench.paper_han_eso_confirmation_evidence import (
            load_han_eso_confirmation_projection,
            render_local_han_eso_confirmation,
        )
        if portfolio is None:
            raise ValueError("Han confirmation requires the historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "2.4"]
        if len(matches) != 1:
            raise ValueError("Han confirmation requires canonical classic2.4")
        root, ledger_sha = han_confirmation
        doi = "10.1109/tie.2008.2011621"
        local_panels[doi] = local_panels.get(doi, "") + (
            render_local_han_eso_confirmation(
                load_han_eso_confirmation_projection(root, ledger_sha, matches[0])
            )
        )
    if zwerger_confirmation is not None:
        from tools.workbench.paper_zwerger_confirmation_evidence import (
            DOI,
            load_zwerger_confirmation_projection,
            render_local_zwerger_confirmation,
        )

        if portfolio is None:
            raise ValueError("Zwerger evidence requires the full historical inventory")
        fixed_rows, _, _, _, _ = portfolio
        matches = [row for row in fixed_rows if row["doi"] == DOI]
        if len(matches) != 1:
            raise ValueError("Zwerger evidence requires canonical fixed24 Group D paper")
        root, ledger_sha = zwerger_confirmation
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_zwerger_confirmation(
            load_zwerger_confirmation_projection(root, ledger_sha, matches[0])
        )
        if zwerger_port_links is not None:
            from tools.workbench.paper_zwerger_port_links import (
                load_zwerger_port_links,
                render_zwerger_port_links,
            )

            pdf, case = zwerger_port_links
            local_panels[DOI] += render_zwerger_port_links(
                load_zwerger_port_links(root, ledger_sha, pdf, case, matches[0])
            )
    if armstrong_delay_evidence is not None:
        from tools.workbench.paper_armstrong_delay_evidence import (
            DOI,
            load_armstrong_delay_projection,
            render_local_armstrong_delay,
        )

        if not (isinstance(armstrong_delay_evidence, (tuple, list))
                and len(armstrong_delay_evidence) == 2
                and all(isinstance(v, (str, Path)) and str(v).strip()
                        for v in armstrong_delay_evidence)):
            raise ValueError("Armstrong delay requires exact reviewed aggregate and SHA256")
        if portfolio is None:
            raise ValueError("Armstrong delay requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        historical = [row for row in classic_rows if row["id"] == "6.3"]
        if len(historical) != 1 or any(row["doi"].lower() == DOI for row in entries):
            raise ValueError("Armstrong delay requires canonical historical-only classic 6.3")
        path, result_sha = armstrong_delay_evidence
        key = "classic:6.3"
        local_panels[key] = local_panels.get(key, "") + render_local_armstrong_delay(
            load_armstrong_delay_projection(path, result_sha, historical[0])
        )

    if leggate_common_evidence is not None:
        from oeal.paper_experiments import load_manifest as canonical_manifest
        from tools.workbench.paper_leggate_common_evidence import (
            DOI,
            load_leggate_common_projection,
            render_local_leggate_common,
        )

        if not (isinstance(leggate_common_evidence, (tuple, list))
                and len(leggate_common_evidence) == 2
                and all(isinstance(v, (str, Path)) and str(v).strip()
                        for v in leggate_common_evidence)):
            raise ValueError("Leggate common support requires exact aggregate and SHA256")
        if portfolio is None:
            raise ValueError("Leggate common support requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        historical = [row for row in classic_rows if row["id"] == "1.3"]
        current = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in canonical_manifest()["entries"] if row["doi"] == DOI]
        if not all(len(rows) == 1 for rows in (historical, current, raw)):
            raise ValueError("Leggate common support requires canonical classic 1.3")
        # _match_manifest already authenticated every non-queue field of current.
        normalized = dict(current[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha = leggate_common_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_leggate_common(
            load_leggate_common_projection(path, result_sha, historical[0], raw[0], normalized)
        )

    if albu_coordinate_evidence is not None:
        from oeal.paper_experiments import load_manifest as canonical_manifest
        from tools.workbench.paper_albu_coordinate_evidence import (
            DOI,
            load_albu_coordinate_projection,
            render_local_albu_coordinate,
        )

        if not (isinstance(albu_coordinate_evidence, (tuple, list))
                and len(albu_coordinate_evidence) == 2
                and all(isinstance(v, (str, Path)) and str(v).strip()
                        for v in albu_coordinate_evidence)):
            raise ValueError("Albu coordinate requires exact aggregate and SHA256")
        if portfolio is None:
            raise ValueError("Albu coordinate requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        historical = [row for row in classic_rows if row["id"] == "8.6"]
        current = [row for row in entries if row["doi"] == DOI]
        raw = [row for row in canonical_manifest()["entries"] if row["doi"] == DOI]
        if not all(len(rows) == 1 for rows in (historical, current, raw)):
            raise ValueError("Albu coordinate requires canonical classic 8.6")
        # _match_manifest already authenticated every non-queue field of current.
        normalized = dict(current[0], queue_match="not_requested", queue_metadata=None)
        path, result_sha = albu_coordinate_evidence
        local_panels[DOI] = local_panels.get(DOI, "") + render_local_albu_coordinate(
            load_albu_coordinate_projection(path, result_sha, historical[0], raw[0], normalized)
        )

    if singer_shaping_evidence is not None:
        from tools.workbench.paper_singer_input_shaping_evidence import (
            load_singer_input_shaping_projection,
            render_local_singer_input_shaping,
        )

        if portfolio is None:
            raise ValueError("Singer evidence requires historical classic inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "7.5"]
        supplements = [row for row in entries if row["doi"] == "10.1115/1.2894142"]
        if len(matches) != 1 or len(supplements) != 1:
            raise ValueError("Singer evidence requires canonical classic7.5 and supplement")
        path, result_sha = singer_shaping_evidence
        local_panels["10.1115/1.2894142"] = render_local_singer_input_shaping(
            load_singer_input_shaping_projection(path, result_sha, matches[0])
        )

    if briz_sensitivity_evidence is not None:
        from tools.workbench.paper_briz_l_sensitivity_evidence import (
            load_briz_l_sensitivity_projection,
            render_local_briz_l_sensitivity,
        )

        if portfolio is None:
            raise ValueError("Briz evidence requires the full historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "5.1"]
        if len(matches) != 1:
            raise ValueError("Briz evidence requires canonical historical classic 5.1")
        path, result_sha, pdf = briz_sensitivity_evidence
        local_panels["classic:5.1"] = local_panels.get("classic:5.1", "") + (
            render_local_briz_l_sensitivity(
                load_briz_l_sensitivity_projection(path, result_sha, pdf, matches[0])
            )
        )
    if briz_fig21_evidence is not None:
        from tools.workbench.paper_briz_induction_fig21_evidence import (
            load_briz_induction_fig21_projection,
            render_local_briz_induction_fig21,
        )
        if portfolio is None:
            raise ValueError("Briz Fig21 evidence requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "5.1"]
        if len(matches) != 1:
            raise ValueError("Briz Fig21 evidence requires canonical classic 5.1")
        path, result_sha, pdf = briz_fig21_evidence
        key = "classic:5.1"
        local_panels[key] = local_panels.get(key, "") + render_local_briz_induction_fig21(
            load_briz_induction_fig21_projection(path, result_sha, pdf, matches[0])
        )

    if briz_fig20_evidence is not None:
        from tools.workbench.paper_briz_induction_fig20_evidence import (
            load_briz_induction_fig20_projection,
            render_local_briz_induction_fig20,
        )
        if portfolio is None:
            raise ValueError("Briz Fig20 requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "5.1"]
        if len(matches) != 1:
            raise ValueError("Briz Fig20 requires canonical classic 5.1")
        path, result_sha, pdf = briz_fig20_evidence
        key = "classic:5.1"
        local_panels[key] = local_panels.get(key, "") + render_local_briz_induction_fig20(
            load_briz_induction_fig20_projection(path, result_sha, pdf, matches[0])
        )

    if briz_fig17_flux_epoch_evidence is not None:
        from tools.workbench.paper_briz_fig17_flux_epoch_evidence import (
            load_briz_fig17_flux_epoch_projection,
            render_local_briz_fig17_flux_epoch,
        )
        opt = briz_fig17_flux_epoch_evidence
        if (portfolio is None or not isinstance(opt, (tuple, list)) or len(opt) != 3
                or any(not isinstance(x, (str, Path)) or not str(x).strip() for x in opt)):
            raise ValueError("Briz Fig17 epoch requires result, SHA, prior archive and history")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "5.1"]
        if len(matches) != 1:
            raise ValueError("Briz Fig17 requires canonical classic 5.1")
        key = "classic:5.1"
        projection = load_briz_fig17_flux_epoch_projection(*opt, matches[0])
        local_panels[key] = (
            local_panels.get(key, "") + render_local_briz_fig17_flux_epoch(projection)
        )

    if haddadin_fig6_momentum_evidence is not None:
        from tools.workbench.paper_haddadin_fig6_momentum_evidence import (
            load_haddadin_fig6_momentum_projection,
            render_local_haddadin_fig6_momentum,
        )
        if portfolio is None:
            raise ValueError("Haddadin Fig6 requires historical inventory")
        option = haddadin_fig6_momentum_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Haddadin Fig6 requires result, SHA256 and archive")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "8.1"]
        if len(matches) != 1:
            raise ValueError("Haddadin Fig6 requires canonical classic 8.1")
        path, result_sha, archive = option
        key = "classic:8.1"
        local_panels[key] = local_panels.get(key, "") + render_local_haddadin_fig6_momentum(
            load_haddadin_fig6_momentum_projection(path, result_sha, archive, matches[0])
        )

    if haddadin_perturbation_evidence is not None:
        from tools.workbench.paper_haddadin_perturbation_evidence import (
            load_haddadin_perturbation_projection,
            render_local_haddadin_perturbation,
        )
        if portfolio is None:
            raise ValueError("Haddadin Fig7–8 requires historical inventory")
        option = haddadin_perturbation_evidence
        if (not isinstance(option, (tuple, list)) or len(option) != 3
                or any(not isinstance(v, (str, Path)) or not str(v).strip() for v in option)):
            raise ValueError("Haddadin Fig7–8 requires result, SHA256 and archive")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "8.1"]
        if len(matches) != 1:
            raise ValueError("Haddadin Fig7–8 requires canonical classic 8.1")
        key = "classic:8.1"
        projection = load_haddadin_perturbation_projection(*option, matches[0])
        local_panels[key] = (
            local_panels.get(key, "") + render_local_haddadin_perturbation(projection)
        )

    if deluca_passivity_evidence is not None:
        from tools.workbench.paper_deluca_passivity_evidence import (
            load_deluca_passivity_projection,
            render_local_deluca_passivity,
        )

        if portfolio is None:
            raise ValueError("De Luca evidence requires the full historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "8.5"]
        if len(matches) != 1:
            raise ValueError("De Luca evidence requires canonical historical classic 8.5")
        path, result_sha, pdf = deluca_passivity_evidence
        local_panels["classic:8.5"] = render_local_deluca_passivity(
            load_deluca_passivity_projection(path, result_sha, pdf, matches[0])
        )
    if deluca_balloon_evidence is not None:
        from tools.workbench.paper_deluca_balloon_display_evidence import (
            load_deluca_balloon_display_projection,
            render_local_deluca_balloon_display,
        )
        if portfolio is None:
            raise ValueError("De Luca balloon evidence requires historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "8.5"]
        if len(matches) != 1:
            raise ValueError("De Luca balloon evidence requires canonical classic 8.5")
        path, result_sha, pdf = deluca_balloon_evidence
        key = "classic:8.5"
        local_panels[key] = local_panels.get(key, "") + render_local_deluca_balloon_display(
            load_deluca_balloon_display_projection(path, result_sha, pdf, matches[0])
        )

    if katz_thermal_evidence is not None:
        from tools.workbench.paper_katz_measured_thermal_evidence import (
            load_katz_measured_thermal_projection,
            render_local_katz_measured_thermal,
        )

        if portfolio is None:
            raise ValueError("Katz evidence requires the full historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "8.3"]
        if len(matches) != 1:
            raise ValueError("Katz evidence requires canonical historical classic 8.3")
        path, result_sha, author_repo = katz_thermal_evidence
        local_panels["classic:8.3"] = render_local_katz_measured_thermal(
            load_katz_measured_thermal_projection(path, result_sha, matches[0], author_repo)
        )
    if katz_cross_evidence is not None:
        from tools.workbench.paper_katz_cross_block_evidence import (
            load_katz_cross_block_projection,
            render_local_katz_cross_block,
        )

        if portfolio is None:
            raise ValueError("Katz cross-block evidence requires full historical inventory")
        _, classic_rows, _, _, _ = portfolio
        matches = [row for row in classic_rows if row["id"] == "8.3"]
        if len(matches) != 1:
            raise ValueError("Katz cross-block evidence requires canonical classic 8.3")
        path, result_sha, author_repo = katz_cross_evidence
        local_panels["classic:8.3"] = local_panels.get(
            "classic:8.3", ""
        ) + render_local_katz_cross_block(
            load_katz_cross_block_projection(path, result_sha, matches[0], author_repo)
        )
    cohorts = Counter(row["intake_cohort"] for row in entries)
    if portfolio:
        fixed, classic, frontier, supplements, queue_count = portfolio
        display_groups = (
            ("fixed24", "固定论文 · Fixed cohort", len(fixed)),
            ("classic36", "经典论文 · Classic cohort", len(classic)),
            ("frontier_dec30", "前沿论文 · Frontier intake", len(frontier)),
        )
    else:
        display_groups = tuple((key, name, cohorts[key]) for key, name in COHORTS if cohorts[key])
    # Check the actual document ID space before emitting any HTML, including
    # normalized identities and existing section/group navigation anchors.
    anchors = [key for key, _, _ in display_groups]
    if portfolio:
        anchors.extend(_paper_anchor("fixed24", row["doi"]) for row in fixed)
        anchors.extend(_paper_anchor("classic36", row["id"]) for row in classic)
        anchors.extend(_catalog_anchor(row) for row in frontier)
    else:
        anchors.extend(_catalog_anchor(row) for row in entries)
    if len(anchors) != len(set(anchors)):
        raise ValueError("duplicate canonical HTML anchor")
    read_scope = (
        "目录基线不读取历史私有源或凭证；本次另行核对操作者指定实验文件。"
        "不执行命令、不评定任何门槛通过；"
        if local_panels
        else "本页不执行命令、不读取私有源或凭证，不评定任何门槛通过；"
    )
    states = Counter(row["availability"] for row in entries)
    joins = Counter(row["queue_match"] for row in entries)
    sections = [
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'\">",
        "<title>OEAL · 论文复现实验入口</title><style>",
        STYLE,
        "</style></head><body><main>",
        "<header><h1>OEAL · 论文复现实验入口</h1>",
        '<p class="muted">统一来源、模型、实验与证据能力索引 · 离线只读视图</p>',
        '<section class="panel" aria-label="范围和证据">检索记录、可执行入口、'
        "归档条件实验、数学确认、原生仿真、原论文数值复现及独立硬件验证是不同门槛。",
        read_scope
        + (
            "历史四门槛照录现有清单，目录补充不覆盖原始来源或实验状态。"
            if portfolio
            else "原60篇历史清单仍独立保留。"
        ),
        '<div class="metrics">',
    ]
    if portfolio:
        for name, count in (
            ("本页论文总数（不重复计补充）", len(fixed) + len(classic) + len(frontier)),
            ("固定论文", len(fixed)),
            ("经典论文", len(classic)),
            (
                "经典原清单精确 PDF",
                sum(r["source_status"] == "exact_pdf_verified" for r in classic),
            ),
            (
                "经典原清单精确 PDF 待核",
                sum(r["source_status"] == "exact_source_pending" for r in classic),
            ),
            (
                "其中在线正文补充（不冒充 PDF）",
                sum(
                    s["source_status"]
                    in ("indexed_exact_text_transcription", "indexed_exact_text_verified")
                    for k, s in supplements.items()
                    if k[0] == "classic"
                ),
            ),
            ("前沿论文", len(frontier)),
            ("历史清单补充目录入口（不额外计篇）", len(supplements)),
            (
                "检索 DOI（仅元数据，独立计数）",
                queue_count if queue_count is not None else "未核对",
            ),
        ):
            sections.append(f'<div class="metric"><strong>{_h(count)}</strong><br>{_h(name)}</div>')
    for name, count in (
        ("能力目录记录（不额外计篇）" if portfolio else "本页目录条目", len(entries)),
        ("仓库公开入口", states["documented_checkout_entrypoint"]),
        ("需授权本地数据", states["operator_inputs_not_checked"]),
        ("无可调用入口", states["blocked_no_entrypoint"]),
        ("检索匹配（元数据）", joins["matched"]),
    ):
        sections.append(f'<div class="metric"><strong>{count}</strong><br>{_h(name)}</div>')
    sections.extend(
        [
            "</div><dl>",
            _code_item("审核基线", document["reviewed_base"]),
            _code_item("目录清单摘要", document["manifest_sha256"]),
            _code_item("检索队列摘要", document["queue_sha256"] or "未提供"),
            '</dl><p class="muted">队列摘要仅引用目录输入，不在此重验证提供方；'
            "文件名是预期接口，不能视为实际产物。未验证不是失败或未做的断言。</p></section></header>",
            '<nav aria-label="分组导航">',
        ]
    )
    for key, name, count in display_groups:
        sections.append(f'<a href="#{_h(key)}">{_h(name)}（{count}）</a>')
    sections.append("</nav>")
    sections.append(_pipeline_overview(entries, portfolio, local_panels))
    if frontier_evidence_index:
        sections.append(_frontier_evidence_index(entries, checked_scopes))
    for key, name, count in display_groups:
        sections.append(f'<section id="{_h(key)}"><h2>{_h(name)}（{count}）</h2>')
        if portfolio and key != "frontier_dec30":
            historical = fixed if key == "fixed24" else classic
            kind = "fixed24" if key == "fixed24" else "classic"
            for row in historical:
                identity = row["doi"] if key == "fixed24" else row["id"]
                supplement = supplements.get((kind, identity))
                sections.append(_historical_card(
                    row, key, supplement,
                    local_panel=local_panels.get(row["doi"]) if key == "fixed24" else (
                        local_panels.get(supplement["doi"]) if supplement else (
                            local_panels.get("classic:" + identity)
                        )
                    ),
                ))
        else:
            sections.extend(
                _row(row, local_lc_panel=local_panels.get(row["doi"]))
                for row in entries
                if row["intake_cohort"] == key
            )
        sections.append("</section>")
    sections.append("</main></body></html>\n")
    return "".join(sections)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True, help="canonical catalog JSON")
    parser.add_argument("--output", type=Path, required=True, help="new local HTML file")
    parser.add_argument(
        "--include-historical",
        action="store_true",
        help="include canonical fixed24 and classic36 cohorts; no experiment runs",
    )
    parser.add_argument("--lc-evidence", type=Path, help="existing operator-local synthetic LC run")
    parser.add_argument("--lc-ledger-sha256", help="previously trusted LC ledger object digest")
    parser.add_argument("--lc-case", help="one recorded LC benchmark case")
    parser.add_argument("--frontier-evidence-index", action="store_true",
                        help="show scoped evidence loaded in this invocation only")
    parser.add_argument(
        "--scara-evidence", type=Path, help="existing operator-local SCARA static study"
    )
    parser.add_argument(
        "--scara-ledger-sha256", help="previously trusted SCARA ledger object digest"
    )
    parser.add_argument(
        "--scara-case", choices=("printed", "reciprocal"), help="one recorded static convention"
    )
    parser.add_argument("--fcs-evidence", type=Path, help="existing operator-local FCS native run")
    parser.add_argument("--fcs-receipt-sha256", help="previously trusted FCS receipt byte digest")
    parser.add_argument("--fcs-case", help="one recorded mismatch/mode pair (e.g. nominal/ACSMDO)")
    parser.add_argument("--sun-native-archive", type=Path, help="existing sealed Sun archive")
    parser.add_argument("--sun-native-case", help="recorded Sun case e.g. 400-ab_positive")
    parser.add_argument("--zhang-evidence", type=Path, help="existing Zhang native run")
    parser.add_argument("--zhang-receipt-sha256", help="previously trusted Zhang receipt digest")
    parser.add_argument("--zhang-case", help="recorded Zhang protocol case")
    parser.add_argument("--gier-evidence-archive", type=Path, help="existing sealed Gier archive")
    parser.add_argument("--kang-evidence", type=Path, help="existing Kang static reference run")
    parser.add_argument("--kang-receipt-sha256", help="previously trusted Kang receipt digest")
    parser.add_argument("--kang-case", help="recorded static model-speed pair, e.g. B-750")
    parser.add_argument("--liu-result", type=Path, help="existing Liu aggregate result JSON")
    parser.add_argument("--liu-result-sha256", help="previously trusted Liu result byte digest")
    parser.add_argument("--liu-case", help="recorded static reference ID, e.g. 0.66")
    parser.add_argument("--local-yepes-voltage", nargs=4,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT", "PRIOR_JSON"))
    parser.add_argument("--yepes-result", type=Path, help="existing Yepes aggregate JSON")
    parser.add_argument("--yepes-result-sha256", help="previously trusted Yepes result digest")
    parser.add_argument("--yepes-source-root", type=Path, help="exact pinned author source files")
    parser.add_argument(
        "--local-yepes-continuous", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT")
    )
    parser.add_argument("--zezula-result", type=Path, help="existing Zezula aggregate JSON")
    parser.add_argument("--zezula-result-sha256", help="previously trusted Zezula result digest")
    parser.add_argument("--zezula-source-root", type=Path, help="exact pinned author source files")
    parser.add_argument("--liu-cta-evidence", type=Path, help="existing four-branch Liu CTA run")
    parser.add_argument("--liu-cta-receipt-sha256", help="trusted Liu CTA receipt digest")
    parser.add_argument("--local-liu-cta-test234", nargs=4,
                        metavar=("JSON", "RECEIPT", "PDF", "SHA256"))
    parser.add_argument("--local-liu-cta-test4", nargs=7,
                        metavar=("CTA", "CTA_SHA", "STANDARD", "STANDARD_SHA",
                                 "MODIFIED", "MODIFIED_SHA", "PDF"))
    parser.add_argument("--local-liu-cta-test2", nargs=9,
                        metavar=("CTA", "CTA_SHA", "STANDARD", "STANDARD_SHA",
                                 "MODIFIED", "MODIFIED_SHA", "PDF", "DISPLAY", "RECEIPT"))
    parser.add_argument("--local-liu-test3-archived", nargs=5,
                        metavar=("JSON", "SHA256", "TRACK", "SOURCE", "DISPLAY"))
    parser.add_argument("--local-liu-test2-pwm-epoch", nargs=3, metavar=("JSON","SHA256","PDF"))
    parser.add_argument("--local-wang-vfs-ripple", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-wang-vfs-fig13", nargs=5,
                        metavar=("JSON", "RECEIPT", "PDF", "PAGES_ROOT", "SHA256"))
    parser.add_argument("--local-lan-source-bode", nargs=4,
                        metavar=("JSON", "RECEIPT", "PDF", "SHA256"))
    parser.add_argument("--wu-result", type=Path, help="existing Wu HRPWM aggregate JSON")
    parser.add_argument("--wu-result-sha256", help="trusted Wu HRPWM result digest")
    parser.add_argument("--wu-source-pdf", type=Path, help="exact pinned Wu publisher PDF")
    parser.add_argument("--jakobeit-result", type=Path, help="existing Jakobeit aggregate JSON")
    parser.add_argument("--jakobeit-result-sha256", help="trusted Jakobeit aggregate digest")
    parser.add_argument("--jakobeit-source-root", type=Path, help="exact pinned author inputs")
    parser.add_argument("--local-jakobeit-stratified", nargs=3,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--lugre-result", type=Path, help="existing LuGre velocity aggregate")
    parser.add_argument("--lugre-result-sha256", help="trusted LuGre aggregate digest")
    parser.add_argument("--lugre-source-pdf", type=Path, help="exact authorized LuGre PDF")
    parser.add_argument("--wrobel-evidence", type=Path, help="existing Wrobel conditional replay")
    parser.add_argument("--wrobel-receipt-sha256", help="trusted Wrobel receipt digest")
    parser.add_argument("--mare-result", type=Path, help="existing Mare analytic aggregate")
    parser.add_argument("--mare-result-sha256", help="trusted Mare result digest")
    parser.add_argument("--mare-source-pdf", type=Path, help="exact pinned Mare source PDF")
    parser.add_argument("--wensing-result", type=Path, help="existing Wensing aggregate")
    parser.add_argument("--wensing-result-sha256", help="trusted Wensing result digest")
    parser.add_argument("--wensing-source-pdf", type=Path, help="exact authorized Wensing source")
    parser.add_argument("--mtpa-evidence", type=Path, help="existing MTPA standstill run")
    parser.add_argument("--mtpa-receipt-sha256", help="trusted MTPA receipt digest")
    parser.add_argument("--long-result", type=Path, help="existing Long loss aggregate JSON")
    parser.add_argument("--long-result-sha256", help="trusted Long result digest")
    parser.add_argument("--long-source-root", type=Path, help="exact pinned Long source inputs")
    parser.add_argument("--local-han-simultaneous", nargs=2, metavar=("JSON","SHA256"))
    parser.add_argument("--han-result", type=Path, help="existing Han full ADRC aggregate")
    parser.add_argument("--han-result-sha256", help="trusted Han result digest")
    parser.add_argument("--han-source-pdf", type=Path, help="exact authorized Han PDF")
    parser.add_argument("--zezula-dtm-result", type=Path, help="existing Zezula DTM aggregate")
    parser.add_argument("--zezula-dtm-result-sha256", help="trusted Zezula DTM digest")
    parser.add_argument(
        "--zezula-dtm-source-root", type=Path, help="exact pinned Zezula DTM inputs"
    )
    parser.add_argument("--wang-rst-evidence", type=Path, help="existing Wang RST conditional run")
    parser.add_argument("--wang-rst-receipt-sha256", help="trusted Wang RST receipt digest")
    parser.add_argument("--local-colgate-unilateral", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-bassani-avc", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-gier-fig16", type=Path, help="operator-local verified Fig16 root")
    parser.add_argument("--local-bauer-validation", nargs=3,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-bauer-input-attribution", nargs=3,
                        metavar=("JSON", "SHA256", "ARCHIVE"))
    parser.add_argument("--local-bauer-direction", nargs=3,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-bauer-held365922", nargs=4,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT", "FROZEN_JSON"))
    parser.add_argument("--local-bam-holdout", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-bam-erob", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-bam-reversal", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-gao-paired", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-hinkkanen-design4", nargs=2, metavar=("ROOT", "SHA256"))
    parser.add_argument("--local-hinkkanen-design2", nargs=2, metavar=("ROOT", "SHA256"))
    parser.add_argument("--local-hinkkanen-port-links", nargs=2, metavar=("DESIGN", "CASE"))
    parser.add_argument("--local-hinkkanen-frequency", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-mai-mixed-holonomy", nargs=3,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-mai-current-angle", nargs=3,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-tulupov-table7-firmware", nargs=3,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-tulupov-span", nargs=4,
                        metavar=("JSON", "SHA256", "ROOT", "PRIOR"))
    parser.add_argument("--local-tulupov-cross-machine", nargs=3,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-zhang-confirmation", nargs=2, metavar=("ROOT", "SHA256"))
    parser.add_argument("--local-lc-confirmation", nargs=2, metavar=("ROOT", "SHA256"))
    parser.add_argument("--local-lc-port-links", action="store_true")
    parser.add_argument("--local-zezula-confirmation", nargs=2, metavar=("ROOT", "SHA256"))
    parser.add_argument("--local-he-confirmation", nargs=2, metavar=("ROOT", "SHA256"))
    parser.add_argument("--local-wang-rst-confirmation", nargs=2, metavar=("ROOT", "SHA256"))
    parser.add_argument("--local-zwerger-confirmation", nargs=2, metavar=("ROOT", "SHA256"))
    parser.add_argument("--local-zwerger-port-links", nargs=2, metavar=("PDF", "CASE"))
    parser.add_argument("--local-lugre-confirmation", nargs=2, metavar=("ROOT", "SHA256"))
    parser.add_argument("--local-briz-confirmation", nargs=2, metavar=("ROOT", "SHA256"))
    parser.add_argument("--local-han-confirmation", nargs=2, metavar=("ROOT", "SHA256"))
    parser.add_argument("--local-katz-thermal", nargs=3, metavar=("JSON", "SHA256", "AUTHOR_REPO"))
    parser.add_argument(
        "--local-katz-cross-block", nargs=3, metavar=("JSON", "SHA256", "AUTHOR_REPO")
    )
    parser.add_argument("--local-tnn-reciprocity", type=Path, help="reviewed summary root")
    parser.add_argument("--local-liu-series", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-deluca-passivity", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument(
        "--local-laksar-holdout", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT")
    )
    parser.add_argument(
        "--local-laksar-fivephase", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT")
    )
    parser.add_argument("--local-wang-joint-source", type=Path, help="reviewed result root")
    parser.add_argument("--local-jansen-pwm", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-lisinski-fig6", nargs=4,
                        metavar=("JSON", "RECEIPT", "SOURCE_ROOT", "SHA256"))
    parser.add_argument("--local-lisinski-mppc", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-lisinski-fig4", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-yuan-ramp", type=Path, help="reviewed result root")
    parser.add_argument("--local-kircanski-current", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-yu-hao-rv", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-yu-hao-calibration-display", nargs=3,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-wohlleben-table2", nargs=3,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-wohlleben-family", nargs=4,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT", "PRIOR"))
    parser.add_argument(
        "--local-wohlleben-fourbar", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT")
    )
    parser.add_argument("--local-hu-fig13", type=Path, help="reviewed result root")
    parser.add_argument("--local-zhu-pole-arc", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-zhu-measured", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-zwerger-hil", type=Path, help="reviewed result root")
    parser.add_argument("--local-wensing-force", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-liu-lptn", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-liu-lptn-holdout", nargs=4,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT", "PRIOR_JSON"))
    parser.add_argument("--local-wolf-iskandar", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-briz-sensitivity", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-oltem-fingerprint", type=Path, help="reviewed result root")
    parser.add_argument("--local-giovannitti", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-giovannitti-clean", nargs=3,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument(
        "--local-giovannitti-noise", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT")
    )
    parser.add_argument("--local-wallscheid-best-fit", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-turlapati", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-ma-arr", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-hebala-period", type=Path, help="reviewed result root")
    parser.add_argument("--local-singer-shaping", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-leggate-common", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-armstrong-delay", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-albu-coordinate", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-lugre-breakaway", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-zhang-hall", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-zhang-hall-dynamic", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-marchal", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-marchal-time", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-bach-delay", type=Path, help="reviewed result root")
    parser.add_argument("--local-hsu-experimental-tables", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-brescia-voltage-bounds", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-openmct-sampled", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-lin-hybrid", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-franzese", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument(
        "--local-bassani-multiband", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-franzese-pose", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-kircanski-stiffness", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-kahsay-difference", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-teler", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-teler-commissioning", nargs=4,
                        metavar=("JSON", "RECEIPT", "SOURCE_ROOT", "SHA256"))
    parser.add_argument("--local-indy7", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-indy7-temperature", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-chen-dclink", type=Path, help="reviewed result root")
    parser.add_argument("--local-chen-display", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-cui-harmonics", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-sarigiannidis-unit", nargs=3, metavar=("JSON", "SHA256", "ROOT"))
    parser.add_argument("--local-bacha-calibration", nargs=3, metavar=("JSON", "SHA256", "ZIP"))
    parser.add_argument("--local-kozovsky-scope", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-lizarraga-firmware", nargs=3, metavar=("JSON", "SHA256", "ROOT"))
    parser.add_argument("--local-lizarraga-validation-labels", nargs=3,
                        metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument("--local-wan-step", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-cui-inverter", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-fang-fig13", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-fang-plateaus", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-jiang-fig7", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-jiang-ab7-archived", nargs=3, metavar=("JSON", "SHA256", "ZIP"))
    parser.add_argument("--local-dong-dynamic", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-fang-frf", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wolfrom", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wolfrom-impedance", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-qu", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-qu-feedforward", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-shi", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-hu-mfpdsc", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-ferkl-lowfreq", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-neuralactuator-command", nargs=3,
                        metavar=("JSON", "SHA256", "ZIP"))
    parser.add_argument("--local-sun-presync", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-sun-hfi-carrier-loop", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-kim-single-shunt", type=Path, help="reviewed result root")
    parser.add_argument("--local-kim-fig21", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-kim-carrier-sequence", nargs=5,
                        metavar=("JSON", "RECEIPT", "PDF", "PAGES_ROOT", "SHA256"))
    parser.add_argument("--local-gu-adaptive-gain", type=Path, help="reviewed result root")
    parser.add_argument("--local-gu-virtual", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wang-fps", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-xiang-dual", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-xiang-step", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument(
        "--local-xiang-decel-coordinate", nargs=3, metavar=("JSON", "SHA256", "PDF")
    )
    parser.add_argument("--local-zhang-idpcc", type=Path, help="reviewed result root")
    parser.add_argument("--local-wang-rst-locus", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wang-fig10-signed", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wang-fig10-dcv", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-lisinski-pvvs", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-ortatepe-srls", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-ortatepe-display", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-alzayed-direct-voltage", type=Path, help="reviewed result root")
    parser.add_argument("--local-ichikawa-ipm", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument(
        "--local-ichikawa-gain-coordinate", nargs=3, metavar=("JSON", "SHA256", "PDF")
    )
    parser.add_argument("--local-ichikawa-fig5", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-sun-active-delay-aam", nargs=4,
                        metavar=("JSON", "RECEIPT", "PDF", "SHA256"))
    parser.add_argument("--local-wang-iasmo-sampled", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-chen-affrls", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-chen-idv", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-chen-table3", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-zhou-variable-flux", type=Path, help="reviewed result root")
    parser.add_argument("--local-zhou-if-load", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-ju-flexible", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-ju-fuzzy", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-lu-composite", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-lu-display", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-liu-angle", type=Path, help="reviewed result root")
    parser.add_argument("--local-yu-lns", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-yu-coherent", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-kovbasa-gan", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-skarolek-gan", type=Path, help="reviewed result root")
    parser.add_argument("--local-skarolek-fig1112", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-zhu-prediction", type=Path, help="reviewed result root")
    parser.add_argument("--local-wu-ddcpll", type=Path, help="reviewed result root")
    parser.add_argument("--local-zhou-czd", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-zhou-czd-fig17", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-letien-fig12", nargs=2, metavar=("ZIP", "SHA256"))
    parser.add_argument("--local-kircanski-friction-fig13", nargs=3,
                        metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-kircanski-contact", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-zhu-slot", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-zhu-slot-opening", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-gao-metric", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-gao-fig3a-temperature", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-kahsay-fitness", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-deluca-balloon", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-colgate-fig3", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-yuan-spectrum", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-sun-metric", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-sun-fft-display", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-sun-vsinc-native", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-sun-frame", nargs=4, metavar=("JSON", "SHA256", "PDF", "PRIOR"))
    parser.add_argument("--local-sun-fig9-speed-impulse", nargs=5,
                        metavar=("JSON", "RECEIPT", "PDF", "PAGES_ROOT", "SHA256"))
    parser.add_argument("--local-briz-fig21", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-oltem-comparator", nargs=5,
                        metavar=("JSON", "SHA256", "PDF", "CSV", "PRIOR"))
    parser.add_argument("--local-lugre-pid-fig8", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument(
        "--local-zezula-fig5-transients", nargs=3, metavar=("JSON", "SHA256", "PDF")
    )
    parser.add_argument(
        "--local-zezula-effective-residual", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT")
    )
    parser.add_argument("--local-zhao-hold-display", type=Path, help="reviewed result root")
    parser.add_argument("--local-zhao-observer-epoch", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-gao-pid-scaling", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-tnn-holdout", nargs=5,
                        metavar=("JSON", "SHA256", "CSV", "PROTOCOL", "PRIOR"))
    parser.add_argument("--local-tnn-protocol", nargs=5,
                        metavar=("JSON", "SHA256", "TORCH", "TF", "CSV"))
    parser.add_argument("--local-gier-s6", nargs=4,
                        metavar=("JSON", "SHA256", "PDF", "COMPANION_ZIP"))
    parser.add_argument(
        "--local-gier-s8-s9", nargs=4, metavar=("JSON", "SHA256", "PDF", "COMPANION_ZIP")
    )
    parser.add_argument("--local-zhu-observed-ports", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-gier-s7", nargs=3, metavar=("JSON","SHA256","COMPANION_ZIP"))
    parser.add_argument("--local-gier-transfer", nargs=5,
                        metavar=("JSON", "SHA256", "PDF", "MEASUREMENT_ZIP", "FEM_ZIP"))
    parser.add_argument("--local-briz-fig20", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-briz-fig17-flux-epoch", nargs=3,
                        metavar=("JSON", "SHA256", "ARCHIVE"))
    parser.add_argument("--local-lisinski-pvvs-step", type=Path, help="reviewed result root")
    parser.add_argument("--local-kang-svs-dynamic", nargs=4,
                        metavar=("JSON", "RECEIPT", "SOURCE_ROOT", "SHA256"))
    parser.add_argument("--local-liu-mdz-moving", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wang-foqr-observer", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-zhu-harmonic-channel", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument(
        "--local-khorshidi-clock", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT")
    )
    parser.add_argument("--local-li-acsmdo-load", nargs=4,
                        metavar=("JSON", "RECEIPT", "PDF", "SHA256"))
    parser.add_argument("--local-li-acsmdo-mismatch", nargs=4,
                        metavar=("JSON", "SHA256", "PDF", "PRIOR_JSON"))
    parser.add_argument("--local-frikha-dq", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-frikha-modal-ports", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-wen-fcs-staged", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wen-display", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wu-hrpwm-display", type=Path, help="reviewed result root")
    parser.add_argument("--local-liu-rank-fig2", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-liu-fig10", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-huo-bode", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-huo-halfslot", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-wensing-fig11", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument(
        "--local-haddadin-fig6-momentum", nargs=3, metavar=("JSON", "SHA256", "ARCHIVE")
    )
    parser.add_argument("--local-haddadin-perturbation", nargs=3, metavar=("JSON", "SHA256", "ZIP"))
    parser.add_argument("--local-wensing-sea-forced", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wensing-fig4", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wensing-imf", nargs=3, metavar=("JSON", "SHA256", "ZIP"))
    parser.add_argument("--local-wensing-geometry", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-hu-budget", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-hu-fig11", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-hu-fig15-vector", nargs=4,
                        metavar=("JSON", "SHA256", "PDF", "ARCHIVE_ROOT"))
    parser.add_argument("--local-zmood-fig12", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-zmood-historic-audits", nargs=3,
                        metavar=("BODE_ZIP", "RL_ZIP", "PDF"))
    parser.add_argument(
        "--local-mtpa-motor2-fig16", nargs=4, metavar=("JSON", "SHA256", "PDF", "PRIOR")
    )
    parser.add_argument("--local-mtpa-motor2", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-mtpa-motor1-law", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-mtpa-differential", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-lugre-fig3", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-boglietti-fig12", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wrobel-metric", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wrobel-observer-noise", nargs=3,
                        metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wrobel-fig7-source-metrics", nargs=4,
                        metavar=("JSON", "SHA256", "PDF", "PRIOR_ROOT"))
    parser.add_argument("--local-he-fig6-compensation", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-he-table4", type=Path, help="reviewed result root")
    parser.add_argument("--local-he-sweep", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-he-common-aperture", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument("--local-jansen-fig13", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-jansen-fig8", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-xiang-vector", type=Path, help="reviewed result root")
    parser.add_argument("--local-xiang-mean-pair", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wang-ssfm", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-wang-ssfm-current", nargs=4,
                        metavar=("JSON", "SHA256", "PDF", "PRIOR"))
    parser.add_argument("--local-zhang-ipf-sampled-gain", nargs=2, metavar=("JSON", "SHA256"))
    parser.add_argument(
        "--local-zhang-ipf-source-lock", nargs=4, metavar=("JSON", "SHA256", "PDF", "CORRECTION")
    )
    parser.add_argument("--local-lo-dpcc-source-lock", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-st-mfcc-adaptation", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-pozo-clock-bound", nargs=3, metavar=("JSON", "SHA256", "PDF"))
    parser.add_argument("--local-choi-display", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT"))
    parser.add_argument(
        "--local-sorrentino-friction", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT")
    )
    parser.add_argument(
        "--local-sorrentino-reversal", nargs=3, metavar=("JSON", "SHA256", "SOURCE_ROOT")
    )
    args = parser.parse_args(argv)
    opt = (args.lc_evidence, args.lc_ledger_sha256, args.lc_case)
    if any(value is not None for value in opt) and not all(value is not None for value in opt):
        parser.error("LC local evidence requires --lc-evidence, --lc-ledger-sha256 and --lc-case")
    scara = (args.scara_evidence, args.scara_ledger_sha256, args.scara_case)
    if any(value is not None for value in scara) and not all(value is not None for value in scara):
        parser.error(
            "SCARA local evidence requires --scara-evidence, --scara-ledger-sha256 and --scara-case"
        )
    fcs = (args.fcs_evidence, args.fcs_receipt_sha256, args.fcs_case)
    if any(value is not None for value in fcs) and not all(value is not None for value in fcs):
        parser.error(
            "FCS local evidence requires --fcs-evidence, --fcs-receipt-sha256 and --fcs-case"
        )
    sun = (args.sun_native_archive, args.sun_native_case)
    if any(value is not None for value in sun) and not all(value is not None for value in sun):
        parser.error("Sun local evidence requires --sun-native-archive and --sun-native-case")
    zhang = (args.zhang_evidence, args.zhang_receipt_sha256, args.zhang_case)
    if any(value is not None for value in zhang) and not all(value is not None for value in zhang):
        parser.error(
            "Zhang evidence requires --zhang-evidence, --zhang-receipt-sha256 and --zhang-case"
        )
    kang = (args.kang_evidence, args.kang_receipt_sha256, args.kang_case)
    if any(value is not None for value in kang) and not all(value is not None for value in kang):
        parser.error(
            "Kang evidence requires --kang-evidence, --kang-receipt-sha256 and --kang-case"
        )
    liu = (args.liu_result, args.liu_result_sha256, args.liu_case)
    if any(value is not None for value in liu) and not all(value is not None for value in liu):
        parser.error(
            "Liu evidence requires --liu-result, --liu-result-sha256 and --liu-case"
        )
    yepes = (args.yepes_result, args.yepes_result_sha256, args.yepes_source_root)
    if any(value is not None for value in yepes) and not all(value is not None for value in yepes):
        parser.error(
            "Yepes evidence requires --yepes-result, --yepes-result-sha256 and --yepes-source-root"
        )
    zezula = (args.zezula_result, args.zezula_result_sha256, args.zezula_source_root)
    if any(v is not None for v in zezula) and not all(v is not None for v in zezula):
        parser.error(
            "Zezula evidence requires --zezula-result, --zezula-result-sha256 "
            "and --zezula-source-root"
        )
    liu_cta = (args.liu_cta_evidence, args.liu_cta_receipt_sha256)
    if any(v is not None for v in liu_cta) and not all(v is not None for v in liu_cta):
        parser.error("Liu CTA evidence requires --liu-cta-evidence and --liu-cta-receipt-sha256")
    wu = (args.wu_result, args.wu_result_sha256, args.wu_source_pdf)
    if any(v is not None for v in wu) and not all(v is not None for v in wu):
        parser.error("Wu evidence requires --wu-result, --wu-result-sha256 and --wu-source-pdf")
    jakobeit = (args.jakobeit_result, args.jakobeit_result_sha256, args.jakobeit_source_root)
    if any(v is not None for v in jakobeit) and not all(v is not None for v in jakobeit):
        parser.error(
            "Jakobeit evidence requires --jakobeit-result, --jakobeit-result-sha256 "
            "and --jakobeit-source-root"
        )
    lugre = (args.lugre_result, args.lugre_result_sha256, args.lugre_source_pdf)
    if any(v is not None for v in lugre) and not all(v is not None for v in lugre):
        parser.error(
            "LuGre evidence requires --lugre-result, --lugre-result-sha256 and --lugre-source-pdf"
        )
    wrobel = (args.wrobel_evidence, args.wrobel_receipt_sha256)
    if any(v is not None for v in wrobel) and not all(v is not None for v in wrobel):
        parser.error("Wrobel evidence requires --wrobel-evidence and --wrobel-receipt-sha256")
    mare = (args.mare_result, args.mare_result_sha256, args.mare_source_pdf)
    if any(v is not None for v in mare) and not all(v is not None for v in mare):
        parser.error(
            "Mare evidence requires --mare-result, --mare-result-sha256 and --mare-source-pdf"
        )
    wensing = (args.wensing_result, args.wensing_result_sha256, args.wensing_source_pdf)
    if any(v is not None for v in wensing) and not all(v is not None for v in wensing):
        parser.error(
            "Wensing evidence requires --wensing-result, --wensing-result-sha256 "
            "and --wensing-source-pdf"
        )
    mtpa = (args.mtpa_evidence, args.mtpa_receipt_sha256)
    if any(v is not None for v in mtpa) and not all(v is not None for v in mtpa):
        parser.error("MTPA evidence requires --mtpa-evidence and --mtpa-receipt-sha256")
    long = (args.long_result, args.long_result_sha256, args.long_source_root)
    if any(v is not None for v in long) and not all(v is not None for v in long):
        parser.error(
            "Long evidence requires --long-result, --long-result-sha256 and --long-source-root"
        )
    han = (args.han_result, args.han_result_sha256, args.han_source_pdf)
    if any(v is not None for v in han) and not all(v is not None for v in han):
        parser.error("Han evidence requires --han-result, --han-result-sha256 and --han-source-pdf")
    zezula_dtm = (
        args.zezula_dtm_result, args.zezula_dtm_result_sha256, args.zezula_dtm_source_root
    )
    if any(v is not None for v in zezula_dtm) and not all(v is not None for v in zezula_dtm):
        parser.error(
            "Zezula DTM evidence requires --zezula-dtm-result, --zezula-dtm-result-sha256 "
            "and --zezula-dtm-source-root"
        )
    wang_rst = (args.wang_rst_evidence, args.wang_rst_receipt_sha256)
    if any(v is not None for v in wang_rst) and not all(v is not None for v in wang_rst):
        parser.error("Wang RST evidence requires --wang-rst-evidence and --wang-rst-receipt-sha256")
    page = render_catalog(
        read_json(args.catalog),
        include_historical=args.include_historical,
        lc_evidence=opt if all(value is not None for value in opt) else None,
        scara_evidence=scara if all(value is not None for value in scara) else None,
        fcs_evidence=fcs if all(value is not None for value in fcs) else None,
        sun_evidence=sun if all(value is not None for value in sun) else None,
        openmct_sampled_evidence=args.local_openmct_sampled,
        zhang_evidence=zhang if all(value is not None for value in zhang) else None,
        gier_evidence=args.gier_evidence_archive,
        kang_evidence=kang if all(value is not None for value in kang) else None,
        liu_evidence=liu if all(value is not None for value in liu) else None,
        yepes_evidence=yepes if all(value is not None for value in yepes) else None,
        yepes_continuous_evidence=args.local_yepes_continuous,
        yepes_voltage_evidence=args.local_yepes_voltage,
        zezula_evidence=zezula if all(value is not None for value in zezula) else None,
        liu_cta_evidence=liu_cta if all(v is not None for v in liu_cta) else None,
        liu_cta_test234_evidence=args.local_liu_cta_test234,
        liu_cta_test4_evidence=args.local_liu_cta_test4,
        liu_cta_test2_evidence=args.local_liu_cta_test2,
        liu_pwm_epoch_evidence=args.local_liu_test2_pwm_epoch,
        liu_test3_archived_evidence=args.local_liu_test3_archived,
        wang_vfs_fig13_evidence=args.local_wang_vfs_fig13,
        wang_vfs_ripple_evidence=args.local_wang_vfs_ripple,
        lan_source_bode_evidence=args.local_lan_source_bode,
        wu_evidence=wu if all(v is not None for v in wu) else None,
        jakobeit_evidence=jakobeit if all(v is not None for v in jakobeit) else None,
        jakobeit_stratified_evidence=args.local_jakobeit_stratified,
        lugre_evidence=lugre if all(v is not None for v in lugre) else None,
        wrobel_evidence=wrobel if all(v is not None for v in wrobel) else None,
        mare_evidence=mare if all(v is not None for v in mare) else None,
        wensing_evidence=wensing if all(v is not None for v in wensing) else None,
        mtpa_evidence=mtpa if all(v is not None for v in mtpa) else None,
        long_evidence=long if all(v is not None for v in long) else None,
        han_evidence=han if all(v is not None for v in han) else None,
        han_simultaneous_evidence=args.local_han_simultaneous,
        zezula_dtm_evidence=zezula_dtm if all(v is not None for v in zezula_dtm) else None,
        wang_rst_evidence=wang_rst if all(v is not None for v in wang_rst) else None,
        colgate_unilateral_evidence=args.local_colgate_unilateral,
        bassani_avc_evidence=args.local_bassani_avc,
        gier_fig16_evidence=args.local_gier_fig16,
        bauer_validation_evidence=args.local_bauer_validation,
        bauer_input_attribution_evidence=args.local_bauer_input_attribution,
        bauer_direction_evidence=args.local_bauer_direction,
        bauer_held365922_evidence=args.local_bauer_held365922,
        bam_holdout_evidence=args.local_bam_holdout,
        bam_erob_evidence=args.local_bam_erob,
        bam_reversal_evidence=args.local_bam_reversal,
        gao_paired_evidence=args.local_gao_paired,
        hinkkanen_design4_evidence=args.local_hinkkanen_design4,
        hinkkanen_design2_evidence=args.local_hinkkanen_design2,
        hinkkanen_port_case=args.local_hinkkanen_port_links,
        hinkkanen_frequency_evidence=args.local_hinkkanen_frequency,
        mai_mixed_holonomy_evidence=args.local_mai_mixed_holonomy,
        mai_current_angle_evidence=args.local_mai_current_angle,
        tulupov_cross_machine_evidence=args.local_tulupov_cross_machine,
        tulupov_span_evidence=args.local_tulupov_span,
        tulupov_table7_firmware_evidence=args.local_tulupov_table7_firmware,
        zhang_confirmation=args.local_zhang_confirmation,
        lc_confirmation=args.local_lc_confirmation,
        lc_port_links=args.local_lc_port_links,
        frontier_evidence_index=args.frontier_evidence_index,
        neuralactuator_command_evidence=args.local_neuralactuator_command,
        ferkl_lowfreq_evidence=args.local_ferkl_lowfreq,
        zezula_confirmation=args.local_zezula_confirmation,
        he_confirmation=args.local_he_confirmation,
        wang_rst_confirmation=args.local_wang_rst_confirmation,
        zwerger_confirmation=args.local_zwerger_confirmation,
        zwerger_port_links=args.local_zwerger_port_links,
        lugre_confirmation=args.local_lugre_confirmation,
        briz_confirmation=args.local_briz_confirmation,
        han_confirmation=args.local_han_confirmation,
        katz_thermal_evidence=args.local_katz_thermal,
        katz_cross_evidence=args.local_katz_cross_block,
        hu_fig13_evidence=args.local_hu_fig13,
        zhu_pole_arc_evidence=args.local_zhu_pole_arc,
        zhu_measured_evidence=args.local_zhu_measured,
        zwerger_hil_evidence=args.local_zwerger_hil,
        wensing_force_evidence=args.local_wensing_force,
        liu_lptn_evidence=args.local_liu_lptn,
        liu_lptn_holdout_evidence=args.local_liu_lptn_holdout,
        wolf_iskandar_evidence=args.local_wolf_iskandar,
        briz_sensitivity_evidence=args.local_briz_sensitivity,
        oltem_fingerprint_evidence=args.local_oltem_fingerprint,
        giovannitti_evidence=args.local_giovannitti,
        giovannitti_noise_evidence=args.local_giovannitti_noise,
        giovannitti_clean_evidence=args.local_giovannitti_clean,
        wallscheid_best_fit_evidence=args.local_wallscheid_best_fit,
        turlapati_evidence=args.local_turlapati,
        ma_arr_evidence=args.local_ma_arr,
        hebala_period_evidence=args.local_hebala_period,
        singer_shaping_evidence=args.local_singer_shaping,
        leggate_common_evidence=args.local_leggate_common,
        armstrong_delay_evidence=args.local_armstrong_delay,
        albu_coordinate_evidence=args.local_albu_coordinate,
        lugre_breakaway_evidence=args.local_lugre_breakaway,
        zhang_hall_evidence=args.local_zhang_hall,
        zhang_hall_dynamic_evidence=args.local_zhang_hall_dynamic,
        marchal_evidence=args.local_marchal,
        marchal_time_evidence=args.local_marchal_time,
        bach_delay_evidence=args.local_bach_delay,
        lin_hybrid_evidence=args.local_lin_hybrid,
        franzese_evidence=args.local_franzese,
        franzese_pose_evidence=args.local_franzese_pose,
        bassani_multiband_evidence=args.local_bassani_multiband,
        kircanski_stiffness_evidence=args.local_kircanski_stiffness,
        kahsay_difference_evidence=args.local_kahsay_difference,
        teler_evidence=args.local_teler,
        teler_commissioning_evidence=args.local_teler_commissioning,
        indy7_evidence=args.local_indy7,
        indy7_temperature_evidence=args.local_indy7_temperature,
        chen_dclink_evidence=args.local_chen_dclink,
        chen_display_evidence=args.local_chen_display,
        cui_harmonics_evidence=args.local_cui_harmonics,
        sarigiannidis_unit_evidence=args.local_sarigiannidis_unit,
        bacha_calibration_evidence=args.local_bacha_calibration,
        kozovsky_scope_evidence=args.local_kozovsky_scope,
        lizarraga_firmware_evidence=args.local_lizarraga_firmware,
        lizarraga_validation_labels_evidence=args.local_lizarraga_validation_labels,
        wan_step_evidence=args.local_wan_step,
        cui_inverter_evidence=args.local_cui_inverter,
        fang_fig13_evidence=args.local_fang_fig13,
        fang_source_plateaus_evidence=args.local_fang_plateaus,
        fang_frf_evidence=args.local_fang_frf,
        jiang_fig7_evidence=args.local_jiang_fig7,
        jiang_ab7_archived_evidence=args.local_jiang_ab7_archived,
        dong_dynamic_evidence=args.local_dong_dynamic,
        wolfrom_evidence=args.local_wolfrom,
        wolfrom_impedance_evidence=args.local_wolfrom_impedance,
        qu_evidence=args.local_qu,
        qu_feedforward_evidence=args.local_qu_feedforward,
        shi_evidence=args.local_shi,
        hu_mfpdsc_evidence=args.local_hu_mfpdsc,
        sun_presync_evidence=args.local_sun_presync,
        sun_hfi_carrier_loop_evidence=args.local_sun_hfi_carrier_loop,
        kim_single_shunt_evidence=args.local_kim_single_shunt,
        kim_carrier_sequence_evidence=args.local_kim_carrier_sequence,
        kim_fig21_evidence=args.local_kim_fig21,
        gu_adaptive_gain_evidence=args.local_gu_adaptive_gain,
        gu_virtual_evidence=args.local_gu_virtual,
        wang_fps_evidence=args.local_wang_fps,
        xiang_dual_evidence=args.local_xiang_dual,
        xiang_step_evidence=args.local_xiang_step,
        xiang_decel_coordinate_evidence=args.local_xiang_decel_coordinate,
        zhang_idpcc_evidence=args.local_zhang_idpcc,
        wang_rst_locus_evidence=args.local_wang_rst_locus,
        wang_fig10_signed_evidence=args.local_wang_fig10_signed,
        wang_fig10_dcv_evidence=args.local_wang_fig10_dcv,
        lisinski_pvvs_evidence=args.local_lisinski_pvvs,
        ortatepe_srls_evidence=args.local_ortatepe_srls,
        ortatepe_display_evidence=args.local_ortatepe_display,
        alzayed_direct_voltage_evidence=args.local_alzayed_direct_voltage,
        ichikawa_ipm_evidence=args.local_ichikawa_ipm,
        ichikawa_fig5_evidence=args.local_ichikawa_fig5,
        ichikawa_gain_coordinate_evidence=args.local_ichikawa_gain_coordinate,
        sun_active_delay_aam_evidence=args.local_sun_active_delay_aam,
        wang_iasmo_sampled_evidence=args.local_wang_iasmo_sampled,
        chen_affrls_evidence=args.local_chen_affrls,
        chen_idv_evidence=args.local_chen_idv,
        chen_table3_evidence=args.local_chen_table3,
        zhou_variable_flux_evidence=args.local_zhou_variable_flux,
        zhou_if_load_evidence=args.local_zhou_if_load,
        ju_flexible_evidence=args.local_ju_flexible,
        ju_fuzzy_evidence=args.local_ju_fuzzy,
        lu_composite_evidence=args.local_lu_composite,
        lu_display_evidence=args.local_lu_display,
        liu_mdz_moving_evidence=args.local_liu_mdz_moving,
        liu_angle_evidence=args.local_liu_angle,
        yu_lns_evidence=args.local_yu_lns,
        yu_coherent_evidence=args.local_yu_coherent,
        kovbasa_gan_evidence=args.local_kovbasa_gan,
        skarolek_gan_evidence=args.local_skarolek_gan,
        skarolek_fig1112_evidence=args.local_skarolek_fig1112,
        zhu_prediction_evidence=args.local_zhu_prediction,
        wu_ddcpll_evidence=args.local_wu_ddcpll,
        zhou_czd_evidence=args.local_zhou_czd,
        zhou_czd_fig17_evidence=args.local_zhou_czd_fig17,
        kircanski_friction_fig13_evidence=args.local_kircanski_friction_fig13,
        letien_fig12_evidence=args.local_letien_fig12,
        kircanski_contact_evidence=args.local_kircanski_contact,
        zhu_slot_evidence=args.local_zhu_slot,
        zhu_slot_opening_evidence=args.local_zhu_slot_opening,
        gao_metric_evidence=args.local_gao_metric,
        gao_fig3a_temperature_evidence=args.local_gao_fig3a_temperature,
        kahsay_fitness_evidence=args.local_kahsay_fitness,
        deluca_balloon_evidence=args.local_deluca_balloon,
        colgate_fig3_evidence=args.local_colgate_fig3,
        yuan_spectrum_evidence=args.local_yuan_spectrum,
        sun_metric_evidence=args.local_sun_metric,
        sun_fig9_speed_impulse_evidence=args.local_sun_fig9_speed_impulse,
        sun_fft_display_evidence=args.local_sun_fft_display,
        sun_vsinc_native_evidence=args.local_sun_vsinc_native,
        sun_frame_evidence=args.local_sun_frame,
        briz_fig21_evidence=args.local_briz_fig21,
        oltem_comparator_evidence=args.local_oltem_comparator,
        lugre_pid_fig8_evidence=args.local_lugre_pid_fig8,
        zezula_fig5_transients_evidence=args.local_zezula_fig5_transients,
        zezula_effective_residual_evidence=args.local_zezula_effective_residual,
        zhao_hold_display_evidence=args.local_zhao_hold_display,
        zhao_observer_epoch_evidence=args.local_zhao_observer_epoch,
        gao_pid_scaling_evidence=args.local_gao_pid_scaling,
        tnn_holdout_evidence=args.local_tnn_holdout,
        tnn_protocol_evidence=args.local_tnn_protocol,
        gier_transfer_evidence=args.local_gier_transfer,
        gier_s8_s9_evidence=args.local_gier_s8_s9,
        gier_s7_evidence=args.local_gier_s7,
        zhu_observed_ports_evidence=args.local_zhu_observed_ports,
        gier_s6_evidence=args.local_gier_s6,
        briz_fig20_evidence=args.local_briz_fig20,
        briz_fig17_flux_epoch_evidence=args.local_briz_fig17_flux_epoch,
        lisinski_pvvs_step_evidence=args.local_lisinski_pvvs_step,
        kang_svs_dynamic_evidence=args.local_kang_svs_dynamic,
        wang_foqr_observer_evidence=args.local_wang_foqr_observer,
        zhu_harmonic_channel_evidence=args.local_zhu_harmonic_channel,
        li_acsmdo_load_evidence=args.local_li_acsmdo_load,
        khorshidi_clock_evidence=args.local_khorshidi_clock,
        li_acsmdo_mismatch_evidence=args.local_li_acsmdo_mismatch,
        frikha_dq_evidence=args.local_frikha_dq,
        frikha_modal_ports_evidence=args.local_frikha_modal_ports,
        wen_fcs_staged_evidence=args.local_wen_fcs_staged,
        wen_display_evidence=args.local_wen_display,
        wu_hrpwm_display_evidence=args.local_wu_hrpwm_display,
        liu_rank_fig2_evidence=args.local_liu_rank_fig2,
        liu_fig10_evidence=args.local_liu_fig10,
        huo_bode_evidence=args.local_huo_bode,
        huo_halfslot_evidence=args.local_huo_halfslot,
        wensing_fig11_evidence=args.local_wensing_fig11,
        haddadin_fig6_momentum_evidence=args.local_haddadin_fig6_momentum,
        haddadin_perturbation_evidence=args.local_haddadin_perturbation,
        wensing_sea_forced_evidence=args.local_wensing_sea_forced,
        wensing_geometry_evidence=args.local_wensing_geometry,
        wensing_fig4_evidence=args.local_wensing_fig4,
        wensing_imf_evidence=args.local_wensing_imf,
        hu_budget_evidence=args.local_hu_budget,
        hu_fig15_vector_evidence=args.local_hu_fig15_vector,
        hu_fig11_evidence=args.local_hu_fig11,
        zmood_fig12_evidence=args.local_zmood_fig12,
        zmood_historic_audits_evidence=args.local_zmood_historic_audits,
        mtpa_motor2_evidence=args.local_mtpa_motor2,
        mtpa_motor2_fig16_rotation_evidence=args.local_mtpa_motor2_fig16,
        mtpa_motor1_law_evidence=args.local_mtpa_motor1_law,
        mtpa_differential_evidence=args.local_mtpa_differential,
        lugre_fig3_evidence=args.local_lugre_fig3,
        boglietti_fig12_evidence=args.local_boglietti_fig12,
        wrobel_metric_evidence=args.local_wrobel_metric,
        wrobel_fig7_source_metrics_evidence=args.local_wrobel_fig7_source_metrics,
        wrobel_observer_noise_evidence=args.local_wrobel_observer_noise,
        he_table4_evidence=args.local_he_table4,
        he_common_aperture_evidence=args.local_he_common_aperture,
        he_fig6_compensation_evidence=args.local_he_fig6_compensation,
        he_sweep_evidence=args.local_he_sweep,
        jansen_fig13_evidence=args.local_jansen_fig13,
        jansen_fig8_evidence=args.local_jansen_fig8,
        xiang_vector_evidence=args.local_xiang_vector,
        xiang_mean_pair_evidence=args.local_xiang_mean_pair,
        wang_ssfm_evidence=args.local_wang_ssfm,
        wang_ssfm_current_evidence=args.local_wang_ssfm_current,
        choi_source_display_evidence=args.local_choi_display,
        zhang_ipf_source_lock_evidence=args.local_zhang_ipf_source_lock,
        zhang_ipf_sampled_gain_evidence=args.local_zhang_ipf_sampled_gain,
        lo_dpcc_source_lock_evidence=args.local_lo_dpcc_source_lock,
        st_mfcc_adaptation_evidence=args.local_st_mfcc_adaptation,
        pozo_clock_bound_evidence=args.local_pozo_clock_bound,
        sorrentino_evidence=args.local_sorrentino_friction,
        sorrentino_reversal_evidence=args.local_sorrentino_reversal,
        tnn_reciprocity_evidence=args.local_tnn_reciprocity,
        liu_series_evidence=args.local_liu_series,
        deluca_passivity_evidence=args.local_deluca_passivity,
        laksar_evidence=args.local_laksar_fivephase,
        laksar_holdout_evidence=args.local_laksar_holdout,
        hsu_experimental_tables_evidence=args.local_hsu_experimental_tables,
        brescia_voltage_bounds_evidence=args.local_brescia_voltage_bounds,
        wang_joint_source_evidence=args.local_wang_joint_source,
        jansen_pwm_evidence=args.local_jansen_pwm,
        lisinski_fig6_evidence=args.local_lisinski_fig6,
        lisinski_fig4_evidence=args.local_lisinski_fig4,
        lisinski_evidence=args.local_lisinski_mppc,
        yuan_ramp_evidence=args.local_yuan_ramp,
        kircanski_current_evidence=args.local_kircanski_current,
        yu_hao_rv_evidence=args.local_yu_hao_rv,
        yu_hao_calibration_display_evidence=args.local_yu_hao_calibration_display,
        wohlleben_family_evidence=args.local_wohlleben_family,
        wohlleben_evidence=args.local_wohlleben_fourbar,
        wohlleben_table2_evidence=args.local_wohlleben_table2,
    )
    # Never overwrite an earlier report; parent directory is caller-selected.
    with args.output.open("x", encoding="utf-8", newline="") as stream:
        stream.write(page)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
