"""Private Kircanski Fig6–9 additive contact-ramp source evidence panel."""

import json
import math
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1177/027836499701600207"
HISTORICAL_ROW_SHA = "48761015a33baf5a56473d392c2b36082d01d2f6d1593e3b9363eac85fc00fca"
RESULT_SHA = "a2657d37bf4d8a6ac9ab555b3a4dc92e774965fefcc7acb4b1e93dc71177742d"
PDF_SHA = "8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6"
ENTRY_SHA = "c57a1df52dc4868aa39c5ad4d2863bd7f20284be24f96510b4a28c25f5a636c7"
LEGACY_ENTRY = "benchmarks/classic_kircanski_fig14.py"
LEGACY_SHA = "011bcbec7be13540cb98e83b7734b252df46139aef5c5e6ceb5c4b34d6042eea"
LEGACY_ENTRYPOINT_SHA = "50178271a89a4ca2614dc05eb997ddbe9b141badcc08524207c673b5133ad5f8"
KEYS = ("fig6_stiff_slow", "fig7_stiff_fast", "fig8_soft_slow", "fig9_soft_fast")


def _interval(v):
    require(
        isinstance(v, list)
        and len(v) == 2
        and all(type(x) in (int, float) and math.isfinite(x) for x in v)
        and v[0] <= v[1],
        "Kircanski finite display interval differs",
    )
    return v


def _overlap(a):
    return max(x[0] for x in a) <= min(x[1] for x in a)


def _near(a, b):
    return type(a) in (int, float) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10)


def load_kircanski_contact_ramps_projection(result_path, result_sha, pdf_path, catalog_row):
    require(isinstance(catalog_row, dict), "Kircanski canonical row required")
    ref, entry = catalog_row.get("cohort_ref"), catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("entrypoint_sha256") == LEGACY_ENTRYPOINT_SHA
        and isinstance(ref, dict)
        and ref.get("id") == "7.4"
        and ref.get("group") == "classic"
        and isinstance(entry, dict)
        and entry.get("path") == LEGACY_ENTRY
        and entry.get("module") == "benchmarks.classic_kircanski_fig14"
        and entry.get("sha256") == LEGACY_SHA
        and catalog_row.get("gates")
        == dict.fromkeys(
            ("algorithm", "native", "publication", "hardware"), "not_evaluated_by_catalog"
        )
        and catalog_row.get("scientific_acceptance") == "not_evaluated",
        "Kircanski canonical supplemental identity differs",
    )
    historical = [row for row in classic_inventory()[0] if row.get("id") == "7.4"]
    require(
        len(historical) == 1
        and historical[0]["source_artifact_sha256"] == PDF_SHA
        and document_hash(historical[0]) == HISTORICAL_ROW_SHA,
        "Kircanski historical identity differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Kircanski contact aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Kircanski contact aggregate identity differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.classic-kircanski-contact-ramps/1"
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["benchmark_sha256"] == ENTRY_SHA
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Kircanski scope or result identity differs",
    )
    for name, digest in (
        (LEGACY_ENTRY, LEGACY_SHA),
        ("benchmarks/classic_kircanski_contact_ramps.py", ENTRY_SHA),
    ):
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest, "Kircanski reviewed code differs"
        )
    p = Path(pdf_path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == 2287736,
        "exact unlinked Kircanski PDF required",
    )
    pdf = p.read_bytes()
    require(pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA, "Kircanski PDF identity differs")
    rows = r["cases"]
    require(set(rows) == set(KEYS), "Kircanski contact case identity differs")
    ratios = []
    deficits = []
    outs = []
    for k in KEYS:
        row = rows[k]
        require(_interval(row["time_s_interval"])[0] > 0, "Kircanski time aperture differs")
        channels = row["channels"]
        expected = (
            {"output", "scaled_angle"} if k == KEYS[1] else {"input", "output", "scaled_angle"}
        )
        require(set(channels) == expected, "Kircanski source channels differ")
        for v in channels.values():
            require(
                _interval(v["display_interval"])[0] > 0 and v["accepted_columns_min"] >= 40,
                "Kircanski source trace aperture differs",
            )
        outs.append(channels["output"]["display_interval"])
        if k == KEYS[1]:
            require(
                row["paired"] is None
                and row["common_input_candidate"] is None
                and row["input_display_status"] == "clipped_or_absent_in_late_window",
                "Kircanski clipped input promoted",
            )
        else:
            require(
                row["input_display_status"] == "paired_visible", "Kircanski paired status differs"
            )
            ratio = _interval(row["paired"]["output_over_reflected_input"])
            deficit = _interval(row["paired"]["reflected_input_minus_output_Nm"])
            require(
                0 < ratio[0] <= ratio[1] < 1 and deficit[0] > 0,
                "Kircanski positive paired torque differs",
            )
            ratios.append(ratio)
            deficits.append(deficit)
    require(
        r["common_input_center_selection_Nm"] == [10.9, 11.4]
        and rows[KEYS[2]]["common_input_candidate"] is None,
        "Kircanski input selection differs",
    )
    a, b = (rows[key]["common_input_candidate"] for key in (KEYS[0], KEYS[3]))
    require(
        a["min_columns"] >= 25
        and b["min_columns"] >= 24
        and _overlap([_interval(a["input_interval"]), _interval(b["input_interval"])])
        and _interval(a["output_interval"])[1] < _interval(b["output_interval"])[0]
        and r["common_input_selected_output_overlap"] is False,
        "Kircanski common-input contrast differs",
    )
    require(
        _overlap(ratios) is r["common_fixed_gain_overlaps"] is False
        and _overlap(deficits) is r["common_fixed_additive_deficit_overlaps"] is False
        and _overlap(outs) is r["common_late_output_band_overlap"] is False
        and _overlap(outs[:2]) is r["stiff_slow_fast_plateaus_overlap"] is False,
        "Kircanski constant transfer contrast differs",
    )
    for s, i, j in (("slow", 0, 2), ("fast", 1, 3)):
        stiff = rows[KEYS[i]]["channels"]["scaled_angle"]["display_interval"]
        soft = rows[KEYS[j]]["channels"]["scaled_angle"]["display_interval"]
        q = r["soft_over_stiff_scaled_angle"][s]
        require(
            _near(q[0], soft[0] / stiff[1]) and _near(q[1], soft[1] / stiff[0]),
            "Kircanski scaled angle comparison differs",
        )
    return dict(result_sha=result_sha, cases=rows, angle=r["soft_over_stiff_scaled_angle"])


