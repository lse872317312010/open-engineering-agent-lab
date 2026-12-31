"""Opt-in reviewed source-display conventions, no dynamic simulation."""
import json
from pathlib import Path

from benchmarks import sarigiannidis_unit_display as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = b.DOI
ROW_SHA = "754fab54cec0bd32dc3eebb8a0f5e6896d6c8cd16c3da727abd599b542457f9a"
MANIFEST_SHA = "55312f0fee69b9acfedb9ce5aa5a726dc4895dcfe516c3bb3f8f85eb819d019f"
RESULT_SHA = "d798cc02d286a6c824320167d8b33f2405b7644cb3fc8769509c9196f8b456e2"
CODE_SHA = "cf07b8fa8f5f88372d56495478a2663e914f585a3b8096db614b53a16bedfb6d"


def load_sarigiannidis_unit_projection(result_path, result_sha, source, row, manifest):
    require(type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA,
            "Sarigiannidis canonical catalog/manifest differs")
    require(result_sha == RESULT_SHA, "reviewed Sarigiannidis aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 9854 and _digest(raw) == RESULT_SHA, "Sarigiannidis result differs")
    r = json.loads(raw)
    require((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
            "Sarigiannidis canonical aggregate differs")
    require(r["doi"] == DOI and r["runner_sha256"] == CODE_SHA
            and r["runtime_pins"] == b.PINS and r["source_indexed_vor"] is True
            and r["source_figure_sha256"] == {str(k): list(v) for k, v in b.IMAGES.items()}
            and all(r[k] is False for k in (
                "source_pdf_binary_available", "source_raw_data_available",
                "fig10_fig11_synchronous", "source_exact_normalization_verified",
                "native_dynamic_replayed", "original_numerical_acceptance",
                "independent_hardware")),
            "Sarigiannidis reviewed source/scope differs")
    require(_digest(_file(b.ROOT, "benchmarks/sarigiannidis_unit_display.py").read_bytes())
            == CODE_SHA, "Sarigiannidis runner differs")
    b.verify_source(source)
    require(len(r["rows"]) == 12 and len(r["losses"]) == 4
            and r["ke_printed_rounding_matches"] == ["line_line_rms"],
            "Sarigiannidis reviewed inventory differs")
    return r


def render_local_sarigiannidis_unit(r):
    def interval(v):
        return f"[{v[0]:.3f}, {v[1]:.3f}]"

    parts = [
        '<section class="local-paper-evidence" data-local-evidence="sarigiannidis-unit-display">',
        "<h4>Sarigiannidis · 量纲与铜耗源图约束</h4>",
        "<p>CC BY正式版索引Table1/Eq4/15，实际核验8张原版550px JPEG与冻结聚合；"
        "非PDF字节、非原始同步记录。本次不解码原图、不重跑原72组弱磁动态实验。</p>",
        "<p>条件幅值不变峰值dq、正弦反电动势：磁链0.013199Wb，"
        "Ke相峰值/相RMS/线峰值/线RMS分别6.9112/4.8869/11.9705/8.4644V/krpm；"
        "仅线RMS舍入至所列8.5，支持但未确认作者/厂家定义。</p>",
        "<p>§4.2实验Fig18–23约1000–1250rpm平台（非3000rpm），蓝色像素阈值20/40与±2/4px读图保护宽度；"
        "两种宽度均6/6峰值√2×标称RMS相容、0/6未缩放RMS相容。"
        "原生静态电磁转矩端点与Eq4符合，窄5/6（Fig20不重合），宽6/6；"
        "不是轴输出转矩，不是动态模型验证。</p>",
        "<table><thead><tr><th>图</th><th>标称Arms</th><th>保护px</th>"
        "<th>源显示Iq(A)</th><th>源显示扭矩(Nm)</th><th>理想静态电磁(Nm)</th>"
        "<th>区间重合</th></tr></thead><tbody>",
    ]
    for q in r["rows"]:
        parts.append(f"<tr><td>{q['figure']}</td><td>{q['rms_label_A']}</td>"
                     f"<td>{q['guard_px']}</td><td>{interval(q['iq_display_A'])}</td>"
                     f"<td>{interval(q['torque_display_Nm'])}</td>"
                     f"<td>{interval(q['ideal_native_torque_Nm'])}</td>"
                     f"<td>{'是' if q['torque_overlap'] else '否'}</td></tr>")
    parts += [
        "</tbody></table><p>§4.1 Simulink仿真Fig10文字负载0.2→1Nm于0.8s，"
        "仿真Fig11源图负载0.4→0.8Nm于1s；"
        "两张仿真图绝非同步配对，无同步实测铜耗/电流，Fig11未给自身Iq。下列只是假定同电流的跨图相容性，"
        "不是拟合或确认论文电阻。60Arms仅条件电流包络，非已证实硬上限。</p>",
        "<table><thead><tr><th>保护px</th><th>假设Rs(Ω)</th><th>Fig10 Iq(A)</th>"
        "<th>Fig11铜耗(W)</th><th>条件所需峰值Iq(A)</th><th>跨图假设重合</th>"
        "</tr></thead><tbody>",
    ]
    for q in r["losses"]:
        parts.append(f"<tr><td>{q['guard_px']}</td><td>{q['resistance_ohm']:.5f}</td>"
                     f"<td>{interval(q['fig10_current_A'])}</td>"
                     f"<td>{interval(q['fig11_copper_W'])}</td>"
                     f"<td>{interval(q['required_peak_current_A'])}</td>"
                     f"<td>{'是' if q['conditional_cross_figure_overlap'] else '否'}</td></tr>")
    parts += [
        "</tbody></table><p>字面40µΩ的条件60Arms铜耗0.432W；40mΩ假设432W。"
        "不证明作者电阻错误、实际铜耗模型、PLL或弱磁反馈。"
        "原论文完整数值、独立硬件未知；保留原动态证据和历史门槛，"
        "不公开原图或轨迹。</p></section>",
    ]
    return "".join(parts)
