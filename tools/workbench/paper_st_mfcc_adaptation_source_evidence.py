"""Private source-display and conditional two-hold ST-MFCC adaptation evidence."""

# ruff: noqa: E501
import json
from pathlib import Path

from benchmarks import st_mfcc_adaptation_source as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = m.DOI
CODE_SHA = "37ed6b8132f0430b473cb25f1a3d7f57f000d56b34d0d10b032a88189819910d"
RESULT_SHA = "3996467167741197b8e4d78fa8aec1b988cb3a8a7e1e83930d127c4bae57a228"
ENTRY = "benchmarks/frontier_delay_audit.py"
ROW_SHA = "02f6f14a6cf978ef0b767ecba80687d1ba0d034c34faa746b32f5320f5186b88"


def load_st_mfcc_adaptation_projection(result_path, result_sha, pdf_path, catalog_row):
    require(result_sha == RESULT_SHA, "reviewed ST-MFCC aggregate required")
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "frontier_dec30"
        and catalog_row.get("entrypoint", {}).get("path") == ENTRY
        and catalog_row["entrypoint"].get("sha256") == m.PINS[ENTRY],
        "canonical ST-MFCC identity differs",
    )
    m.check(pdf_path)
    require(m.sha(Path(m.__file__).read_bytes()) == CODE_SHA, "reviewed ST-MFCC code differs")
    p = Path(result_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == 15503,
        "exact local ST-MFCC aggregate required",
    )
    raw = p.read_bytes()
    require(m.sha(raw) == RESULT_SHA, "ST-MFCC aggregate digest differs")
    z = json.loads(raw)
    require(
        z["schema"] == "oeal.st-mfcc-adaptation-source/1"
        and z["doi"] == DOI
        and z["source_sha256"] == m.PDF_SHA
        and z["source_images"] == {str(k): list(v) for k, v in m.IMAGES.items()}
        and z["core_sha256"] == m.PINS
        and z["code_sha256"] == CODE_SHA
        and z["strict_source_intake"]["status"] == "rejected"
        and z["strict_source_intake"]["text_sha256"] == m.TEXT_SHA
        and z["full_acceptance"] is False
        and z["independent_hardware"] is False,
        "ST-MFCC source scope differs",
    )
    f, n = z["figure5"], z["two_holds"]
    require(
        len(f["alpha_bands"]) == 12
        and len(f["visible_reference_pulse_counts"]) == 9
        and all(q["visible_groups"] == 145 for q in f["visible_reference_pulse_counts"])
        and n["actual_native_holds"] == 20
        and len(n["rows"]) == 10,
        "ST-MFCC figure/native inventory differs",
    )
    return {"figure": f, "native": n, "table3": z["table3_source_step_cycles"]}


def render_local_st_mfcc_adaptation(p):
    f, n = p["figure"], p["native"]
    out = [
        '<section class="local-paper-evidence" data-local-evidence="st-mfcc-adaptation-source">',
        "<h4>ST-MFCC · 原Fig5自适应状态与两拍分母核验</h4>",
        "<p>2025-11-20正式出版13页，CC BY4.0。源PDF通用输入拒绝第3页8个原始控制字符，不更改通用门槛；此为独立精确源核验。原Fig5两个精确嵌入图块只读取显示数值，未重构图。原始6,000周期条件历史保留、不重跑。</p>",
        f"<p>源PDF <code>{m.PDF_SHA}</code><br>原提取文本 <code>{m.TEXT_SHA}</code><br>源图原编码/像素 <code>{m.IMAGES[318][2]}</code>/<code>{m.IMAGES[318][3]}</code><br><code>{m.IMAGES[319][2]}</code>/<code>{m.IMAGES[319][3]}</code><br>审核代码 <code>{CODE_SHA}</code><br>结果 <code>{RESULT_SHA}</code></p>",
        "<h5>原Fig5显示级alpha区间（非统计置信区间）</h5><table><thead><tr><th>参考位置</th><th>像素护栏</th><th>αc显示区间</th></tr></thead><tbody>",
    ]
    for q in f["alpha_bands"]:
        lo, hi = q["alpha_interval"]
        out.append(
            f"<tr><td>{q['label']}</td><td>±{q['guard_px']}</td><td>[{lo:.6f}, {hi:.6f}]</td></tr>"
        )
    out += [
        "</tbody></table>",
        f"<p>9组黑色参考墨迹阈值/孔径均识别145组可见脉冲峰。若每峰来自不同100µs控制时刻，其最小跨度{f['conservative_min_distinct_peak_span_ms']:.1f}ms，与印刷1.5ms不兼容；显示时钟、抽稀或采样语义未知，不判定作者真实采样错误。五个正α区间互不重叠，不能由未经滤波的常数kα直接符号输出单独产生。实际累加、初始化与滤波规则未知。尾部同时容纳名义α111.111与精确恒压有效α110.129，不从显示推定更新规则。</p>",
        "<h5>10个实际两拍条件（20个原生保持）</h5><table><thead><tr><th>αc</th><th>参考A</th><th>条件指令V</th><th>Table1 Euler A</th><th>原生A</th><th>Euler/精确符号</th><th>直接输出/单位kα (Euler/精确)</th><th>归一化相反更新方向 (Euler/精确)</th></tr></thead><tbody>",
    ]
    for q in n["rows"]:
        out.append(
            f"<tr><td>{q['alpha_c']:.6f}</td><td>{q['reference_a']:+.1f}</td><td>{q['command_v']:.6f}</td><td>{q['table1_euler_second_a']:.6f}</td><td>{q['native_second_a']:.6f}</td><td>{q['euler_error_sign']}/{q['exact_error_sign']}</td><td>{q['direct_output_per_unit_kalpha']:.0f}/{q['direct_exact_output_per_unit_kalpha']:.0f}</td><td>{q['polarity_normalized_negative_direction']}/{q['polarity_normalized_negative_exact_direction']}</td></tr>"
        )
    residual = max(q["independent_endpoint_error_a"] for q in n["rows"])
    out += [
        "</tbody></table>",
        f"<p>源Table1 αm/αc：较小αc产生正脉冲超调，与相邻原文陈述相反。条件静止、零初态/首拍零电压：独立解析RL有效系数{n['exact_effective_alpha']:.6f}，端点残差最大{residual:.3e} A；指令33.333V的母线可达性未知，不假定限幅。直接符号为0或负时不能作正物理除数。正累加方向对正脉冲反向，负脉冲符号翻转；极性归一化相反方向仅数学方向，不是作者公布增益/累加器或闭环证明。</p>",
        "<h5>源Table3步数标签（不作仿真验收）</h5><table><thead><tr><th>条件</th><th>DPCC</th><th>SMO-DPCC</th><th>ST-MFCC</th></tr></thead><tbody>",
    ]
    for key, vals in p["table3"].items():
        # Exact pinned aggregate values contain only known source labels.
        cells = ["&gt;15" if v == ">15" else str(v) for v in vals]
        out.append(
            f"<tr><td>{key}</td><td>{cells[0]}</td><td>{cells[1]}</td><td>{cells[2]}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>源k1/k2/kα、实际母线、观测器实现与时序、原始波形均缺失；无全作者算法或独立硬件确认。云回滚后源码格式改变，重建复验20保持，除代码哈希外全部原聚合数值逐项完全一致；不宣称原代码字节相同。</p></section>",
    ]
    return "".join(out)
