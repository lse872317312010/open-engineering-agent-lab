"""Private source-required Gier fixed24 S8/S9 static power summary."""

# ruff: noqa: E501
import io
import json
import zipfile
from pathlib import Path

from benchmarks import gier_s8_s9_static_power as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = m.DOI
ROW_SHA = "9f6ed9c0566583c6fb1b1138f7a8c630332bcda794c884235236a55dbd74d0d3"
MANIFEST_SHA = "fa0e2a825d32a87188d8f938dd011ae506d03657acf4dc66fdca75247af914fd"
RESULT_SHA = "632f90149d1025983a7d969d871c56cf39593cd2ff1db9f48781b3817dc99ec1"
CODE_SHA = "95e01554dee31dabcc8c72ef62bc27c2cbadd74e1dfc018e60a6c94af34ec7e8"
MODEL_SHA = "8e9306536977ff455a224d008e8b271d755f902b4d47b9ca1163bb66f30f1c7c"


def load_gier_s8_s9_projection(
    result_path, result_sha, pdf_path, companion_path, historical_row, manifest_row
):
    require(
        type(historical_row) is dict
        and document_hash(historical_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "Gier canonical fixed24 historical or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Gier S8/S9 aggregate required")
    require(m.sha(Path(m.__file__).read_bytes()) == CODE_SHA, "reviewed Gier runner differs")
    m.check_runtime()
    raw = m.exact(result_path, (15561, RESULT_SHA))
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.gier-s8-s9-static-power/1"
        and r["doi"] == DOI
        and r["companion_doi"] == m.COMPANION
        and r["source_pins"]
        == {
            k: list(v)
            for k, v in {
                "target_pdf": m.PDF,
                "companion_zip": m.ZIP,
                "s8": m.S8,
                "s9": m.S9,
            }.items()
        }
        and r["code_sha256"] == CODE_SHA
        and r["runtime_pins"] == {mod.__name__: h for mod, h in m.PINS.items()}
        and r["compiled"]["description_sha256"] == MODEL_SHA
        and r["source_same_model_not_independent"] is True
        and all(
            r[k] is False
            for k in (
                "companion_pdf_binary_available",
                "author_optimizer_reproduced",
                "dynamic_waveform_reconstructed",
                "physical_energy_balance_claimed",
                "scientific_acceptance",
                "hardware_acceptance",
            )
        ),
        "reviewed Gier source, units or compiler proof differs",
    )
    m.exact(pdf_path, m.PDF)
    with zipfile.ZipFile(io.BytesIO(m.exact(companion_path, m.ZIP))) as z:
        for name, pin in (("File S8.xlsx", m.S8), ("File S9.mat", m.S9)):
            require(z.namelist().count(name) == 1, "reviewed Gier member count differs")
            data = z.read(name)
            require((len(data), m.sha(data)) == pin, "reviewed Gier member bytes differ")
    # No workbook/MAT parser, compiler, native or prior replay during rendering.
    require(
        r["parity"]["arrays"] == 71
        and r["parity"]["numeric_cells"] == 572938
        and r["parity"]["nans"] == 0
        and r["parity"]["exact_numeric_equal"] is True
        and (r["source_points"], r["positive_domain"], r["exception_domain"]) == (8550, 8170, 380)
        and r["compiled"]["rows"] == 8550
        and r["compiled"]["outputs_per_row"] == 4
        and r["compiled"]["max_scalar_error_W"] < 1e-8
        and r["compiled"]["max_balanced_phase_reference_error_W"] < 1e-8
        and r["source_drive_cycle"]["points"] == 22
        and r["exception_overlap_counts"]
        == dict(
            negative_electromagnetic_power=217,
            negative_idc=193,
            negative_shaft_torque=113,
            nonpositive_terminal=331,
            terminal_exact_zero=218,
            terminal_negative=0,
            terminal_tiny_positive=113,
            zero_speed=50,
        ),
        "reviewed Gier source counts differ",
    )
    return r


