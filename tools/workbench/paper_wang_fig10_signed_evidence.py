"""Private read-only projection of reviewed Wang Fig10 signed sensitivity."""

import json
from collections import Counter
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_he_table4_excitation_evidence import table
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1631/fitee.1601390"
RESULT_SHA = "a886c680cbedba47f6162b1f78807e06e81989ae3c449c0449301b565d7b7b66"
CODE_SHA = "837f8e03b096bd13609de62840f66327871da1dd079f4102032bcff0885abcc5"
PDF_SHA = "97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d"
HISTORICAL_SHA = "2943bee746915a38b08a925c662080849014f52070a5591e21dd67d0f9145b12"
ROW_SHA = "3247d72ef073cc4b680b91823d01eb35d81d7754585855399b8d8bc253729b2a"
MANIFEST_SHA = "4e1638d86c94afb398423ba13a212e70fbcea3085ada4156c95fd6f1688ec8dd"


def load_wang_fig10_signed_projection(path, digest, pdf, historical, row, manifest):
    require(
        all(
            type(x) is dict and x.get("doi") == DOI and document_hash(x) == h
            for x, h in ((historical, HISTORICAL_SHA), (row, ROW_SHA), (manifest, MANIFEST_SHA))
        ),
        "canonical Wang historical/catalog/manifest differs",
    )
    require(digest == RESULT_SHA, "reviewed Wang Fig10 aggregate required")
    p = Path(path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 30502 and _digest(raw) == RESULT_SHA, "Wang Fig10 aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "Wang Fig10 aggregate not canonical",
    )
    s = Path(pdf).absolute()
    source = _file(s.parent, s.name).read_bytes()
    require(len(source) == 1354191 and _digest(source) == PDF_SHA, "exact Wang source differs")
    require(
        r["doi"] == "10.1631/FITEE.1601390"
        and r["source_pdf_sha256"] == PDF_SHA
        and r["runner_sha256"] == CODE_SHA
        and r["source_page"] == 8
        and r["source_control_period_s"] == 0.0001
        and r["source_electrical_hz"] == 200
        and r["source_target_bandwidth_hz"] == 500
        and r["dc_vpi_not_modeled"] is True
        and all(
            r[k] is False
            for k in (
                "original_native_replayed",
                "original_numerical_acceptance",
                "independent_hardware",
            )
        )
        and len(r["rows"]) == 54,
        "Wang reviewed scope differs",
    )
    require(
        _digest(_file(ROOT, "benchmarks/wang_fig10_signed_sensitivity.py").read_bytes())
        == CODE_SHA,
        "reviewed Wang runner differs",
    )
    for name, pin in r["dependencies"].items():
        require(_digest(_file(ROOT, name).read_bytes()) == pin, "reviewed Wang dependency differs")
    return r


def render_local_wang_fig10_signed(r):
    names = {
        "voltage_main": "电压扰动主图",
        "voltage_inset": "电压扰动插图",
        "noise_main": "测量噪声主图",
    }
    labels = {
        "within": "相容",
        "outside": "超出",
        "no_vector_support": "无矢量支持",
        "no_vector_support_above_axis": "无矢量支持且计算超轴",
        "axis_ceiling_not_numeric": "轴顶截断，非数值比较",
    }

    def interval(v):
        return "未解析" if v is None else f"[{v[0]:.5f}, {v[1]:.5f}]"

    counts = []
    for panel in names:
        rows = [v for v in r["rows"] if v["panel"] == panel]
        counts.append(
            [
                names[panel],
                len(rows),
                sum(v["primary_status"] == "within" for v in rows),
                sum(v["wide_status"] == "within" for v in rows),
            ]
        )
    key = []
    exceptions = []
    for v in r["rows"]:
        if v["frequency_over_fs"] in (-0.02, 0.02) and v["panel"] != "voltage_inset":
            key.append(
                [
                    names[v["panel"]],
                    v["design"],
                    f"{v['frequency_hz']:.0f}",
                    v["unit"],
                    f"{v['computed_magnitude']:.6f}",
                    interval(v["primary_interval"]),
                    interval(v["wide_interval"]),
                ]
            )
        if v["primary_status"] != "within":
            exceptions.append(
                [
                    names[v["panel"]],
                    v["design"],
                    f"{v['frequency_hz']:.0f}",
                    f"{v['computed_magnitude']:.6f}",
                    labels[v["primary_status"]],
                    labels[v["wide_status"]],
                ]
            )
    primary = Counter(v["primary_status"] for v in r["rows"])
    wide = Counter(v["wide_status"] for v in r["rows"])
    err = max(v["factorized_parity"] for v in r["rows"])
    return (
        '<section class="local-paper-evidence" data-local-evidence="wang-fig10-signed">'
        "<h4>Wang · Fig.10 有符号扰动与测量噪声灵敏度</h4>"
        "<p>精确13页出版PDF、已有RST参数和冻结派生结果已核验。"
        "本面板仅验证摘要，不重读矢量曲线、不重跑原生仿真。"
        "与既有Fig.11根轨迹、Fig.14/15阶跃及电压/传感器脉冲诊断独立。"
        "源PDF不分发。</p>"
        f"<p>原文<code>{PDF_SHA}</code><br>运行器<code>{CODE_SHA}</code><br>"
        f"聚合<code>{RESULT_SHA}</code></p>"
        "<p>Eq.22标称R=.171Ω、L=3.521mH、100µs，电频200Hz，500Hz参考设计，p₁=.5464。"
        "同步坐标中的有符号频率f/fs；静止坐标直流位于−.02而非+.02。"
        "Syp为发出电压扰动到电流(A/V)，Syb为测量电流噪声到电流(无量纲)。"
        "未重建DCV-PI。本次未取得实际电压扰动或ADC噪声幅值/序列。</p>"
        "<p>原图橙色连续线和蓝色虚线，主图及插图读数采用预定9个频率比，"
        "横向窗口与纵向保护各.75/1.5页面点；是图形支持区间，非统计置信区间，"
        "不连线、无原图或原始曲线重建。"
        f"54个限定比较，主保护{primary['within']}/54，宽保护{wide['within']}/54；"
        f"两个宽保护剩余均为插图.4轴顶截断，不构成数值失配。完整特征多项式"
        f"独立分解最大差{err:.3e}。</p>"
        + table(["窗口", "比较数", "主保护相容", "宽保护相容"], counts)
        + "<p>以下为静止直流与反号对照。−200Hz时第一设计3.88703 A/V峰附近，"
        "原图主窗口范围很宽，不能证明峰高或峰位精确吻合；"
        "错误使用简化跟踪分母在该点误差超过3.86A/V。"
        "这不是原作者实测闭环频谱或实际噪声。</p>"
        + table(["窗口", "2DOF", "Hz", "单位", "条件值", "主保护", "宽保护"], key)
        + "<p>全部主保护未进入相容范围的点：保留虚线缺失、轴顶截断及一项数值超出，"
        "不根据宽保护反推作者数据。</p>"
        + table(["窗口", "2DOF", "Hz", "条件值", "主保护", "宽保护"], exceptions)
        + "<p>没有原测量扰动、实际ADC、PWM、母线或独立硬件，"
        "不宣称原论文数值验收；原固定24四门槛保持不变。</p></section>"
    )
