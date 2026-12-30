"""Private numeric source-conditioned Lisiński Fig6 cascade evidence."""

# ruff: noqa: E501
import hashlib
import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.2478/pead-2026-0032"
PDF = "fa09f6e63b82cd59c5b09880145f0c473f99b3f9e667d9557cd9636279e3d4af"
RGB = "2ec6a3e14760dc031e3587e19bb8429e327b7114ba5076ad650b12e5884c4635"
RESULT = "c5ceb1ec4a3f33baf8db6d3fa637efe04a1c74bbb3b2dd8d72f8a07d602416f1"
RECEIPT = "103ba176667bc5e9bbeefacba759da1cceb6350c9b8f0f4301789345e0616fb0"
ENTRY = "benchmarks/lisinski_fig6_load.py"
PREV = "benchmarks/frontier_lisinski_mppc.py"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: "b2f21957be39abd575172b53f3312b705daa3a2b19679aa323549b8e532f988d",
    PREV: "3144f9dda7578c02a94ee7d3b2da06001c84c5ba819760743eabde2a67789b72",
    "src/oeal/current_control.py": "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}


def _large(path, size, digest):
    path = Path(path).absolute()
    require(
        path.is_file() and path.resolve() == path and path.stat().st_size == size,
        "wrong exact local Fig6 source size/path",
    )
    h = hashlib.sha256()
    count = 0
    with path.open("rb") as f:
        while count < size:
            b = f.read(min(1 << 20, size - count))
            require(bool(b), "truncated Fig6 source")
            count += len(b)
            h.update(b)
        require(not f.read(1), "oversized Fig6 source")
    require(count == size and h.hexdigest() == digest, "Fig6 source identity differs")


def load_lisinski_fig6_load_projection(
    result_path, receipt_path, source_root, result_sha, catalog_row
):
    require(result_sha == RESULT, "reviewed Fig6 result required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "frontier_dec30",
        "canonical Fig6 identity differs",
    )
    e = catalog_row.get("entrypoint", {})
    require(
        e.get("path") == PREV and e.get("sha256") == PINS[PREV],
        "canonical prior Lisiński entry differs",
    )
    for path, digest in PINS.items():
        require(_digest(_file(ROOT, path).read_bytes()) == digest, "reviewed Fig6 code differs")

    def read(path, digest, size):
        path = Path(path).absolute()
        p = _file(path.parent, path.name)
        require(p.stat().st_size == size, "Fig6 artifact size differs")
        raw = p.read_bytes()
        require(_digest(raw) == digest, "Fig6 artifact identity differs")
        return json.loads(raw)

    r = read(result_path, RESULT, 194488)
    rec = read(receipt_path, RECEIPT, 461)
    _large(Path(source_root) / "article.pdf", 14562312, PDF)
    _large(Path(source_root) / "fig6.rgb", 1888 * 1282 * 3, RGB)
    require(
        rec
        == dict(
            doi=DOI,
            entry_sha256=PINS[ENTRY],
            prior_sha256=PINS[PREV],
            result_sha256=RESULT,
            source_sha256=PDF,
            source_rgb_sha256=RGB,
        ),
        "Fig6 receipt differs",
    )
    source = r["source"]
    rows = r["branches"]
    groups = r["aggregate_groups"]
    require(
        r["doi"] == DOI
        and r["full_acceptance"] is False
        and r["clock_s"] == 0.0001
        and r["source_load_window_s"] == [0.3, 0.6]
        and r["source_load_Nm"] == 2
        and source["strict_status"] == "rejected"
        and len(source["control_glyphs"]) == 10
        and source["pdf_sha256"] == PDF
        and source["source_rgb_sha256"] == RGB,
        "Fig6 source/scope differs",
    )
    require(
        len(rows) == 21
        and all(x["completed"] for x in rows)
        and sum(x["ticks"] for x in rows) == 210000
        and len(groups) == 7
        and all(x["completed"] for x in groups),
        "Fig6 branch scope differs",
    )
    require(
        sum(x["theta"] for g in groups for x in g["source_display_compatible"]) == 0
        and sum(x["time"] for g in groups for x in g["source_display_compatible"]) == 3,
        "Fig6 mismatch scope differs",
    )
    require(
        [x["actual_iq_above_reference_limit_ticks"] for x in rows if x["current_gain_scale"] == 1]
        == [2696, 2802, 2867]
        and sum(x["actual_speed_above_reference_limit_ticks"] for x in rows) == 441,
        "Fig6 limit negatives differ",
    )
    return dict(
        display=source["display"],
        groups=groups,
        rows=[{k: v for k, v in x.items() if k != "sparse_derived"} for x in rows],
    )


