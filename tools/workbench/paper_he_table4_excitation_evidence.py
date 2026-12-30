"""Private numerical-only He Table4 excitation companion."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/s26031072"
PDF = "f0116f04b08066bb0f9ff0f844ec847cb3f33cb7b68a8c79c46ee2d2f843591e"
RESULT = "51f62cb6a159dc52644932f89bb2239d4367b9214dae53c10d0141bd4fc91e49"
RECEIPT = "9173faa8d25654cf672ce1669bc0810799fdf0d0c134cab834970ebdd9486e99"
ENTRY = "4a5a83c3bfe2245b9b4ff9bf90d547eb33027257fc225d5677a1ca9102d5584a"
ROOT = Path(__file__).resolve().parents[2]
PAGES = {
    "12": "de5bb86b0b3a16296f3b17767acd06beed09587b61fe302d664c43da0bc2d3e0",
    "17": "3876b774e7cfd95e77d7f36336dcfd0596fda4cc9eeab8a75e07c172fde4fa8f",
}
CORE = {
    "benchmarks/he_table4_excitation.py": ENTRY,
    "benchmarks/he_source_sweep.py": (
        "be05b3225b17e0b2b90cf88d0d8168ae8707a9600492b1c56376329ca4003c34"
    ),
    "benchmarks/he_zoh_binding.py": (
        "a911c551fe9660881d342d1ccdbcab28b5d887a49d85d2467bbd30aa0c5b3727"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "benchmarks/zhu_deadbeat_prediction.py": (
        "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
SCOPE = (
    "Source Table4 speed/load/amplitude and source 4kHz clock; conditional 10Hz carryover "
    "from Section 4.1. Nominal inverse-oracle native electrical acquisition and physical "
    "local sensitivity; no author estimator, hardware or raw voltage."
)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def pinned(root, name, digest, size=None):
    p = root / name
    require(
        p.is_file() and p.resolve() == p and p.is_relative_to(root),
        "missing, linked or escaped He evidence",
    )
    require(p.stat().st_size <= 1_000_000, "oversized He evidence")
    raw = p.read_bytes()
    require(
        (size is None or size == len(raw)) and hashlib.sha256(raw).hexdigest() == digest,
        "He evidence identity mismatch",
    )
    return raw


def checked_json(root, name, digest, size):
    raw = pinned(root, name, digest, size)
    obj = json.loads(raw)
    require(
        type(obj) is dict
        and (
            json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode()
        == raw,
        "noncanonical He evidence",
    )
    return obj


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def load_he_table4_excitation_projection(root, receipt_sha=RECEIPT):
    require(receipt_sha == RECEIPT, "untrusted He receipt")
    root = Path(os.path.abspath(root))
    r = checked_json(root, "result.json", RESULT, 10795)
    receipt = checked_json(root, "receipt.json", RECEIPT, 273)
    for path, digest in CORE.items():
        pinned(ROOT, path, digest)
    require(
        receipt == dict(doi=DOI, pdf_sha256=PDF, entry_sha256=ENTRY, result_sha256=RESULT)
        and r["doi"] == DOI
        and r["pdf_sha256"] == PDF
        and r["page_png_sha256"] == PAGES
        and r["scientific_acceptance"] is False
        and r["scope"] == SCOPE,
        "He source/scope mismatch",
    )
    s = r["source"]
    require(
        s["source_intake"]["status"] == "accepted"
        and s["source_intake"]["page_count"] == 23
        and s["source_load_nm"] == 3
        and s["source_current_injection_a"] == 0.5
        and s["conditional_injection_hz"] == 10
        and s["injection_hz_context"]
        == "Section 4.1 2000 rpm/4 Nm; conditional carryover to Table4."
        and s["source_pwm_hz"] == 4000
        and close(s["source_control_period_s"], 0.00025)
        and s["source_dc_bus_known"] is False
        and s["source_rated_voltage_v"] == 380
        and s["nominal"] == [0.64, 0.0055, 0.142]
        and s["table4"]
        == {
            "500": [0.663, 0.005556, 0.138],
            "1500": [0.671, 0.005457, 0.1391],
            "3000": [0.702, 0.005816, 0.1353],
        },
        "He source Table4 context mismatch",
    )
    rows = r["rows"]
    expected = [(n, a) for n in (500, 1500, 3000) for a in (0.0, 0.5)]
    require(
        len(rows) == 6
        and r["native_half_holds"] == 4800
        and sum(x["native_half_holds"] for x in rows) == 4800,
        "He native inventory mismatch",
    )
    cond = []
    for x, (rpm, amp) in zip(rows, expected, strict=True):
        e = x["excitation"]
        require(
            x["rpm"] == rpm
            and x["injection_a"] == amp
            and x["pwm_intervals"] == 400
            and x["native_half_holds"] == 800
            and x["max_native_reference_error_a"] < 1e-7
            and x["max_relative_jacobian_fd_error_a"] < 1e-8
            and close(x["ideal_iq_a"], 3 / (1.5 * 4 * 0.142))
            and x["source_table4_parameters"] == s["table4"][str(rpm)]
            and set(e) == {"full", "dual", "dual_gate_T", "dual_gate_H"}
            and e["full"]["rank"] == (3 if amp else 2)
            and all(e[k]["rank"] == 3 for k in ("dual", "dual_gate_T", "dual_gate_H"))
            and x["gate_accepted_periods"]["T"] <= x["gate_accepted_periods"]["H"] <= 400,
            "He native condition/rank mismatch",
        )
        if amp:
            cond.append(e["dual"]["relative_condition"])
        else:
            require(
                e["full"]["relative_condition"] is None and e["dual"]["relative_condition"] > 2000,
                "He zero-injection negative lost",
            )
    require(cond[0] < cond[1] < cond[2], "He injection condition trend mismatch")
    require(
        [x["gate_accepted_periods"]["T"] for x in rows if x["injection_a"]] == [349, 241, 63]
        and [x["gate_accepted_periods"]["H"] for x in rows if x["injection_a"]] == [369, 302, 184],
        "He polarity-gate count mismatch",
    )
    return dict(source=s, rows=rows)


def table(headers, rows):
    def cells(tag, row):
        return "<tr>" + "".join(f"<{tag}>{escape(str(x))}</{tag}>" for x in row) + "</tr>"

    return (
        "<table><thead>"
        + cells("th", headers)
        + "</thead><tbody>"
        + "".join(cells("td", row) for row in rows)
        + "</tbody></table>"
    )


def cond(p):
    return "秩亏" if p["relative_condition"] is None else f"{p['relative_condition']:.2f}"


def render_local_he_table4_excitation(view):
    rows = view["rows"]
    rank_rows = []
    residual = []
    for x in rows:
        e = x["excitation"]
        rank_rows.append(
            [
                x["rpm"],
                x["injection_a"],
                e["full"]["rank"],
                cond(e["full"]),
                e["dual"]["rank"],
                cond(e["dual"]),
                x["gate_accepted_periods"]["T"],
                cond(e["dual_gate_T"]),
                x["gate_accepted_periods"]["H"],
                cond(e["dual_gate_H"]),
                *(f"{v:.5f}" for v in e["dual"]["column_rms_a"]),
            ]
        )
        r, inductance, psi = x["source_table4_parameters"]
        residual.append(
            [
                x["rpm"],
                x["injection_a"],
                f"{r:.3f}",
                f"{1000 * inductance:.3f}",
                f"{psi:.4f}",
                f"{x['peak_inverse_oracle_voltage_v']:.3f}",
                f"{x['table4_prediction_residual']['full']['rms_a']:.6f}",
                f"{x['table4_prediction_residual']['dual']['rms_a']:.6f}",
                f"{x['max_native_reference_error_a']:.3e}",
                f"{x['max_relative_jacobian_fd_error_a']:.3e}",
            ]
        )
    return (
        '<section class="he-table4-excitation-evidence" aria-label="He Table4激励证据">'
        "<h2>He 2026：Table4工况双采样、物理激励与条件数</h2>"
        f"<p>DOI {DOI}，CC BY，23页原版严格导入通过。"
        "本诊断补充原有FFRLS及静态Table4误差证据，不更换既有模型或扩展科学验收。</p>"
        "<h3>明确的源工况，非作者闭环重放</h3>"
        "<p>源4 kHz PWM/控制、250 µs整周期、125 µs双采样，Table4 3 Nm与0.5 A d轴注入。"
        "10 Hz明确来自§4.1的2000rpm/4Nm，在Table4未重复声明，仅作为条件沿用。"
        "取Table4中500/1500/3000 rpm；R=.64Ω、Ld=Lq=5.5mH、ψ=.142 Wb、4极对，"
        "忽略损耗得到条件iq=3.5211A。每组400周期（一注入周期），加0 A注入对照。"
        "用名义精确ZOH逆解作为理想电压oracle以构建给定轨迹，"
        "不是实际电流环、估计器、逆变器或所测电压。"
        "380 V是额定电压不是已知母线，因此不判定电压可实现性。</p>"
        "<h3>物理相对参数Jacobian：零注入反例与门限</h3>"
        "<p>对固定采样状态与已施加保持电压计算R/L/ψ相对（log）参数的局部雅可比，"
        "独立有限差分校核，SVD秩阈值1e-8相对最大奇异值。"
        "在本理想固定状态，零注入整周期端点秩2，双半周期秩3但条件数很大；"
        "不能将这视为一般任意信号的秩证明或作者FFRLS收敛。"
        "0.5A注入双样本条件数132.22→394.96→758.70，随速度升高变差；"
        "相对条件数与绝对列RMS不同。R列近似不变，而L/ψ列绝对敏感度增加，"
        "不可由此推断实际噪声/SNR。两半相电流均过门限|i|sin(ωT)或|i|sin(ωH)，"
        "分别保留，实际采样判定顺序不明。门限计数均为400周期中的接受数。</p>"
        + table(
            (
                "rpm",
                "注入 A",
                "整秩",
                "整κ",
                "双秩",
                "双κ",
                "T门限数",
                "T门限κ",
                "H门限数",
                "H门限κ",
                "R列 RMS A",
                "L列 RMS A",
                "ψ列 RMS A",
            ),
            rank_rows,
        )
        + "<h3>源报告参数放入名义轨迹的同状态预测残差</h3>"
        "<p>原生OEAL静止系电压保持RK4与独立精确SPMSM解，每条件800半保持，"
        f"共4,800；局部最大差{max(x['max_native_reference_error_a'] for x in rows):.3e} A。"
        "解析相对Jacobian与中心差分最大差"
        f"{max(x['max_relative_jacobian_fd_error_a'] for x in rows):.3e} A。"
        "用Table4真实报告三参数替代名义值预测同一保持，不拟合估计器。"
        "条件0.5A半保持RMS残差.01693/.03897/.17954A；"
        "这些是名义oracle的模型差，不是作者实际采样、辨识误差或硬件残差。"
        "逆解峰值电压非真实逆变器波形。未取得原始ADC/PWM/FFRLS数据，"
        "未进行作者估计器复现或独立实验硬件验收。</p>"
        + table(
            (
                "rpm",
                "注入 A",
                "源R Ω",
                "源L mH",
                "源ψ Wb",
                "oracle峰 V",
                "整保持残差 A RMS",
                "半保持残差 A RMS",
                "独立局部差 A",
                "相对Jacobian差 A",
            ),
            residual,
        )
        + f"<details><summary>内容身份</summary><p>PDF {PDF}<br>结果 {RESULT}<br>回执 {RECEIPT}<br>"
        f"入口 {ENTRY}<br>八项依赖/既有入口校验通过</p></details></section>"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    fragment = render_local_he_table4_excitation(load_he_table4_excitation_projection(a.root))
    with a.out.open("x", encoding="utf-8") as f:
        f.write(
            '<!doctype html><html lang="zh"><meta charset="utf-8"><title>He Table4激励证据</title>'
            "<style>body{font-family:system-ui;margin:2rem}table{border-collapse:collapse}"
            "th,td{padding:6px;border:1px solid #aaa}</style>" + fragment + "</html>\n"
        )


if __name__ == "__main__":
    main()
