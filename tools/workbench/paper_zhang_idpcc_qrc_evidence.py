"""Private Zhang IDPCC/QRC exact derived evidence, stdlib-only."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/electronics15173790"
SOURCE_SHA = "b5e17b7a0f74c56f5c73df767e6ed4c787c75ff1aae710dc05ee694d0764a52c"
PAGE_SHA = "2b88e03bd5b97c182d33644e27780ba86364217e30733bd392101ac75c4460b8"
RESULT_SHA = "5435f33323b7c7c288a7fb4ad7bffce71ec90e10cf8953189cde3667302b6210"
RECEIPT_SHA = "5caf00572c07396bdd66cc5d3cb85debb4ede45e534cd3c8699ae5a425044cae"
ENTRY_SHA = "fb2d85857ccc3b99405a539ae61920d8bcebbe5b9ff84f7ef19b93b3f9bcf74c"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/zhang_idpcc_qrc.py"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def checked(root, name, digest, size=None):
    path = root / name
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "linked, escaped or missing evidence file",
    )
    require(path.stat().st_size <= 1_000_000, "oversized evidence file")
    raw = path.read_bytes()
    require(
        (size is None or size == len(raw)) and hashlib.sha256(raw).hexdigest() == digest,
        "Zhang IDPCC evidence identity mismatch",
    )
    return raw


def checked_json(root, name, digest, size):
    raw = checked(root, name, digest, size)
    value = json.loads(raw)
    require(
        type(value) is dict
        and (
            json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode()
        == raw,
        "noncanonical evidence JSON",
    )
    return value


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def load_zhang_idpcc_qrc_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Zhang IDPCC receipt")
    root = Path(os.path.abspath(root))
    result = checked_json(root, "result.json", RESULT_SHA, 127512)
    receipt = checked_json(root, "receipt.json", RECEIPT_SHA, 470)
    checked(ROOT, ENTRY, ENTRY_SHA)
    require(
        receipt
        == dict(
            schema="oeal.zhang-idpcc-qrc/1",
            doi=DOI,
            source_sha256=SOURCE_SHA,
            source_page_sha256=PAGE_SHA,
            benchmark_sha256=ENTRY_SHA,
            result_sha256=RESULT_SHA,
            hardware_acceptance=False,
            scientific_acceptance=False,
        ),
        "Zhang IDPCC receipt scope mismatch",
    )
    require(
        result["doi"] == DOI
        and result["source_sha256"] == SOURCE_SHA
        and result["source_page_sha256"] == PAGE_SHA
        and result["source_bytes"] == 3418225
        and result["hardware_acceptance"] is False
        and result["scientific_acceptance"] is False
        and result["qrc_compiler_spec_sha256"]
        == "277a29ec19f48afc72a6e600f3ced4b67f2a06fc30dbb047432722bf6099da8d"
        and result["source_eq9_c_sign"] == "printed minus Delta C; direct subtraction plus Delta C",
        "Zhang IDPCC source scope mismatch",
    )
    intake = result["intake"]
    require(
        intake["status"] == "rejected"
        and intake["reason"] == "empty or invalid page text; no OCR or guess fallback"
        and intake["raw_extract_bytes"] == 78353
        and intake["raw_extract_sha256"]
        == "f0f7b0bf8bc0bc055db170a55ef3deaa9e6e0580a236593854b57d1c84ca0bff"
        and intake["typed_transcription_sha256"]
        == "2e15725d80756c124cf983348878673fd2ae176fbf470c038d99ed2f6082637b"
        and len(intake["page_control_glyph_locations"]) == 34
        and {v[0] for v in intake["page_control_glyph_locations"]} == {5, 7, 8, 9, 11, 12},
        "Zhang IDPCC source extraction identity mismatch",
    )
    nonlinear = result["nonlinear_fal_increment"]
    require(
        close(nonlinear["difference_of_fal"], 2**0.22 - 1)
        and nonlinear["fal_of_difference"] == 1.0,
        "Zhang IDPCC nonlinear witness mismatch",
    )
    fft = result["source_display"]["fft"]
    require(
        [(r["method"], r["reported_thd_pct"]) for r in fft]
        == [("pi", 7.43), ("ieso", 4.26), ("proposed", 3.25)],
        "source FFT inventory mismatch",
    )
    fft_rows = []
    for r, dy in zip(fft, (46.8, 100.0, 117.2), strict=True):
        values = r["display_bins_pct"]
        require(
            len(values) == 46
            and r["fundamental_bin_clipped"] is True
            and r["fifth_seventh_pct"] == [values[15], values[21]],
            "source FFT bin inventory mismatch",
        )
        nonfund = [k for k in range(1, 46) if k != 3]
        for key, indices, n in (
            ("all_non_dc_nonfundamental", nonfund, 2),
            ("all_non_dc_nonfundamental_wide", nonfund, 4),
            ("harmonic_only", range(6, 46, 3), 2),
            ("dc_included_wide", [0, *nonfund], 4),
        ):
            v = [values[k] for k in indices]
            expected = [
                math.hypot(*v),
                math.hypot(*[max(0, x - n / dy) for x in v]),
                math.hypot(*[x + n / dy for x in v]),
            ]
            require(
                all(close(a, b) for a, b in zip(expected, r[key], strict=True)),
                "source FFT RSS arithmetic mismatch",
            )
        wide = r["all_non_dc_nonfundamental_wide"]
        dc = r["dc_included_wide"]
        fft_rows.append(
            [
                r["method"],
                r["reported_thd_pct"],
                f"{wide[0]:.4f}",
                f"{wide[1]:.4f}–{wide[2]:.4f}",
                f"{dc[0]:.4f}",
                f"{dc[1]:.4f}–{dc[2]:.4f}",
                *[f"{v:.4f}" for v in r["fifth_seventh_pct"]],
            ]
        )
    require(
        fft[-1]["all_non_dc_nonfundamental_wide"][2] < 3.25
        and fft[-1]["dc_included_wide"][1] < 3.25 < fft[-1]["dc_included_wide"][2],
        "Zhang IDPCC source FFT alternate definition lost",
    )
    speed = []
    require(
        [r["figure"] for r in result["source_display"]["speed"]]
        == ["11a", "11c", "11e", "13a", "13b", "13c", "13d"],
        "source speed inventory mismatch",
    )
    for r in result["source_display"]["speed"]:
        low, high = r["displayed_minmax_rpm"]
        require(close((high - low) / 2, r["half_span_rpm"]), "source speed arithmetic mismatch")
        speed.append(
            [
                r["figure"],
                r["visible_columns"],
                f"{low:.3f}–{high:.3f}",
                f"{r['half_span_rpm']:.3f}",
                "–".join(f"{v:.3f}" for v in r["max_deviation_with_guard_rpm"]),
            ]
        )
    frozen = result["qrc_coefficients"]
    require(
        [(r["gain"], r["speed_rpm"]) for r in frozen]
        == [(g, s) for g in ("initial", "tuned") for s in (-50.0, -1.0, 0.0, 1.0, 50.0)],
        "QRC frozen inventory mismatch",
    )
    poles = []
    for r in frozen:
        zero = r["speed_rpm"] == 0
        require(
            r["zero_speed_pole_cancellation"] == zero
            and r["strict_frozen_radius"] == (not zero and r["radius"] < 1.0)
            and (not zero or close(r["radius"], 1.0))
            and r["bilinear_max_error"] < 3e-7,
            "QRC zero-speed guard mismatch",
        )
        poles.append(
            [r["gain"], r["speed_rpm"], f"{r['radius']:.9f}", "否（极零相消）" if zero else "是"]
        )
    branch = [
        ("initial", "idpcc", False),
        ("initial", "ieso_both", False),
        ("initial", "ieso_both", True),
        ("tuned", "ieso_both", False),
        ("tuned", "ieso_both", True),
        ("tuned", "ieso_prediction_only", True),
    ]
    cases = result["cases"]
    require(
        [(r["model"], r["gain"], r["controller"], r["qrc"]) for r in cases]
        == [(m, g, c, q) for m in ("nominal", "common_2l", "q_only_2l") for g, c, q in branch],
        "Zhang IDPCC native inventory mismatch",
    )
    rows = []
    selected = {}
    for r in cases:
        require(
            r["status"] == "complete"
            and r["ticks"] == 12000
            and r["compiler_max_error"] == 0
            and len(r["retained_dq"]) == 120
            and r["terminal"] == r["retained_dq"][-1][1:]
            and all(
                len(p) == 3 and close(p[0], (i + 1) * 0.01) and all(math.isfinite(v) for v in p)
                for i, p in enumerate(r["retained_dq"])
            ),
            "Zhang IDPCC retained native trace mismatch",
        )
        admission = r["model"] == "nominal"
        require(
            (
                admission
                and r["voltage_clip_count"] == r["command_clip_count"] == 0
                and r["current_rmse_a"] < 0.004
            )
            or (
                not admission
                and r["current_rmse_a"] > 20.0
                and r["command_clip_count"] > 9000
                and r["voltage_clip_count"] > 4000
            ),
            "Zhang IDPCC saturation negative lost",
        )
        rows.append(
            [
                r["model"],
                r["gain"],
                r["controller"],
                "有" if r["qrc"] else "无",
                f"{r['current_rmse_a']:.6f}",
                r["command_clip_count"],
                r["voltage_clip_count"],
                f"{r['phase_fundamental_a']:.5f}",
                f"{r['phase_harmonic_only_thd_pct']:.5f}",
                f"{r['phase_all_nonfundamental_pct']:.5f}",
                "仅名义条件" if admission else "跟踪失败",
            ]
        )
        if r["gain"] == "tuned" and r["controller"] == "ieso_both" and r["qrc"]:
            selected[r["model"]] = r
    parity = max(r["independent_current_error_a"] for r in cases)
    require(
        sum(r["ticks"] for r in cases) == 216000 and parity < 4e-10 and len(selected) == 3,
        "Zhang IDPCC native parity inventory mismatch",
    )
    return {
        "fft": fft_rows,
        "speed": speed,
        "poles": poles,
        "rows": rows,
        "selected": selected,
        "parity": parity,
    }


def table(headers, rows):
    def cells(tag, values):
        return "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)

    return (
        "<div style='overflow-x:auto'><table><thead><tr>"
        + cells("th", headers)
        + "</tr></thead><tbody>"
        + "".join("<tr>" + cells("td", r) + "</tr>" for r in rows)
        + "</tbody></table></div>"
    )


def plot(case):
    values = case["retained_dq"]
    low = min(min(p[1:]) for p in values)
    high = max(max(p[1:]) for p in values)
    span = max(high - low, 1e-9)
    traces = []
    for comp, color in ((1, "#2563eb"), (2, "#b91c1c")):
        points = " ".join(
            f"{45 + p[0] / 1.2 * 590:.2f},{15 + (high - p[comp]) / span * 145:.2f}" for p in values
        )
        traces.append(f'<polyline stroke="{color}" fill="none" points="{points}"/>')
    return (
        f'<svg role="img" aria-label="retained dq samples" viewBox="0 0 660 190">'
        f'<path d="M45 15V160H635" stroke="#333" fill="none"/>'
        f'<text x="2" y="20">{high:.2f}A</text><text x="2" y="160">{low:.2f}A</text>'
        '<text x="45" y="183">0s</text><text x="595" y="183">1.2s</text>'
        + "".join(traces)
        + "</svg>"
    )


def render_local_zhang_idpcc_qrc(view):
    fft = table(
        [
            "方法",
            "原报告THD%",
            "除DC/基波RSS%",
            "±4像素范围%",
            "含DC RSS%",
            "含DC宽范围%",
            "5次%",
            "7次%",
        ],
        view["fft"],
    )
    speed = table(["源图", "可见列", "最低–最高rpm", "半峰峰rpm", "最大偏离保护rpm"], view["speed"])
    poles = table(["参数", "速度rpm", "谱半径", "严格小于1"], view["poles"])
    rows = table(
        [
            "参数模型",
            "参数集",
            "补偿端口",
            "QRC",
            "电流RMSE A",
            "命令夹限次数",
            "施加夹限次数",
            "相基波A",
            "整数谐波THD%",
            "所有非基波%",
            "条件判定",
        ],
        view["rows"],
    )
    plots = "".join(f"<h4>{escape(m)}</h4>" + plot(c) for m, c in view["selected"].items())
    return f"""<section id="local-zhang-idpcc-qrc" class="local-paper-evidence">
