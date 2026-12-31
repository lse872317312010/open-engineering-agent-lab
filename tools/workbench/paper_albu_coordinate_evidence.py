"""Private Albu 8.6 static coordinate diagnostic; no historical replay."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1177/0278364907073776"
HISTORICAL_SHA = "ed1fc2f550167ec42e6ea812f9c1746a96e27083ab1bfae65c71b5e5bb8280d9"
CATALOG_SHA = "e9370d59ae6d5c4200d5112cd62368bbd1dbcac8e97c3ea3c319b1a9f0034452"
MANIFEST_SHA = "750b448e8add626b7fde351345959f83c569376a8f4fb9bfc13d972f06594f13"
RESULT_SHA = "e562141304f1e782a7fb80c5296d9c34662d620dddce06147cd17accd214c186"
RESULT_BYTES = 8976
CODE = "benchmarks/classic_albu_coordinate_margin.py"
CODE_SHA = "a9d6ad051976e81181c0b7911f27056e497d215df6c6a8558df9fcc29fa51f6c"
PINS = {
    "benchmarks/classic_albu_stiffness.py": (
        "297aa200b2c53725508e1d1705eed4d8ad1c917ac289dcc612856458dad026df"
    ),
    "docs/classic-albu-stiffness.md": (
        "4392a54c0bccf92b5b4324290ca842a1421f160314ab72d4201dfac6acdc1a05"
    ),
}
GAINS = [[12000,811,2,.01],[12000,811,0,0],[4000,270.3,0,0]]


def _aggregate(r):
    require(
        r["doi"] == DOI and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == PINS
        and r["source_status"] == "indexed_exact_text_verified_PDF_bytes_absent"
        and r["source_pdf_sha256"] is None
        and r["original_numerical_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Albu source and scope differ",
    )
    cases = r["cases"]
    require([g["gains"] for g in cases] == GAINS, "Albu reviewed gains differ")
    for g in cases:
        rows = g["rows"]
        require(
            [x["lever_m_per_rad"] for x in rows] == [.01,.1,1.,10.,100.]
            and all(
                x["physical_positive"] is True
                and math.isclose(x["schur"], x["determinant_over_a"], rel_tol=1e-12)
                and math.isclose(
                    x["schur"]*x["lever_m_per_rad"]**2,
                    x["fixed_rotary_velocity_dissipation_W"], rel_tol=1e-12,
                )
                for x in rows
            ),
            "Albu quadratic covariance differs",
        )
    require(
        [x["literal_positive"] for x in cases[0]["rows"]] == [False]*4+[True],
        "Albu literal sign witness differs",
    )
    return cases


def load_albu_coordinate_projection(result_path, result_sha, historical, raw, row):
    require(
        type(historical) is dict and document_hash(historical) == HISTORICAL_SHA
        and type(raw) is dict and document_hash(raw) == MANIFEST_SHA
        and type(row) is dict and document_hash(row) == CATALOG_SHA,
        "canonical Albu classic8.6 identities differ",
    )
    require(result_sha == RESULT_SHA, "reviewed Albu aggregate required")
    p = Path(result_path).absolute()
    data = _file(p.parent,p.name).read_bytes()
    require(len(data) == RESULT_BYTES and _digest(data) == RESULT_SHA, "Albu aggregate differs")
    r = json.loads(data)
    require(
        (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode() == data,
        "Albu canonical aggregate differs",
    )
    for name, digest in (PINS | {CODE: CODE_SHA}).items():
        require(_digest(_file(ROOT,name).read_bytes()) == digest, "Albu reviewed code differs")
    return _aggregate(r)


def render_local_albu_coordinate(cases):
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="albu-coordinate-margin">',
        "<h4>Albu-Schäffer · Eq54/55阻尼坐标协变性条件核查</h4>",
        "<p>历史索引全文已审阅，未取得并核验期刊PDF字节。"
        "历史采用反射旋转K=21900 Nm/rad，索引打印单位N/m；"
        "源归一化及指数未知，未判定作者错误。既有60000步原生证据未读取或重跑，"
        "仅新静态数学15组，不改变历史门槛。</p>",
        f"<p>聚合 <code>{RESULT_SHA}</code><br>运行器 <code>{CODE_SHA}</code></p>",
        "<p>任意坐标x=ℓθ（ℓ单位m/rad）；力=转矩/ℓ，速度乘ℓ，"
        "惯量、刚度、阻尼除以ℓ²。若符号为未归一化物理量，"
        "Eq54的二次型功率不变，独立行列式除以Dθ等于"
        "Schur补D−(D−Ds)²/(4Dθ)；索引Eq55乘Dθ的两项"
        "分别按ℓ⁻²和ℓ⁻⁶缩放且量纲不相同。"
        "这是条件解释而非原文指数或归一化确认。</p>",
        "<table><thead><tr><th>历史增益组</th><th>任意ℓ</th><th>Schur补</th>"
        "<th>索引字面数值（非同单位）</th><th>相同速度耗散 W</th>"
        "<th>字面正值</th></tr></thead><tbody>",
    ]
    for i,g in enumerate(cases,1):
        for x in g["rows"]:
            yes = "是" if x["literal_positive"] else "否"
            parts.append(
                f"<tr><td>{i}</td><td>{x['lever_m_per_rad']:g}</td>"
                f"<td>{x['schur']:.7g}</td><td>{x['literal']:.7g}</td>"
                f"<td>{x['fixed_rotary_velocity_dissipation_W']:.7f}</td><td>{yes}</td></tr>"
            )
    parts.append(
        "</tbody></table><p>第一组字面数值在ℓ=10与100之间翻转，"
        "物理二次型仍正定且同一速度耗散5.5197064W；其余两组9.6200000W。"
        "无实际力臂识别、原Fig4复现、动态运行或独立硬件验收。</p></section>"
    )
    return "".join(parts)
