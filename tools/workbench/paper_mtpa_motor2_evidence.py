"""Private Motor2 source display aggregate, separate from Motor1 replay."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/electronics13040699"
ROW_SHA = "1339f8b524842eda2215a20d0f2779a8025e409ebd5e5af67f77ad50aae76886"
RESULT_SHA = "55ee72a3b3d9877f523926ad90fe38c0ba307e81b8f069affdc1a4258a05b0e6"
PDF_SHA = "bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b"
CODE_SHA = "18b68a65d76c356dac4932ff1ac0d5faec9f66e0cc507d60563c8bb4e11921c1"
CORE_SHA = "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
LDS = {"estimated_32_9mH": 0.0329, "nominal_38_1mH": 0.0381}
SCHEMES = {"fixed_intercepts": "固定截距", "Lq_only": "Lq(q)", "Lq_and_PM": "Lq(q)+ψm(q)"}
COEFF = [-0.0002429, -0.002636, 0.06685, -0.007501, 0.2291]


def _interval(x):
    require(
        isinstance(x, list)
        and len(x) == 2
        and all(type(a) in (float, int) and math.isfinite(a) for a in x)
        and x[0] <= x[1],
        "MTPA finite interval differs",
    )
    return x


def _overlap(a, b):
    al, ah = _interval(a)
    bl, bh = _interval(b)
    return max(al, bl) <= min(ah, bh)


def _near(a, b):
    return type(a) in (int, float) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10)


def _model_torque(x, q, scheme, ld):
    a, b, c, d, e = COEFF
    if scheme == "fixed_intercepts":
        a = b = d = 0.0
    elif scheme == "Lq_only":
        d = 0.0
    return 4.5 * ((d * q + e) + (ld - (a * q * q + b * q + c)) * x) * q


def load_mtpa_motor2_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("doi") == DOI
        and historical_row.get("in_fixed_24") == 1
        and historical_row.get("group") == "F"
        and document_hash(historical_row) == ROW_SHA,
        "MTPA canonical fixed24 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed MTPA Motor2 result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "MTPA Motor2 result identity differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.mtpa-motor2-source/1"
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["benchmark_sha256"] == CODE_SHA
        and r["native_code_sha256"] == CORE_SHA
        and r["fit_coefficients"] == COEFF
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "MTPA Motor2 scope or result differs",
    )
    for name, digest in (
        ("benchmarks/mtpa_motor2_source.py", CODE_SHA),
        ("src/oeal/models/pmsm.py", CORE_SHA),
    ):
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest, "MTPA Motor2 code identity differs"
        )
    p = Path(pdf_path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == 2373937,
        "exact unlinked MTPA PDF required",
    )
    data = p.read_bytes()
    require(data.startswith(b"%PDF-") and _digest(data) == PDF_SHA, "MTPA PDF identity differs")
    fig14 = dict.fromkeys(LDS, 0)
    fig15 = dict.fromkeys(LDS, 0)
    require(len(r["fig14"]) == 15 and len(r["fig15b"]) == 12, "MTPA case count differs")
    for entries, count, is_torque in ((r["fig14"], fig14, False), (r["fig15b"], fig15, True)):
        for n, item in enumerate(entries):
            scheme = tuple(SCHEMES)[n % 3]
            require(
                item["scheme"] == scheme and set(item["branches"]) == set(LDS),
                "MTPA branch identity differs",
            )
            for key, ld in LDS.items():
                branch = item["branches"][key]
                if is_torque:
                    r0, r1 = _interval(item["radius_interval_a"])
                    x, q = branch["reference_id_a"], branch["reference_iq_a"]
                    center = branch["common_identified_map_nm"]
                    physical = branch["common_map_aperture_envelope_nm"]
                    gap = branch["independent_grid_gap_nm"]
                    require(
                        0 < r0 <= item["radius_a"] <= r1 <= 4
                        and x <= 0 <= q <= 4
                        and _near(math.hypot(x, q), item["radius_a"])
                        and _near(center, _model_torque(x, q, "Lq_and_PM", 0.0329))
                        and _near(branch["own_model_optimum_nm"], _model_torque(x, q, scheme, ld))
                        and _interval(physical)[0] <= center <= physical[1]
                        and -1e-9 <= gap < 1e-6,
                        "MTPA actual reference or same-map torque differs",
                    )
                    overlap = _overlap(physical, item["display_torque_interval_nm"])
                    require(branch["overlaps"] is overlap, "MTPA torque overlap differs")
                else:
                    q0, q1 = _interval(item["display_iq_interval"])
                    require(0 <= q0 <= q1 <= 4, "MTPA q aperture differs")
                    overlap = _overlap(
                        branch["prediction_id_interval"], item["display_id_interval"]
                    )
                    require(branch["overlap"] is overlap, "MTPA trajectory overlap differs")
                count[key] += int(overlap)
    require(
        fig14 == r["fig14_overlap_counts"] == dict(estimated_32_9mH=0, nominal_38_1mH=15)
        and fig15 == r["fig15b_overlap_counts"] == dict(estimated_32_9mH=1, nominal_38_1mH=1),
        "MTPA selected overlap counts differ",
    )
    return dict(result_sha=result_sha, fig14_counts=fig14, fig15_counts=fig15, torque=r["fig15b"])


def _band(v):
    return f"[{v[0]:.4f}, {v[1]:.4f}]"


def render_local_mtpa_motor2(p):
    out = [
        '<section class="paper-local-evidence">'
        "<h4>MTPA Motor 2 Fig.14/15b 静态源图验证（本地）</h4>",
        "<p>独立于 Motor 1 Fig.8/9 原生辨识实验。原文拟合 a,b,c,d,e 与 Eq.20/21 固定电流轨迹，"
        "通过 OEAL 静态转矩函数和 4097 角度网格检查；忽略 PM 斜率的负例不满足完整驻点条件。"
        "固定参数分支使用拟合截距这一明确条件，不认定作者实际常数。</p>",
        "<p>Fig.14 五个 q 电流窗口、三个可辨轨迹，共 15 项：辨识 Ld=32.9 mH 的区间重合 0/15；"
        "标称 Ld=38.1 mH 的区间重合 15/15。只支持所选显示特征的条件解释，不能确认作者代码。</p>",
        "<table><thead><tr><th>电流 A / 方案</th><th>Fig.15b 可见转矩 Nm</th>"
        "<th>辨识 Ld 参考的同一映射 Nm</th><th>标称 Ld 参考的同一映射 Nm</th>"
        "<th>重合</th></tr></thead><tbody>",
    ]
    for row in p["torque"]:
        a, b = (row["branches"][key] for key in LDS)
        flags = ["是" if x["overlaps"] else "否" for x in (a, b)]
        out.append(
            f"<tr><td>{row['radius_a']:.2f} / {SCHEMES[row['scheme']]}</td>"
            f"<td>{_band(row['display_torque_interval_nm'])}</td>"
            f"<td>{_band(a['common_map_aperture_envelope_nm'])}</td>"
            f"<td>{_band(b['common_map_aperture_envelope_nm'])}</td><td>{flags[0]}/{flags[1]}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table><p>两种参考 Ld 仅各 1/12 与原图重合。所有参考在同一辨识非线性转矩映射"
            "（Ld=32.9 mH）比较，不能拿各自优化模型的理论转矩冒充同一电机的输出；"
            "表中预测为窗口中央及两端计算跨度，而非严格全局包络。"
            "原图转矩趋势并未由条件模型充分解释。</p>",
            "<p>无原始同步电流/转矩、交叉饱和或动态微分电感，未验证 Fig.16 旋转实验。"
            "科学与硬件验收仍未确认。</p>",
            f"<details><summary>聚合证据身份</summary><p>报告：{_h(p['result_sha'])}</p></details></section>",
        ]
    )
    return "".join(out)