def render_local_gier_s8_s9(r):
    c = r["contrasts"]
    p = [
        '<section class="local-paper-evidence" data-local-evidence="gier-s8-s9-static-power">',
        "<h4>Gier 固定24 C组 · S8/S9 含损耗静态功率端口</h4>",
        "<p>原目标 CC BY PDF、伴随论文官方在线正文和确切 S8/S9 补充资料 ZIP；不声称伴随PDF二进制。S8/S9是同一个设计数据的两种存储，不是独立实验。既有S6无损/Q1–4实测/识别时序全部保留，本次不拟合或重跑。</p>",
        f"<p>代码<code>{CODE_SHA}</code>；聚合<code>{RESULT_SHA}</code>；编译描述<code>{MODEL_SHA}</code>。</p>",
        "<p>71矩阵/572938数值逐项相同，0 NaN；两项kT单位仅Excel字面CR转义 vs MAT CRLF区别；Phase_Advance与Power_Factor的空白单位保留，不猜测。rpm、Nm、W、%、峰/RMS A/V、mVs、Hz与秒显式分别。功率计算为幅值不变dq及机械角速度条件。</p>",
        "<p>8550静态点分为8170正向域（正机械速/正轴转矩/Pterm&gt;1e−9W）与380例外。以下计数有重叠：负轴转矩113、零速50、Pterm≤1e−9W 331（零218、极小正113、负0）、负Idc193、负电磁功率217。效率只在正向条件且分母守卫后计算，其他不硬除、不删除。</p>",
        "<table><thead><tr><th>同源功率关系</th><th>正向最大差</th><th>全部最大差</th><th>全域超过1e−6数量</th></tr></thead><tbody>",
    ]
    for key, label in (
        ("shaft_signed_W", "Pshaft−机械ωT (W)"),
        ("electromagnetic_signed_W", "Pem−机械ωTem (W)"),
        ("terminal_dq_peak_W", "Pterm−1.5(vdid+vqiq)峰值 (W)"),
        ("terminal_dc_W", "Pterm−Vdc Idc (W)"),
        ("terminal_minus_shaft_and_total_loss_W", "Pterm−Pshaft−总损 (W)"),
        ("total_loss_categories_W", "总损−分类之和 (W)"),
        ("terminal_minus_em_copper_only_hypothesis_W", "Pterm−Pem−铜损假设 (W)"),
        ("shaft_nonnegative_hypothesis_W", "非负轴功率假设 (W)"),
        ("terminal_nonnegative_dc_hypothesis_W", "非负DC功率假设 (W)"),
        ("wrong_rms_as_peak_terminal_W", "错误RMS作峰值 (W)"),
        ("wrong_electrical_speed_shaft_W", "错误电角速作机械速 (W)"),
        ("omit_iron_loss_W", "漏铁损 (W)"),
        ("omit_mechanical_loss_W", "漏机械损 (W)"),
    ):
        v = c[key]
        p.append(
            f"<tr><td>{label}</td><td>{v['positive']['max_abs']:.6g}</td><td>{v['all']['max_abs']:.6g}</td><td>{v['all']['abs_over_1e_6']}</td></tr>"
        )
    p += [
        "</tbody></table>",
        f"<p>正向效率100Pshaft/Pterm最大差{r['efficiency_positive_terminal_only_percent']['max_abs']:.3e}百分点。轴功率非负后数值匹配，DC截断仍24项不闭合；Pterm−Pem仅铜损假设正向最大0.353246W，未知原因，不强制闭合。0rpm处0.066667Hz，1rpm下限仅条件解释；相/线及峰/RMS表格对应关系并非独立接线鉴定。</p>",
        f"<p>静态编译器{r['compiled']['rows']}点×4输出独立标量差{r['compiled']['max_scalar_error_W']:.3e}W，逆Park/Clarke平衡相功率对照{r['compiled']['max_balanced_phase_reference_error_W']:.3e}W。22个0–140s源工况标签仅逐点P=ωmT，最大差{r['source_drive_cycle']['power_residual_W']['max_abs']:.3e}W。不生成时间波形、插值或能量积分。保留模型口径冲突，不推断作者错误、真实物理不守恒、优化器、独立硬件或整篇科学验收。</p></section>",
    ]
    return "".join(p)
