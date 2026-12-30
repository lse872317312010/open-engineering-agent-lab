"""Additive Zhu/Howe classic4.4 Fig3/5 source slot-pole factor projection."""

import json
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/60.900501"
ENTRY = "benchmarks/classic_zhu_source_skew.py"
ENTRY_SHA = "63c0e6f06d53451d4bfeba2ae15fc5fbbe3905c627cb6d2db8539910b37b88e4"
ENTRYPOINT_SHA = "6154507d8f391c54ba644b61c5a33e4a1f9d72a9e2eedbdb9b17dbacfdc5beaa"
HISTORICAL_SHA = "6c7b0e2f8e444cf25e533a7277d39fd8fbe1a199dc2dd62c11e4d37bc7ea98ac"
CODE = "benchmarks/classic_zhu_slot_factor.py"
CODE_SHA = "f753be29e854b0bd9ed221cb3b6e07ccfd039ddb2f5faf4a95b9c1c8493ee84a"
RESULT_SHA = "fb1ab8018f64a8e5220f242fa70f50b93d36b5ebeaeddda74f696b029f1b079c"
PDF_SHA = "0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db"
COMPONENTS = dict(
    (
        (
            "examples/paper/classic_zhu_cogging.json",
            "b06852b87bd18c15289e61cba9da94a4dd0ac5c88faefc8ed7e630f8ff3e73b9",
        ),
        (
            "examples/paper/classic_zhu_cogging.md",
            "1da5c009588e416d9cec227f2f4685107b070a7febff4f56b771f503731180cf",
        ),
        (
            "src/oeal/algorithm_model.py",
            "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
        ),
        (
            "benchmarks/classic_paper_components.py",
            "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa",
        ),
    )
)


def load_zhu_slot_factor_projection(result_path, result_sha, pdf_path, catalog_row):
    require(isinstance(catalog_row, dict), "Zhu canonical historical row required")
    ref, entry = catalog_row.get("cohort_ref"), catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("entrypoint_sha256") == ENTRYPOINT_SHA
        and catalog_row.get("source_url") == "https://doi.org/" + DOI
        and catalog_row.get("source_status") == "exact_source_pdf_and_data_required"
        and catalog_row.get("scientific_acceptance") == "not_evaluated"
        and catalog_row.get("gates")
        == dict.fromkeys(
            ("algorithm", "native", "publication", "hardware"), "not_evaluated_by_catalog"
        )
        and isinstance(ref, dict)
        and ref.get("id") == "4.4"
        and ref.get("group") == "classic"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == "benchmarks.classic_zhu_source_skew"
        and document_hash(entry) == ENTRYPOINT_SHA,
        "Zhu canonical historical skew identity differs",
    )
    historical = [a for a in classic_inventory()[0] if a.get("id") == "4.4"]
    require(
        len(historical) == 1
        and historical[0]["source_artifact_sha256"] == PDF_SHA
        and document_hash(historical[0]) == HISTORICAL_SHA,
        "Zhu historical source row differs",
    )
    require(
        entry.get("sha256") == ENTRY_SHA == _digest(_file(ROOT, ENTRY).read_bytes()),
        "Zhu canonical historical skew code differs",
    )
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Zhu slot factor code differs")
    require(
        all(_digest(_file(ROOT, path).read_bytes()) == sha for path, sha in COMPONENTS.items()),
        "Zhu reviewed compiler component differs",
    )
    require(result_sha == RESULT_SHA, "Exact Zhu slot factor aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Zhu slot factor aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Zhu slot factor scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == 314784
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Zhu exact institutional PDF differs",
    )
    require(
        r["source_table_factor_checks"] == 25
        and r["compiler_ticks"] == 2100
        and r["compiler_max_difference"] < 1e-12,
        "Zhu factor and compiler scope differs",
    )
    for key, n, wrong in (("source_fig3", 7, 3), ("source_fig5", 12, 1)):
        rows = r[key]
        require(
            len(rows) == n + 1
            and rows[0]["train"] is True
            and all(a["train"] is False for a in rows[1:])
            and sum(a["center_inside"] for a in rows[1:]) == n
            and sum(a["box_overlap"] for a in rows[1:]) == n
            and sum(a["wrong_lcm_center_inside"] for a in rows[1:]) == wrong,
            "Zhu held comparison differs",
        )
    return dict(
        report=r, pdf_sha=PDF_SHA, entry_sha=ENTRY_SHA, code_sha=CODE_SHA, result_sha=result_sha
    )


