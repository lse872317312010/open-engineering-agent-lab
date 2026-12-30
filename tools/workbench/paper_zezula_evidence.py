"""Operator-local, aggregate-only Zezula actual paired-log evidence projection."""

import json
import math
from pathlib import Path

from benchmarks import frontier_zezula_fault as z
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = z.DOI.lower()
ENTRY = "benchmarks/frontier_zezula_fault.py"
ROOT = Path(z.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "685152875b1819b2b6cd2e93f9aca07dee6bf1be9c54f68480cbdd486460e049"
CHANNELS = ("Pin", "Pseg", "Pout")
RESIDUALS = {
    "true_sigma": "已知 6/25 匝间短路比例",
    "estimated_sigma": "记录估计严重度",
    "swapped_trig_negative": "交换正弦/余弦（负对照）",
    "reversed_sign_negative": "反向符号（负对照）",
}


def _json(raw):
    def unique(items):
        obj = {}
        for key, value in items:
            require(key not in obj, "duplicate Zezula JSON key")
            obj[key] = value
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Zezula result JSON",
    )
    return obj


def _finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def _close(a, b):
    return _finite(a) and _finite(b) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)


def load_zezula_projection(result_path, result_sha, source_root, catalog_row):
    """Check exact reviewed aggregate and source bytes, without optional MCOS decode."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Zezula result identity required")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and entry is not None
        and entry["path"] == ENTRY,
        "catalog does not bind reviewed Zezula entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(entry["sha256"] == code_sha, "reviewed Zezula entrypoint bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Zezula aggregate result identity differs")
    report = _json(raw)
    require(
        report["source"] == z.DOI
        and report["dataset"] == z.DATASET
        and report["author_preprint"] == z.SOURCE
        and report["hardware_acceptance"] is False
        and report["original_full_algorithm_acceptance"] is False,
        "Zezula source/run/scope identity differs",
    )
    source_root = Path(source_root).absolute()
    require(
        source_root.is_dir() and source_root.resolve() == source_root,
        "linked or invalid Zezula source root",
    )
    # Verify exact bytes; do not import matio, run source code, or redisplay raw samples.
    z.verify_inputs(source_root)
    model = report["model"]
    descs = [z.compile_fault(rsc).description for rsc in z.RSC]
    require(
        model["model_hashes"] == [document_hash(desc) for desc in descs]
        and model["cases"] == 4
        and model["ticks"] == 640
        and 0 <= model["max_abs_A"] < 1e-12
        and model["wrong_epoch_max_A"] > 0.1,
        "Zezula compiled model/negative reference differs",
    )
    comp = report["source_comparison"]
    require(
        comp["scope"]
        == "one author's paired Fig5 condition; independent chosen windows, not hardware repeat"
        and comp["windows_s"] == [[18.5, 19.5], [26.5, 27.5]]
        and set(comp["paired_runs"]) == {"comp", "flt"},
        "Zezula paired window identity differs",
    )
    runs = comp["paired_runs"]
    for key, fault_time, start in (
        ("comp", 20.0745, 0.00465453184310638),
        ("flt", 20.0777, 0.0027731507877799544),
    ):
        run = runs[key]
        require(_close(run["detected_fault_s"], fault_time), "Zezula fault epoch differs")
        for name in CHANNELS:
            row = run[name]
            analyzer = name != "Pout"
            n = 20 if analyzer else 10000
            require(
                set(row) == {"counts", "first_s", "means_W", "period_s"}
                and row["counts"] == [n, n]
                and _close(row["first_s"], start if analyzer else 0.0)
                and _close(row["period_s"], 0.05 if analyzer else z.TS)
                and len(row["means_W"]) == 2
                and all(_finite(v) and v >= 0 for v in row["means_W"]),
                "Zezula channel clock/window differs",
            )
        require(
            0 < run["eq2_issued_voltage_one_step_rms_A"] < run["eq2_zero_order_baseline_rms_A"],
            "Zezula Eq2 residual/persistence differs",
        )
        eq3 = run["eq3_rms_A"]
        require(
            set(eq3) == set(RESIDUALS)
            and all(len(v) == 2 and all(_finite(x) and x >= 0 for x in v) for v in eq3.values())
            and max(eq3["true_sigma"]) < 0.08
            and min(eq3["swapped_trig_negative"]) > 0.65
            and min(eq3["reversed_sign_negative"]) > 0.65,
            "Zezula Eq3 residual/negative witness differs",
        )
        angle = run["angle_clock"]
        require(
            0 <= angle["max_unit_norm_error"] < 1e-6
            and angle["median_angle_speed_rad_s"] > 1300
            and abs(angle["median_angle_speed_rad_s"] - angle["mean_recorded_speed_rad_s"]) < 2,
            "Zezula angle/timebase witness differs",
        )
    for name in ("Pin", "Pseg"):
        d = [runs[k][name]["means_W"][1] - runs[k][name]["means_W"][0] for k in ("comp", "flt")]
        require(
            d[1] > d[0] > 0 and _close(comp["reduction_percent"][name], 100 * (1 - d[0] / d[1])),
            "Zezula paired mitigation algebra differs",
        )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        source_hashes={name: pin[1] for name, pin in z.PINS.items()},
        descs=descs,
        model=model,
        comparison=comp,
    )


def render_local_zezula(p):
    """Private aggregate means and residuals; no raw sample or invented trace."""
    comp = p["comparison"]
    runs = comp["paired_runs"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Zezula 三相 PMSM 匝间短路缓解</h4>",
        "<p>已核对作者公开 arXiv v1（非 IEEE VOR）、Zenodo v1 中实际选定 MAT/MLX "
        "文件及严格 JSON。源数据曾由 BSD-3-Clause mat-io 1.0.1 解码具名 MCOS "
        "timeseries；此页仅核验文件字节和既有汇总，不重新解码、不执行作者脚本、"
        "不绘制未记录的波形。作者硬件记录不等于 OEAL 独立硬件复验。</p>",
        "<p>原图 Fig. 5 中列：6/25 匝、1400 电角 rad/s、1 N·m，补偿/未补偿成对运行。"
        "原始时间窗独立选为 [18.5, 19.5) s 和 [26.5, 27.5) s，非作者确认统计窗。</p><dl>",
        f"<dt>可信结果摘要</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码摘要</dt><dd><code>{_h(p['code_sha'])}</code></dd></dl>",
        "<details><summary>实际核对三份源文件 SHA-256（非整 ZIP）</summary><dl>",
    ]
    for name, digest in sorted(p["source_hashes"].items()):
        parts.append(f"<dt>{_h(name)}</dt><dd><code>{_h(digest)}</code></dd>")
    parts.append("</dl></details><h4>结构 · Eq. (2) 状态推进 / Eq. (3) 电流构成</h4>")
    desc = p["descs"][0]
    parts.append(
        f"<p>生成节点 <code>{_h(desc['id'])}</code>；旧状态 f(k) 参与本周期电流构成，"
        "f(k+1) 独立更新。四个 Table I 短路电阻共 640 合成编译步；"
        f"独立标量解最大差 {_h(p['model']['max_abs_A'])} A，"
        f"错误采样时序最大差 {p['model']['wrong_epoch_max_A']:.6f} A。</p>"
        "<details><summary>来源绑定方程与四个模型摘要</summary><ul>"
    )
    for eq in desc["equations"]:
        parts.append(
            f"<li><code>{_h(eq['name'])} = {_h(eq['expr'])}</code> ({_h(eq['unit'])})</li>"
        )
    for digest in p["model"]["model_hashes"]:
        parts.append(f"<li><code>{_h(digest)}</code></li>")
    parts.append("</ul></details><h4>实验 · 真实记录的窗口均值（W）</h4>")
    parts.append(
        "<p>Pin 为测得输入电功率；Pseg 作者重建局部电阻损耗，Pout 作者重建轴功率；"
        "不存在本文原始电压、转矩与温度独立复验。以下仅比较已记录窗口平均值。</p>"
        "<table><thead><tr><th>通道</th><th>补偿前窗</th><th>补偿后窗</th>"
        "<th>无补偿前窗</th><th>无补偿后窗</th><th>故障增量降幅</th></tr></thead><tbody>"
    )
    for name in CHANNELS:
        values = [x for k in ("comp", "flt") for x in runs[k][name]["means_W"]]
        cells = "".join(f"<td>{v:.6f}</td>" for v in values)
        pct = f"{comp['reduction_percent'][name]:.3f}%" if name in ("Pin", "Pseg") else "未计算"
        parts.append(f"<tr><th>{name}</th>{cells}<td>{pct}</td></tr>")
    parts.append(
        "</tbody></table><p>论文汇总约 23–36% 输入增量降低、18–27% 局部损耗增量降低。"
        "本选定窗口 Pin 略低于汇总下界，保留偏差，不调整时间窗以迎合结果。"
        "Pseg 的降幅不是实测温度降低，不外推全部工况。</p>"
        "<h4>时钟与负对照 · 保留非零误差</h4>"
        "<p>Pin/Pseg 分别为 994（补偿）/986（无补偿）条 50 ms 分析仪记录，"
        "与 500001 条 100 µs 控制记录（各运行）保持独立时基。"
        "每窗分析仪 20 点、控制 10000 点；不插值、不逐点跨时基对齐。</p><dl>"
    )
    for k, label in (("comp", "补偿"), ("flt", "无补偿")):
        run = runs[k]
        parts.append(
            f"<dt>{label} · 分析仪起点 {run['Pin']['first_s']:.9f} s</dt>"
            f"<dd>控制起点 0 s；可检测故障 {run['detected_fault_s']:.4f} s；"
            f"角度导数中位数 {run['angle_clock']['median_angle_speed_rad_s']:.3f} rad/s；"
            f"记录速度均值 {run['angle_clock']['mean_recorded_speed_rad_s']:.3f} rad/s</dd>"
        )
        parts.append(
            f"<dt>{label} Eq. (2) · 单步 RMS</dt>"
            f"<dd>指令电压模型 {run['eq2_issued_voltage_one_step_rms_A']:.6f} A；"
            f"保持上一步基线 {run['eq2_zero_order_baseline_rms_A']:.6f} A。"
            "最严重 Rsc4 假设；非实测端电压，不是完整闭环复现。</dd>"
        )
        for key, label2 in RESIDUALS.items():
            d, q = run["eq3_rms_A"][key]
            parts.append(f"<dt>{label} Eq. (3) · {label2}</dt><dd>d/q RMS {d:.6f}/{q:.6f} A</dd>")
    parts.append(
        "</dl><p>Eq. (3) 使用实测故障电流，但健康电流为作者估计，不是独立健康电流真值。"
        "方程子模块验证、原始作者单一工况汇总和 OEAL 独立硬件验证必须分开。"
        "完整控制器/闭环与独立硬件门槛仍未通过。</p></div>"
    )
    return "".join(parts)
