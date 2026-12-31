"""Private aggregate only for reviewed Skarolek Fig11/12 display evidence."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/electronics11091503"
ROW_SHA = "e5445fa0e28a14d0eb33c87fa308bf6133ac82f1dd7e742ef2759e29f1eb4dbe"
MANIFEST_SHA = "c295dd1f099fb8b683cd15a4735a9302d37a8782e77332c5717941ed5a087a2b"
RESULT_SHA = "3981763db441c4c490439f38c5142b8446721cc4150725a2d3c93fec0bb2d9c2"
CODE_SHA = "0f388bbdcbaeb2c2a7c1fa4f0bdd9f4139dc5cda32d68dda8c5e81f88507dea5"
PDF_SHA = "4225e6c0749dc93a62222ec62888761906e0b438d13cbc913db7d48c60eba59b"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/skarolek_fig1112_input.py"
PINS = {
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
RGB = {
    "333": "fecba89eff0a880852970ebcd0a0898d75fc5db8eb7c0a1dc782cd631c0bba88",
    "334": "53fe51b6ef439f5ecd024b215b637fd7d595d80172357a4e6eedbbb155a7aad0",
}
SPEEDS, LOADS = (1500, 2000, 2500), (200, 100, 50, 33, 25)


def validate(r):
    require(
        r["doi"] == DOI and r["source_sha256"] == PDF_SHA
        and r["source_figure_rgb_sha256"] == RGB
        and r["runner_sha256"] == CODE_SHA and r["core_sha256"] == PINS
        and r["pwm_hz"] == 100000 and r["current_control_hz"] == 25000 and r["lut_hz"] == 10
        and r["bus_v"] == 100
        and r["source_scope"] == "page 10 Fig11/12 display bounds, not raw measurements"
        and r["original_scientific_acceptance"] is False
        and r["independent_hardware_acceptance"] is False,
        "Skarolek Fig11/12 identity or scope differs",
    )
    rows = r["source_display"]
    require([(a["rpm"], a["load_ohm"]) for a in rows] ==
            [(s, load) for s in SPEEDS for load in LOADS], "Skarolek condition grid differs")
    require(sum(a["raw_markers"] for a in rows) == 315, "Skarolek raw marker count differs")
    for key in ("guard_4_3", "guard_8_6"):
        guards = [a[key] for a in rows]
        require(sum(a["compared_nonzero"] for a in guards) == 284
                and sum(a["normalization_miss_count"] for a in guards) == 0
                and sum(a["wrong_shared_speed_baseline_miss_count"] for a in guards) == 224
                and all(a["normalized_defined_origin_interval_pu"] == [1., 1.] for a in guards),
                "Skarolek normalization or origin differs")
        for a in rows:
            g = a[key]
            if a["rpm"] == 2500:
                require(g["normalized_endpoint_interval_pu"][1] < 1
                        and g["normalized_resolved_rising_edges"] == 0
                        and 0 not in g["normalized_min_candidates_including_unresolved"],
                        "Skarolek FW display bounds differ")
    native = r["conditional_native"]
    require(len(native) == 10 and sum(a["native_samples"] for a in native) == 4
            and sum(a["status"] == "rejected_voltage_circle" for a in native) == 6
            and all(a["rpm"] == 2500 for a in native),
            "Skarolek native condition scope differs")
    admitted = [a for a in native if a["native_samples"]]
    require(sum(a["wrong_q_emf_sign"] for a in admitted) == 2
            and all(a["reference_max_error_a_per_s"] < 1e-10 for a in admitted)
            and all(a["residual_a_per_s"] == [0., 0.] for a in admitted
                    if not a["wrong_q_emf_sign"])
            and all(a["residual_a_per_s"][1] < -9000 for a in admitted
                    if a["wrong_q_emf_sign"]),
            "Skarolek native derivative or sign negative differs")


def load_skarolek_fig1112_projection(result_path, result_sha, pdf_path, row, manifest):
    require(type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA,
            "canonical Skarolek Fig11/12 catalog or manifest row differs")
    require(result_sha == RESULT_SHA, "reviewed Skarolek Fig11/12 result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 62134 and _digest(raw) == RESULT_SHA, "Skarolek aggregate bytes differ")
    r = json.loads(raw)
    require((json.dumps(r, indent=2, sort_keys=True, allow_nan=False)+"\n").encode() == raw,
            "noncanonical Skarolek aggregate")
    validate(r)
    p = Path(pdf_path).absolute()
    require(p.is_file() and p.resolve() == p and p.stat().st_size == 7036479,
            "missing, linked or changed Skarolek exact publisher PDF")
    pdf = p.read_bytes()
    require(len(pdf) == 7036479 and pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA,
            "Skarolek source PDF identity differs")
    for rel, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, rel).read_bytes()) == digest,
                "Skarolek runner/core identity differs")
    return r


def _band(v):
    return f"[{v[0]:.5f}, {v[1]:.5f}]"


def _table_status(g):
    if "table2_baseline_overlap" not in g:
        return "—"
    return ("重合" if g["table2_baseline_overlap"] else "不重合") + " / " + (
        "重合" if g["table2_min_overlap"] else "不重合")


def render_local_skarolek_fig1112(r):
    validate(r)
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="skarolek-fig1112-input">',
        "<h4>Skarolek · Fig.11/12 输入电流归一化和显示范围</h4>",
        "<p>精确期刊正式版，第10页。仅展示审阅过的派生数值汇总，不含原图、"
        "原始测量序列或新仿真。通用PDF摄取的控制字符拒绝仍保留，未清洗或绕过。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"汇总 <code>{RESULT_SHA}</code></p>",
        "<p>Fig.11 315个标记（15条曲线×21个整数阈值）；"
        "Fig.12 284/300 个非零阈值可辨识，16个不可见/不确定点未填补。"
        "每条曲线自己的 I(0) 归一化：284/284 显示区间重合；"
        "错误使用同转速200Ω公共分母：224/284 不重合。"
        "零阈值按定义严格为[1,1]，参与最小值和相邻变化判断，"
        "并不等于所有原图颜色在零点可见。4/8px 原标记、3/6px 归一化曲线容差"
        "不是统计置信区间或测量精度。</p>",
        "<p>100V DC恒定，电流比等于输入功率比，不是逆变器独立损耗比。"
        "PWM 100 kHz、采样与控制 25 kHz、LUT 10 Hz 分别定义。"
        "不推断THD或损耗最优点。</p>",
        "<h5>显示区间和 Table 2 数值</h5>",
        "<p>下表最小值区间仅来自可见颜色；候选数包含未解析非零阈值和区间并列。"
        "末列分别比较 Table 2 零阈值/最小电流。1500 rpm四组在4px均不重合；"
        "8px下50Ω零阈值和33Ω两项仍不重合。2000 rpm五组均重合。"
        "不推断作者错误，不将不同实验条件视为同一测量。</p>",
        "<table><thead><tr><th>rpm/Ω</th><th>Fig.12终点 p.u.（3px）</th>"
        "<th>可见最低 p.u.（3px）</th><th>候选数（3/6px）</th>"
        "<th>Table 2（4px；8px）</th></tr></thead><tbody>",
    ]
    for a in r["source_display"]:
        g, w = a["guard_4_3"], a["guard_8_6"]
        parts.append(
            f'<tr><td>{a["rpm"]}/{a["load_ohm"]}</td>'
            f'<td>{_band(g["normalized_endpoint_interval_pu"])}</td>'
            f'<td>{_band(g["normalized_min_visible_interval_pu"])}</td>'
            f'<td>{len(g["normalized_min_candidates_including_unresolved"])}/'
            f'{len(w["normalized_min_candidates_including_unresolved"])}</td>'
            f'<td>{_table_status(g)}；{_table_status(w)}</td></tr>'
        )
    parts += [
        "</tbody></table>",
        "<p>2500 rpm（文中弱磁区）五组20%终点均低于1，显示区间无可区分相邻上升；"
        "不可证明严格单调或唯一最优阈值，原始标记中心的小幅上升仍保留不确定。</p>",
        "<h5>条件原生电气导数与电压约束</h5>",
        "<p>采用源Table 1 R=1.63Ω、Ld=10.3mH、Lq=10.9mH、p=2，"
        "固定2500 rpm；id=0/−1A、iq=1A仅为条件分支。"
        "dq幅值≤3.6A是条件限制，而非推断印刷电流约定。"
        "按100V/√3理想线性电压圆求正q磁链边界，乘0.95/1.05；"
        "另试90%裕量，不拟合实际磁链。10个条件：2个原生零电流导数、"
        "6个电压圆拒绝、2个错误反电势符号反例。</p>",
    ]
    for a in r["conditional_native"]:
        if a["native_samples"] and a["wrong_q_emf_sign"]:
            parts.append(f'<p>符号负例 id={a["id_a"]:.0f} A：dq导数 '
                         f'iq={a["residual_a_per_s"][1]:.2f} A/s；'
                         f'独立代数参考差≤{a["reference_max_error_a_per_s"]:.3g} A/s。</p>')
    parts += [
        "<p>只验证静态电气导数，不重跑动力学或闭环。未知实际磁链、"
        "负载转矩、弱磁id/iq、PI及脉冲级电压；无真实逆变器损耗最优值、"
        "完整论文复现或独立硬件验收。</p></section>",
    ]
    return "".join(parts)
