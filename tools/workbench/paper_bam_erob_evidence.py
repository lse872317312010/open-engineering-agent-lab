"""Operator-local aggregate projection of reviewed BAM eRob80:100 log replay."""

import json
import math
from pathlib import Path

from benchmarks import frontier_bam_erob as bam
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = bam.DOI.lower()
ENTRY = "benchmarks/frontier_bam_erob.py"
ROOT = Path(bam.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "bf72f75d8dcf28c883cfef369f89cd07a0ec8af65a859fdd0e0fce1d4d22bd71"
BRANCHES = (
    *((f"m{i}", "code_closed_goal", f"M{i} · 代码位置控制") for i in range(1, 7)),
    ("m6", "paper_old_velocity", "M6 · 论文旧速度积分"),
    ("m6", "measured_current", "M6 · 实测电流回放"),
    ("m6", "demand_not_current", "M6 · 错误需求量当电流"),
)


def _json(raw):
    def unique(items):
        obj = {}
        for key, value in items:
            require(key not in obj, "duplicate BAM JSON key")
            obj[key] = value
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical BAM result JSON",
    )
    return obj


def _num(x):
    return type(x) in (float, int) and math.isfinite(x)


def _close(a, b):
    return _num(a) and _num(b) and math.isclose(a, b, rel_tol=1e-11, abs_tol=1e-12)


