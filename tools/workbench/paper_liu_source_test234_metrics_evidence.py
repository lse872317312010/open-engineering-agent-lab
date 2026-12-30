"""Operator-local exact supplemental Liu source metric panel."""

# ruff: noqa: E501

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.3390/en17122974"
ROOT = Path(__file__).resolve().parents[2]
PDF_SHA = "f012e54bd0bfa442a9ab14e9d763180f1430d5ed633da275f14b12cc99b67064"
RESULT_SHA = "57a720b1919bbf9c1078481572cae19a5642689565045b3e7741792610ee055c"
RECEIPT_SHA = "f766ef0bef5e022d7be059bc87c74473c727b0fba9fd820774f1ff723952837b"
ENTRY = "benchmarks/liu_source_test234_metrics.py"
CODE_SHA = "772018e0ad8cad925ee1b34360ef57f9fe3cf82d27474b5636d1ddaa07a94409"
CATALOG_SHA = "d4ac8cec65caf94d9cca342d1e888ba6c7ecff99a814b7c76a3a51122e6a72fb"
PINS = {
    "benchmarks/track_e/liu.py": "f869512f541ee16260be2b42709fa1ef8edf6f468a127016f6f15a9885e4e41a",
    "benchmarks/liu_source_test1.py": "d922cb4670da367f18f58cdc23c62b16225c8fb632c14d2cc91bd603b27e29b4",
}


def load_liu_source_test234_metrics_projection(
    result_path, receipt_path, pdf_path, result_sha, catalog_row
):
    require(result_sha == RESULT_SHA, "reviewed Liu Tests2–4 aggregate required")
    require(
        isinstance(catalog_row, dict) and document_hash(catalog_row) == CATALOG_SHA,
        "canonical Liu fixed24 identity differs",
    )
    for path, d in {ENTRY: CODE_SHA, **PINS}.items():
        require(_digest(_file(ROOT, path).read_bytes()) == d, "reviewed Liu code differs")

    def read(path, digest, size):
        p = Path(path).absolute()
        f = _file(p.parent, p.name)
        require(f.stat().st_size == size, "reviewed artifact size differs")
        raw = f.read_bytes()
        require(_digest(raw) == digest, "reviewed artifact bytes differ")
        return json.loads(raw)

    r = read(result_path, RESULT_SHA, 21303)
    rec = read(receipt_path, RECEIPT_SHA, 522)
    p = Path(pdf_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == 3120671,
        "exact unlinked Liu PDF required",
    )
    require(_digest(p.read_bytes()) == PDF_SHA, "exact Liu source differs")
    require(
        rec
        == dict(
            doi=DOI,
            source_sha256=PDF_SHA,
            result_sha256=RESULT_SHA,
            entry_sha256=CODE_SHA,
            code_pins=PINS,
        ),
        "reviewed Liu receipt differs",
    )
    require(
        r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["entry_sha256"] == CODE_SHA
        and r["code_pins"] == PINS
        and r["source_band_deg"] == 0.1
        and r["source_curve_is_simulation_not_hardware"] is True
        and all(
            r[k] is False
            for k in (
                "source_raw_samples_available",
                "source_settling_algorithm_known",
                "native_controller_rerun",
                "scientific_acceptance",
                "hardware_acceptance",
            )
        ),
        "reviewed source scope differs",
    )
    require(
        [(q["test"], q["controller"]) for q in r["rows"]]
        == [(i, k) for i in (2, 3, 4) for k in ("cta", "standard", "modified")],
        "reviewed Liu case inventory differs",
    )
    for width in (0, 1):
        require(
            all(
                q["guards"][width]["peak_overlap"] and q["guards"][width]["local_overlap"]
                for q in r["rows"]
            )
            and [q["guards"][width]["full_overlap"] for q in r["rows"]] == [True] * 6 + [False] * 3,
            "reviewed Liu display mismatch witness differs",
        )
    require(
        [q["test"] for q in r["command_display"]] == [3, 4]
        and all(
            [sum(p["overlap"][i] for p in q["rows"]) for i in (0, 1)] == [13, 5]
            for q in r["command_display"]
        ),
        "reviewed Liu command witness differs",
    )
    return r


def render_local_liu_source_test234_metrics(r):
    def span(a):
        return _h(f"{a[0]:.4f}–{a[1]:.4f}")

    out = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>Liu CTA/STA-DO · Test2–4 源图峰值、局部恢复与参考时标</h4>",
        "<p>保留既有 Test1 原生全历史与 Track E 条件实验。精确出版 PDF Fig4–6／Table5–7；矢量墨迹不是作者采样。源±0.1°容差，实际判定算法与原数据未知。本次只做源数值比较，不重跑原生闭环。</p>",
        f"<p>PDF <code>{PDF_SHA}</code><br>代码 <code>{CODE_SHA}</code><br>结果 <code>{RESULT_SHA}</code><br>回执 <code>{RECEIPT_SHA}</code></p>",
        "<p>两个条件显示孔径 ±.35/.60pt；以下主孔径 .35pt，时间相对负载跳变。局部窗口 Test2 8–10s、Test3/4 13–15s；全图到10/19s。</p>",
        "<table><thead><tr><th>Test/控制器</th><th>源峰值 °</th><th>显示峰值 °</th><th>源恢复 s</th><th>局部末越界 s</th><th>全图末越界 s</th></tr></thead><tbody>",
    ]
    for q in r["rows"]:
        g = q["guards"][0]
        out.append(
            f"<tr><td>{q['test']}/{_h(q['controller'])}</td><td>{q['source_peak_deg']:.2f}</td><td>{span(g['visible_peak_deg'])}</td><td>{q['source_settle_s']:.2f}</td><td>{span(g['local_last_excursion_s'])}</td><td>{span(g['full_last_excursion_s'])}</td></tr>"
        )
    out += [
        "</tbody></table><p>两孔径下九个峰值及九个局部恢复均相容。Test4 全图三项均不相容，15s 后另一参考边沿造成再次越界；这不是作者真实判定实现的证明。表7的局部负载恢复与全后缀永久恢复不是同一指标。</p>",
        "<p>Fig5/6 红色 Reference 各13个独立显示窗口：既有 Eq14 5s 边沿间距26/26 相容，字面5s完整周期10/26。保留原分支，不把图形当原始时钟。未得真实逆变器、控制器状态、原始数据或硬件/科学验收。</p></div>",
    ]
    return "".join(out)
