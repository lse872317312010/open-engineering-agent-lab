"""Private exact-source Gier S7 static refactor diagnostic, no data decoding."""

import io
import json
import zipfile
from pathlib import Path

from benchmarks import gier_s7_refactoring as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = m.DOI
ROW_SHA = "9f6ed9c0566583c6fb1b1138f7a8c630332bcda794c884235236a55dbd74d0d3"
MANIFEST_SHA = "fa0e2a825d32a87188d8f938dd011ae506d03657acf4dc66fdca75247af914fd"
RESULT_SHA = "cf87894175e2291ada1b4c39b22c0849dc4b092e7af2569f89218d9a72991960"
CODE_SHA = "d5610a1d57e15ab1437626eb0b1c7ac8ca68d4a3a4dda957b2152f3275d1a3eb"
ENTRY = "benchmarks/gier_s7_refactoring.py"


def validate(r):
    require(
        r["doi"] == DOI
        and r["companion_doi"] == m.COMPANION
        and r["runner_sha256"] == CODE_SHA
        and r["runtime_pins"] == m.PINS
        and r["source_pins"]
        == {"companion_zip": list(m.prior.ZIP), "s7": list(m.SOURCE), "s9": list(m.prior.S9)}
        and r["source_vor_indexed_only"] is True
        and r["source_domain_exact"] is True
        and r["raw_sheet_and_refactored_same_simulation_not_independent"] is True
        and all(
            r[k] is False
            for k in (
                "author_interpolation_policy_verified",
                "source_optimizer_recovered",
                "dynamic_or_hardware_acceptance",
                "original_optimization_acceptance",
            )
        ),
        "Gier S7 source identity/scope differs",
    )
    require(
        (
            r["source_speed_rows"],
            r["source_torque_columns"],
            r["maps"],
            r["finite_cells_per_map"],
            r["missing_cells_per_map"],
        )
        == (171, 87, 10, 8064, 6813)
        and r["crossing_counts"]
        == dict(flat=0, no_crossing=0, multi_crossing=50, unique_nondegenerate=8014)
        and r["multiple_segments_zero_torque_only"] is True
        and r["multiple_segments_speed_range_rpm"] == [12100, 17000]
        and r["raw_flat_zero_segments"] == 160
        and r["raw_nonmonotonic_rows"] == 118
        and r["raw_backwards_segments"] == 1114
        and set(r["adjacent_linear_residual"]) == set(m.MAPS)
        and all(v["count"] == 8014 for v in r["adjacent_linear_residual"].values()),
        "Gier S7 refactored domain/branch inventory differs",
    )
    q = r["efficiency_independent_ratio"]
    require(
        q["above_pp"] == {"1": 170, "5": 130, "10": 31}
        and q["positive_power"]["count"] == 7807
        and q["zero_power_count"] == 257
        and q["zero_power_nonzero_source_efficiency_count"] == 0
        and q["denominator_zero_count"] == 1
        and q["nonpositive_nonzero_denominator_count"] == 0
        and q["worst"]["speed_rpm"] == 15900
        and q["worst"]["torque_Nm"] == 2
        and q["worst"]["signed_residual_pp"] < -47
        and abs(
            q["worst_bracket"]["interpolated_efficiency_percent"] - q["worst"]["source_percent"]
        )
        < 1e-10
        and abs(q["worst_bracket"]["interpolated_loss_W"] - q["worst"]["loss_W"]) < 1e-9
        and r["copper_AC_DC_sum_residual_W"]["max_abs"] < 2e-11,
        "Gier S7 ratio/exception evidence differs",
    )
    return r


def load_gier_s7_projection(result_path, result_sha, companion_path, historic, manifest):
    require(
        type(historic) is dict
        and document_hash(historic) == ROW_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA,
        "canonical Gier fixed24 historical/manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Gier S7 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 4341 and _digest(raw) == RESULT_SHA, "Gier S7 aggregate bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical aggregate",
    )
    for rel, pin in (m.PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, rel).read_bytes()) == pin, "reviewed Gier S7 runtime differs")
    with zipfile.ZipFile(io.BytesIO(m.prior.exact(companion_path, m.prior.ZIP))) as z:
        for name, pin in (("File S7.xlsx", m.SOURCE), ("File S9.mat", m.prior.S9)):
            require(z.namelist().count(name) == 1, "source member count differs")
            member = z.read(name)
            require((len(member), _digest(member)) == pin, "reviewed source member differs")
    return validate(r)


