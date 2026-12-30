"""Operator-local source-pinned Sorrentino friction/clock aggregate projection."""

import json
import math
from pathlib import Path

from benchmarks import frontier_sorrentino_friction as fr
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = fr.DOI.lower()
ENTRY = "benchmarks/frontier_sorrentino_friction.py"
ROOT = Path(fr.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "97f98f8c6cf54fbe23b4eee3c00cc0e26c9a254b716a520c035764d0e4a1df5d"


def _json(raw):
    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate Sorrentino JSON key")
            obj[k] = v
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Sorrentino JSON",
    )
    return obj


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def load_sorrentino_friction_projection(result_path, result_sha, source_root, catalog_row):
    """Verify exact source identities and reviewed result; no HDF5 or benchmark execution."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Sorrentino result identity required")
    e = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and e is not None
        and e["path"] == ENTRY,
        "catalog does not bind reviewed Sorrentino entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(e["sha256"] == code_sha, "reviewed Sorrentino entrypoint bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Sorrentino aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == fr.DOI
        and r["source"] == fr.SOURCE
        and r["repo"] == fr.REPO
        and r["commit"] == fr.COMMIT
        and r["dataset"] == fr.DATASET
        and r["revision"] == fr.REV
        and r["source_sha256"] == {k: v[1] for k, v in fr.PINS.items()}
        and SHA.fullmatch(r["compiler_sha"])
        and all(
            r[k] is False
            for k in (
                "original_joint_torque_recovered",
                "original_pinn_recovered",
                "original_closed_loop_acceptance",
                "independent_hardware_acceptance",
            )
        ),
        "Sorrentino source/run/scope identity differs",
    )
    root = Path(source_root).absolute()
    require(root.is_dir() and root.resolve() == root, "linked or invalid Sorrentino source root")
    fr.source_identity(root)
    require(
        r["gear_ratio"] == fr.RATIO == -160
        and r["torque_constant"] == fr.KT
        and r["paper_epochs"] == 350
        and r["public_config_epochs"] == 700
        and r["paper_cv"] == list(fr.CV)
        and r["paper_scv"] == list(fr.SCV)
        and r["public_helper"] == list(fr.HELPER),
        "Sorrentino model/config identity differs",
    )
    rows = r["rows"]
    require(
        set(rows) == {"sinusoid.mat", "ramp.mat"}
        and sum(x["samples"] for x in rows.values()) == 120629
        and sum(x["chunks"] for x in rows.values()) == 43
        and sum(x["negative_velocity_literal_float_power_invalid"] for x in rows.values()) == 59790
        and sum(x["cross_gap_windows_if_naive"] for x in rows.values()) == 779
        and sum(x["compiler_probes"] for x in rows.values()) == 2000,
        "Sorrentino source record counts differ",
    )
    out = []
    for name, n, c in (("sinusoid.mat", 26354, 4), ("ramp.mat", 94275, 39)):
        a = rows[name]
        require(
            a["samples"] == n
            and a["chunks"] == c
            and 0.000999 < a["median_dt_s"] < 0.001001
            and 4.3 < a["max_gap_s"] < 4.31
            and a["cross_gap_windows_if_naive"] == (c - 1) * 19
            and a["within_chunk_history_windows"] == n - c * 19
            and 0 <= a["partial_eligible_without_load_gate"] <= a["within_chunk_history_windows"]
            and -160.3 < a["position_ratio"] < -160.1
            and -160.3 < a["filtered_velocity_ratio"] < -160
            and a["raw_velocity_ratio"] < 0
            and a["filter_boundary_max_A"] > 0
            and math.isclose(
                a["filter_boundary_torque_max_Nm"],
                a["filter_boundary_max_A"] * abs(fr.RATIO * fr.KT),
            )
            and all(
                _num(a[k]) and a[k] >= 0
                for k in (
                    "filter_global_chunk_rms_A",
                    "filter_boundary_rms_A",
                    "causal_zero_phase_rms_A",
                    "raw_current_abs_max_A",
                    "desired_current_abs_max_A",
                    "scv_cv_difference_rms_Nm",
                    "helper_scv_difference_rms_Nm",
                    "wrong_ratio_load_difference_rms_Nm",
                    "desired_measured_load_difference_rms_Nm",
                    "offset_epoch_max_difference_rad",
                    "velocity_fixed_ratio_rmse_rad_s",
                )
            )
            and a["wrong_motor_velocity_friction_max_Nm"] > 38
            and a["rational_signed_friction_max_Nm"] > 90
            and a["compiler_max_abs_Nm"] < 1e-12
            and a["compiler_probes"] == 1000,
            "Sorrentino source port and adverse summary differs",
        )
        for key in ("model_friction_rms_Nm", "inferred_load_rms_not_truth_Nm"):
            require(
                set(a[key]) == {"cv", "scv_abs", "helper"}
                and all(_num(x) and x >= 0 for x in a[key].values()),
                "Sorrentino model aggregate differs",
            )
        out.append(dict(label=name.split(".")[0], **a))
    require(
        out[1]["filter_boundary_torque_max_Nm"] > 17.8 and out[1]["filter_boundary_max_A"] > 1.67,
        "Sorrentino chunk filter negative evidence differs",
    )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        source_hashes=r["source_sha256"],
        compiler_sha=r["compiler_sha"],
        rows=out,
        ratio=r["gear_ratio"],
        kt=r["torque_constant"],
        paper_cv=r["paper_cv"],
        paper_scv=r["paper_scv"],
        helper=r["public_helper"],
        paper_epochs=r["paper_epochs"],
        config_epochs=r["public_config_epochs"],
    )


def render_local_sorrentino_friction(p):
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Sorrentino ergoCub 谐波传动摩擦</h4>",
        "<p>Humanoids 2024 与作者 arXiv v1（未取得会议 VOR 字节）；"
        "作者 Git 七个源代码/配置、公开 BSD 训练数据两份 MAT 与数据元信息已核对。"
        "本页不执行作者代码、不重训、不解码原始波形、不分发数据。</p><dl>",
        f"<dt>作者代码提交</dt><dd><code>{_h(fr.COMMIT)}</code></dd>",
        f"<dt>训练数据修订</dt><dd><code>{_h(fr.REV)}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd></dl>",
        "<details><summary>12 个核对的源文件摘要</summary><dl>",
    ]
    for n, h in sorted(p["source_hashes"].items()):
        parts.append(f"<dt>{_h(n)}</dt><dd><code>{_h(h)}</code></dd>")
    parts += [
        "</dl></details><h5>真实记录、传动与时序</h5>",
        "<p>120629 个左踝 roll 关节记录，43 个块。原文电流环 20 kHz、"
        "采集 500 Hz、离线重采样 1 kHz，实测时间间隔约 1 ms，"
        "块间最大 4.307354 s 间隙。20 样本历史按作者规则不可跨块；"
        "若直接拼接，779 个历史窗会跨间隙。"
        "未获得真实关节载荷力矩门控，因此不称为作者训练集计数。</p>",
        f"<p>作者配置减速比 {p['ratio']:.0f}、Kt={p['kt']:.9f} Nm/A。"
        "MAT 单位字段为 n.d.，按纸面、loader 和配置共同解释；"
        "电流推算力矩不是传感器实测。</p>",
        "<table><thead><tr><th>数据</th><th>样本/块</th><th>角度比</th>"
        "<th>滤波速度比</th><th>原速度比</th><th>最大间隙 s</th>"
        "<th>偏置历元最大差 rad</th></tr></thead><tbody>",
    ]
    for a in p["rows"]:
        parts.append(
            f"<tr><td>{_h(a['label'])}</td><td>{a['samples']}/{a['chunks']}</td>"
            f"<td>{a['position_ratio']:.6f}</td><td>{a['filtered_velocity_ratio']:.6f}</td>"
            f"<td>{a['raw_velocity_ratio']:.6f}</td><td>{a['max_gap_s']:.6f}</td>"
            f"<td>{a['offset_epoch_max_difference_rad']:.6f}</td></tr>"
        )
    parts += [
        "</tbody></table><h5>源代码全文件滤波与分块滤波的条件差异</h5>",
        "<p>作者 loader 的 100 Hz 五阶零相位 Butterworth 在拼接文件上过滤电流，"
        "首两/末三点用目标电流替换。独立复算相同端点替换，与每个真实块分别滤波比较。"
        "因果滤波另列，零相位不是在线实现。下列块间差异等效到电流推算关节力矩，"
        "不是实测载荷，也不能认定作者运行的固件出现该伪影。</p>",
        "<table><thead><tr><th>数据</th><th>全局/分块 RMS A</th>"
        "<th>边界最大 A</th><th>等效最大差 Nm</th><th>因果/零相位 RMS A</th>"
        "<th>实测/目标峰值 A</th></tr></thead><tbody>",
    ]
    for a in p["rows"]:
        parts.append(
            f"<tr><td>{_h(a['label'])}</td><td>{a['filter_global_chunk_rms_A']:.6f}</td>"
            f"<td>{a['filter_boundary_max_A']:.6f}</td>"
            f"<td>{a['filter_boundary_torque_max_Nm']:.6f}</td>"
            f"<td>{a['causal_zero_phase_rms_A']:.6f}</td>"
            f"<td>{a['raw_current_abs_max_A']:.6f}/{a['desired_current_abs_max_A']:.6f}</td></tr>"
        )
    parts += [
        "</tbody></table><h5>CV/SCV 公式与公开实现边界</h5>",
        "<p>Table I 论文 CV/SCV 与公开 helper 配置参数、指数不同。"
        f"Table II 为 {p['paper_epochs']} epochs，公开配置 {p['config_epochs']}；"
        "尚未证实属于同一模型版本。原文 Eq.4 的带符号非整数指数，"
        "标准实数浮点计算在 59790 个负速度样本域无效。"
        "独立采用 |v| 非负延拓，与数学可定义但负速度增长的有符号 3/5 延拓分别审查，"
        "不把错误域应用到控制。</p>",
        "<table><thead><tr><th>数据</th><th>CV/SCV RMS 差 Nm</th>"
        "<th>helper/SCV RMS 差 Nm</th><th>有符号延拓最大 Nm</th>"
        "<th>错用电机速度最大 Nm</th><th>错减速比 RMS 差 Nm</th>"
        "<th>目标/实测电流推算 RMS 差 Nm</th></tr></thead><tbody>",
    ]
    for a in p["rows"]:
        parts.append(
            f"<tr><td>{_h(a['label'])}</td><td>{a['scv_cv_difference_rms_Nm']:.6f}</td>"
            f"<td>{a['helper_scv_difference_rms_Nm']:.6f}</td>"
            f"<td>{a['rational_signed_friction_max_Nm']:.6f}</td>"
            f"<td>{a['wrong_motor_velocity_friction_max_Nm']:.6f}</td>"
            f"<td>{a['wrong_ratio_load_difference_rms_Nm']:.6f}</td>"
            f"<td>{a['desired_measured_load_difference_rms_Nm']:.6f}</td></tr>"
        )
    maxerr = max(a["compiler_max_abs_Nm"] for a in p["rows"])
    parts += [
        "</tbody></table>",
        f"<p>2000 个实际状态的 OEAL 编译器公式探针，非线性因子外部供给，"
        f"Eq.2/4 算术独立差 {maxerr:.6g} Nm。"
        "所选 MAT 不含独立关节载荷真值，原 iDynTree/URDF、PINN 权重未恢复。"
        "未复现原机器人闭环、未独立硬件验证；推算载荷非真值。</p></div>",
    ]
    return "\n".join(parts)
