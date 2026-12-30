"""Pinned historical Katz author-data aggregate; optional local source recheck."""

import json
import subprocess
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
TITLE = "A Low Cost Modular Actuator for Dynamic Robots"
SOURCE_URL = "https://sce.nau.edu/capstone/projects/ME/2021/20F09_ExoskeletonActuator/Documents/1057343368-MIT.pdf"
PDF_SHA = "be6bf4780645b138c1a32fda45fb207ce1546ded4b8f7e6d3d7f326ea47ad8d1"
CODE = "benchmarks/classic_katz_measured_thermal.py"
CODE_SHA = "ba25d5c69de58d00723b2d3bc744cdfdcab3a8ab82c1f3e486148475d8b3acfa"
RESULT_SHA = "7c37d3c282c920f6d05cec437ddcdd859d4c8b7b87582b58cb34f394bc26ab83"
COMMIT = "de121f7d1f2b97f93e59c13f808778333ce42d49"
TREE = "6c3d319b470ea7500a9cc9cc5c844f1584b876b0"
SOURCE_PINS = {
    "README.txt": "68ef72e5f8b9cd35ec98f2f4a56822b516bb3475dcdd56b57b91c339a2bf5cfd",
    "ex8_emap_raw.csv": "c6b5fea82d6ff438903ee2eff99c66e2af761a643cbdf1bc6e22fa5189fe68fd",
    "get_motor_performance.m": "de6a958a7e4e39131740e6be0e5945b68a1a5d6ce8b757f08f64bee72da37742",
    "lookup.mat": "1ad6b79e55b40e719572b64961db1729650643ac25cf47927c6d5bcc19307e85",
    "motor_tester.m": "44d109c2ac9a414f1044b8856410778e72d0af899936010fcfe0e3b3d252c4c6",
}


def load_katz_measured_thermal_projection(
    result_path, result_sha, historical_row, author_repo=None
):
    """Bind classic roster—not a fabricated catalog DOI—and exact reviewed bytes."""
    require(
        historical_row.get("id") == "8.3"
        and historical_row.get("title") == TITLE
        and historical_row.get("source_pointer") == SOURCE_URL
        and historical_row.get("source_artifact_sha256") == PDF_SHA,
        "historical Katz classic identity differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Katz measured thermal result required")
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Katz benchmark bytes differ")
    result = Path(result_path).absolute()
    raw = _file(result.parent, result.name).read_bytes()
    require(_digest(raw) == result_sha, "Katz measured thermal aggregate bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["author_commit"] == COMMIT
        and r["author_tree"] == TREE
        and r["source_pins"] == SOURCE_PINS
        and r["historical_thesis_pdf_sha256"] == PDF_SHA
        and r["exact_thesis_pdf_supplied_this_run"] is False
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Katz source/acceptance identity differs",
    )
    require(
        r["raw_total_rows"] == 67320
        and r["duplicate_timestamp_rows"] == 25684
        and r["time_reset_first_row_1indexed"] == 33589
        and r["native_thermal_intervals"] == 459400
        and r["original_row_negative_net_loss_count"] == 4458
        and (r["source_thermal_R_K_W"], r["source_thermal_C_J_K"], r["source_ambient_C"])
        == (1.23, 32.0, 25.0)
        and [(k["block"], k["method"]) for k in r["rows"]]
        == [(1, "mean"), (1, "last"), (2, "mean"), (2, "last")],
        "Katz thermal source conditions differ",
    )
    checked = False
    if author_repo is not None:
        from benchmarks.classic_katz_measured_thermal import verify_author

        checkout = Path(author_repo).absolute()
        require(checkout.resolve() == checkout, "linked Katz author checkout")
        try:
            pins = verify_author(checkout)
        except (OSError, subprocess.CalledProcessError, ValueError):
            raise ValueError("Katz actual author source differs") from None
        require(pins == SOURCE_PINS, "Katz actual author source differs")
        checked = True
    return dict(report=r, local_author_checked=checked, code_sha=CODE_SHA, result_sha=result_sha)


