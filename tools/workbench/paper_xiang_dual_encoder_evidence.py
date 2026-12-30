"""Private Xiang/Chen/Jiang collaborative robot dual-encoder evidence."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/app15052548"
ENTRY = "benchmarks/frontier_xiang_dual_encoder.py"
CODE_SHA = "3fdf6bfc97b236e0454d9d9fda7ee49e0744751a1a9f270eb9d863cbfb78acf1"
RESULT_SHA = "ddfd053463d7fe3bfa550353280187a4d8cddac50015b9d1dfa13472e8a0da35"
PDF_SHA = "2799b27617e29d88c50a7c86d107fc6dc8b44cbe13f1149e2d521cc7d8af0d10"
PDF_BYTES = 4471704
URL = (
    "https://mdpi-res.com/d_attachment/applsci/applsci-15-02548/article_deploy/applsci-15-02548.pdf"
)


def load_xiang_dual_encoder_projection(result_path, result_sha, pdf_path, catalog_row):
    e = catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "frontier_dec30"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(e, dict)
        and e.get("path") == ENTRY
        and e.get("module") == "benchmarks.frontier_xiang_dual_encoder",
        "Xiang dual encoder catalog identity differs",
    )
    require(
        e.get("sha256") == CODE_SHA == _digest(_file(ROOT, ENTRY).read_bytes()),
        "Xiang dual encoder source code differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Xiang dual encoder aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Xiang dual encoder aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_url"] == URL
        and r["source_total_Kt_unit_unresolved"] is True
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Xiang dual encoder reviewed scope differs",
    )
    pdf = Path(pdf_path).absolute()
    # Exact PDF is larger than the shared small-artifact limit.
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == PDF_BYTES
        and _digest(pdf.read_bytes()) == PDF_SHA,
        "Xiang dual encoder original PDF differs",
    )
    rows = r["source_fig11"]
    lo, hi = r["reducer_rms_box_reduction_percent"]
    require(
        [(a["mode"], a["reducer_color"], a["motor_color"]) for a in rows]
        == [("single", "red", "blue"), ("dual", "blue", "red")]
        and lo < 0 < hi
        and r["source_fig11"][1]["reducer"]["peak_abs_box_rpm"][1] > 4
        and r["native_clock"]["native_steps"] == 1000
        and r["native_clock_fine"]["native_steps"] == 2000
        and r["native_clock_fine"]["native_max_error"] < r["native_clock"]["native_max_error"]
        and r["native_clock"]["skew_12p8us_exact_envelope"] > 0,
        "Xiang dual encoder original comparison/negative differs",
    )
    return dict(report=r, pdf_sha=PDF_SHA, code_sha=CODE_SHA, result_sha=result_sha)


def render_local_xiang_dual_encoder(p):
    r = p["report"]
    rows = r["source_fig11"]
    n, fine = r["native_clock"], r["native_clock_fine"]
    lo, hi = r["reducer_rms_box_reduction_percent"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Xiang/Chen/Jiang 2025 · 协作机器人双编码器抑振</h4>",
        "<p>独立来源 10.3390/app15052548，不是原24篇中的 Xiang 逆变器非线性论文。"
        "原文19页，Fig.11 原始实验显示的颜色标签交换：单编码器控制时减速器红色、电机蓝色；"
        "双编码器控制时减速器蓝色、电机红色。仅统计可见图形，不代表原始样本。"
        "240dpi，横向±2px邻列，纵向±1.5px及轴锚±1px；缺失不填充。"
        "误差相对500rpm命令而非去均值方差；图形区间非统计置信区间。</p><dl>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>实验入口 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<table><thead><tr><th>反馈</th><th>端口/颜色</th><th>可见列/要求列</th>"
        "<th>RMS中心 rpm</th><th>RMS图形区间 rpm</th><th>峰值中心 rpm</th>"
        "<th>峰值图形区间 rpm</th></tr></thead><tbody>",
    ]
    for a in rows:
        for side in ("reducer", "motor"):
            s = a[side]
            mode = "单" if a["mode"] == "single" else "双"
            port = "减速器" if side == "reducer" else "电机"
            color = "红" if a[side + "_color"] == "red" else "蓝"
            x, y = s["rms_box_rpm"]
            z, w = s["peak_abs_box_rpm"]
            parts.append(
                f"<tr><td>{mode}</td><td>{port}/{color}</td>"
                f"<td>{s['points']}/{s['requested']}</td>"
                f"<td>{s['rms_center_rpm']:.5f}</td><td>[{x:.5f}, {y:.5f}]</td>"
                f"<td>{s['peak_abs_center_rpm']:.5f}</td><td>[{z:.5f}, {w:.5f}]</td></tr>"
            )
    parts.extend(
        [
            "</tbody></table>",
            f"<p>减速器RMS中心下降 {r['reducer_rms_center_reduction_percent']:.4f}%，"
            f"独立图形包络 [{lo:.4f}, {hi:.4f}]% 跨零，不能独立确认完整记录的降幅。"
            "双编码器减速器峰值中心3.66379rpm，图形上界5.06466rpm，未认证原文±4rpm表述。"
            f"错误地固定跟踪红色得到 {r['wrong_same_red_color_reduction_percent']:.4f}% ，"
            "但混入了双编码器方案的电机端，不能用于减速器比较。不认定作者错误。</p>",
            "<h4>Table 1 与 Eq.7–9：条件共坐标弹性子模型</h4>",
            f"<p>J₁=2.46e−4、J₂=1.15e−3kg·m²，Ks=394Nm/rad。"
            f"共坐标无阻尼自由模态 {n['frequency_Hz']:.6f}Hz，"
            f"反谐振 {n['antiresonance_Hz']:.6f}Hz；不假设原文真实机械减速比。</p>",
            "<table><thead><tr><th>步长</th><th>原生RK4步数</th><th>独立解析最大数字差</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a in (n, fine):
        parts.append(
            f"<tr><td>{1e6 * a['step_s']:.0f}µs</td><td>{a['native_steps']}</td>"
            f"<td>{a['native_max_error']:.6e}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>差为角度(rad)、速度(rad/s)单状态坐标的最大绝对数值差，"
            "非混合量纲物理范数。惯量加权同步速度抵消条件自由模态；"
            "并非原论文推荐的0.7/0.3闭环权重。"
            f"假设存在12.8µs时标偏差，单位相对速度激励的独立残余上界 "
            f"{n['skew_12p8us_exact_envelope']:.9f}rad/s；"
            f"3.2µs时为 {n['skew_3p2us_exact_envelope']:.9f}rad/s。</p>",
            "<p>原文2.5MHz/12.8µs对应32时钟，100µs周期串行双帧耗时25.6µs，"
            "名义剩余74.4µs；假定10MHz为6.4/93.6µs。"
            "串行传输时间不等于物理采样偏差；剩余时间也没有计入全部处理和PWM装载。"
            "Table 1 Kt=100的量纲列为0，Eq.2/3时间常数与Sec.8积分参数的对应未确认。"
            "未取得原始数据、真实标定、控制器完整闭环或独立硬件验证。</p></div>",
        ]
    )
    return "".join(parts)