def _band(x):
    return f"[{x[0]:.3f}, {x[1]:.3f}]"


def render_local_kircanski_contact_ramps(p):
    out = [
        '<section class="paper-local-evidence"><h4>Kircanski Fig.6–9 接触斜坡转矩（本地）</h4>',
        "<p>原图电机测力元件转矩已乘齿比 N=50，输出为关节转矩传感器。"
        "同列可见转矩比不是效率或功率比；三阈值、独立像素校准仅为图形区间，非原始采样记录。</p>",
        "<table><thead><tr><th>原图接触/斜坡</th><th>晚段 s</th><th>输入折算 Nm</th>"
        "<th>输出 Nm</th><th>输出/输入</th><th>同列差 Nm</th></tr></thead><tbody>",
    ]
    labels = ("Fig.6 硬/慢", "Fig.7 硬/快", "Fig.8 软/慢", "Fig.9 软/快")
    for k, label in zip(KEYS, labels, strict=True):
        row = p["cases"][k]
        out_t = _band(row["channels"]["output"]["display_interval"])
        if row["paired"] is None:
            inp, ratio, deficit = "输入出图/缺失", "不推定", "不推定"
        else:
            inp = _band(row["channels"]["input"]["display_interval"])
            ratio = _band(row["paired"]["output_over_reflected_input"])
            deficit = _band(row["paired"]["reflected_input_minus_output_Nm"])
        out.append(
            f"<tr><td>{label}</td><td>{_band(row['time_s_interval'])}</td><td>{inp}</td>"
            f"<td>{out_t}</td><td>{ratio}</td><td>{deficit}</td></tr>"
        )
    a, b = (p["cases"][k]["common_input_candidate"] for k in (KEYS[0], KEYS[3]))
    out.extend(
        [
            "</tbody></table><p>硬接触两个晚段输出区间不重合；软接触晚段输出明显更高，"
            "但不认定已达到普遍饱和值。三种可配对条件并无共同固定比例或固定转矩差。</p>",
            "<p>同一显示输入中心 10.9–11.4 Nm 的筛选："
            f"硬/慢输入 {_band(a['input_interval'])}，"
            f"软/快输入 {_band(b['input_interval'])}，宽区间重合，"
            f"但输出分别 {_band(a['output_interval'])} 与 {_band(b['output_interval'])} Nm，"
            "不重合。"
            "不同接触和斜坡速度仍互相混杂，不认定单一因果机制或完整硬件复现。</p>",
            f"<p>同标度晚段转角软/硬比：慢 {_band(p['angle']['slow'])}、"
            f"快 {_band(p['angle']['fast'])}；"
            "非完整同步行程，不否认作者约五倍的近似叙述。"
            "未验证内部齿轮接触、传感器相位、原始动态模型或独立硬件/科学验收。"
            "与 Fig.11/12 刚度/滞回、Fig.14 FRF 及自由电流证据独立。</p>",
            f"<details><summary>聚合证据身份</summary><p>报告：{_h(p['result_sha'])}</p></details></section>",
        ]
    )
    return "".join(out)