def render_local_lisinski_fig6_load(p):
    out = [
        '<section class="local-paper-evidence" data-local-evidence="lisinski-fig6-load">',
        "<h4>Lisiński/Tarczewski · Fig6 三惯量负载扰动</h4>",
        "<p>正式出版17页PDF及Fig6原始嵌入图xref118的1888×1282 RGB精确核对。严格输入拒绝10个控制字符（第1、3、4、7页），未清理或绕过。只由已核对的数值转写和图像区间分析建立条件验证；不改变此前梯度/PVVS独立模型。</p>",
        f"<p>源PDF <code>{PDF}</code><br>源图RGB <code>{RGB}</code><br>审核代码 <code>{PINS[ENTRY]}</code><br>结果 <code>{RESULT}</code><br>回执 <code>{RECEIPT}</code></p>",
        "<p>原文2Nm负载 0.3–0.6s、10kHz、J=.0072/.0177/.0313 kg·m²。条件零位保持、零初值；两种级联结构，负载观测器关闭或理想瞬时负载前馈，后者不是作者Luenberger。作者观测器增益、真实初值、PI单位、控制时序、负载上升时间和编码器测量未知。</p>",
        "<h5>图中三惯量合并极值区间（非单条原始数据）</h5><table><thead><tr><th>结构</th><th>负载开始附近最小角 mrad</th><th>时间 s</th><th>卸载附近最大角 mrad</th><th>时间 s</th></tr></thead><tbody>",
    ]

    def bounds(v):
        return f"{v[0]:.4f}…{v[1]:.4f}"

    for name, vals in p["display"].items():
        a, b = vals
        out.append(
            f"<tr><td>{name}</td><td>{bounds(a['theta_mrad_interval'])}</td><td>{bounds(a['time_s_interval'])}</td><td>{bounds(b['theta_mrad_interval'])}</td><td>{bounds(b['time_s_interval'])}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>按颜色阈值25/35/45及5像素范围，所有三惯量轨迹合并；未识别重叠的个体轨迹。窗口0.30–0.46s和0.60–0.72s，源负向极值约0.37–0.38s；与论文负载起点0.30s的间隔只是显示事实，不推定未知负载坡度。FGM两结构仅显示源值，未虚构动量或观测器。</p>",
        "<h5>21条真实条件闭环，210,000次更新；振幅0/14相容、时点3/14相容</h5><table><thead><tr><th>结构/观测器/电流增益倍率/时序</th><th>负载开始极值 mrad / s</th><th>幅值/时点相容</th><th>卸载极值 mrad / s</th><th>幅值/时点相容</th></tr></thead><tbody>",
    ]

    def yes(a):
        return "是" if a else "否"

    for g in p["groups"]:
        label = " / ".join(str(v) for v in g["key"])
        a, b = g["aggregate_extrema"]
        ca, cb = g["source_display_compatible"]
        out.append(
            f"<tr><td>{label}</td><td>{a['theta_mrad']:.4f} / {a['time_s']:.4f}</td><td>{yes(ca['theta'])} / {yes(ca['time'])}</td><td>{b['theta_mrad']:.4f} / {b['time_s']:.4f}</td><td>{yes(cb['theta'])} / {yes(cb['time'])}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>原生满量程100V条件、当前PI归一化乘100或物理倍率1；混合PVVS为k+1/k+2候选误差条件。源负载观察器未获，不能用无观测器或完美前馈来宣称作者复现。</p>",
        "<h5>硬限幅参考不是实际状态约束</h5><table><thead><tr><th>J kg·m²</th><th>实际|iq|&gt;5A 次</th><th>实际|ω|&gt;50rad/s 次</th><th>最大|iq| A</th><th>最大|ω| rad/s</th></tr></thead><tbody>",
    ]
    for x in p["rows"]:
        if x["current_gain_scale"] == 1:
            out.append(
                f"<tr><td>{x['J']:.4f}</td><td>{x['actual_iq_above_reference_limit_ticks']}</td><td>{x['actual_speed_above_reference_limit_ticks']}</td><td>{x['max_iq_A']:.4f}</td><td>{x['max_speed_rad_s']:.4f}</td></tr>"
            )
    mx = [max(x["max_independent_local_abs"][i] for x in p["rows"]) for i in range(4)]
    cost = max(x["candidate_cost_max_delta_A2"] for x in p["rows"])
    out += [
        "</tbody></table>",
        f"<p>同输入独立直接方程25µs RK4局部最大差：d/q电流 {mx[0]:.3e}/{mx[1]:.3e} A，机械速度 {mx[2]:.3e} rad/s，角度 {mx[3]:.3e} rad；候选成本差 {cost:.3e} A²。非整条独立闭环一致性。</p>",
        "<p>无原论文作者硬件、原始数据、完整科学或FGM验收。只显示审核数值聚合，无原图、轨迹重建或私有路径。</p></section>",
    ]
    return "".join(out)
