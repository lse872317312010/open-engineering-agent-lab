"""Private evidence adjunct for exact Sun AAM; canonical catalog stays blocked."""

# ruff: noqa: E501
import hashlib
import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.1109/TTE.2026.3722504"
PDF = "70bf8f24467f83695baa55321ea4359e5658a0d7bcad6e2c6c095ad827ca4c86"
RESULT = "95375fe29bb0f1259da0023ecbedc5288cb95ffb6d0f1b4dfaab8f5fa5e99537"
RECEIPT = "cdb40d4111567e2e906dc1d1430b4a9dfeefbaac2b287b4142fbda1ab6226335"
ENTRY = "benchmarks/sun_active_delay_aam.py"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: "19f5bf70ec12aff60fd63fc985baa7abe039066c66fa85ae420866386b39ad06",
    "benchmarks/reproduce_hu_fscd.py": "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}


def load_sun_active_delay_aam_projection(
    result_path, receipt_path, source_pdf, result_sha, catalog_row
):
    require(result_sha == RESULT, "reviewed Sun AAM result required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI.lower()
        and catalog_row.get("intake_cohort") == "frontier_dec30"
        and catalog_row.get("source_status") == "metadata_only"
        and catalog_row.get("input_policy") == "blocked"
        and catalog_row.get("entrypoint") is None,
        "Sun metadata-only canonical identity differs",
    )
    for path, digest in PINS.items():
        require(_digest(_file(ROOT, path).read_bytes()) == digest, "reviewed Sun code differs")

    def read(path, digest, size):
        path = Path(path).absolute()
        p = _file(path.parent, path.name)
        require(p.stat().st_size == size, "Sun artifact size differs")
        raw = p.read_bytes()
        require(_digest(raw) == digest, "Sun artifact digest differs")
        return json.loads(raw)

    r = read(result_path, RESULT, 19078)
    rec = read(receipt_path, RECEIPT, 290)
    path = Path(source_pdf).absolute()
    require(
        path.is_file() and path.resolve() == path and path.stat().st_size == 19104791,
        "Sun exact AAM size/path differs",
    )
    h = hashlib.sha256()
    count = 0
    with path.open("rb") as f:
        while count < 19104791:
            b = f.read(min(1 << 20, 19104791 - count))
            require(bool(b), "truncated Sun AAM")
            count += len(b)
            h.update(b)
        require(not f.read(1), "oversized Sun AAM")
    require(h.hexdigest() == PDF, "Sun AAM hash differs")
    require(
        rec == dict(doi=DOI, source_sha256=PDF, entry_sha256=PINS[ENTRY], result_sha256=RESULT),
        "Sun receipt differs",
    )
    src = r["source"]
    rows = r["branches"]
    require(
        src["doi"] == DOI
        and src["pdf_sha256"] == PDF
        and src["pages"] == 13
        and src["edition"] == "accepted-author-manuscript-not-VOR"
        and src["strict_intake"] == "rejected"
        and len(src["control_glyphs"]) == 52
        and r["full_acceptance"] is False,
        "Sun source/scope differs",
    )
    require(
        len(rows) == 28
        and sum(x["completed"] for x in rows) == 25
        and sum(x["ticks"] for x in rows) == 12625
        and max(x["local_native_reference_max_A"] for x in rows) < 1e-8,
        "Sun native scope differs",
    )
    require(
        [x["ticks"] for x in rows if not x["completed"]] == [4, 103, 18]
        and r["source_fig9_approx_ratio"] == 0.707,
        "Sun failure/source metric differs",
    )
    return r


