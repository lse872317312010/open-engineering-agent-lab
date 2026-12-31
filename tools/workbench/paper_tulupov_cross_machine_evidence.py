"""Exact private Tulupov cross-machine and timing aggregate."""

import hashlib
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.5281/zenodo.22767461"
ROW_SHA = "8d1f1c4ddb0a0f55a471750dd28ae4a2e9d589c4800a2d545516eafae7ca75a5"
MANIFEST_SHA = "d5358467b543e22d593251d05b97bf7f8513796c82f891b3a0d27c1bcf5f28c0"
RESULT_SHA = "9c0e3c7795a3f5c96a88c2f5d61a958543ea4a14f720d26c9ae8a22f9518d871"
CODE_SHA = "a0a966b8097e1301d9d811f9e691580ad458fa873d9860241299ab4018dbcbad"
ENTRY = "benchmarks/tulupov_cross_machine_timing.py"
ASSETS = {
    "package.zip": [
        1024581,
        "9c6a3bdcac7ef06750460ba7d4d5d96e87308495091452b60d229677370dce6a",
        "e5028050ddb2392a7f8812b40708d02c",
    ],
    "preprint.pdf": [
        4204627,
        "3da2436992e843bf18b07a54de4afca1855931d309edc89ab44814c9de5353b4",
        "ff4736154749d15e4712718fb0d79c1d",
    ],
}
PINS = {
    "benchmarks/tulupov_author_data.py": (
        "538a858d99bd1f7a8f9e3e392f852e5bb84b8f67c6e147c9aab4fb17fae35d1a"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
}
NATIVE = {
    "oeal.algorithm_model": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "oeal.paper_source": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
MACHINES = ("Gen1.1", "Gen2", "e2", "e10", "MathWorks")
TIMINGS = ("CONSTANT_DQ", "COTM", "POLYNOMIAL_2", "POLYNOMIAL_3", "LUT_DQ")


def canonical_result(raw):
    require(
        len(raw) == 20361 and _digest(raw) == RESULT_SHA,
        "reviewed Tulupov cross-machine aggregate differs",
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.tulupov.cross-machine-timing/1"
        and r["doi"] == DOI
        and r["data_doi"] == "10.5281/zenodo.21826940"
        and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == PINS
        and r["native_sha256"] == NATIVE
        and r["source"]["assets"] == ASSETS
        and r["source"]["archive_commit_comment"] == "59e53edd4c3102828595c097e12d7b1a581f3346"
        and len(r["source"]["member_manifest"]) == 35,
        "reviewed Tulupov source identity differs",
    )
    require(
        set(r["table5"]) == set(MACHINES)
        and set(r["table8"]) == set(TIMINGS)
        and sum(sum(x["rounded_match"]) for x in r["table5"].values()) == 30
        and [r["table5"][k]["full_span_rounds_to_print"] for k in MACHINES]
        == [True, True, True, True, False]
        and [x["result"]["n"] for x in r["table6"]] == [383, 50, 29, 29, 29]
        and sum(sum(x["rounded_match"]) for x in r["table6"]) == 25
        and sum(sum(x["rounded_match"]) for x in r["table8"].values()) == 15
        and r["table6_rejected"] == {"6000": 1}
        and r["native_static_arithmetic_count"] == 937
        and r["native_count_includes_repeated_matched_1000rpm_and_in_sample_regular"] is True
        and r["table5_fit_count"] == 5
        and r["table6_fit_count"] == 1
        and r["source_timing_distinct_call_counts_per_model"] == 10
        and r["wrong_sqrt2_current_offgrid"]["rmse_Nm"] > 79
        and r["table8"]["LUT_DQ"]["intercept_us"] < 0,
        "reviewed Tulupov comparison scope differs",
    )
    return r


def load_tulupov_cross_machine_projection(
    result_path, result_sha, source_root, catalog_row, manifest_row
):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Tulupov catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "exact reviewed Tulupov cross-machine result required")
    path = Path(result_path).absolute()
    r = canonical_result(_file(path.parent, path.name).read_bytes())
    root = Path(source_root).absolute()
    require(root.resolve() == root and root.is_dir(), "canonical Tulupov private source required")
    for name, (size, digest, md5) in ASSETS.items():
        f = root / name
        require(
            f.resolve() == f and f.is_file() and f.stat().st_size == size,
            "exact unlinked Tulupov source file required",
        )
        raw = f.read_bytes()
        require(
            _digest(raw) == digest and hashlib.md5(raw).hexdigest() == md5,
            "Tulupov source digest differs",
        )
    deps = {f"src/{k.replace('.', '/')}.py": v for k, v in NATIVE.items()}
    for name, digest in (PINS | deps | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Tulupov code identity differs")
    return r


def render_local_tulupov_cross_machine(r):
    canonical_result((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="tulupov-cross-machine">',
        "<h4>Tulupov · Table5/6/8 跨机型、固定系数速度迁移与执行时间</h4>",
        "<p>原始预印本v1与作者v2.0.0补充包均CC BY4.0且官方双向关联；"
        "39归档条目/35文件清单，旧7文件哈希一致，不运行归档脚本。"
        "此处仅展示冻结汇总，不展示源文件路径、原始图表或作者代码。</p>",
        f"<p>运行器 <code>{CODE_SHA}</code><br>冻结聚合 <code>{RESULT_SHA}</code></p>",
        "<p>Table5 四个Motor-CAD模拟轴转矩图，RMSCurrent/PhaseAdvance原定义"
        "（不乘√2），±8A吸附、正q分组；按q切片15%留出seed42。"
        "MathWorks为作者转存的外部参考数据（源称测量），5/40A分组、80/20原始行拆分、"
        "716训练行形成577训练网格、201测试行。原始行留出并非分箱留出："
        "独立同行审查确认62个训练/测试共享分箱坐标，但无精确d/q重叠。"
        "五机型分别训练识别，不是直接共享系数，不是本次新测硬件。</p>",
        "<table><thead><tr><th>机器</th><th>训练/测试</th><th>R² / RMSE Nm</th>"
        "<th>MAE / MaxAE Nm</th><th>NRMSE 测试跨度 / 全保留跨度 / 印刷 %</th>"
        "<th>全跨度匹配印刷</th></tr></thead><tbody>",
    ]
    for name in MACHINES:
        a = r["table5"][name]
        m = a["test"]
        parts.append(
            f"<tr><td>{name}</td><td>{a['train']} / {m['n']}</td>"
            f"<td>{m['r2']:.6f} / {m['rmse_Nm']:.6f}</td>"
            f"<td>{m['mae_Nm']:.6f} / {m['max_Nm']:.6f}</td>"
            f"<td>{m['nrmse_span_percent']:.6f} / "
            f"{a['nrmse_full_retained_span_percent']:.6f} / {a['printed'][4]:.3f}</td>"
            f"<td>{'是' if a['full_span_rounds_to_print'] else '否'}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>测试跨度定义30/35字段舍入吻合，四个Motor-CAD全保留跨度"
            "NRMSE吻合。MathWorks测试跨度0.697441%、全保留0.697075%、"
            "全原始工作簿0.693106%均不等于印刷0.696%（三位小数）；保留差异，非作者错误。</p>",
            "<p>Table6 Gen1.1全383规则网格单次识别，冻结系数评价独立50个1000rpm"
            "离网点及29个1000/3000/6000rpm精确匹配点；6000rpm一条未收敛无转矩排除。"
            "25/25数值吻合。</p>",
            "<table><thead><tr><th>组</th><th>N</th><th>R² / RMSE Nm</th>"
            "<th>MAE / MaxAE Nm</th><th>模型−源平均残差 Nm</th></tr></thead><tbody>",
        ]
    )
    for a in r["table6"]:
        m = a["result"]
        parts.append(
            f"<tr><td>{a['label']}</td><td>{m['n']}</td><td>{m['r2']:.6f} / "
            f"{m['rmse_Nm']:.6f}</td><td>{m['mae_Nm']:.6f} / {m['max_Nm']:.6f}</td>"
            f"<td>{m['mean_prediction_minus_reference_Nm']:.6f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>源Motor-CAD相对1000rpm的3000/6000rpm平均转矩变化"
            "−0.362733/−0.903913Nm，最大绝对值0.482631/1.202884Nm。源正文残差是源−模型，"
            f"表中相反。错误√2转换离网RMSE {r['wrong_sqrt2_current_offgrid']['rmse_Nm']:.6f}Nm，"
            "正常1.425461Nm，不重拟合。</p>",
            "<p>937次编译表达式静态算术涵盖在样本及重复1000rpm匹配点，非独立937记录。"
            "独立表达式差0Nm。复用旧build_model的表达式与编译器而非372行旧校准或"
            "旧PDF缺失假设；本次原始预印本已取得。未准入外部机器物理域、动态闭环或温度包络。</p>",
            "<p>Table8 源AT32F403A/407，240MHz，5种C实现各10个不同调用次数N"
            "（100..1000），拟合总时间斜率而非最后总时间/N。15/15印刷字段吻合。</p>",
            "<table><thead><tr><th>实现</th><th>斜率 μs/次</th><th>R²</th>"
            "<th>相对COTM</th><th>拟合截距 μs</th><th>相邻增量 μs/次</th>"
            "<th>错误最后总时间/N μs/次</th></tr></thead><tbody>",
        ]
    )
    for name in TIMINGS:
        a = r["table8"][name]
        lo, hi = a["adjacent_increment_us_range"]
        parts.append(
            f"<tr><td>{name}</td><td>{a['slope_us']:.6f}</td><td>{a['r2']:.6f}</td>"
            f"<td>{a['ratio']:.6f}</td><td>{a['intercept_us']:.6f}</td>"
            f"<td>{lo:.6f} / {hi:.6f}</td><td>{a['wrong_total_over_last_call_us']:.6f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>LUT负拟合截距−15.928653μs是回归外推，不是负物理开销。"
        "斜率含增量调用与循环开销；同一N无重复记录、无尾延迟/WCET、"
        "无编译二进制或新硬件测试，未通过整体论文或独立硬件验收。</p></section>"
    )
    return "".join(parts)
