"""Exact private Fang Fig9/12 aggregate, not Fig13 or original timing admission."""

import json
import math
from pathlib import Path

from benchmarks.fang_source_plateaus import IMAGES, PDF_BYTES, PDF_SHA, PINS
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/en17112649"
HISTORICAL_ROW = "c645fe2f0f7c2378c08e5e7ae5f06077b0ee7db96aea8042f365ef985d3d361b"
RESULT_SHA = "638ac264bc86938dea0aa07068bd913f13b38ddcf073d1eed447799544ff6d44"
CODE_SHA = "620084b7049e1954b31b65a727318fb59d6b8c5548e8b6def4ed2f054ba84040"


def _interval(bounds):
    require(
        isinstance(bounds, list)
        and len(bounds) == 2
        and all(math.isfinite(x) for x in bounds)
        and bounds[0] <= bounds[1],
        "Fang finite visible envelope differs",
    )
    return bounds


def load_fang_source_plateaus_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("doi") == DOI
        and historical_row.get("in_fixed_24") == 1
        and historical_row.get("group") == "A"
        and document_hash(historical_row) == HISTORICAL_ROW,
        "Fang canonical historical fixed24 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Fang Fig9/12 aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Fang visible aggregate bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.fang-source-plateaus/1"
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["benchmark_sha256"] == CODE_SHA
        and r["native_code_pins"] == PINS
        and r["scope"]["science"] is False
        and r["scope"]["hardware"] is False
        and r["scope"]["no_fit_to_midpoints"] is True,
        "Fang source aggregate scope differs",
    )
    for path_name, digest in (PINS | {"benchmarks/fang_source_plateaus.py": CODE_SHA}).items():
        require(
            _digest(_file(ROOT, path_name).read_bytes()) == digest,
            "Fang reviewed code/source differs",
        )
    pdf = Path(pdf_path).absolute()
    require(pdf.resolve() == pdf and pdf.is_file(), "linked or missing Fang original PDF")
    require(
        pdf.stat().st_size == PDF_BYTES and _digest(pdf.read_bytes()) == PDF_SHA,
        "Fang original PDF identity differs",
    )
    require(
        r["embedded_rgb_identities"]
        == [dict(image_ordinal=n, sha256=d, size_px=list(size)) for n, (d, size) in IMAGES.items()]
        and set(IMAGES) == {1, 6, 7},
        "Fang exact Fig9/12 image manifest differs",
    )
    timing = r["fig9_timing"]
    require(set(timing) == {"dpcc", "mfcc"}, "Fang Fig9 timing rows differ")
    for row in timing.values():
        red, blue = (_interval(row[n]) for n in ("red_delay_ms", "blue_delay_ms"))
        require(
            red[0] <= 0.1 <= red[1] < blue[0] <= 0.2 <= blue[1],
            "Fang visible step timing witness differs",
        )
    rows = r["source_midpoint_comparisons"]
    expected = dict(
        **{
            "12a": ("f12_dpcc_half", 7, 8),
            "12b": ("f12_p1_half", 0, 3),
            "12c": ("f12_dpcc_double", 1, 0),
            "12d": ("f13b", 6, 5),
        }
    )
    require(set(rows) == set(expected), "Fang Fig12 case list differs")
    old = next_ = eligible = 0
    for name, (trial, n0, n1) in expected.items():
        q = rows[name]
        require(
            q["figure_panel"] == name
            and q["native_trial"] == trial
            and q["requested_midpoints"] == q["eligible_midpoints"] == 15
            and q["omitted_or_censored"] == 0
            and q["native_start_in_display_envelope"] == n0
            and q["native_next_in_display_envelope"] == n1
            and 0 <= q["native_gap_a"] < 1e-9
            and 0 <= q["native_gap_v"] < 1e-7
            and math.isfinite(q["native_radius"])
            and 0 < q["native_radius"] < 1
            and math.isfinite(q["native_start_max_distance_outside_a"])
            and q["native_start_max_distance_outside_a"] > 0
            and math.isfinite(q["native_start_display_center_rms_a"])
            and q["native_start_display_center_rms_a"] > 0,
            "Fang conditional native/waveform comparison differs",
        )
        for key in (
            "source_visible_midpoint_span_a",
            "source_last_ten_display_midpoint_span_a",
            "native_comparable_midpoint_span_a",
        ):
            _interval(q[key])
        old += n0
        next_ += n1
        eligible += q["eligible_midpoints"]
    c, d = rows["12c"], rows["12d"]
    require(
        old == 14
        and next_ == 16
        and eligible == 60
        and c["source_visible_midpoint_span_a"][0] < -0.05
        and c["native_comparable_midpoint_span_a"][0] >= 0
        and c["native_start_max_distance_outside_a"] > 0.4
        and d["native_start_max_distance_outside_a"] > 0.15,
        "Fang retained double-L negative differs",
    )
    return dict(result_sha=result_sha, timing=timing, rows=rows)