def render_local_gier_s7(r):
    validate(r)
    h = r["source_headlines"]
    q = r["efficiency_independent_ratio"]
    w = q["worst"]
    b = q["worst_bracket"]
    out = [
        '<section class="local-paper-evidence" data-local-evidence="gier-s7-refactoring" '
        'data-evidence-scope="source static-numerical diagnostic">',
        "<h4>Gier 固定24 C组 · S7 含损耗图重整理与效率一致性</h4>",
        "<p>伴随论文 §3.5 官方索引正文和确切 S7/S9 原补充 ZIP，以哈希绑定。"
        "S7重整理和S9原数据出自同一Motor-CAD设计仿真，非独立实测。"
        "无伴随PDF二进制，不重跑S6/S8/S9旧实验，不改历史四级状态。</p>",
        f"<p>ZIP <code>{m.prior.ZIP[1]}</code><br>S7 <code>{m.SOURCE[1]}</code>"
        f"<br>S9 <code>{m.prior.S9[1]}</code><br>代码 <code>{CODE_SHA}</code>"
        f"<br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>十图171速点×87轴转矩点，各8064有效/6813 NaN；共享有限点与TrqMax表边界"
        "完全相容，仅证明数据覆盖。峰值："
        f"{h['max_torque_Nm']:.6f}Nm、{h['max_envelope_shaft_power_W'] / 1000:.6f}kW、"
        f"{h['max_efficiency_percent']:.6f}%、{h['max_loss_W'] / 1000:.6f}kW；"
        "原文显示171.8Nm/80kW/98%/5.5kW。</p>",
        "<p>S9原始轴转矩118/171行回折、1114反向段；独立同速点原始相邻段线性插值"
        "8014唯一非退化、50多段候选不选、0越界、0单一平段。"
        "50多段均为零转矩12100–17000rpm；160原始零平段，不等于多物理分支。共享端点也不任意去重。S7电流A未明确峰/RMS，以下仅条件比较S9峰值。</p>",
        "<table><thead><tr><th>字段</th><th>最大绝对残差</th><th>RMS残差</th></tr></thead><tbody>",
    ]
    for name, (_, _, unit) in m.MAPS.items():
        v = r["adjacent_linear_residual"][name]
        label = "pp" if unit == "%" else unit
        out.append(
            f"<tr><td>{name} ({label})</td><td>{v['max_abs']:.6g}</td><td>{v['rms']:.6g}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>以上是相邻段独立插值，不是作者插值或寻优器重建。"
        "另一个独立诊断仅对同一S7单元计算100ω机械T/(ω机械T+Total)："
        f"7807正功率点中绝对差&gt;1/5/10pp为170/130/31，"
        f"RMS {q['positive_power']['rms']:.6f}pp，最大{q['positive_power']['max_abs']:.6f}pp。"
        f"最差{w['speed_rpm']:g}rpm/{w['torque_Nm']:g}Nm，"
        f"源效率{w['source_percent']:.6f}%、比值{w['ratio_percent']:.6f}%、"
        f"源总损{w['loss_W']:.6f}W。该点唯一S9相邻轴转矩0–"
        f"{b['torque_bracket_Nm'][1]:.10f}Nm，α={b['alpha']:.9f}；"
        f"独立先插值效率={b['interpolated_efficiency_percent']:.12f}%，"
        f"先插值总损={b['interpolated_loss_W']:.12f}W，均重现S7字段。"
        "比值的插值不等于插值量的比值，直接解释此处数值差。257零轴功率不进入正比值域，源效率均0；"
        "一处原点零分母不计算，负分母0。</p>",
        f"<p>铜损AC+DC闭合最大{r['copper_AC_DC_sum_residual_W']['max_abs']:.3g}W；"
        f"总损减显示铜/铁/磁体分类余量0–"
        f"{r['other_unseparated_loss_remainder_W']['max']:.6f}W。"
        "余量不能解释为未建模实际损耗。比值和插值的差异保留；"
        "独立插值比值、端点、分支策略均可能不同，不宣称作者错误或物理能量违背。"
        "只加载来源和静态数学/诊断；无原动态、原作者优化目标/约束/控制器、"
        "完整优化验收、真实硬件或原始数据图。</p></section>",
    ]
    return "".join(out)