def render_local_sun_active_delay_aam(r):
    out = [
        '<section class="local-paper-evidence" data-local-evidence="sun-active-delay-aam">',
        "<h4>Sun 等 · 主动阻尼数字延迟补偿 AAM</h4>",
        "<p>已从作者机构开放取得13页接受稿（非正式排版VOR），最终期刊引用IEEE TTE12(6)9882–9894。严格输入拒绝第3–8页52个控制字符，未清理或绕过；独立公式转写及条件验证。原目录仍为metadata-only/blocked，此附加面板不构成V2激活。</p>",
        f"<p>AAM <code>{PDF}</code><br>审核代码 <code>{PINS[ENTRY]}</code><br>结果 <code>{RESULT}</code><br>回执 <code>{RECEIPT}</code></p>",
        "<p>源表I R=.6Ω、Ld=Lq1.8mH、磁链.15Wb、2极对、Ts100µs、死区2.5µs，SSSUB一拍计算延迟加半拍平均调制。Fig9/10转速300rpm，Fig8转速未给；条件300rpm、q轴1→3A和500Hz正弦2±1A（振幅自行设定）。没有作者母线、死区波形、抗饱和增益、原始曲线。</p>",
        "<h5>Eq19/20 α单位与500Hz测量口径</h5><table><thead><tr><th>模型/α标签</th><th>解释</th><th>−3dB Hz</th><th>500Hz比值</th></tr></thead><tbody>",
    ]

    def fmt(x):
        return "—" if x is None else f"{x:.5g}"

    for x in r["theory"]:
        out.append(
            f"<tr><td>{x['mode']}/{x['label']}</td><td>{x['convention']}</td><td>{fmt(x['cutoff_Hz'])}</td><td>{fmt(x['ratio_500Hz'])}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>2π×500/783对应1,121.55/1,121.61Hz匹配截止频率，却非500Hz；原文Fig9约0.707幅值比与这两套字面解释均不符。不能据此认定作者实现出错。</p>",
        "<h5>逐项原生与独立数学参考</h5><table><thead><tr><th>rpm</th><th>Eq4印刷F差 A/V</th><th>Eq6近似F差 A/V</th><th>原生独立保持最大差 A</th></tr></thead><tbody>",
    ]
    for x in r["physical_coeff"]:
        out.append(
            f"<tr><td>{x['rpm']}</td><td>{fmt(x['printed_eq4_F_error_A_per_V'])}</td><td>{fmt(x['eq6_F_error_A_per_V'])}</td><td>{fmt(x['native_independent_max_A'])}</td></tr>"
        )
    fe = max(x["physical_feedback_identity_max_A_per_V"] for x in r["feedback_identity"])
    fl = max(x["printed_without_FH_difference_A_per_V"] for x in r["feedback_identity"])
    ce = max(x["direct_vs_consistent_partial_V"] for x in r["controller_algebra"])
    cl = max(x["direct_vs_printed_current_epoch_V"] for x in r["controller_algebra"])
    out += [
        "</tbody></table>",
        f"<p>Eq7反馈代数独立恒等误差{fe:.3e} A/V，印刷多项式缺F1H分支差{fl:.6f} A/V；维度及时序一致的直接/部分分式误差{ce:.3e} V，字面当前误差更新与系数分支差{cl:.6f} V。保持两种候选，不以猜测修订源作者代码。</p>",
        "<h5>28条源条件/负例，25完成、3保护停止，12,625个保持</h5><table><thead><tr><th>算法/α/解释</th><th>工况/L/R估计/限压</th><th>更新</th><th>2%调节ms</th><th>超调%</th><th>500Hz比值</th><th>最大|u| V</th></tr></thead><tbody>",
    ]
    for x in r["branches"]:
        label = f"{x['mode']}/{x['alpha_label']}/{'2π' if x['alpha_scale'] > 1 else '1'}"
        condition = (
            f"{x['scenario']}/{x['l_model_ratio']}/{x['r_model_ratio']}/{fmt(x['voltage_cap_V'])}"
        )
        ticks = f"{x['ticks']}" + (" 停止" if not x["completed"] else "")
        out.append(
            f"<tr><td>{label}</td><td>{condition}</td><td>{ticks}</td><td>{fmt(x.get('settling_2pct_step_ms'))}</td><td>{fmt(x.get('overshoot_step_percent'))}</td><td>{fmt(x.get('ratio_500Hz'))}</td><td>{fmt(x['max_voltage_V'])}</td></tr>"
        )
    mx = max(x["local_native_reference_max_A"] for x in r["branches"])
    out += [
        "</tbody></table>",
        f"<p>Fig8源报告低带宽调节1.1/.9/.7ms，高带宽1.65/1.75/.7ms、超调9/13/0%；本模型条件2%定义不同，高带宽超调24.61/25.76/1.19%，保留差异。α=Ts⁻¹纯两拍理论，原生条件2.869%/6ms vs源0/.55ms。L估计2倍两分支及H字面分支停止；8V限压为假定低于反电动势负例，非源母线。局部同输入解析最大误差{mx:.3e} A，非整条独立闭环。未验证原始硬件、PWM死区、饱和或完整科学复现。</p></section>",
    ]
    return "".join(out)
