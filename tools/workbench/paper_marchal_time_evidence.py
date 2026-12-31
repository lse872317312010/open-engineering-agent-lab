"""Opt-in Marchal actual author-log timing and offline-processing aggregate only."""

import hashlib
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require
from tools.workbench.paper_marchal_load_torque_evidence import ASSETS, COMMIT

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1177/17298806241228371"
ROW_SHA = "93f9f80d6c874987439b428d6b7eeab64cc2c832634778e64450ba4b9267a110"
MANIFEST_SHA = "72968713c1d2e255f25df62e7d4fc21069ff0978c1a9ee52ca68590419038e52"
CODE_SHA = "e7bdefc8833ad2befd8eeaf4c84620034673abe9e0322995b6ff9dcf6b4d1fb3"
RESULT_SHA = "89abdff276a927b3cde33863ecbe67dc533ffe56085cb93096fff8466ca504c5"
RESULT_BYTES = 58144
ENTRY = "benchmarks/marchal_time_alignment.py"
ANALYSIS = "elastic_actuation_arm/calibration/optimisation/analysis/sim2real.py"
ANALYSIS_SHA = "a3504fb089380654e9122bed69408537adefbfee838c1c0e8e207f19f0b3a2e7"
ANALYSIS_BLOB = "fcafdd1c0722cacc5ad885e36ccb157363951430"
PINS = {
    "benchmarks/frontier_marchal_load_torque.py": (
        "3c13162abaa8f142cdd1ac9f029d8fee777afa634f48f4268bed9a5b59205f95"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "benchmarks/frontier_qu_double_position.py": (
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
}
METRICS = {
    "rawload_nearest_pair_minus_cubic_Nm": "配对最近 vs 各自三次插值",
    "nonlinear_interpolation_order_difference_Nm": "非线性估计前/后插值",
    "wrong_common_clock_difference_Nm": "错误共同时间轴",
    "raw_vs_offline_smoothed_load_Nm": "原始 vs 离线平滑",
    "wrong_uniform_dt_load_Nm": "固定6ms梯度 vs 实际非均匀梯度",
    "smooth_vs_raw_cubic_absolute_window_Nm": "绝对时窗平滑 vs 原始",
}


def _aggregate(r):
    require(
        r["doi"] == DOI
        and r["author_commit"] == COMMIT
        and r["source_asset_hashes"] == (ASSETS | {ANALYSIS: ANALYSIS_SHA})
        and r["analysis_git_blob"] == ANALYSIS_BLOB
        and r["code_dependencies"] == PINS
        and r["runner_sha256"] == CODE_SHA
        and r["runtime"] == {"numpy": "2.3.5", "scipy": "1.17.0"}
        and r["source_experiments"] == 8
        and r["source_raw_rows"] == 152212
        and r["paired_grid_count"] == 79999
        and r["native_load_evaluations"] == 464422
        and r["common_overlap_grid_s"] == 0.006
        and r["offline_savgol_window_samples"] == 499
        and r["offline_savgol_polynomial_order"] == 3
        and r["source_measured_load_torque_rows"] == 0
        and r["source_simulation_rows"] == 0
        and r["source_analysis_wrapper_verified"] is False
        and r["data_license_unconfirmed"] is True
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Marchal reviewed timing/source scope differs",
    )
    s = r["summary"]
    ex = r["experiments"]
    rows = [j for e in ex for j in e["per_joint"]]
    require(
        [e["experiment"] for e in ex] == [1, 3, 4, 6, 7, 9, 10, 12]
        and len(rows) == 16
        and all([j["joint"] for j in e["per_joint"]] == [2, 3] for e in ex)
        and sum(e["grid_count"] for e in ex) == 79999
        and sum(j["rows"] for j in rows) == 152212
        and s["paired_joint_query_count"] == 159998
        and s["paired_future_joint_queries"] == sum(j["paired_future"] for j in rows) == 78686
        and s["paired_vs_individual_nearest_different"]
        == sum(j["paired_diff_independent_nearest_count"] for j in rows)
        == 24733
        and s["paired_L1_exact_tie_queries"]
        == sum(e["exhaustive_L1_exact_tie_count"] for e in ex)
        == 816
        and s["absolute_relative_window_membership_difference"] == 16
        and set(s["max_by_metric"]) == set(METRICS)
        and s["offline_future_half_span_s"][1] > 1.94
        and s["native_reference_max_Nm"] < 1e-10
        and all(a < 1e-10 for a in r["independent_cubic_max_by_port"].values()),
        "Marchal timing counts or negative evidence differs",
    )
    return dict(summary=s, experiments=ex, cubic=r["independent_cubic_max_by_port"])


def load_marchal_time_projection(result_path, result_sha, source_root, catalog_row, manifest_row):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Marchal catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Marchal timing aggregate required")
    path = Path(result_path).absolute()
    data = _file(path.parent, path.name).read_bytes()
    require(
        len(data) == RESULT_BYTES and _digest(data) == RESULT_SHA, "Marchal timing bytes differ"
    )
    r = json.loads(data)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == data,
        "noncanonical Marchal aggregate",
    )
    root = Path(source_root).absolute()
    require(root.resolve() == root and root.is_dir(), "canonical operator-local source required")
    for name, digest in (ASSETS | {ANALYSIS: ANALYSIS_SHA}).items():
        raw = _file(root, name).read_bytes()
        require(_digest(raw) == digest, "Marchal private source asset differs")
        if name == ANALYSIS:
            require(
                hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == ANALYSIS_BLOB,
                "Marchal analysis blob differs",
            )
    for name, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Marchal exact code pin differs")
    return _aggregate(r)


def _nm(m):
    return f"{m['rms']:.4f} / {m['peak']:.4f}"


def render_local_marchal_time(p):
    s = p["summary"]
    c = p["cubic"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="marchal-time-alignment">',
        "<h4>Marchal et al. · 实际作者日志的时标、非线性插值及离线处理差异</h4>",
        "<p>精确原作者提交、16份原始肩/肘关节日志（8个实验）、已有解析及扭矩算式"
        "和分析脚本共19项哈希核对。原机构论文在线内容曾核对，未核对PDF字节。"
        "日志仅为实测执行器扭矩及运动学；源数据许可未明确，操作者私有输入，"
        "无原文件、原代码、路径和逐拍记录再分发。"
        "不把无传感器负载估计当成独立负载测量。</p>",
        f"<p>作者提交 <code>{COMMIT}</code><br>分析脚本 <code>{ANALYSIS_SHA}</code><br>"
        f"运行器 <code>{CODE_SHA}</code><br>冻结聚合 <code>{RESULT_SHA}</code></p>",
        "<h5>原始标定日志时标与配对规则</h5>",
        "<p>标定解析以两关节最晚首样时刻为共同t₀，各列保留原时间轴；"
        "配对最近选择按两关节时间差绝对值之和，前进扫描，相等选后者。"
        "仅在本次声明的6ms共同交集网格验证，不是作者原仿真查询时刻。"
        "79,999个配对查询的扫描结果全部与独立全搜索一致，其中816个确切并列。"
        "159,998个关节查询中24,733个索引不同于各自最近点，78,686个选择了查询后的样值，"
        f"年龄区间[{s['paired_age_range_s'][0]:.6f},{s['paired_age_range_s'][1]:.6f}]s。"
        "这是离线对齐，不是实时因果估计。各关节三次插值按自身时间，保留错误共同轴反例，"
        "同时比较先非线性负载估计后插值与先插值后估计。</p>",
        "<h5>分析脚本与标定解析分开</h5>",
        "<p>分析脚本明确Savitzky–Golay窗口 int(3//0.006)=499 样点、三阶多项式；"
        "平滑执行器扭矩和角速度，在原始非均匀时间轴上重新计算梯度，再平滑角加速度。"
        "已知同一作者提交的负载算式用于条件组合；分析的add_load_torque包装层缺失，"
        "不假装运行完整原作者分析。"
        f"实际中心窗跨度{s['offline_window_span_s'][0]:.6f}–"
        f"{s['offline_window_span_s'][1]:.6f}s，未来半窗"
        f"{s['offline_future_half_span_s'][0]:.6f}–{s['offline_future_half_span_s'][1]:.6f}s。"
        "窗口依赖未来样值，不可直接作为在线滤波。"
        "作者代码的5&lt;t&lt;55筛选用于仿真数据；本次仅应用于声明的比较网格。"
        "相对t₀与原绝对时窗计数相等、成员合计16个不同；未获仿真日志，不能重算原NRMSE。</p>",
        "<h5>静态估计对照 · 差异不是原论文误差</h5>",
        "<table><thead><tr><th>加工条件差分</th><th>单关节文件最大RMS Nm</th>"
        "<th>最大绝对差 Nm</th></tr></thead><tbody>",
    ]
    for k, label in METRICS.items():
        m = s["max_by_metric"][k]
        parts.append(
            f"<tr><td>{label}</td><td>{m['max_single_joint_file_rms']:.6f}</td>"
            f"<td>{m['peak']:.6f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>464,422次编译静态负载估计算式求值，分别为原始、离线平滑"
            "和插值端口；不是原生动力学步数。"
            f"独立算式最大差{s['native_reference_max_Nm']:.3e}Nm；"
            f"独立三次插值最大差扭矩{c['torque_Nm']:.3e}Nm、"
            f"角速度{c['velocity_rad_s']:.3e}rad/s、"
            f"角加速度{c['acceleration_rad_s2']:.3e}rad/s²。"
            "源滤波的独立多项式及非均匀梯度数值校验并不证明负载真值。</p>",
            "<h5>16个实际关节文件 · RMS / 峰值 Nm</h5>",
            "<table><thead><tr><th>实验/关节</th><th>记录数</th><th>未来样值/查询</th>"
            "<th>配对最近 vs 插值</th><th>错误共同轴</th><th>算式顺序</th>"
            "<th>平滑 vs 原始</th><th>固定时标梯度</th></tr></thead><tbody>",
        ]
    )
    for e in p["experiments"]:
        for j in e["per_joint"]:
            parts.append(
                f"<tr><td>{e['experiment']} / {j['joint']}</td><td>{j['rows']}</td>"
                f"<td>{j['paired_future']}/{j['grid_count']}</td>"
                f"<td>{_nm(j['rawload_nearest_pair_minus_cubic_Nm'])}</td>"
                f"<td>{_nm(j['wrong_common_clock_difference_Nm'])}</td>"
                f"<td>{_nm(j['nonlinear_interpolation_order_difference_Nm'])}</td>"
                f"<td>{_nm(j['raw_vs_offline_smoothed_load_Nm'])}</td>"
                f"<td>{_nm(j['wrong_uniform_dt_load_Nm'])}</td></tr>"
            )
    parts.append(
        "</tbody></table><p>152,212原记录与处理敏感度，仅说明定时/对齐/离线平滑会改变"
        "派生负载值。没有源独立负载传感器真值、仿真记录、完整作者代码包装或动力学"
        "校准求解结果；不能从这些差值推断作者模型错误、优化器效果、论文NRMSE或硬件验收。"
        "不改变既有目录状态。</p></section>"
    )
    return "".join(parts)
