"""Optional read-only private LuGre Fig3 source lag projection."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/9.376053"
ROW_SHA = "beb49d4dcc79efdeaae290b0107f12004b2924bc1f3d8bc7dcaf5d5af79f6e1c"
RESULT_SHA = "018b59834117c997022409a5b9a31f69d0ae572e2c6be2a9dffcb3a17e6dd58b"
PDF_SHA = "f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a"
ENTRY_SHA = "1dab721c856db8ac690e8bfd65e3333de69f7e96e4a5b80c7cae87422cdccdda"
CORE = {
    "benchmarks/classic_paper_components.py": (
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa"
    ),
    "examples/paper/classic_lugre.json": (
        "e9f67fca8892822210a3e61b568b9172e1a9864d252d8100c293c8fe6009eb42"
    ),
    "examples/paper/classic_lugre.md": (
        "ac431e36e6560673d5c52dd609e8730f0182ee7ac6d75a85e6e20cb39c38e320"
    ),
}


def _interval(a):
    require(
        isinstance(a, list)
        and len(a) == 2
        and all(type(x) in (int, float) and math.isfinite(x) for x in a)
        and a[0] <= a[1],
        "LuGre finite interval differs",
    )
    return a


def _overlap(a, b):
    al, ah = _interval(a)
    bl, bh = _interval(b)
    return max(al, bl) <= min(ah, bh)


def load_lugre_fig3_lag_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "6.1"
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and document_hash(historical_row) == ROW_SHA,
        "LuGre canonical classic6.1 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed LuGre Fig3 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "LuGre Fig3 aggregate identity differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.classic-lugre-fig3-lag/1"
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["benchmark_sha256"] == ENTRY_SHA
        and r["component_hashes"] == CORE
        and r["frequencies_rad_s"] == [1, 10, 25]
        and r["assumed_velocity_center_m_s"] == 0.0015
        and r["assumed_velocity_amplitude_m_s"] == 0.0011
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "LuGre Fig3 source or scientific scope differs",
    )
    for name, digest in {**CORE, "benchmarks/classic_lugre_fig3_lag.py": ENTRY_SHA}.items():
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest, "LuGre reviewed component differs"
        )
    p = Path(pdf_path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == 2783197,
        "exact unlinked LuGre PDF required",
    )
    source = p.read_bytes()
    require(
        source.startswith(b"%PDF-") and _digest(source) == PDF_SHA, "LuGre PDF identity differs"
    )
    counts = dict(lower_overlap=0, upper_overlap=0, width_overlap=0, quasistatic_width_overlap=0)
    regions = r["source"]["regions"]
    support = _interval(r["source"]["approximate_visible_velocity_support_m_s"])
    require(
        len(regions) == 7 and 0 < support[0] < support[1] < 0.003, "LuGre source support differs"
    )
    require(set(r["native"]) == {"1", "10", "25"}, "LuGre compiled case set differs")
    for w, n in r["native"].items():
        require(
            n["samples"] == math.floor(math.tau / float(w) / 0.0001)
            and n["period_s"] == 0.0001
            and 0 <= n["compiled_held_force_error_N"] < 1e-12
            and 0 <= n["compiled_held_update_error_N"] < 1e-12
            and 0 <= n["independent_reference_convergence_N"] < 1e-9
            and 0 <= n["continuous_vs_compiled_max_force_error_N"] < 0.001
            and n["wrong_new_state_force_max_error_N"] > 1e-5,
            "LuGre actual epoch or independent check differs",
        )
    for row in regions:
        require(
            support[0]
            <= _interval(row["velocity_interval_m_s"])[0]
            <= row["velocity_interval_m_s"][1]
            <= support[1],
            "LuGre aperture support differs",
        )
        low, high = _interval(row["source_lower_force_N"]), _interval(row["source_upper_force_N"])
        expected = [max(0.0, high[0] - low[1]), high[1] - low[0]]
        require(row["source_width_N"] == expected, "LuGre display width arithmetic differs")
        for role in ("lower", "upper", "width"):
            tail = "force_N" if role != "width" else "N"
            state = _overlap(row[f"source_{role}_{tail}"], row[f"continuous_outer_{role}_N"])
            require(row[f"{role}_overlap"] is state, "LuGre overlap count differs")
            counts[f"{role}_overlap"] += int(state)
        neg = _overlap([0.0, 0.0], expected)
        require(row["quasistatic_width_overlap"] is neg, "LuGre memoryless overlap differs")
        counts["quasistatic_width_overlap"] += int(neg)
        witnesses = row["center_widths_N"]
        require(set(witnesses) == {"1", "10", "25"}, "LuGre center witness identity differs")
        previous = 0.0
        for w in ("1", "10", "25"):
            x = witnesses[w]
            require(
                previous < x["continuous"] == x["continuous_increasing_minus_decreasing"]
                and x["memoryless"] == 0
                and abs(x["compiled"] - x["continuous"])
                <= 2 * r["native"][w]["continuous_vs_compiled_max_force_error_N"] + 1e-12,
                "LuGre frequency order or width discrepancy differs",
            )
            previous = x["continuous"]
    require(
        counts
        == r["counts"]
        == dict(lower_overlap=7, upper_overlap=7, width_overlap=7, quasistatic_width_overlap=1),
        "LuGre selected source count differs",
    )
    return dict(result_sha=result_sha, regions=regions, native=r["native"], support=support)


def _band(a):
    return f"[{a[0]:.5f}, {a[1]:.5f}]"


def render_local_lugre_fig3_lag(p):
    support = [v * 1000 for v in p["support"]]
    out = [
        '<section class="paper-local-evidence"><h4>LuGre Fig.3 摩擦滞后（本地）</h4>',
        "<p>原图是作者对 Hess–Soom 现象的数值模拟，不是原始测量。"
        f"可见速度支持约 {support[0]:.3f}–{support[1]:.3f} mm/s；"
        "条件输入采用 1.5 mm/s 中心及 1.1 mm/s 振幅，属于图读推断，不是原作者精确输入。"
        "三组源标注频率 1/10/25 rad/s，71,627 个 100 µs 编译模型拍，非论文实际采样时钟。</p>",
        "<table><thead><tr><th>速度区间 mm/s</th><th>原图外包宽度 N</th>"
        "<th>连续参考外包 N</th><th>中心宽度 1/10/25 rad/s N</th></tr></thead><tbody>",
    ]
    for row in p["regions"]:
        v = [a * 1000 for a in row["velocity_interval_m_s"]]
        widths = " / ".join(
            f"{row['center_widths_N'][w]['continuous']:.5f}" for w in ("1", "10", "25")
        )
        out.append(
            f"<tr><td>{_band(v)}</td><td>{_band(row['source_width_N'])}</td>"
            f"<td>{_band(row['continuous_outer_width_N'])}</td><td>{widths}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table><p>七个可见窗口的条件参考下端、上端与宽度均各重合 7/7；"
            "无记忆静态宽度零仅重合 1/7（窄区分辨率有限）。七处中心均满足频率越高滞回宽度越大，"
            "且增速侧摩擦力大于减速侧。原图重叠线未作逐条认定；预测跨度仅为窗口两端及中心，"
            "不是严格全局区间。</p>",
            "<table><thead><tr><th>ω rad/s</th><th>实际模型拍</th><th>连续/保持最大差 N</th>"
            "<th>错误新状态力最大差 N</th></tr></thead><tbody>",
        ]
    )
    for w in ("1", "10", "25"):
        n = p["native"][w]
        out.append(
            f"<tr><td>{w}</td><td>{n['samples']}</td>"
            f"<td>{n['continuous_vs_compiled_max_force_error_N']:.4g}</td>"
            f"<td>{n['wrong_new_state_force_max_error_N']:.4g}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table><p>独立连续半/四分步参考与精确保持更新已核，错误新状态力负例保留；"
            "与 Fig.4 起动摩擦、Fig.6 黏滑、Eq.15 观测器和历史模型确认独立。"
            "无原始实际输入、同步测量、硬件及完整科学验收。</p>",
            f"<details><summary>聚合证据身份</summary><p>报告：{_h(p['result_sha'])}</p></details></section>",
        ]
    )
    return "".join(out)
