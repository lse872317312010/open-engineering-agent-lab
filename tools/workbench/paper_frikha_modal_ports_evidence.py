"""Private numerical Frikha modal-port projection; no source decoder or replay."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/en19215286"
ROW_SHA = "3d73aa1733008c55b8176843175196f2a05c1671f8437eda67a15924f2e1fdb5"
MANIFEST_SHA = "6140c9ebee33178c8aa5d56d38bb08f9e64b152662c3a31bbb5d06ec8d44a62a"
RESULT_SHA = "be92a122abe471b34691963afab19fdc7c19043ba542ab43746a0d2804a5c323"
CODE_SHA = "6a8c801e9eb7319a51420ddc4386fe2dc2d9d18b048900d364ed04144782bc03"
SOURCE_SHA = "212a1760be6c5bb11f55affba03f55c8bbb8f3addf25f966f3398b98066698e5"
ENTRY = "benchmarks/frikha_modal_ports.py"
SOURCE = "benchmarks/frikha_modal_ports.md"


def validate(r):
    require(
        r["doi"] == DOI
        and r["source_note_sha256"] == SOURCE_SHA
        and r["runner_sha256"] == CODE_SHA
        and r["source_kind"] == (
            "indexed publisher VOR; no present binary, previous exact PDF historical only"
        )
        and r["scope"] == (
            "conditional crossover and balanced modal port algebra; no original xy "
            "identification, control, inverter or hardware replay"
        ),
        "Frikha modal source/scope differs",
    )
    b = r["bounds"]
    require(
        b["printed_PM_overlaps_exact_half_sample"] is False
        and b["exact_exponential_PM_outer_deg"][1] < b["source_PM_rounding_deg"][0]
        and len(r["ports"]) == 4
        and len(r["unit_hold_responses"]) == 4
        and all(p["line_voltage_rank"] == 4
                and p["two_common_mode_null_error"] == 0
                and p["literal_xy_counter_rotation_error"] > .5
                and p["reflected_xy_counter_rotation_error"] < 1e-10
                and p["same_dq_block_error_H"] < 1e-18
                and min(p["full_positive_min_eigen_H"]) > 0 for p in r["ports"])
        and all(x["rk4_parity_A_per_V"] < 1e-9 for x in r["unit_hold_responses"]),
        "Frikha modal scope/negative counts differ",
    )
    return r


def load_frikha_modal_ports_projection(result_path, result_sha, catalog_row, manifest_row):
    require(
        type(catalog_row) is dict and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Frikha paper row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Frikha modal aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 5589 and _digest(raw) == RESULT_SHA, "Frikha modal aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical aggregate",
    )
    for rel, pin in ((ENTRY, CODE_SHA), (SOURCE, SOURCE_SHA)):
        require(_digest(_file(ROOT, rel).read_bytes()) == pin, "Frikha modal source/code differs")
    return validate(r)


def render_local_frikha_modal_ports(r):
    validate(r)
    b = r["bounds"]
    lo, hi = b["conditional_L_bounds_H"]
    pmin, pmax = b["exact_exponential_PM_outer_deg"]
    dmin, dmax = b["delay_compatible_outer_us"]
    out = [
        '<section class="local-paper-evidence" data-local-evidence="frikha-modal-ports">',
        "<h4>Frikha · 六相横向子空间端口与条件非唯一性</h4>",
        "<p>公开出版社索引原文 §3.1–3.4 Eq1–9、表5/6/8/13、§5.2；"
        "本次未取得实际PDF字节，旧超限PDF来源证据保留而不改通用入口。"
        "两组三相绕组电角差30°，原文未给出测量Lx/Ly；非原生六相闭环。</p>",
        f"<p>数值说明 <code>{SOURCE_SHA}</code><br>代码 <code>{CODE_SHA}</code>"
        f"<br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>表8 x/y Kp=.05, Ki=36, fc=869.82Hz, PM=72.49°, GM=15.26dB, "
        "BW=1300.82Hz, OS=2.09%。名义相电阻3mΩ、假设末位就近舍入，"
        f"由幅值穿越反演条件L为 {lo*1e6:.6f}–{hi*1e6:.6f}µH，"
        f"中心 {b['nominal_xy_crossover_L_H']*1e6:.6f}µH，非实测泄漏电感。"
        f"若延时严格50µs指数模型，PM保守外界 {pmin:.6f}–{pmax:.6f}°，"
        "不覆盖原文72.485–72.495°印刷区间；"
        f"条件兼容延时外界 {dmin:.6f}–{dmax:.6f}µs，"
        "不代表作者实测延时；实际Rxy、精度、延时实现未知，不定性为作者错误。</p>",
        "<p>Eq3/4印刷矩阵P归一化候选P/2，平衡相功率为模态功率3倍；"
        "印刷xy与dq同旋，Eq5横向项异旋；单独反射y坐标的候选满足异旋方向，"
        "不冒充作者变换实现。假定组内线电压接线，秩4，"
        "两个独立组共模不可见；实际探头分配/中性点及零序阻抗未知。</p>",
        "<p>4个角度、两种正定相域矩阵扩展：共享dq块，横向电感不同。"
        "固定任意正零序电感只为数学补全，不代表真实绕组。"
        "表13的三个平衡dq参考空间RMS仍为70.7107/50/70.7107A，"
        "不是实测相电流或THD。按源PWM 20kHz/控制10kHz、500rpm，"
        "独立实状态RK4与复数解析单位x电压灵敏度对照如下；"
        "单位电压灵敏度A/V不是作者注入命令。</p>",
        "<table><thead><tr><th>Lxy条件分支</th><th>保持 µs</th>"
        "<th>x A/V</th><th>y A/V</th><th>RK4误差 A/V</th></tr></thead><tbody>",
    ]
    for row in r["unit_hold_responses"]:
        x,y = row["unit_voltage_sensitivity_A_per_V"]
        branch = "低界" if row["branch"] == "low" else "高界"
        out.append(
            f"<tr><td>{branch}</td><td>{row['hold_s']*1e6:g}</td>"
            f"<td>{x:.6f}</td><td>{y:.6f}</td><td>{row['rk4_parity_A_per_V']:.3g}</td></tr>"
        )
    out += [
        "</tbody></table><p>仅条件端口算术和非唯一性反例，不重跑旧dq实验；"
        "无本次原始PDF、原始测量数据、作者xy辨识、原生全六相动态、"
        "原文数值验收或硬件验收。</p></section>",
    ]
    return "".join(out)