def render_local_zhu_slot_factor(p):
    r = p["report"]
    names = {"nonoverlap": "非重叠绕组", "overlap": "重叠绕组", "brushed": "有刷2极"}
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Zhu/Howe 2000 经典4.4 · Fig.3/5 槽极组合补充</h4>",
        "<p>独立补充原斜极、Fig.2实测以及Fig.9极弧证据，保持原目录入口。"
        "本次仅原 Fig.3/5 设计图形峰值和 Table I/II 因子，非硬件实测、非FE验证。"
        "式1基波机械空间阶次 Nc=lcm(Qs,2p)，式3经验幅值因子 Ct=2pQs/Nc=gcd(Qs,2p)。"
        "原作者未建立普适幅值公式；这里只检验特定源图设计组。</p><dl>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>原斜极入口 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>120dpi图形，人工固定可见标记中心并核验墨迹，纵向±4px盒；"
        "Fig.3极对数1和6的边界标记不纳入。没有共同坐标轴标定不确定性传播，"
        "图形盒非统计置信区间。每图独立仅一个标定点，其他留出。</p>",
    ]
    for key, title in (("source_fig3", "Fig.3 两种绕组"), ("source_fig5", "Fig.5 两极有刷")):
        rows = r[key]
        c = rows[0]["peak"] / rows[0]["CT"]
        parts.extend(
            [
                f"<h4>{title}</h4><p>仅首点标定系数 {c:.6f}Nm/Ct。</p>",
                "<table><thead><tr><th>角色/组</th><th>槽/极</th><th>Nc</th><th>Ct</th>"
                "<th>源峰 Nm（中心/盒）</th><th>Ct预测 Nm（中心/传播盒）</th>"
                "<th>错误Nc幅值 Nm（中心）</th></tr></thead><tbody>",
            ]
        )
        for a in rows:
            lo, hi = a["peak_box"]
            x, y = a["propagated_peak_box"]
            role = "校准" if a["train"] else "留出"
            center = "盒内" if a["center_inside"] else "未匹配"
            wrong = "盒内" if a["wrong_lcm_center_inside"] else "未匹配"
            parts.append(
                f"<tr><td>{role}/{names[a['group']]}</td><td>{a['slots']}/{a['poles']}</td>"
                f"<td>{a['Nc']}</td><td>{a['CT']}</td>"
                f"<td>{a['peak']:.4f} [{lo:.4f}, {hi:.4f}]</td>"
                f"<td>{a['predicted_peak']:.4f} [{x:.4f}, {y:.4f}] · {center}</td>"
                f"<td>{a['wrong_lcm_peak']:.4f} · {wrong}</td></tr>"
            )
        n = len(rows) - 1
        parts.append(
            "</tbody></table>"
            f"<p>留出中心及标定误差传播盒交叠均 {n}/{n}；"
            "错误的直接Nc幅值中心仅 "
            f"{sum(a['wrong_lcm_center_inside'] for a in rows[1:])}/{n}。</p>"
        )
    parts.extend(
        [
            f"<p>原表25组 Nc/Ct 精确核对。采用已有zhu_cogging编译组件，"
            f"21种设计×100相位共 {r['compiler_ticks']} 次单谐波计算，独立正弦幅值乘积"
            f"最大数值差 {r['compiler_max_difference']:.3e}。"
            "这是用标定峰值和空间阶次构建的条件谐波代理，不重构原磁场、所有谐波、"
            "电磁有限元、真实闭环或独立硬件。未认证完整原作者结果。</p></div>",
        ]
    )
    return "".join(parts)
