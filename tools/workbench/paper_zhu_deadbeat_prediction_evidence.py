"""Private numerical-only read-only projection of Zhu 2020 prediction evidence."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/electronics981325"
SOURCE_SHA = "d661adb250c76e0f7df73697cbeea46a1c7b95cfa0de38558075ea3adc44d087"
RESULT_SHA = "cee2eb8c8b2c9caba8933180bf0de537727788998f9e9a392dc832f63943aabf"
RECEIPT_SHA = "ba28324c8ed4e01107f4b269a636f8e389fb2125cc1b0af733c3c139029c65b4"
ENTRY_SHA = "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434"
FORMULA_PAGES = {
    "7": "9ab1cacc4270c912b7871908784b50087d5e904cbf5d8d4f2454d9c27efa072e",
    "8": "31e0d8b2fcb108c24bda72ac4c97f1325e0f4160eecc09fa7eee2a5e29dcc4b2",
}
PPM = {
    "12": "9ca85adf652c776616390e9459e7650fa70901987c30473e806390dbe0d55da8",
    "14": "634854eab16745d10ea9826362b8264df2d359310e84b6df966d9650dd1ecc5a",
    "15": "db5afba5419ac53644a8264a98b57566bc6a3eeb67c248bd1c3cdf60cafaf394",
}
ROOT = Path(__file__).resolve().parents[2]
CORE = {
    "benchmarks/zhu_deadbeat_prediction.py": ENTRY_SHA,
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
SCOPE = (
    "Conditional fixed-speed native current demand, not source speed loop/PLL/hardware. "
    "Rated 36V treated conditionally as DC bus; actual bus and K3 unavailable."
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked_bytes(root, name, digest, size=None):
    path = root / name
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "linked, escaped or missing Zhu evidence",
    )
    require(path.stat().st_size <= 1_000_000, "oversized Zhu evidence")
    raw = path.read_bytes()
    require(
        (size is None or len(raw) == size) and hashlib.sha256(raw).hexdigest() == digest,
        "Zhu evidence identity mismatch",
    )
    return raw


def checked_json(root, name, digest, size):
    raw = checked_bytes(root, name, digest, size)
    obj = json.loads(raw)
    require(
        type(obj) is dict
        and (
            json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode()
        == raw,
        "noncanonical Zhu JSON",
    )
    return obj


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def load_zhu_deadbeat_prediction_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Zhu receipt")
    root = Path(os.path.abspath(root))
    r = checked_json(root, "result.json", RESULT_SHA, 144575)
    receipt = checked_json(root, "receipt.json", RECEIPT_SHA, 281)
    for path, digest in CORE.items():
        checked_bytes(ROOT, path, digest)
    require(
        receipt
        == dict(doi=DOI, entry_sha256=ENTRY_SHA, pdf_sha256=SOURCE_SHA, result_sha256=RESULT_SHA),
        "Zhu receipt scope mismatch",
    )
    require(
        r["doi"] == DOI
        and r["pdf_sha256"] == SOURCE_SHA
        and r["pdf_bytes"] == 18226586
        and r["ppm_sha256"] == PPM
        and r["formula_pages_sha256"] == FORMULA_PAGES
        and r["scope"] == SCOPE
        and r["scientific_acceptance"] is False,
        "Zhu source scope mismatch",
    )
    i = r["intake"]
    require(
        i["status"] == "rejected"
        and i["reason"] == "empty or invalid page text; no OCR or guess fallback"
        and i["raw_bytes"] == 66338
        and i["raw_sha256"] == "7024b8c97c4e48c535385971921ef7c898b0543cd76729a5e17af581924c5417"
        and len(i["control_glyphs"]) == 33
        and {p[0] for p in i["control_glyphs"]} == {1, 3, 4, 6, 7, 8, 9},
        "Zhu source rejection lost",
    )
    figures = r["figures"]
    require(
        [f["figure"] for f in figures] == ["10" + c for c in "abcd"] + ["14" + c for c in "abcdef"],
        "Zhu source figure inventory mismatch",
    )
    for f in figures:
        is_current = f["figure"].startswith("10")
        require(
            f["unit"] == ("A" if is_current else "deg")
            and f["tested_bound"] == (0.4 if is_current else 4.0)
            and f["claim_applies"] == (not is_current or f["figure"] in ("10b", "10d"))
            and f["min"] <= f["max"]
            and close(f["max_abs"], max(abs(f["min"]), abs(f["max"])))
            and close(f["guard6"], 2 * f["guard3"])
            and f["guard3"] > 0
            and f["outside_3px"] == (f["max_abs"] - f["guard3"] > f["tested_bound"])
            and f["outside_6px"] == (f["max_abs"] - f["guard6"] > f["tested_bound"])
            and f["visible_columns"] >= 0.7 * f["columns"],
            "Zhu source interval mismatch",
        )
    require(
        [f["figure"] for f in figures if f["claim_applies"] and f["outside_6px"]]
        == ["10b", "10d", "14a"]
        and figures[-2]["condition"] == "3000rpm load label conflict",
        "Zhu uncertainty counterexample lost",
    )
    s = r["scalar"]
    require(
        s["typed_cases"] == 6
        and s["compiler_max_v"] == 0
        and s["literal_eq22_rejection"] == "addition/subtraction dimensions differ"
        and close(s["eq25_independent_flux_term_a"], -6e-4 * s["eq25_literal_flux_number_not_a"])
        and s["eq25_literal_flux_number_not_a"] < 0 < s["eq25_independent_flux_term_a"],
        "Zhu typed formula evidence mismatch",
    )
    jury = s["jury"]
    require(
        [(a["ratio"], a["kts"]) for a in jury]
        == [(ratio, g) for ratio in (1.0, 1.5) for g in (0.0, 0.05, 2 / 3, 0.7)]
        and [a["strict_stable"] for a in jury]
        == [False, True, True, True, False, True, False, False]
        and jury[-1]["radius"] > 1,
        "Zhu Jury boundary evidence lost",
    )
    rows = r["native"]
    expected = [
        (m, 1.0, 1.0, 0.0, 0.5)
        for m in ("source29", "derived22", "conventional20", "exact_horizon")
    ]
    expected += [
        (m, ratio, p, g, 0.5)
        for m in ("source29", "derived22")
        for ratio, p in ((1.5, 1.0), (1.0, 1.5))
        for g in (0.0, 0.05, 0.7)
    ]
    expected += [("source29", 1.0, 1.0, 0.0, 0.0), ("source29", 1.5, 1.0, 0.05, 0.0)]
    require(
        [
            (x["mode"], x["ldq_ratio"], x["flux_ratio"], x["k3ts"], x["angle_offset_period"])
            for x in rows
        ]
        == expected
        and sum(x["ticks"] for x in rows) == 10800
        and sum(x["rated_current_exceed_samples"] for x in rows) == 1372
        and sum(x["rated_current_exceed_samples"] > 0 for x in rows) == 4,
        "Zhu native branch inventory mismatch",
    )
    for x in rows:
        require(
            x["completed"] is True
            and x["ticks"] == 600
            and len(x["trace"]) == 61
            and [p[0] for p in x["trace"]] == [*range(1, 600, 10), 600]
            and all(len(p) == 7 and all(math.isfinite(v) for v in p) for p in x["trace"])
            and 0 <= x["clamps"] <= 600
            and 0 <= x["rated_current_exceed_samples"] <= 600
            and 0 <= x["native_max_diff_a"] < 1e-6,
            "Zhu native retained sample mismatch",
        )
    require(
        rows[3]["sample_rms_a"] > rows[3]["boundary_rms_a"]
        and rows[5]["terminal_d_a"] < -40
        and abs(rows[11]["terminal_d_a"]) < 0.2
        and rows[-2]["clamps"] == 514,
        "Zhu timing and source29 negative lost",
    )
    return dict(figures=figures, scalar=s, native=rows)


def table(headers, rows):
    return (
        "<table><thead><tr>"
        + "".join("<th>" + escape(str(v)) + "</th>" for v in headers)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join("<td>" + escape(str(v)) + "</td>" for v in row) + "</tr>"
            for row in rows
        )
        + "</tbody></table>"
    )


def render_local_zhu_deadbeat_prediction(view):
    figures, s, cases = (view[k] for k in ("figures", "scalar", "native"))
    figrows = []
    for f in figures:
        figrows.append(
            [
                f["figure"],
                f["condition"],
                f["unit"],
                f"{f['min']:.3f} / {f['max']:.3f}",
                f"{f['max_abs']:.3f}",
                f"{f['max_abs'] - f['guard3']:.3f}–{f['max_abs'] + f['guard3']:.3f}",
                f"{f['max_abs'] - f['guard6']:.3f}–{f['max_abs'] + f['guard6']:.3f}",
                (
                    "不适用"
                    if not f["claim_applies"]
                    else ("仍超界" if f["outside_6px"] else "未判超界")
                ),
            ]
        )
    juryrows = [
        [
            x["ratio"],
            f"{x['kts']:.6f}",
            f"{x['radius']:.6f}",
            "严格稳定" if x["strict_stable"] else "非严格稳定",
        ]
        for x in s["jury"]
    ]
    rows = [
        [
            x["mode"],
            x["ldq_ratio"],
            x["flux_ratio"],
            x["k3ts"],
            x["angle_offset_period"],
            x["ticks"],
            x["clamps"],
            x["rated_current_exceed_samples"],
            f"{x['sample_rms_a']:.5f}",
            f"{x['boundary_rms_a']:.5f}",
            f"{x['terminal_d_a']:.5f}",
            f"{x['terminal_q_error_a']:.5f}",
            f"{x['post_tail_max_a']:.5f}",
        ]
        for x in cases
    ]
    diff = max(x["native_max_diff_a"] for x in cases)
    return (
        '<section class="zhu-deadbeat-prediction-evidence" aria-label="Zhu无差拍电流预测数值证据">'
        "<h2>Zhu 2020：1.5周期电流预测及源图表条件复核</h2>"
        f"<p>DOI {DOI}，CC BY，17页，18,226,586 B。原 PDF 严格导入拒绝，"
        "33个控制字符，提取层重复/错位，未用清洗替代。源公式页7/8独立目视确认；"
        "另行类型化Eq22/23，6个编译样本差0 V，字面缺Ts项被拒绝"
        "（addition/subtraction dimensions differ）。</p>"
        "<h3>中点采样与PWM末端：不是同一目标时刻</h3>"
        "<p>Fig5 给出采样中点后0.5Ts至下一次PWM更新；1Ts后是下一测量中点，"
        "1.5Ts后才是下一PWM末端，不能把预测末端电流当作下一采样。"
        "源Eq22电感项无Ts，q交叉项为负号，Eq23/24补Ts且假设实际id=0；"
        "由两式相减，独立磁链项 −6TsωΔψ/(3R′Ts+4L′)，与印刷Eq25/28正号且无Ts不同。"
        f"条件1.5倍控制器磁链：独立项 {s['eq25_independent_flux_term_a']:.3f} A，"
        f"印刷值 {s['eq25_literal_flux_number_not_a']:.3f}（A/s，不能当A）。"
        "Eq29实际图像是磁链正号，不采用错位提取；原d轴简式没有对实测id的电阻/电感校正。"
        "K3实际值未给出。下表仅Eq34/36标量Jury条件，不替代延迟系统稳定性。</p>"
        + table(("L控制器/实际", "K3Ts", "标量谱半径", "严格Jury判定"), juryrows)
        + "<h3>源显示数值与保守像素区间</h3>"
        "<p>Fig10：3000rpm、0.2Nm负载，提议方法d/q峰值0.523/0.459 A；"
        "Fig14a：1000rpm空载4.612°。3及6像素守卫下仍超出文中0.4A与4°显示界限，"
        "q轴6像素差异很窄。14e图注写3000rpm/0.4Nm，正文指空载，条件未解决。"
        "下表只记录可见峰值与守卫区间，不重建原始采样、不判断作者错误。</p>"
        + table(
            ("图", "工况", "单位", "最小/最大", "绝对峰", "±3px峰区间", "±6px峰区间", "文字界限"),
            figrows,
        )
        + "<h3>OEAL 原生条件对照：非作者速度环、Luenberger、PLL或硬件</h3>"
        "<p>固定3000rpm真值、x轴电流目标0，0.2Nm映射q目标3.0303A，"
        "Ts100µs，Rs=.0113Ω，L=.322mH，ψ=.011Wb，p=4。"
        "额定36V仅条件作为直流母线；实际Vdc、K3和PWM角度基准未确定。"
        "18 条件、10,800 周期、21,600 半保持区间，"
        f"独立解析最大局部误差 {diff:.3e} A。"
        "全部数值路径完成，不等于科学通过：四枝共1,372个样本超过源额定转矩推导峰值19.242A；"
        "未设作者实际过流限制，不视为可行硬件点。"
        "原Eq29 d简式在1.5倍控制器L、K3Ts=.05条件出现−45.986A的d轴终值，"
        "完整独立推导为−0.190A；原文实验补偿后d轴接近零，不能以本条件结果称作者复现。"
        "角度offset定义为实际施加PWM内相对装载边界0或0.5Ts；"
        "source29名义条件起点角度产生514次限幅，中点仅1次。"
        "sample RMS是下一采样中点，boundary RMS是独立模型在1.5Ts边界的计算误差。</p>"
        + table(
            (
                "控制器",
                "L比",
                "磁链比",
                "K3Ts",
                "角度offset/Ts",
                "周期",
                "限幅",
                "超额定样本",
                "sample RMS A",
                "boundary RMS A",
                "末端id A",
                "末端iq误差 A",
                "末100点最大误差 A",
            ),
            rows,
        )
        + "<p>局部源公式、图表和独立模型验证；未宣称完整原论文控制器、"
        "传感器无感估计、硬件或科学验收。</p>"
        + f"<details><summary>内容身份</summary><p>PDF {SOURCE_SHA}<br>结果 {RESULT_SHA}<br>"
        f"回执 {RECEIPT_SHA}<br>入口 {ENTRY_SHA}<br>六项核心依赖校验通过</p></details></section>"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    out = render_local_zhu_deadbeat_prediction(load_zhu_deadbeat_prediction_projection(args.root))
    with args.out.open("x", encoding="utf-8") as f:
        f.write(
            '<!doctype html><html lang="zh"><meta charset="utf-8"><title>Zhu电流预测证据</title>'
            "<style>body{font-family:system-ui;margin:2rem;max-width:1200px}"
            "table{border-collapse:collapse;font-size:.9rem}"
            "td,th{padding:6px;border:1px solid #aaa}</style>" + out + "</html>\n"
        )


if __name__ == "__main__":
    main()
