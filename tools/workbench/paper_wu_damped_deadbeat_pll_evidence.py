"""Private numerical-only Wu DDCPLL evidence projection."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/en19071660"
PDF = "199e96889854fdbbe711c67ea1d0955047361c8bb61d526a76b21a9112594965"
RESULT = "ada11bd7fb342a49bb4be37df387275f487fa1616e53bf850cd573147dc6c1bc"
RECEIPT = "bfce260fbb6bac6d81e3360ae4f9a833f0aebb1695e4470fc45bfe0ce699005c"
ENTRY = "9dd4821f5ee13bbece40a25acd68f5851b3f09408bed13590b531850c17afc61"
ROOT = Path(__file__).resolve().parents[2]
PAGES = {
    "08": "935a8b957c56e397b93a58b2bdffc66b9f9a9966df13c1e60a14b3ff2ef53e6a",
    "09": "6f79df5028a6c4a16557528dc5df7913878be6ef55d5a308e244edd4cbe0d5f7",
    "10": "4a5dd0c07b00a320f4ec1eac21981c053dbd412a042c20a58ec3e479b3c00a33",
    "11": "91e1af88abd6a56bdea47d4fef5eb6c646c10fc8f333dc70343773602aaaa98f",
    "12": "11cd7a4453d44c99becb3ac1b843718f0eeea97005452557fb9db7f771948182",
    "15": "c20086270e9432c02f95ed636a94b7a9be9f27c58df96a51a91e5b44a4fdce5b",
}
CORE = {
    "benchmarks/wu_damped_deadbeat_pll.py": ENTRY,
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "benchmarks/zhu_deadbeat_prediction.py": (
        "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
SCOPE = (
    "Conditional differential electrical recurrence and ideal linear PLL; "
    "source HIL display only, no author hardware or full sensorless reproduction."
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(root, name, digest, size=None):
    path = root / name
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "missing, linked or escaped Wu evidence",
    )
    require(path.stat().st_size <= 1_000_000, "oversized Wu evidence")
    raw = path.read_bytes()
    require(
        (size is None or len(raw) == size) and hashlib.sha256(raw).hexdigest() == digest,
        "Wu evidence identity mismatch",
    )
    return raw


def check_json(root, name, digest, size):
    raw = pinned(root, name, digest, size)
    obj = json.loads(raw)
    require(
        type(obj) is dict
        and (
            json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode()
        == raw,
        "noncanonical Wu evidence",
    )
    return obj


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def load_wu_damped_deadbeat_pll_projection(root, receipt_sha=RECEIPT):
    require(receipt_sha == RECEIPT, "untrusted Wu receipt")
    root = Path(os.path.abspath(root))
    r = check_json(root, "result.json", RESULT, 46452)
    receipt = check_json(root, "receipt.json", RECEIPT, 274)
    for path, digest in CORE.items():
        pinned(ROOT, path, digest)
    require(
        receipt == dict(doi=DOI, pdf_sha256=PDF, entry_sha256=ENTRY, result_sha256=RESULT)
        and r["doi"] == DOI
        and r["pdf_sha256"] == PDF
        and r["page_png_sha256"] == PAGES
        and r["scientific_acceptance"] is False
        and r["scope"] == SCOPE,
        "Wu source/scope mismatch",
    )
    i = r["intake"]
    require(
        i["status"] == "accepted"
        and i["extractor"].startswith("pdftotext:")
        and set(i["page_sha256"]) == {str(n) for n in range(1, 20)},
        "Wu intake mismatch",
    )
    s, m, c = r["source"], r["math"], r["native"]
    require(
        s["pwm_hz"] == 2000
        and close(s["ts_s"], 0.0005)
        and close(s["r_ohm"], 0.000257)
        and close(s["ld_h"], 0.000104)
        and close(s["lq_h"], 0.000156)
        and s["rated_rpm"] == 640
        and s["rated_electrical_hz"] == 96
        and s["inferred_pole_pairs"] == 9
        and s["rated_current_rms_a"] == 7270
        and s["rated_torque_nm"] == 129500
        and s["j_kg_m2"] == 750
        and close(s["gamma"], 0.25)
        and close(s["lambda_value"], 0.5),
        "Wu source table mismatch",
    )
    require(
        m["eq22_literal_duplicate_id"] is True
        and m["eq24_printed_iqd"] is True
        and m["eq32_compiler_points"] == 3
        and m["eq32_compiler_max_a"] == 0,
        "Wu equation negative mismatch",
    )
    require(
        [x["speed_fraction"] for x in m["eq27"]] == [0.0, 0.03, 0.1, 1.0]
        and all(
            x["independent_quadrature_relative_error"] < 1e-12
            and x["averaged_eq28_relative_difference"] > 0.19
            for x in m["eq27"]
        )
        and all(x["literal_eq27_relative_error"] > 1.9 for x in m["eq27"][1:]),
        "Wu Eq27 evidence mismatch",
    )
    duration = s["figure10_proposed_ramp_duration_conditional_s"]
    accel = s["implied_constant_electrical_acceleration_rad_s2"]
    require(
        len(duration) == len(accel) == 2
        and 0.074 < duration[0] < 0.076
        and 0.104 < duration[1] < 0.105
        and close(s["figure10_inset_proposed_rad"], 0.00005)
        and close(s["figure10_conventional_prose_rad"], 0.12)
        and len(m["pll"]) == 8,
        "Wu source ramp mismatch",
    )
    for x, (a, lam) in zip(
        m["pll"], [(a, lam) for a in accel for lam in (0.0, 0.5, 1.0, 1.05)], strict=True
    ):
        require(
            close(x["acceleration_rad_s2"], a)
            and close(x["lambda_value"], lam)
            and x["eq19_max_error_rad"] < 1e-14
            and (
                abs(x["terminal_error_rad"]) < 1e-12 if lam < 1 else x["terminal_error_rad"] > 1e-4
            ),
            "Wu PLL comparison mismatch",
        )
    expected = [
        (s, p, t, d)
        for s in (0.0, 0.03, 0.1, 1.0)
        for p, t, d in (
            ("average", "nominal", 1),
            ("average", "fig7", 1),
            ("salient", "nominal", 1),
            ("salient", "fig7", 1),
            ("average", "nominal", 0),
        )
    ]
    require(
        len(c) == 20 and sum(x["native_hold_intervals"] for x in c) == 2000,
        "Wu native inventory mismatch",
    )
    for x, (speed, plant, tune, delay) in zip(c, expected, strict=True):
        require(
            (x["speed_fraction"], x["plant"], x["tune"], x["command_delay_samples"])
            == (speed, plant, tune, delay)
            and x["native_hold_intervals"] == 100
            and x["independent_defect_a"] < 2e-8
            and x["flux_cancel_defect_a"] < 1e-9,
            "Wu native comparison mismatch",
        )
    require(
        c[-1]["max_ideal_error_a"] > 0.24
        and c[-1]["max_cross_axis_a"] > 0.12
        and c[-3]["max_ideal_error_a"] > 0.10,
        "Wu wrong epoch/saliency negative lost",
    )
    # No per-epoch traces in the numerical projection.
    return dict(
        source=s,
        math={**m, "pll": [{k: v for k, v in x.items() if k != "trace"} for x in m["pll"]]},
        native=[{k: v for k, v in x.items() if k != "trace"} for x in c],
    )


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


def render_local_wu_damped_deadbeat_pll(view):
    m, c = (view[k] for k in ("math", "native"))
    eqrows = [
        [
            f"{100 * x['speed_fraction']:.0f}",
            f"{x['neglected_ratio']:.3f}",
            f"{x['literal_eq27_relative_error']:.6f}",
            f"{100 * x['averaged_eq28_relative_difference']:.3f}",
            f"{x['independent_quadrature_relative_error']:.3e}",
        ]
        for x in m["eq27"]
    ]
    pllrows = [
        [
            f"{x['acceleration_rad_s2']:.2f}",
            x["lambda_value"],
            f"{x['peak_error_rad']:.6e}",
            f"{x['terminal_error_rad']:.3e}",
            f"{x['eq19_max_error_rad']:.3e}",
        ]
        for x in m["pll"]
    ]
    native = [
        [
            f"{100 * x['speed_fraction']:.0f}",
            x["plant"],
            x["tune"],
            x["command_delay_samples"],
            x["native_hold_intervals"],
            f"{x['max_ideal_error_a']:.6f}",
            f"{x['max_cross_axis_a']:.6f}",
            f"{x['terminal_error_a']:.6f}",
            f"{x['peak_differential_command_v']:.6f}",
            f"{x['independent_defect_a']:.3e}",
        ]
        for x in c
    ]
    return (
        '<section class="wu-damped-deadbeat-pll-evidence" aria-label="Wu DDCPLL数值证据">'
        "<h2>Wu 2026：低开关频率Damped Deadbeat PLL及离散电流环</h2>"
        f"<p>DOI {DOI}，CC BY，原版19页、3,628,194 B，严格导入19页通过。"
        "源实验：Typhoon HIL，不是实际电机硬件验证。</p>"
        "<h3>明确的源参数与索引约定</h3>"
        "<p>2 kHz、Ts=0.5 ms，R=.257 mΩ、Ld=.104 mH、Lq=.156 mH，"
        "额定96 Hz/640 rpm推得9极对，7270 Arms、129.5 kNm、J=750 kg·m²。"
        "γ=.25、λ=.5。Eq22字面重复id，Eq24印有iqd；不作为正确PMSM直接执行。"
        "Eq31/32采用按发出时刻旋转的一周期指令保持，输出电流体现两采样延迟。"
        "实际闭环磁链、母线、注入及ADC孔径未给定。</p>"
        "<h3>Eq27：保留印刷符号与小量近似差异</h3>"
        "<p>源Eq27分母R−jω(Lq−Ld)，从Eq25冻结EEMF并使用静止系保持独立积分得到"
        "R+jω(Lq−Ld)。表中差是复数相对差，不是作者电流误差；"
        "3%/10%额定转速下被略去项与R之比已达3.661/12.205。"
        "Eq28平均电感近似与冻结EEMF系数差20–21%，不等于完整凸极电机误差。"
        "独立Simpson积分验证正号表达式；不指称作者错误。</p>"
        + table(
            ("额定速度%", "忽略项/R", "字面Eq27相对复数差", "Eq28相对差%", "积分相对差"), eqrows
        )
        + "<h3>源HIL显示与理想线性PLL区间</h3>"
        "<p>图10传统方案正文约.12 rad，显示峰值约+.051/−.060 rad，可能指峰峰值。"
        "提议方案局部标注5e-5 rad，主图尺度不能独立分辨该量。"
        "显示速度斜坡3%→10%额定，以100 ms/div和近似端点得75–104 ms条件范围，"
        "非原始HIL轨迹。恒电角加速度405–564 rad/s²条件下，"
        "Eq15三阶差分与Eq19闭式独立吻合；λ=.5峰值7.595e-5–1.057e-4 rad，"
        "不能宣称匹配原始5e-5 rad。λ=1不衰减，λ=1.05发散；"
        "均保留。未复现高频注入解调或作者完整PLL。</p>"
        + table(("条件加速度 rad/s²", "λ", "峰相差 rad", "末相差 rad", "独立闭式差 rad"), pllrows)
        + "<h3>OEAL原生差分电流环，全部20分支</h3>"
        "<p>Eq32两采样离散模型3点通过编译校验；1 A q轴条件阶跃、每分支100保持区间，"
        "共2,000。原生RK4相对独立矩阵指数局部差最大"
        f"{max(x['independent_defect_a'] for x in c):.3e} A，"
        f"更换虚拟磁链差分抵消最大{max(x['flux_cancel_defect_a'] for x in c):.3e} A。"
        "average=平均电感模型，salient=实际源Ld/Lq差，fig7=0.7R/1.3L参数。"
        "delay=0是故意错误时序对照。绝对电流/电压饱和与母线未知，"
        "仅差分电压和电流，不是实际载波波形、硬件或作者闭环复现。"
        "未进行完整科学或硬件验收。</p>"
        + table(
            (
                "额定速度%",
                "植物",
                "参数",
                "指令延迟采样数",
                "区间数",
                "最大理想差 A",
                "最大交轴 A",
                "末误差 A",
                "差分指令峰 V",
                "独立局部差 A",
            ),
            native,
        )
        + f"<details><summary>内容身份</summary><p>PDF {PDF}<br>结果 {RESULT}<br>回执 {RECEIPT}<br>"
        f"入口 {ENTRY}<br>七项核心依赖校验通过</p></details></section>"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    fragment = render_local_wu_damped_deadbeat_pll(load_wu_damped_deadbeat_pll_projection(a.root))
    with a.out.open("x", encoding="utf-8") as f:
        f.write(
            '<!doctype html><html lang="zh"><meta charset="utf-8"><title>Wu DDCPLL证据</title>'
            "<style>body{font-family:system-ui;margin:2rem}table{border-collapse:collapse}"
            "th,td{padding:6px;border:1px solid #aaa}</style>" + fragment + "</html>\n"
        )


if __name__ == "__main__":
    main()