<h2>Zhang 等 2026：低速PMSM增量死拍、IESO与准谐振控制</h2>
<p>DOI {DOI}，CC BY 4.0。26页PDF原始严格提取拒绝
（5/7/8/9/11/12页共34个控制字形）；独立核对Eq20转录并编译，
未清洗原文。18组、216,000个原生电压保持区间，独立矩阵指数电流最大差
{view["parity"]:.3e}A，QRC编译递推误差为零。
<strong>没有作者DDPG权重、完整速度闭环或硬件复现。</strong></p>
<h3>论文真实显示数值，不是恢复原始数据</h3>
<p>Fig12使用约1.11Hz频率格，原文统计范围50Hz。显示基波柱顶被截断，
只核对相对幅值柱，不恢复原始FFT。PI7.408%和IESO4.268%的非DC、非基波
RSS包含其原报告值；所提算法2.9208%，±4像素上界3.0250%低于报告3.25%。
若包含DC，宽保护范围包含3.25%，原文未确认具体口径，保留解释和差异，
不指认作者错误。</p>{fft}
<p>Fig11/13速度显示有限窗口，三像素保护区间，不是原始测量或统计全局峰值。</p>{speed}
<h3>源公式与离散零速条件</h3>
<p>Eq9印刷−ΔC，直接相减为+ΔC；固定速度时均抵消，变速不能直接外推。
Eq17非线性差分：先fal再相减与先相减再fal不同（例 .1647336 / 1.0）。
按源明示的增量形式单独测试，不当作恒等式。
Eq20双线性变换独立复核，零速理想极零相消，但完整递推状态有单位根，
不能依据传递函数约去极点而宣称严格Schur稳定或全变速稳定。</p>{poles}
<h3>原生条件及严重失配反例</h3>
<p>源表1/2：50rpm固定速度、100µs、Rs=.077Ω、L=.745mH、4极对、磁链.1781Wb；
1Nm电流目标及源1V正交6次谐波，540V是表3硬件母线，此处条件使用。
不执行速度环和DDPG；两套已披露参数固定，补偿端口留两种解释。
0.5R/2L共轴与只q轴两分支；1.2秒，每组末0.9秒频域分析非源10秒工况。
完成积分不代表控制通过。名义QRC降低THD；失配全部严重跟踪失败，
即使某些THD较低，仍有20–35A以上RMSE及大量电压饱和。</p>{rows}
<p>以下仅为每组120个实际保留的原生电流样本，蓝id、红iq，各图纵轴独立，
且仅每100个保持周期显示一点，不能据此重建高频峰值或作者波形。
选用tuned/IESO双端口/QRC三分支，没有捏造0秒或未保留采样。</p>{plots}
<p>作者真实DDPG权重、参数更新时刻、原始速度/电流数据、实际电压时序仍未取得，
未宣称完整论文数值或独立硬件验收。</p>
<p><small>PDF SHA-256：{SOURCE_SHA}<br>渲染 SHA-256：{PAGE_SHA}<br>
代码 SHA-256：{ENTRY_SHA}<br>结果 SHA-256：{RESULT_SHA}<br>
收据 SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    html = render_local_zhang_idpcc_qrc(load_zhang_idpcc_qrc_projection(args.root))
    with args.out.open("x", encoding="utf-8") as handle:
        handle.write(
            "<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Zhang IDPCC 本地证据</title><style>body{font:16px system-ui;"
            "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
            "margin:1rem 0}td,th{border:1px solid #ccc;padding:.3rem}th{background:#eee}"
            "small{overflow-wrap:anywhere}svg{width:100%;max-width:900px}</style>"
            "<body>" + html + "</body></html>"
        )


if __name__ == "__main__":
    main()
