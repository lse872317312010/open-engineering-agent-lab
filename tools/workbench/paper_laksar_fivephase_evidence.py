"""Operator-local aggregate Laksar projection; no source arrays or data execution."""

import json
import math
from pathlib import Path

from benchmarks import frontier_laksar_fivephase as laksar
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = laksar.DOI.lower()
ENTRY = "benchmarks/frontier_laksar_fivephase.py"
ROOT = Path(laksar.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "1e8286952791b8c1ae97fceb7293f6ee6f70f27e819191950f67ca7e9fdb288d"


def _json(raw):
    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate Laksar JSON key")
            obj[k] = v
        return obj

    result = json.loads(raw, object_pairs_hook=unique)
    require(
        type(result) is dict
        and (json.dumps(result, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Laksar JSON",
    )
    return result


def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def load_laksar_fivephase_projection(result_path, result_sha, source_root, catalog_row):
    """Bind exact reviewed result, loaded benchmark and 12 operator-local assets."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Laksar result identity required")
    e = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and e is not None
        and e["path"] == ENTRY,
        "catalog does not bind reviewed Laksar entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(e["sha256"] == code_sha, "reviewed Laksar entrypoint bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Laksar aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == laksar.DOI
        and r["source_index"] == laksar.SOURCE_INDEX
        and r["dataset"] == laksar.DATASET
        and r["repository"] == laksar.REPO
        and r["commit"] == laksar.COMMIT
        and r["archive"] == laksar.ARCHIVE
        and r["asset_sha256"] == {n: v[1] for n, v in laksar.PINS.items()}
        and r["final_pdf_bytes_sha"] is None
        and all(
            r[k] is False
            for k in (
                "independent_hardware_acceptance",
                "original_closed_loop_acceptance",
                "scope_control_clock_confirmed",
                "scope_point_identity_confirmed",
                "ch7_voltage_scale_confirmed",
            )
        ),
        "Laksar source/run/scope identity differs",
    )
    source_root = Path(source_root).absolute()
    require(
        source_root.is_dir() and source_root.resolve() == source_root,
        "linked or invalid Laksar source root",
    )
    laksar.source_identity(source_root)
    m = r["map"]
    require(
        m["source_ZSC"] is True
        and m["exact_fit_map_binding_confirmed"] is False
        and m["total_nodes"] == 850 * 804 == 683400
        and m["feasible_nodes"] == 616088
        and m["invalid_nodes"] == 67312
        and m["feasible_nodes"] + m["invalid_nodes"] == m["total_nodes"]
        and set(m["source_regions"]) == {str(k) for k in range(8)}
        and sum(m["source_regions"].values()) == m["feasible_nodes"]
        and m["same_region_nodes"] + m["selector_mismatch"] == m["feasible_nodes"]
        and m["sampled_nodes"] == 3791
        and m["coeff_arrays_compared"] == 74
        and m["compiler_probes"] == 1000
        and SHA.fullmatch(m["compiler_sha"])
        and all(
            0 <= m[k] < 1e-7
            for k in (
                "compiler_max_abs",
                "max_torque_residual_Nm",
                "sampled_mI_residual_A",
                "sampled_mU13_residual_V",
                "sampled_mU_residual_V",
            )
        )
        and 0 < m["dense_source_current_peak_excess_A"] < 0.002
        and 0 < m["dense_source_voltage_peak_excess_V"] < 0.001,
        "Laksar source map summary differs",
    )
    require(
        m["selector_mismatch"] == 65020
        and m["same_region_nodes"] == 551068
        and m["lookup_nodes_over_point1_A"] == 141108
        and m["same_region_error_over_point1_A"] == 78070
        and 0
        <= m["lookup_nodes_over_point1_A"] - m["same_region_error_over_point1_A"]
        <= m["selector_mismatch"]
        and m["oracle_region_nodes_over_point1_A"] == 115855
        and 0 < m["minimum_abs_denominator"] < 2e-6
        and m["lookup_component_max_error_A"] > 8744
        and m["oracle_region_component_max_error_A"] > 35916
        and m["lookup_torque_max_residual_Nm"] > 44
        and m["lookup_dense_over_current"] == 1391
        and m["lookup_dense_over_voltage"] == 810
        and m["lookup_dense_current_max_A"] > 2349
        and m["lookup_dense_voltage_max_V"] > 795
        and m["worst_lookup_node"]["generated_region"] == 7
        and m["worst_lookup_node"]["source_region"] == 6
        and m["worst_lookup_node"]["requested_dq_component_max_A"] > 8738,
        "Laksar selector and negative summary differs",
    )
    w = r["scope_waveform"]
    require(set(w) == {"7", "8"}, "Laksar scope channel identity differs")
    for ch, unit in (("7", "V"), ("8", "A")):
        row = w[ch]
        require(
            row["unit"] == unit
            and row["samples"] == 1500000
            and row["sample_period_s"] == 2e-7
            and row["fft_bin_hz"] == 180
            and all(
                _num(row[k])
                for k in (
                    "fundamental_hz",
                    "first_peak",
                    "third_peak",
                    "residual_rms",
                    "mean",
                    "rms",
                    "peak",
                )
            )
            and 180.7 < row["fundamental_hz"] < 180.8
            and 0 < row["third_peak"] < row["first_peak"] < row["peak"]
            and 0 < row["residual_rms"] < row["rms"] <= row["peak"],
            "Laksar scope harmonic summary differs",
        )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        source_hashes=r["asset_sha256"],
        map=m,
        scope=w,
        archive=r["archive"],
    )


def render_local_laksar_fivephase(p):
    """Display aggregate quantities only, not map/trajectory/other raw source assets."""
    m = p["map"]
    q = m["worst_lookup_node"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Laksar 五相同步电机最优电流设定</h4>",
        "<p>IEEE TIE 已核对机构记录与作者公开接受稿文本，未获取最终 VOR PDF 字节。"
        "作者 Git 提交与 CC BY 4.0 数据集分别核对；软件无独立许可确认。"
        "原数据仅本地使用，不执行作者程序、不解码原始波形、不重新仿真。</p><dl>",
        f"<dt>作者 Git 提交</dt><dd><code>{_h(laksar.COMMIT)}</code></dd>",
        f"<dt>数据集 DOI</dt><dd>{_h(laksar.DATASET)}</dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd></dl>",
        "<details><summary>12 个核对原始文件摘要</summary><dl>",
    ]
    for n, h in sorted(p["source_hashes"].items()):
        parts.append(f"<dt>{_h(n)}</dt><dd><code>{_h(h)}</code></dd>")
    parts += [
        "</dl></details>",
        "<h5>作者 Machine2 数值优化图：零序电压利用（ZSC）平滑版本</h5>",
        f"<p>850 × 804 = {m['total_nodes']} 节点；有限有效 {m['feasible_nodes']}，"
        f"无效 {m['invalid_nodes']}（排除），8 个可见区域标签。"
        f"转矩独立关系最大残差 {m['max_torque_residual_Nm']:.6g} Nm；"
        f"1000 个 OEAL 编译器转矩/相电流探针最大差 {m['compiler_max_abs']:.6g}。"
        "这是静态模型确认，非物理闭环。</p>",
        f"<p>{m['sampled_nodes']} 个分层节点，700 角度源约束复算电流残差 "
        f"{m['sampled_mI_residual_A']:.6g} A、ZSC 电压 {m['sampled_mU_residual_V']:.6g} V。"
        "加密到 3500 角度后，30 A / 13 V 限制最大超出 "
        f"{m['dense_source_current_peak_excess_A']:.6g} A / "
        f"{m['dense_source_voltage_peak_excess_V']:.6g} V。</p>",
        "<h5>跨资产条件检验：公开生成式近似 vs 此 ZSC map</h5>",
        f"<p>作者 C 与 MATLAB 的 {m['coeff_arrays_compared']} 组数字系数一致。"
        f"区域选择不一致 {m['selector_mismatch']}；最大分量误差 &gt;0.1 A 的节点 "
        f"{m['lookup_nodes_over_point1_A']}；即使区域一致仍有 "
        f"{m['same_region_error_over_point1_A']}/{m['same_region_nodes']}；"
        f"强制用源区域仍有 {m['oracle_region_nodes_over_point1_A']} 节点超限。"
        "尚无证据确认此 ZSC 平滑地图就是生成系数的拟合目标，不能把差异定性为论文错误。</p>",
        f"<p>最小绝对分母 {m['minimum_abs_denominator']:.6g}；最大分量误差 "
        f"{m['lookup_component_max_error_A']:.6g} A。最差条件为电角速度 "
        f"{q['omega_rad_s']:.6g} rad/s、转矩 {q['torque_Nm']:.6g} Nm，"
        f"源区域 {q['source_region']} / 生成区域 {q['generated_region']}；"
        f"请求 dq 最大分量 {q['requested_dq_component_max_A']:.6g} A。"
        "这不是实测电流，而是独立近似计算输出。</p>",
        f"<p>分层节点密集复算中，生成近似超 30.001 A：{m['lookup_dense_over_current']}；"
        f"超 13.001 V：{m['lookup_dense_over_voltage']}；最大相电流 "
        f"{m['lookup_dense_current_max_A']:.6g} A、"
        f"电压 {m['lookup_dense_voltage_max_V']:.6g} V。"
        "须先确认拟合对象、分母域及物理限制再接入控制器，禁止执行超限请求。</p>",
        "<h5>原始示波器局部归档：Tek000，两个通道独立谐波拟合</h5>",
        "<p>每通道 1500000 点，200 ns（5 MHz）是示波器采样，不是控制周期。"
        "完整数值 map 归档 MD5 已核对；波形归档仅官方区间和选定成员 CRC/哈希核对，"
        "未计算完整波形归档 MD5。Ch7 只有示波器 V 单位，物理 DAC 比例未知，"
        "不可转成转矩；Tek000 未绑定原文 Fig.10 或 Table V 具体工况。</p>",
        "<table><thead><tr><th>通道</th><th>单位</th><th>RMS</th><th>平均</th>"
        "<th>峰值</th><th>基频 Hz</th><th>一次峰值</th><th>三次峰值</th>"
        "<th>残差 RMS</th></tr></thead><tbody>",
    ]
    for ch in ("7", "8"):
        r = p["scope"][ch]
        vals = [
            r[k]
            for k in (
                "rms",
                "mean",
                "peak",
                "fundamental_hz",
                "first_peak",
                "third_peak",
                "residual_rms",
            )
        ]
        parts.append(
            f"<tr><td>Ch{ch}</td><td>{_h(r['unit'])}</td>"
            + "".join(f"<td>{v:.6f}</td>" for v in vals)
            + "</tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>未绑定原文实验工况、未确认控制时钟；未运行原闭环，未独立硬件验证。"
        "不分发数值地图或示波器轨迹。</p></div>",
    ]
    return "\n".join(parts)
