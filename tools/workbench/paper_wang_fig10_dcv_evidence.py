"""Private read-only nominal DCV-PI source display diagnostic."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_he_table4_excitation_evidence import table
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1631/fitee.1601390"
RESULT_SHA = "16e3feff761519ccfc1c37bd187f040a4825290eef4555d7ae73d7dc91c94b49"
CODE_SHA = "ed7a4684f949555b2050be5f1a6a378fdaa704affc5e3e24fa6f39a4fe020066"
PDF_SHA = "97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d"
HISTORICAL_SHA = "2943bee746915a38b08a925c662080849014f52070a5591e21dd67d0f9145b12"
ROW_SHA = "3247d72ef073cc4b680b91823d01eb35d81d7754585855399b8d8bc253729b2a"
MANIFEST_SHA = "4e1638d86c94afb398423ba13a212e70fbcea3085ada4156c95fd6f1688ec8dd"
MODES = ("half_power", "rounded_minus3dB")
LABELS = ("半功率", "字面 −3dB")
PANELS = {"voltage_main": "电压扰动主图", "voltage_inset": "电压扰动插图", "noise_main": "噪声主图"}


def load_wang_fig10_dcv_projection(path, digest, pdf, historical, row, manifest):
    require(
        all(type(v) is dict and v.get("doi") == DOI and document_hash(v) == h
            for v, h in ((historical, HISTORICAL_SHA), (row, ROW_SHA), (manifest, MANIFEST_SHA))),
        "canonical Wang historical/catalog/manifest differs",
    )
    require(digest == RESULT_SHA, "reviewed Wang DCV aggregate required")
    p = Path(path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 36113 and _digest(raw) == RESULT_SHA, "Wang DCV aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == "10.1631/FITEE.1601390" and r["source_pdf_sha256"] == PDF_SHA
        and r["source_pdf_bytes"] == 1354191 and r["runner_sha256"] == CODE_SHA
        and r["source_page"] == 8 and r["source_control_period_s"] == .0001
        and r["source_electrical_hz"] == 200 and r["source_bandwidth_hz"] == 500
        and all(r[k] is False for k in (
            "source_bandwidth_definition_known", "gains_inferred_from_plot",
            "original_native_replayed", "original_numerical_acceptance", "independent_hardware",
        ))
        and [g["mode"] for g in r["gains"]] == list(MODES)
        and len(r["rows"]) == 54,
        "Wang DCV scope differs",
    )
    s = Path(pdf).absolute()
    src = _file(s.parent, s.name)
    require(src.stat().st_size == 1354191, "Wang exact PDF size differs")
    with src.open("rb") as f:
        data = f.read(1354192)
    require(len(data) == 1354191 and _digest(data) == PDF_SHA, "Wang exact PDF differs")
    require(
        _digest(_file(ROOT, "benchmarks/wang_fig10_dcv_pi.py").read_bytes()) == CODE_SHA,
        "Wang DCV reviewed runner differs",
    )
    for name, h in r["code_pins"].items():
        require(_digest(_file(ROOT, name).read_bytes()) == h, "Wang DCV dependency differs")
    return r


def render_local_wang_fig10_dcv(r):
    gains = [[label, f'{g["positive_loop_gain"]:.9f}', f'{g["controller_K_V_per_A"]:.8f}',
              f'{g["magnitude_at_500Hz"]:.9f}']
             for label, g in zip(LABELS, r["gains"], strict=True)]
    summary = []
    for mode, label in zip(MODES, LABELS, strict=True):
        for panel, pname in PANELS.items():
            rows = [v for v in r["rows"] if v["bandwidth_mode"] == mode and v["panel"] == panel]
            summary.append([label, pname, len(rows),
                            sum(v["primary_status"] == "within" for v in rows),
                            sum(v["wide_status"] == "within" for v in rows)])
    key = []
    for mode, label in zip(MODES, LABELS, strict=True):
        for panel, f in (("voltage_main", -.02), ("voltage_main", 0.),
                         ("voltage_inset", -.02), ("noise_main", -.02)):
            v = next(v for v in r["rows"] if v["bandwidth_mode"] == mode and v["panel"] == panel
                     and v["frequency_over_fs"] == f)
            a = v["primary_interval"]
            display = "无矢量支持" if a is None else f"[{a[0]:.6f}, {a[1]:.6f}]"
            key.append([label, PANELS[panel], f, f'{v["magnitude"]:.6f}', display])
    return (
        '<section class="local-paper-evidence" data-local-evidence="wang-fig10-dcv">'
        "<h4>Wang RST Fig10 · DCV-PI遗漏曲线的无拟合条件核验</h4>"
        "<p>原Fig10两种2DOF证据不变；新增青色点划线DCV-PI。核验精确PDF及冻结聚合、"
        "代码指纹，不重跑源图提取、原生仿真或旧曲线。Fig10为原文分析频响，不是硬件原始采样。</p>"
        f"<p>源PDF <code>{PDF_SHA}</code><br>代码 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>"
        "<p>源R=.171Ω、L=3.521mH、Ts=100µs、电频率200Hz、"
        "500Hz目标带宽。作者精确带宽定义和K未知；源2DOF p1=.5464计算"
        "500Hz约−3.010597dB，支持但不证明半功率解释。"
        "由Eq13/14代数正根分别推导两种增益，不从图线拟合；负根与不稳定条件拒绝。</p>"
        + table(["带宽条件", "g", "K V/A", "|H(500Hz)|"], gains)
        + "<p>Eq22保留电压扰动通道被跟踪约消的电机极点；"
        "噪声通道可约消。独立全分母、因子式及反馈商最大差9.94e−16。"
        "有符号频率−.02对应静止坐标DC，镜像为错误条件。"
        ".75/1.5pt是显示笔迹孔径，非统计置信区间；插图/主图重复同九点，非独立实验。</p>"
        + table(["带宽条件", "视图", "项数", "窄相容", "宽相容"], summary)
        + "<p>两种条件均25/27窄、26/27宽相容。主图f=0仅窄范围一项数值超出，"
        "宽范围包含零；插图−.02窄无矢量支持且计算超轴，宽轴顶截断，非数值比较。"
        "不插值虚线缺口，不把缺项计为成功或数值失败。</p>"
        + table(["带宽", "视图", "f/fs", "计算幅值", "窄显示区间"], key)
        + "<p>−.02主图宽阔笔迹不能证明准确共振峰值或峰位。"
        "错误删除电机极点差3.374253A/V，反转符号差3.325000A/V。"
        "本结果仅支持可读点的条件解析相容，原作者精确K、完整论文数值、"
        "实际闭环、噪声谱及独立硬件尚未验收；历史门槛不变。</p></section>"
    )