def load_bam_erob_projection(result_path, result_sha, source_root, catalog_row):
    """Verify reviewed JSON, source pins and aggregate relations, without decoding tar."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed BAM result identity required")
    e = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and e is not None
        and e["path"] == ENTRY,
        "catalog does not bind reviewed BAM entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(e["sha256"] == code_sha, "reviewed BAM entrypoint bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "BAM aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == bam.DOI
        and r["source"] == bam.SOURCE
        and r["repository"] == bam.REPO
        and r["commit"] == bam.COMMIT
        and r["license_commit"] == bam.LICENSE_COMMIT
        and r["data_folder"] == bam.DATASET_URL
        and r["data_file"] == bam.DATASET_FILE
        and r["asset_sha256"] == {n: v[1] for n, v in bam.PINS.items()}
        and r["git_blobs"] == {n: v[2] for n, v in bam.PINS.items() if v[2]}
        and r["original_split_recovered"] is False
        and r["original_closed_loop_acceptance"] is False
        and r["independent_hardware_acceptance"] is False,
        "BAM source/run/scope identity differs",
    )
    source_root = Path(source_root).absolute()
    require(
        source_root.is_dir() and source_root.resolve() == source_root,
        "linked or invalid BAM source root",
    )
    bam.source_bytes(source_root)
    require(
        r["actual_logs"] == 60
        and r["samples"] == 360060
        and r["period_s"] == 0.001
        and r["mass_counts"] == {"3.1": 16, "8.2": 16, "12.7": 16, "14.92": 4, "19.6": 8}
        and r["kp_counts"] == {str(k): 15 for k in (10, 25, 50, 100)}
        and r["disabled_samples"] == 47989
        and r["measured_current_max_A"] > 13.6
        and r["current_vs_demand_max_difference"] > 10.8
        and r["fitted_R_absent"] is True
        and r["code_default_R_ohm"] == 2
        and SHA.fullmatch(r["compiler_sha"]),
        "BAM actual archive/port summary differs",
    )
    rows = r["results"]
    require(len(rows) == len(BRANCHES), "BAM branch count differs")
    for row, (m, mode, _) in zip(rows, BRANCHES, strict=True):
        trace = row["trace_mae_rad"]
        grouped = row["by_kp_mae_rad"]
        require(
            row["model"] == m
            and row["mode"] == mode
            and row["conditions"] == 60
            and row["ticks"] == 360000
            and len(trace) == 60
            and all(_num(x) and x >= 0 for x in trace)
            and _close(row["mae_rad"], math.fsum(trace) / 60)
            and set(grouped) == {"10", "25", "50", "100"}
            and all(_num(x) and x >= 0 for x in grouped.values())
            and _close(row["mae_rad"], math.fsum(grouped.values()) / 4)
            and 0 <= row["discrete_free_speed_excess_rad_s"] < 1e-12
            and 0 <= row["max_speed_rad_s"] < 100
            and 0 <= row["voltage_limit_ticks"] <= 360000
            and 0 <= row["signed_viscous_negative_budget_ticks"] <= 360000
            and 0 <= row["instantaneous_positive_friction_power_ticks"] <= 360000,
            "BAM branch aggregate differs",
        )
    b, m5, m6 = rows[0], rows[4], rows[5]
    compare = r["m6_vs_m1"]
    require(
        _close(compare["mean_mae_ratio"], b["mae_rad"] / m6["mae_rad"])
        and compare["improves"]
        == sum(a < c for a, c in zip(m6["trace_mae_rad"], b["trace_mae_rad"], strict=True))
        == 59
        and compare["worsens"]
        == sum(a > c for a, c in zip(m6["trace_mae_rad"], b["trace_mae_rad"], strict=True))
        == 1
        and compare["unchanged"] == 0
        and compare["m5_better_than_m6"]
        == sum(a < c for a, c in zip(m5["trace_mae_rad"], m6["trace_mae_rad"], strict=True))
        == 18
        and m5["by_kp_mae_rad"]["50"] < m6["by_kp_mae_rad"]["50"]
        and m6["compiler_probes"] == 1000
        and 0 <= m6["compiler_max_abs"] < 1e-12
        and m6["epoch_position_max_rad"] > 5e-5
        and m6["quadratic_gate_max_Nm"] > 4
        and m6["signed_viscous_negative_budget_ticks"] == 50488
        and m6["instantaneous_positive_friction_power_ticks"] == 34940
        and rows[6]["mae_rad"] > m6["mae_rad"]
        and rows[7]["mae_rad"] > 0.043
        and rows[8]["mae_rad"] > 0.042,
        "BAM comparative/negative summary differs",
    )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        source_hashes=r["asset_sha256"],
        samples=r["samples"],
        logs=r["actual_logs"],
        mass_counts=r["mass_counts"],
        kp_counts=r["kp_counts"],
        disabled=r["disabled_samples"],
        current_max=r["measured_current_max_A"],
        demand_diff=r["current_vs_demand_max_difference"],
        compare=compare,
        rows=[{k: v for k, v in a.items() if k != "trace_mae_rad"} for a in rows],
        compiler_sha=r["compiler_sha"],
    )


def render_local_bam_erob(p):
    """Display reviewed aggregate evidence only; no per-log raw data or fabricated trajectories."""
    a = p["rows"][5]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · BAM eRob80:100 谐波减速伺服摩擦模型</h4>",
        "<p>ICRA 2025 论文，已核对作者 arXiv v1（非会议 VOR PDF）、论文时期 Git 提交、"
        "6 个拟合参数文件与公开原始归档。Apache-2.0 为后续仓库许可证，"
        "独立数据许可证未确认；仅本地研究，不分发。"
        "本页不解码原始日志、不执行作者程序、不运行仿真、不显示逐条轨迹。</p><dl>",
        f"<dt>论文时期作者提交</dt><dd><code>{_h(bam.COMMIT)}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd></dl>",
        "<details><summary>16 个核对的原始文件摘要</summary><dl>",
    ]
    for n, h in sorted(p["source_hashes"].items()):
        parts.append(f"<dt>{_h(n)}</dt><dd><code>{_h(h)}</code></dd>")
    parts += [
        "</dl></details><h5>作者原归档与实际端口</h5>",
        f"<p>{p['logs']} 组 × 6001 点 = {p['samples']} 条作者已插值的 1 ms 记录。"
        "每个 kp=10/25/50/100 各 15 组。质量组（kg:组数）"
        + "，".join(f"{_h(k)}:{v}" for k, v in p["mass_counts"].items())
        + "。原文表格 14.6 kg vs 归档 14.92 kg，原文约 100 组 vs 公开归档 60 组；"
        "原训练/验证划分未恢复，本页不称为留出验证。</p>",
        f"<p>实际电流峰值 {p['current_max']:.6f} A 超过 ±12 A 命令限制，"
        f"实测电流与需求量最大差 {p['demand_diff']:.6f}（源字段差值，并非同单位扭矩证明），"
        f"使能关闭 {p['disabled']} 点。六份参数均无 R 字段，使用历史代码默认 2 Ω，"
        "不是已辨识电阻。</p>",
        "<h5>独立位置控制模型复现：9 分支 × 360000 步</h5>",
        "<table><thead><tr><th>模型/分支</th><th>位置 MAE rad</th><th>kp10</th>"
        "<th>kp25</th><th>kp50</th><th>kp100</th><th>速度 MAE rad/s</th></tr></thead><tbody>",
    ]
    for row, (_, _, label) in zip(p["rows"], BRANCHES, strict=True):
        g = row["by_kp_mae_rad"]
        vals = [row["mae_rad"], *[g[str(k)] for k in (10, 25, 50, 100)], row["speed_mae_rad_s"]]
        parts.append(
            f"<tr><td>{_h(label)}</td>" + "".join(f"<td>{v:.6f}</td>" for v in vals) + "</tr>"
        )
    c = p["compare"]
    parts += [
        "</tbody></table>",
        f"<p>M1/M6 平均位置 MAE 比 {c['mean_mae_ratio']:.6f}；"
        f"M6 改善 {c['improves']}/60、变差 {c['worsens']}/60；"
        f"M5 仍在 {c['m5_better_than_m6']}/60 组优于 M6（kp50 平均也更低）。"
        "作者拟合程序使用仿真位置控制，实测电流回放并不是原拟合流程；错误需求端口单列。</p>",
        "<h5>离散时序、摩擦预算和能量边界</h5>",
        f"<p>1000 个实际 M6 状态编译器最大差 {a['compiler_max_abs']:.6g}；"
        f"新/旧速度积分单步位置差最大 {a['epoch_position_max_rad']:.6g} rad。"
        f"原文带符号粘性预算负值 {a['signed_viscous_negative_budget_ticks']} 次，"
        f"二次负载方向门控差最大 {a['quadratic_gate_max_Nm']:.6g} Nm；"
        "这些诊断不执行负摩擦预算。</p>",
        f"<p>离散摩擦后速度幅值超过无摩擦自由步的最大差 "
        f"{max(x['discrete_free_speed_excess_rad_s'] for x in p['rows']):.6g} rad/s；"
        "M6 按旧时刻速度计算的瞬时功率仍有 "
        f"{a['instantaneous_positive_friction_power_ticks']} 次为正，"
        "因此不能称连续物理无源性验证。</p>",
        "<p>未重新编译；未独立硬件验证；未恢复原训练划分、未复现原 2R 实验。"
        "当前是作者公开数据目标的独立条件仿真，并非完整出版物验收。</p></div>",
    ]
    return "\n".join(parts)