def _bounds(v):
    return f"{v[0]:.4g}–{v[1]:.4g}"


def render_local_fang_source_plateaus(projection):
    p = projection
    out = [
        '<section class="paper-local-confirmation">'
        "<h4>Fang Fig.9/12 原图时序与显示平台（本地）</h4>",
        "<p>原出版商精确 PDF；仅 Fig9/12 嵌入 RGB 身份已核，不重绘原图。"
        "Fig9 原文 10 kHz，红色预测和蓝色电流相对黑色指令可见边缘：</p>",
        "<table><thead><tr><th>分支</th><th>预测延时 ms</th>"
        "<th>蓝色电流延时 ms</th></tr></thead><tbody>",
    ]
    for key, label in (("dpcc", "DPCC"), ("mfcc", "MFCC")):
        q = p["timing"][key]
        out.append(
            f"<tr><td>{label}</td><td>{_bounds(q['red_delay_ms'])}</td>"
            f"<td>{_bounds(q['blue_delay_ms'])}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table><p>图像显示区间支持 1 拍预测 / 2 拍电流的顺序，"
            "并非 ADC/PWM 实测时序，也不能区分真实装载角或保持方式。</p>",
            "<p>Fig12 仅读取相对可见黑色阶跃后的 60 个蓝色显示中点。"
            "三色阈值及像素误差包络，不是原始采样数据；沿用已固定的条件原生速度代理，"
            "不再拟合，也不事后挑选最佳对齐。12d 使用已有 P1 双倍电感试验，"
            "仅为增益条件候选，不替代另行进行的 Fig13 证据。</p>",
            "<table><thead><tr><th>Fig12 / 条件</th><th>本拍在区间内</th>"
            "<th>下一拍在区间内</th><th>本拍最大越界 A</th>"
            "<th>最终十个显示中点范围 A</th></tr></thead><tbody>",
        ]
    )
    labels = {"12a": "DPCC / 0.5L", "12b": "MFCC / 0.5L", "12c": "DPCC / 2L", "12d": "MFCC / 2L"}
    for key in ("12a", "12b", "12c", "12d"):
        q = p["rows"][key]
        out.append(
            f"<tr><td>{key} {labels[key]}</td><td>{q['native_start_in_display_envelope']}/15</td>"
            f"<td>{q['native_next_in_display_envelope']}/15</td>"
            f"<td>{q['native_start_max_distance_outside_a']:.4g}</td>"
            f"<td>{_bounds(q['source_last_ten_display_midpoint_span_a'])}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table><p>本拍 14/60，下一拍 16/60；两种对齐都未复现原图。"
            "DPCC 双倍电感原图包含负电流显示中点，条件原生保持非负。"
            "有限窗口显示波动收窄不等于原作者完整控制器稳定性或硬件验收；"
            "保留 PWM 角度、限幅策略、原始波形与科学验收待核。</p>",
            f"<details><summary>聚合证据身份</summary><p>报告：{_h(p['result_sha'])}"
            f"<br>论文：{_h(PDF_SHA)}</p></details></section>",
        ]
    )
    return "".join(out)
