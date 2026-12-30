"""Optional private figure aggregate; no raster, source path or controller claim."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/TPEL.2003.810852"
HISTORICAL_ROW = "a2270908e51f23686bbc15de9fb7ec3debd15cb25cdb06567886378c764c273f"
RESULT_SHA = "a9da97f45ecf8a03ab387af4ef75249703f66fd43af4b589687e4c9ea20e2cf9"
CODE_SHA = "14db1e35b28516fd0f49ef5e4a3a47689cb38e4739f7ef59a2abb9eb68d06e45"
HELPER_SHA = "082fbd5819e14e32c039bab54fdce2bc70d075fcfedc9e7096e0794e8c662030"
PDF_SHA = "b3bd83b4040d0365fec30c6e0639ee3ff6f18f476f517ad80fe70dc6a874221d"
PDF_BYTES = 924843
BRANCHES = ("printed_eq12", "double_numerator", "half_denominator_damping")


def _interval(v):
    require(
        isinstance(v, list)
        and len(v) == 2
        and all(type(x) in (int, float) and math.isfinite(x) for x in v)
        and v[0] <= v[1],
        "Zmood finite interval differs",
    )
    return v


def _close(a, b):
    return type(a) in (int, float) and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def _gain_db(hz, wc, k):
    w, w0 = 2 * math.pi * hz, 2 * math.pi * 50
    return 20 * math.log10(2 * k * w / math.hypot(w0 * w0 - w * w, 2 * wc * w))


def load_zmood_fig12_detune_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "4.2"
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and document_hash(historical_row) == HISTORICAL_ROW,
        "Zmood canonical classic 4.2 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Zmood aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Zmood aggregate identity differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.zmood-fig12-detune/1"
        and r["doi"] == DOI
        and r["benchmark_sha256"] == CODE_SHA
        and r["source_helper_sha256"] == HELPER_SHA
        and r["source_pdf_sha256"] == PDF_SHA
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False
        and r["scope"]["no_original_closed_loop"] is True,
        "Zmood scope or aggregate identity differs",
    )
    for name, sha in (
        ("benchmarks/classic_zmood_fig12_detune.py", CODE_SHA),
        ("benchmarks/classic_zmood_bode.py", HELPER_SHA),
    ):
        require(
            _digest(_file(ROOT, name).read_bytes()) == sha, "Zmood reviewed code identity differs"
        )
    p = Path(pdf_path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == PDF_BYTES,
        "exact unlinked Zmood source PDF required",
    )
    pdf = p.read_bytes()
    require(pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA, "Zmood PDF identity differs")

    counts = {}
    for item in r["features"]:
        band = _interval(item["display_interval"])
        _interval(item["w_rad_s_interval"])
        group = (item["source_curve"], item["kind"])
        row = counts.setdefault(group, dict(total=0, **dict.fromkeys(BRANCHES, 0)))
        row["total"] += 1
        require(set(item["branches"]) == set(BRANCHES), "Zmood candidate branch differs")
        for name, v in item["branches"].items():
            lo, hi = _interval(v["prediction_interval"])
            overlap = max(lo, band[0]) <= min(hi, band[1])
            require(
                v["overlaps"] is overlap and 0 <= v["independent_state_max_error"] < 1e-9,
                "Zmood interval or independent model witness differs",
            )
            row[name] += int(overlap)
    require(
        counts
        == {
            ("wide_8pi", "magnitude_db"): dict(
                total=4, printed_eq12=4, double_numerator=0, half_denominator_damping=1
            ),
            ("wide_8pi", "phase_deg"): dict(
                total=8, printed_eq12=8, double_numerator=8, half_denominator_damping=0
            ),
            ("overlapping_small_damping_set", "magnitude_db"): dict(
                total=4, printed_eq12=4, double_numerator=0, half_denominator_damping=4
            ),
        }
        and r["wide_feature_count"] == 12
        and r["wide_branch_overlap_counts"]
        == dict(printed_eq12=12, double_numerator=8, half_denominator_damping=1),
        "Zmood figure grouped regions differ",
    )
    damping = (0, math.pi / 8, math.pi / 2, 2 * math.pi, 8 * math.pi)
    require(len(r["analytic"]) == len(damping), "Zmood analytic case count differs")
    for item, wc in zip(r["analytic"], damping, strict=True):
        require(
            _close(item["omega_c_rad_s"], wc)
            and _close(item["fixed_k_detune_48_db"], _gain_db(48, wc, 1))
            and _close(item["fixed_k_detune_52_db"], _gain_db(52, wc, 1)),
            "Zmood fixed-K detuning differs",
        )
        if wc == 0:
            require(
                all(
                    item[key] is None
                    for key in (
                        "fixed_k_peak_linear",
                        "relative_half_power_width_hz",
                        "fixed_ki_1_detune_48_db",
                    )
                ),
                "Zmood lossless singularity differs",
            )
        else:
            require(
                _close(item["fixed_k_peak_linear"], 1 / wc)
                and _close(item["relative_half_power_width_hz"], wc / math.pi)
                and _close(item["fixed_ki_1_detune_48_db"], _gain_db(48, wc, wc)),
                "Zmood gain normalization or half-power width differs",
            )
    return dict(result_sha=result_sha, counts=counts, analytic=r["analytic"])


def render_local_zmood_fig12_detune(p):
    out = [
        '<section class="paper-local-evidence"><h4>Zmood Fig.12 谐振项失谐与归一化（本地）</h4>',
        "<p>原图仅为固定 K=1 的 Eq.12 谐振项，基频 50 Hz。16 个可见特征区间采用 ±4 像素，"
        "不是原始数据、测量置信区间或闭环频响。</p>",
        "<table><thead><tr><th>原图特征组</th><th>原式</th><th>分子翻倍</th>"
        "<th>分母阻尼减半</th></tr></thead><tbody>",
    ]
    for group, label in (
        (("wide_8pi", "magnitude_db"), "8π 宽阻尼：幅值"),
        (("wide_8pi", "phase_deg"), "8π 宽阻尼：相位"),
        (("overlapping_small_damping_set", "magnitude_db"), "小阻尼重叠集合：幅值"),
    ):
        row = p["counts"][group]
        cells = "".join(f"<td>{row[k]}/{row['total']}</td>" for k in BRANCHES)
        out.append(f"<tr><td>{label}</td>{cells}</tr>")
    out.extend(
        [
            "</tbody></table><p>宽阻尼独立可辨的 12 项：原式 12/12，分子翻倍 8/12（仅相位），"
            "减半阻尼 1/12。小阻尼重叠线不能逐条认定。Fig.9 完整 PR 的 Eq.10 分子冲突仍单独保留，"
            "此处不能反推其全局修正。</p>",
            "<table><thead><tr><th>ωc rad/s</th><th>固定 K：48 Hz dB</th>"
            "<th>固定 K：52 Hz dB</th><th>固定 K：峰值</th><th>相对半功率带宽 Hz</th>"
            "<th>固定 Ki=1：48 Hz dB</th></tr></thead><tbody>",
        ]
    )
    keys = (
        "omega_c_rad_s",
        "fixed_k_detune_48_db",
        "fixed_k_detune_52_db",
        "fixed_k_peak_linear",
        "relative_half_power_width_hz",
        "fixed_ki_1_detune_48_db",
    )
    for row in p["analytic"]:
        cells = "".join(
            "<td>不定义</td>" if row[k] is None else f"<td>{row[k]:.4f}</td>" for k in keys
        )
        out.append(f"<tr>{cells}</tr>")
    out.extend(
        [
            "</tbody></table><p>固定 K 的峰值为 1/ωc，带宽为 ωc/π Hz。无损谐振点奇异，"
            "不定义有限峰值或相对半功率带宽。另列固定 Ki=1（K=Ki·ωc）的数学归一化"
            "不是论文 Fig.12 原设定；"
            "48 Hz 幅值升降方向不同，不能混用。原作者物理闭环、科学及硬件验收仍未确认。</p>",
            f"<details><summary>聚合证据身份</summary><p>报告：{_h(p['result_sha'])}</p></details></section>",
        ]
    )
    return "".join(out)
