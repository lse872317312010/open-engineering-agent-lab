"""Read-only complementary original fixed24 Wang Fig13 source evidence."""

# ruff: noqa: E501
import hashlib
import json
import math
from pathlib import Path

DOI = "10.3390/wevj14030064"
PDF = "3b61ef19b226a8c0eee42d05bcf25294a0c92ad8172b8d94fff0e783a90883f5"
PAGES = {
    "3": "a47f7190d9bc5de10338184acf7f9f746fb7b5d2c4cd3307d6bed531e25ea086",
    "14": "17a68bc8be8c7ccb445ba8208e7f0fe8b2413d14c1254ea6aad6fab04fc5fb20",
}
RESULT = "7c63638e7983c06d93e80d52b668de457de0954ecf975aa545978d91af735f60"
RECEIPT = "a2aa96cd4004f58d97f58de7dc0c63a7485c6143823c26e6e878ec34176fcc3e"
ENTRY = "benchmarks/wang_vfs_fig13.py"
ENTRY_SHA = "7c66bfd823be4f353dd6dbc66c34cf08590152f016564038fc3931cddd176506"
PRIOR = "benchmarks/wang_source_fig18.py"
PRIOR_SHA = "5ad5c94eb75a3c572c963ea9baa94de9694691990ba6ca1809bf33c26cee4e10"
ROOT = Path(__file__).resolve().parents[2]
CORE = {
    "benchmarks/reproduce_hu_fscd.py": "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "benchmarks/wang_pwm_split.py": "f7a2bdab05c87c8afc13c915f9f2323b6dab4804627d2195d149aa1635c26ee7",
    "benchmarks/zhu_deadbeat_prediction.py": "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
CASES = {
    ("dq_literal_numeric", 0.0, 1.0, 540.0): "Eq5 字面数值压力（量纲拒绝）",
    ("dq_cross_plus", 0.0, 1.0, 540.0): "仅恢复 /L、交叉正号",
    ("dq_physical", 0.0, 1.0, 540.0): "Eq1 交叉负号、角 k",
    ("dq_physical", 1.0, 1.0, 540.0): "Eq1 交叉负号、角 k+1",
    ("dq_physical", 1.5, 1.0, 540.0): "Eq1 交叉负号、角 k+1.5",
    ("ab_same", 0.0, 1.0, 540.0): "Eq12/13 同角度",
    ("ab_future", 0.0, 1.0, 540.0): "Eq12/13 未来角、2 s",
    ("ab_future", 0.0, 0.5, 540.0): "Eq12/13 未来角、1 s",
    ("ab_future", 0.0, 1.0, 300.0): "300 V 反例（非源工况）",
}


def require(c, reason):
    if not c:
        raise ValueError(reason)


def read(path, digest, size=None):
    p = Path(path).absolute()
    require(p.is_file() and p.resolve() == p, "linked or missing Wang Fig13 artifact")
    n = p.stat().st_size
    require(0 < n <= 20_000_000 and (size is None or n == size), "Wang Fig13 artifact size differs")
    raw = p.read_bytes()
    require(
        len(raw) == n and hashlib.sha256(raw).hexdigest() == digest,
        "Wang Fig13 artifact identity differs",
    )
    return raw


def key(a):
    return (a["kind"], a["epoch"], a["clock_scale"], a["bus_assumed_v"])


def load_wang_vfs_fig13_projection(
    result_path, receipt_path, pdf_path, pages_root, result_sha, catalog_row
):
    require(result_sha == RESULT, "reviewed Wang Fig13 result required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "fixed24"
        and catalog_row.get("input_policy") == "operator_local",
        "canonical Wang Fig13 identity differs",
    )
    e = catalog_row.get("entrypoint")
    require(
        type(e) is dict and e.get("path") == PRIOR and e.get("sha256") == PRIOR_SHA,
        "canonical prior Wang Fig18 entry differs",
    )
    for path, digest in {**CORE, ENTRY: ENTRY_SHA, PRIOR: PRIOR_SHA}.items():
        read(ROOT / path, digest)
    read(pdf_path, PDF, 17731277)
    for p, digest in PAGES.items():
        read(Path(pages_root) / f"page-{p}.rgb", digest, 1786 * 2526 * 3)
    r = json.loads(read(result_path, RESULT, 24970))
    rec = json.loads(read(receipt_path, RECEIPT, 1234))
    require(
        rec
        == dict(
            doi=DOI,
            source_sha256=PDF,
            result_sha256=RESULT,
            entry_sha256=ENTRY_SHA,
            core_sha256=CORE,
        ),
        "Wang Fig13 receipt differs",
    )
    require(
        r["doi"] == DOI
        and r["pdf_sha256"] == PDF
        and r["page_rgb_sha256"] == PAGES
        and r["source_parameters"]
        == dict(
            R_ohm=0.38,
            L_H=0.0032,
            flux_Wb=0.145,
            pole_pairs=2,
            rpm=8000,
            T_s=0.0001,
            pwm_hz=5000,
            rated_voltage_v=540.0,
            rated_current_number_a=19.3,
        ),
        "Wang Fig13 source parameter scope differs",
    )
    src = r["source"]
    h = src["source_header"]
    require(
        h["traditional_count"] == 2500001
        and h["improved_count"] == 1250001
        and h["sample_interval_s"] == 8e-7
        and h["contiguous_traditional_s"] == 2.0
        and h["contiguous_improved_s"] == 1.0
        and h["printed_both_plot_s"] == 2.0
        and src["printed_tracking_error_q_a"] == [1.0, 1.4],
        "Wang Fig13 timing source ambiguity differs",
    )
    for a in src["plateaus"].values():
        require([b["target_q_a"] for b in a] == [0, 2, 4], "Wang Fig13 plateau coverage differs")
        for b in a:
            for c in b["axes"].values():
                require(
                    c["display_bounds_a"][0] <= c["center_a"] <= c["display_bounds_a"][1]
                    and all(math.isfinite(x) for x in c["display_bounds_a"]),
                    "Wang Fig13 display interval differs",
                )
    comp = r["compiler_witness"]
    require(
        [a["status"] for a in comp] == ["rejected", "admitted_scalar", "admitted_scalar"]
        and comp[0]["reason"] == "addition/subtraction dimensions differ",
        "Wang Eq5 unit gate differs",
    )
    cases = r["cases"]
    require(
        len(cases) == 9
        and {key(a) for a in cases} == set(CASES)
        and sum(a["ticks"] for a in cases) == r["total_ticks"] == 150011
        and sum(a["split_holds"] for a in cases) == r["total_split_holds"] == 600044
        and 0 < r["reference_max_a"] < 1.5e-7,
        "Wang Fig13 native coverage differs",
    )
    for a in cases:
        if a["bus_assumed_v"] == 300:
            require(
                a["stop"] is not None
                and a["ticks"] == a["clipped_ticks"] == 11
                and a["plateaus"][0]["q_mean"] is None,
                "Wang 300V guard differs",
            )
        else:
            require(
                a["stop"] is None
                and a["ticks"] == round(20000 * a["clock_scale"])
                and len(a["plateaus"]) == 3,
                "Wang completed sequence differs",
            )
    counts = [
        sum(
            v is True
            for b in a["plateaus"]
            for v in b["source_display_mean_numeric_inside"].values()
        )
        for a in cases
    ]
    require(counts == [3, 1, 4, 6, 5, 4, 6, 6, 0], "Wang Fig13 source overlap count differs")
    return dict(
        source=src, cases=cases, counts=counts, reference=r["reference_max_a"], compiler=comp
    )


def n(x):
    return "—" if x is None else f"{x:.6g}"


def span(v):
    return "—" if v is None else "–".join(n(x) for x in v)


def render_local_wang_vfs_fig13(p):
    out = [
        '<section class="local-paper-evidence" data-local-evidence="wang-vfs-fig13">',
        "<h3>Wang Fig.13：传统 dq 预测与改进静止坐标系预测（追加证据）</h3>",
        "<p>原 fixed24 同一 DOI，保留 Fig18 开关边沿旧面板。作者实验 8000 rpm、5 kHz PWM、100 µs 控制、q 目标 0→2→4 A、d 目标 0；两个 Fig13 都用传统调制。R=.38 Ω、L=3.2 mH、磁链 .145 Wb、2 极对；540 V 是额定电压而非已验证母线。</p>",
        "<p>Fig13 左侧 2,500,001 点 ×800 ns 对应 2 s，右侧 1,250,001 点对应 1 s；但两图均标 200 ms/div ×10=2 s。保留 0.4/1.2 s 与右图 0.2/0.6 s 两个条件时长，不能从示波器头部推断控制时刻。</p>",
        "<table><thead><tr><th>源图</th><th>q 参考 A</th><th>d 显示中心/区间 A</th><th>q 显示中心/区间 A</th></tr></thead><tbody>",
    ]
    for mode, label in (("traditional", "传统"), ("improved", "改进")):
        for a in p["source"]["plateaus"][mode]:
            d, q = (a["axes"][k] for k in ("d", "q"))
            out.append(
                f"<tr><td>{label}</td><td>{n(a['target_q_a'])}</td><td>{n(d['center_a'])} / {span(d['display_bounds_a'])}</td><td>{n(q['center_a'])} / {span(q['display_bounds_a'])}</td></tr>"
            )
    out.extend(
        [
            "</tbody></table>",
            "<p>表中为选定可见墨迹中心和宽区间，不是原始样本、均值或实测 RMS。传统 4 A q 区间 4.007–6.5 A 支持正偏差；论文文字差值约 1/1.4 A，保留未匹配的标量差异。改进 d 显示仍容纳非零墨迹，不将文字解释为严格零误差。</p>",
            "<p>原文 Eq5 的 q 轴交叉项为 +Tωid，磁链项 −Tωψ 缺 /L；字面式被现有编译器拒绝为量纲不一致。仅恢复 /L 的正号候选与 Eq1 负号一致候选，在 id=1 A 时相差 0.335103 A。Eq6 原文反解一致应用；字面数值压力不是可接受的物理模型，也不代表作者实际代码。</p>",
            f"<p>9 个条件原生开关序列，共 150011 个控制更新 / 600044 个分段保持，独立静止坐标系精确保持最大差 {n(p['reference'])} A。8 条完成；300 V 反例 11 拍全部限压后停止。固定转速、100 µs FIFO、假定母线、圆形线性限幅及传统 PWM；采样/调制实际时刻没有作者日志。</p>",
            "<table><thead><tr><th>条件</th><th>q 目标 A</th><th>d 后半均值 A</th><th>q 后半均值 A</th><th>相对 q 目标差 A</th><th>d/q 数值处于源显示区间</th><th>保持拍数/限压</th><th>状态</th></tr></thead><tbody>",
        ]
    )
    for a in p["cases"]:
        for b in a["plateaus"]:
            flags = "/".join(
                "未比较" if x is None else "是" if x else "否"
                for x in (b["source_display_mean_numeric_inside"][k] for k in ("d", "q"))
            )
            delta = None if b["q_mean"] is None else b["q_mean"] - b["target_q_a"]
            status = "停止（条件 19.3 A 向量门）" if a["stop"] else "完成"
            out.append(
                f"<tr><td>{CASES[key(a)]}</td><td>{n(b['target_q_a'])}</td><td>{n(b['d_mean'])}</td><td>{n(b['q_mean'])}</td><td>{n(delta)}</td><td>{flags}</td><td>{b['executed_ticks']}/{b['clipped_ticks']}</td><td>{status}</td></tr>"
            )
    out.extend(
        [
            "</tbody></table>",
            "<p>传统 Eq1 角 k/k+1/k+1.5 的宽显示区间数值覆盖 4/6、6/6、5/6；这并不能辨认作者实际角度。角 k 的 2/4 A q 偏差约 .305/.423 A 并没有重现文字的 ~1/1.4 A。改进同角度 4/6，未来角两个时长均 6/6，但宽区间不是波形复现或统计验收。300 V 不作原文数值比较；19.3 A 仅额定数字条件向量域门，非真实 RMS/过流保护。未建立实际母线、电流采样/装载时刻与原始波形，未验证作者完整算法或独立硬件。</p>",
            "</section>",
        ]
    )
    return "".join(out)
