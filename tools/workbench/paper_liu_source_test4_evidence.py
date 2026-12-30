"""Private aggregate projection of Liu's three full Test4 histories."""
# ruff: noqa: E501

import json
from pathlib import Path

from benchmarks import liu_source_test4 as m
from tools.workbench.paper_lc_evidence import require

DOI = m.DOI
CODE_SHA = "ffda63f75126094c57e108774e464df00c5d736876fd930ad521ab580f20d886"
RESULTS = {
    "cta": ("a6719154d86f0e502795b1f5918f4a3a103facbef871d14a70340ac164461570", 4056),
    "standard": ("153426cdeea37668773bcbc4603bb084357b0a91e9a461cec8b25da1931f6583", 4221),
    "modified": ("b383737323b80f84d603f1a7b3cdaabfb23a5183fabfaa4cedc187f2ca1e88c0", 4227),
}
ENTRY = "benchmarks/liu_source_test1.py"


def load_liu_source_test4_projection(result_paths, result_shas, pdf_path, catalog_row):
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "fixed24"
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("entrypoint", {}).get("path") == ENTRY
        and catalog_row["entrypoint"].get("sha256") == m.PINS[ENTRY],
        "canonical Liu identity differs",
    )
    require(
        set(result_paths) == set(RESULTS) and result_shas == {k: v[0] for k, v in RESULTS.items()},
        "reviewed Liu Test4 result set required",
    )
    m.verify_source(pdf_path)
    require(m.sha(Path(m.__file__).read_bytes()) == CODE_SHA, "reviewed Liu Test4 entry differs")
    rows = []
    for law, (digest, size) in RESULTS.items():
        p = Path(result_paths[law]).absolute()
        require(
            p.resolve() == p and p.is_file() and p.stat().st_size == size,
            "exact local Liu aggregate required",
        )
        raw = p.read_bytes()
        require(m.sha(raw) == digest, "Liu result identity differs")
        r = json.loads(raw)
        require(
            r["schema"] == "oeal.liu-test4-source-native/1"
            and r["doi"] == DOI
            and r["source_sha256"] == m.PDF_SHA
            and r["core_sha256"] == m.PINS
            and r["code_sha256"] == CODE_SHA
            and r["full_acceptance"] is False
            and r["independent_hardware"] is False
            and r["native"]["controller"] == law
            and r["native"]["ticks"] == m.END
            and r["local_pre_edge"]["ticks"] == m.EDGE - m.START
            and r["full_suffix"]["ticks"] == m.END - m.START
            and r["full_suffix"]["settling_s"] == r["native"]["settling_s"]
            and "trace" not in r["native"],
            "Liu Test4 result scope differs",
        )
        rows.append(r)
    return {"rows": rows}


def render_local_liu_source_test4(p):
    def fmt(v):
        return "—" if v is None else f"{v:.6f}"

    out = [
        '<section class="local-paper-evidence" data-local-evidence="liu-source-test4">',
        "<h4>Liu CTA · Test4原论文19s完整历史（原fixed24论文）</h4>",
        "<p>3条实际原生闭环，11,400,000控制周期；0–19s零初值，5µs采样，300V，500Hz电流环；J×3、磁链×1.1、B×6；13s负载3→0.5Nm。Eq14参考每5s边沿（前次源图26/26点兼容），不是5s全周期。Eq8实测q电流，不是Fig2指令q电流。源10kHz开关逆变器目前是平均SVPWM条件模型；未获实际限流、开关时序、速度测量与PI实现。</p>",
        f"<p>源PDF <code>{m.PDF_SHA}</code><br>新审核代码 <code>{CODE_SHA}</code><br>原native <code>{m.PINS['benchmarks/track_e/liu.py']}</code></p>",
        "<h5>源Table7与实际闭环（±0.1°）</h5><table><thead><tr><th>控制</th><th>源峰值°/恢复s</th><th>13–15s峰值°/恢复s</th><th>13–19s峰值°/恢复s</th><th>峰值电流A/超4A次数/电压限幅</th></tr></thead><tbody>",
    ]
    for r in p["rows"]:
        n, a, b, s = r["native"], r["local_pre_edge"], r["full_suffix"], r["source_table7"]
        out.append(
            f"<tr><td>{n['controller']}</td><td>{fmt(s[0])} / {fmt(s[1])}</td><td>{fmt(a['peak_deg'])} / {fmt(a['settling_s'])}</td><td>{fmt(b['peak_deg'])} / {fmt(b['settling_s'])}</td><td>{fmt(n['peak_current_a'])} / {n['above_nominal_current_ticks']} / {n['voltage_limited_ticks']}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>同一原生运行透明观测每一原始摘要打包行，字节完全不变；分别统计13–15s（负载恢复至下一个参考边沿前）和13–19s整段。恢复定义仅指指定窗口最后一次超±0.1°之后的首个样本；后续15s参考边沿使整段恢复更晚。原源图前次审计支持前者，不应将整段指标误对比源Table7。</p>",
        "<p>与既有精确Fig6显示区间比较：窄±0.35 PDF点峰值三项均不重叠；宽±0.60点CTA/standard重叠而modified不重叠。13–15s局部恢复CTA/standard两种护栏均重叠，modified 0.468555s甚至低于宽护栏下界0.470995s。13–19s整段恢复三项均在两种显示区间内，但不是Table7指标。modified排序有利仍保留此差异，不判定论文错误。超4A样本持续35.700/36.080/36.225ms不是实测过载。</p>",
        "<h5>独立保留相邻样本物理/控制平衡</h5><table><thead><tr><th>算法</th><th>连续5µs对数</th><th>磁链残差V</th><th>动量残差Nm</th><th>角速度残差</th><th>CTA残差</th><th>源结果SHA</th></tr></thead><tbody>",
    ]
    for r in p["rows"]:
        n, a = r["native"], r["independent_retained_trace"]
        v = a["residual_maxima"]
        out.append(
            f"<tr><td>{n['controller']}</td><td>{a['contiguous_pairs']}</td><td>{v['stationary_flux_v']:.3e}</td><td>{v['momentum_nm']:.3e}</td><td>{v['angle_rate']:.3e}</td><td>{v['cta_cmd_rad_s2']:.3e}</td><td><code>{RESULTS[n['controller']][0]}</code></td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>未添加4A限流（作者未给精确实现），超额定计数保留。源修改STA a4=50不满足给出的充分不等式a4&gt;2a2²=1800；负载阶跃也不满足有界导数假设。局部连续样本守恒/控制递推不等于第二次全轨迹独立积分。保留原Test1和Tests2–4源图证据、源数值差异及所有有限窗口条件；不声称作者错误、完整论文复现或独立硬件验收。</p></section>",
    ]
    return "".join(out)
