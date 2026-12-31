"""Exact private Jiang Fig7 forecast display and one-hold diagnostic, no replay."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/machines13110995"
ROW_SHA = "8537b6cf0e10b91c7392940e7e436c1392f7976e3affcb368012eb717a76792d"
MANIFEST_SHA = "0169888142872ebf04d6fb077d111c92183aebc4a71e2b554f151b15e5658a90"
HISTORICAL_SHA = "73ab86c327f910d82629086ceb3730d8eff784059e2ffacff3719950d4a6fc64"
RESULT_SHA = "690bae609c09666171d499b654a59ffc12385a979f6d31586c99ad9375803a2e"
RESULT_BYTES = 56640
PDF_SHA = "f3f8499d421e60ae8ebb7c73209b4795d7ba86ea5432ded1ae4a85111aff789a"
PDF_BYTES = 3610949
CODE_SHA = "c48d946b8213471dec4a9f7c644e2f9e45bf5ea0a0d0c4d6494c39e20311fef4"
ENTRY = "benchmarks/jiang_fig7_source.py"
PINS = {
    "benchmarks/ab4_jiang.py": "aeeed99346f1f8a49613f071e9b0c65ff5e84539babde0a48719ce99b51b658a",
    "benchmarks/ab7_jiang.py": "479f31e8a2cf7ba235577bb2defa0c501a8b3be69c8e50ef4a7099eea8de19f4",
    "benchmarks/jiang_inverse_binding.py": (
        "21e4c7b0ad2d5f6018e559fb73b3c87c308d97c5690aed18df20a6e4c6da2c16"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
CRS = (10, 15, 20, 40, 60, 80)
MODES = ("standard", "corrected", "flux")
LABELS = {"standard": "常规", "corrected": "修正冻结欧拉", "flux": "独立磁链候选"}
NAMES = ("conventional_d", "conventional_q", "improved_d", "improved_q")
HYPOTHESES = ("signed", "reversed", "absolute")


def _aggregate(r):
    require(
        r["doi"] == DOI
        and r["pdf_sha256"] == PDF_SHA
        and r["source_license"] == "CC BY 4.0"
        and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == PINS
        and all(
            r[k] is False
            for k in ("source_accepted", "original_closed_loop_accepted", "hardware_accepted")
        ),
        "Jiang reviewed source or scope differs",
    )
    display = r["vector_display"]
    rows = r["conditional_rows"]
    require(
        [x["cr"] for x in display] == list(CRS)
        and all(set(x["intervals_A"]) == set(NAMES) for x in display)
        and all(
            (x["intervals_A"][k] is None) == (x["cr"] in (10, 80) and k.startswith("improved"))
            for x in display
            for k in NAMES
        )
        and [(x["cr"], x["mode"], x["conditional_q_A"]) for x in rows]
        == [(c, m, q) for c in CRS for m in MODES for q in (0.0, 12.5, 13.3)]
        and all(0 < x["spectral_radius"] < 1 and x["equilibrium_residual_A"] < 6e-15 for x in rows),
        "Jiang branch or source interval differs",
    )
    admitted = [x for x in rows if x["status"] == "conditional_native_single_hold"]
    rejected = [x for x in rows if x["status"] == "conditional_equilibrium_not_admitted"]
    require(
        len(admitted) == 50
        and len(rejected) == 4
        and all(
            x["conditional_17A_peak_admitted"]
            and x["conditional_400V_circle_admitted"]
            and x["native_endpoint_error_A"] < 1e-8
            for x in admitted
        )
        and [(x["cr"], x["mode"], x["conditional_q_A"]) for x in rejected]
        == [
            (10, "standard", 0.0),
            (10, "standard", 12.5),
            (10, "standard", 13.3),
            (15, "standard", 13.3),
        ]
        and all(not x["conditional_17A_peak_admitted"] for x in rejected)
        and [x["conditional_400V_circle_admitted"] for x in rejected]
        == [False, False, False, True],
        "Jiang conditional current/voltage admission differs",
    )
    counts = {}
    for m in MODES:
        counts[m] = []
        for h in HYPOTHESES:
            values = [
                v
                for x in admitted
                if x["mode"] == m
                for v in x[h + "_visible_interval_match"]
                if v is not None
            ]
            counts[m].append((sum(values), len(values)))
    require(
        counts
        == {
            "standard": [(6, 28), (22, 28), (22, 28)],
            "corrected": [(12, 24), (14, 24), (12, 24)],
            "flux": [(22, 24), (22, 24), (20, 24)],
        },
        "Jiang sign convention negative comparison differs",
    )
    return dict(
        display=display,
        counts=counts,
        rejected=rejected,
        example=[x for x in admitted if x["cr"] == 15 and x["conditional_q_A"] == 12.5],
        max_native_error=max(x["native_endpoint_error_A"] for x in admitted),
    )


def load_jiang_fig7_projection(result_path, result_sha, pdf, historical_row, row, manifest):
    require(
        type(historical_row) is dict
        and document_hash(historical_row) == HISTORICAL_SHA
        and type(row) is dict
        and document_hash(row) == ROW_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA,
        "canonical Jiang fixed24 identities differ",
    )
    require(result_sha == RESULT_SHA, "reviewed Jiang Fig7 aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(
        len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA, "Jiang aggregate identity differs"
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "Jiang aggregate canonical bytes differ",
    )
    p = Path(pdf).absolute()
    require(
        p.resolve() == p
        and p.is_file()
        and p.stat().st_size == PDF_BYTES
        and _digest(p.read_bytes()) == PDF_SHA,
        "exact private Jiang PDF required",
    )
    for name, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Jiang reviewed code differs")
    return _aggregate(r)


def _interval(a):
    if a is None:
        return "无可见线段"
    return f"[{a[0]:.6f}, {a[1]:.6f}]"


def render_local_jiang_fig7(p):
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="jiang-fig7-forecast">',
        "<h4>Jiang · Fig7 有符号预测误差与条件稳态单保持</h4>",
        "<p>正式版CC BY 4.0；Eq13源定义上一拍预测减当前值，稳态1秒平均。"
        "Fig7常规d/q大多为正，但作者图线使用有符号、反号或绝对误差口径未知。"
        "六个载波比10/15/20/40/60/80，原图线段几何±0.94pt含半线宽和校准余量；"
        "仅有可见支撑才取范围，不跨虚线缺口；这不是统计置信区间。</p>",
        f"<p>PDF <code>{PDF_SHA}</code><br>聚合 <code>{RESULT_SHA}</code><br>"
        f"运行器 <code>{CODE_SHA}</code></p>",
        "<table><thead><tr><th>CR</th><th>源常规d A</th><th>源常规q A</th>"
        "<th>源改进d A</th><th>源改进q A</th></tr></thead><tbody>",
    ]
    for a in p["display"]:
        vals = "".join(f"<td>{_interval(a['intervals_A'][n])}</td>" for n in NAMES)
        parts.append(f"<tr><td>{a['cr']}</td>{vals}</tr>")
    parts.append(
        "</tbody></table><p>条件370rpm、22极对、h=1/(CR·f_e)，q参考0/12.5/13.3A"
        "来自独立假设与另一图的参考而非Fig7。54个未限幅稳态计算，"
        "50个准入的原生单静止电压保持（每个128步RK4），"
        f"独立仿射积分最大端点差{p['max_native_error']:.3e}A。"
        "没有原始1秒闭环；平衡点不能识别采样时刻，极点模小于1亦不是全源系统稳定性证明。</p>"
        "<p>若理想圆形SVPWM且400V直流母线、17A峰值监测成立，以下四组不准入。"
        "最小条件DC母线=sqrt(3)·|dq电压|，不是端子电压；额定源电压/电流口径未知。</p>"
        "<table><thead><tr><th>CR / q参考A</th><th>稳态峰值A</th>"
        "<th>条件最小DC母线V</th><th>17A/400V</th></tr></thead><tbody>"
    )
    for a in p["rejected"]:
        cur = "通过" if a["conditional_17A_peak_admitted"] else "拒绝"
        bus = "通过" if a["conditional_400V_circle_admitted"] else "拒绝"
        parts.append(
            f"<tr><td>{a['cr']} / {a['conditional_q_A']:g}</td>"
            f"<td>{a['steady_peak_A']:.6f}</td><td>{a['voltage_required_V']:.6f}</td>"
            f"<td>{cur}/{bus}</td></tr>"
        )
    parts.append(
        "</tbody></table><h5>可见且准入的条件比较，计数不是源试验率</h5>"
        "<table><thead><tr><th>条件模型</th><th>有符号</th><th>反号</th>"
        "<th>绝对值</th></tr></thead><tbody>"
    )
    for m in MODES:
        vals = "".join(f"<td>{x}/{n}</td>" for x, n in p["counts"][m])
        parts.append(f"<tr><td>{LABELS[m]}</td>{vals}</tr>")
    parts.append(
        "</tbody></table><h5>CR15 / q12.5A 示例</h5>"
        "<table><thead><tr><th>条件模型</th><th>有符号 d/q A</th>"
        "<th>有符号重叠d/q</th><th>反号重叠d/q</th></tr></thead><tbody>"
    )
    for a in p["example"]:
        d, q = a["signed_eq13_A"]
        signed = "/".join("是" if x else "否" for x in a["signed_visible_interval_match"])
        rev = "/".join("是" if x else "否" for x in a["reversed_visible_interval_match"])
        parts.append(
            f"<tr><td>{LABELS[a['mode']]}</td><td>{d:.6f}/{q:.6f}</td>"
            f"<td>{signed}</td><td>{rev}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>常规有符号预测与正值源显示不一致，反号仅d重叠；"
        "修正冻结欧拉不重叠，独立磁链候选有符号仅d重叠。"
        "CR20/40/60条件磁链两轴存在重叠不证明作者模型或工况匹配。"
        "原图CR低于15的失稳描述不等于本条件未限幅极点。"
        "无原始波形、完整DPCC闭环、作者数值验收或独立硬件，不裁定作者错误。"
        "保持历史四门槛不变。</p></section>"
    )
    return "".join(parts)