def render_local_katz_measured_thermal(p):
    """Only actual aggregate calculations, not source bytes, waveform or measured temperature."""
    r = p["report"]
    rows = r["rows"]
    status = (
        "本次面板已核对本地作者源码与数据"
        if p["local_author_checked"]
        else ("图表绑定已复核聚合结果；本次面板未重新读取作者本地原件")
    )
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Katz 2018 经典8.3 · 原始测功机时序条件热回放</h4>",
        "<p>原经典条目是 MIT 学位论文（不添加 DOI）。独立热回放使用作者公开仓库真实测功机"
        "时间记录及其公开热参数/功率查表，非原论文测温实验。"
        "本次热回放没有重新提供论文 PDF；历史论文标识不意味着本次核验 PDF。"
        f"{status}。</p><dl>",
        f"<dt>历史论文 SHA-256</dt><dd><code>{PDF_SHA}</code></dd>",
        f"<dt>实际热回放代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>作者仓库提交 / 树</dt><dd><code>{COMMIT}</code> / <code>{TREE}</code></dd>",
    ]
    for name, sha in SOURCE_PINS.items():
        parts.append(f"<dt>{_h(name)} SHA-256</dt><dd><code>{sha}</code></dd>")
    parts.extend(
        [
            "</dl><p>67320 原始行；第33589行时间重置，两个记录块独立处理；"
            "25684 重复时间戳行，不假设隐含子时钟。4458 原始负净功率行，不将其静默抹去。"
            "额外标志位语义、测量校准与起始真实温度未知。"
            "独立计算均从25°C开始，Rθ=1.23 K/W、Cθ=32 J/K。</p>",
            "<h4>两个原始记录块（每块只计一次）</h4>",
            "<table><thead><tr><th>块</th><th>原始行</th><th>唯一时刻</th><th>重复行</th>"
            "<th>全块时长 s</th><th>映射合法时刻</th><th>连续段数</th><th>合法区间 s</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a in rows[::2]:
        parts.append(
            f"<tr><td>{a['block']}</td><td>{a['raw_rows']}</td><td>{a['unique_timestamps']}</td>"
            f"<td>{a['duplicate_rows']}</td><td>{a['raw_duration_s']:.3f}</td>"
            f"<td>{a['all_inside_timestamp_count']}</td><td>{a['map_valid_segment_count']}</td>"
            f"<td>{a['map_valid_duration_s']:.3f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>全块净功率代理：不是有效实测温度</h4>",
            "<p>P=Vdc·Idc−τω 是电源到轴的净功率代理，并非已辨识的绕组热损耗。"
            "保留有符号输入，并单列归零负值的敏感性分支；重复时间戳按均值或末次处理。"
            "全块代理数值可能很高，不能作为电机实际温度，也不能当成热模型已获硬件确认。</p>",
            "<table><thead><tr><th>块 / 去重</th><th>负功率时刻</th><th>有符号能量 kJ</th>"
            "<th>截零能量 kJ</th><th>有符号代理峰 °C</th><th>截零代理峰 °C</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a in rows:
        s, c = a["raw_signed"], a["raw_nonnegative"]
        m = "平均" if a["method"] == "mean" else "末次"
        parts.append(
            f"<tr><td>{a['block']} / {m}</td><td>{a['negative_group_count']}</td>"
            f"<td>{s['input_energy_j'] / 1000:.3f}</td><td>{c['input_energy_j'] / 1000:.3f}</td>"
            f"<td>{s['peak_temperature_c']:.3f}</td><td>{c['peak_temperature_c']:.3f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>同一合法区间的能量比较及最长连续片段</h4>",
            "<p>映射域仅含该时间戳所有原始点都在作者查表矩形内的连续正时间间隔。"
            "不外推、补洞、串接不同块或跨越非法点；各连续段单独初始化25°C。"
            "能量列累加所有合法片段，温度列仅取最长片段，不可互相解释为整块温度。</p>",
            "<table><thead><tr><th>块 / 去重</th><th>同区间有符号 kJ</th><th>截零 kJ</th>"
            "<th>查表loss kJ</th><th>查表输入−轴 kJ</th><th>最长 s</th>"
            "<th>有符号峰 °C</th><th>截零峰 °C</th><th>loss峰 °C</th>"
            "<th>表输入−轴峰 °C</th><th>作者等步近似峰 °C</th></tr></thead><tbody>",
        ]
    )
    for a in rows:
        e, b = a["compared_segment_energy_j"], a["longest_valid_segment"]
        m = "平均" if a["method"] == "mean" else "末次"
        parts.append(
            f"<tr><td>{a['block']} / {m}</td><td>{e['raw_signed'] / 1000:.3f}</td>"
            f"<td>{e['raw_nonnegative'] / 1000:.3f}</td><td>{e['map_loss'] / 1000:.3f}</td>"
            f"<td>{e['map_input_minus_shaft'] / 1000:.3f}</td><td>{b['duration_s']:.3f}</td>"
            f"<td>{b['raw_signed']['peak_temperature_c']:.3f}</td>"
            f"<td>{b['raw_nonnegative']['peak_temperature_c']:.3f}</td>"
            f"<td>{b['map_loss']['peak_temperature_c']:.3f}</td>"
            f"<td>{b['map_input_minus_shaft']['peak_temperature_c']:.3f}</td>"
            f"<td>{b['author_even_filter']['peak_temperature_c']:.3f}</td></tr>"
        )
    proxies = [a[k] for a in rows for k in ("raw_signed", "raw_nonnegative")]
    max_error = max(a["native_exact_max_k"] for a in proxies)
    max_balance = max(a["energy_balance_max_j"] for a in proxies)
    parts.append(
        "</tbody></table><p>459400 原生 RK4 热积分区间；"
        "实际时钟线性输入解析参考的最大差 "
        f"{max_error:.3e} K；"
        "全块热平衡最大残差 "
        f"{max_balance:.3e} J；"
        f"独立查表插值最大差 {r['map_interpolation_max_w']:.3e} W。"
        "作者原始温度记录、真实初始热状态、完整测功机标定和物理独立验证仍缺。"
        "<strong>完整原论文数值接受及独立硬件门槛未通过。</strong></p></div>"
    )
    return "".join(parts)
