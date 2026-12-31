"""Private fixed24 Wróbel independent observer perturbation evidence, no replay."""
import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/en18236113"
ROW_SHA = "85864e67cf910b29e4ae9cb6ab238634536b095a5415c29a3a028c3894e83176"
MANIFEST_SHA = "580da4b9074c2033c97dde9980543790c8565be16610ac8daa9d6f9fbefc0b6f"
HISTORICAL_SHA = "96dca425e3f13f538086b8ef7f76bb10ee8af46cb8ec9e6ffcdff798f2079472"
PDF_SHA = "8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997"
RESULT_SHA = "62cb2e8654aae4dfe9c95fd8d3026706bf6f91611d2d0551b564b5681a25abab"
CODE_SHA = "241ec3dd6d3e021f9eb3fa33749ea16ae17ba5e6fb8378531b29c05c70878170"
CODE = "benchmarks/wrobel_observer_noise_transfer.py"
PINS = {
    "experiments/track_f/wrobel/input.json": (
        "635f9aa20323605fe36a5c14deed90996550cc31f3902fafbc97507c13e7abcb"
    ),
    "experiments/track_f/wrobel/source.md": (
        "938eab651bfded60a23be27e12ff1544ce01c18f62b4d174ccb54d63bf600b91"
    ),
    "experiments/track_f/wrobel/model.py": (
        "2807805343bb001cf5c7d964d0fd7af2a63431fa4177371ab52461a8dea7bd14"
    ),
    "experiments/track_f/wrobel/reference.py": (
        "d22701aed56a5597f2bfe9879048df529a7bfe48e41c87e8a2b4693516a1876a"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}


def _aggregate(r):
    require(r["doi"] == DOI and r["schema"] == "oeal.wrobel-observer-noise/1"
            and r["source_pdf_sha256"] == PDF_SHA and r["code_sha256"] == CODE_SHA
            and r["dependency_sha256"] == PINS and r["period_s"] == .0005
            and r["noise_peak_pu"] == .001 and r["fixed_blend_weights"] == [.2,.5,.3]
            and r["conditional_stand_for_p120"] is True
            and r["native_plant_intervals"] == 448 and r["generated_observer_updates"] == 4032
            and r["ports"] == ["w1","w2","ms","ml"], "Wróbel source and scoped receipt differs")
    rows = r["cases"]
    require([(x["p_per_s"],x["frequency_hz"]) for x in rows]
            == [(p,f) for p in (75,120) for f in (10,100,500)],
            "Wróbel conditional case inventory differs")
    for row in rows:
        require(row["source_a"] == .7 and row["native_plant_intervals"] == 2000/row["frequency_hz"]
                and row["generated_observer_updates"] == 9*row["native_plant_intervals"]
                and 0 <= row["independent_resolvent_max_error_per_unit"] < 1e-10
                and 0 <= row["common_noise_difference_max_error_pu"] < 1e-12
                and 0 <= row["static_weighted_noise_max_error_pu"] < 1e-12
                and 0 <= row["independent_plant_max_error_pu"] < 1e-8
                and row["delayed_if_mistaken_current_epoch_complex_error"] > .3,
                "Wróbel reference or epoch differs")
        for key, mag in (("response_current_noise_per_unit", "magnitude_per_unit"),
                         ("response_delayed_noise_per_unit", "delayed_magnitude_per_unit")):
            v = row[key]
            require(len(v["real"]) == len(v["imag"]) == len(row[mag]) == 4
                    and all(math.isclose(math.hypot(a,b),c,abs_tol=1e-12)
                            for a,b,c in zip(v["real"],v["imag"],row[mag],strict=True)),
                    "Wróbel complex magnitude differs")
        require(all(math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10) for a,b in zip(
            row["magnitude_per_unit"],row["delayed_magnitude_per_unit"],strict=True)),
            "Wróbel delay-only magnitude differs")
    return r


def load_wrobel_observer_noise_projection(path, result_sha, pdf, raw, row, historical):
    require(all(type(v) is dict and document_hash(v) == h for v,h in (
        (raw, MANIFEST_SHA), (row, ROW_SHA), (historical, HISTORICAL_SHA))),
        "canonical Wróbel fixed24 identities differ")
    require(result_sha == RESULT_SHA, "reviewed Wróbel perturbation aggregate required")
    p=Path(path).absolute()
    data=_file(p.parent,p.name).read_bytes()
    require(len(data)==12388 and _digest(data)==RESULT_SHA,"Wróbel aggregate differs")
    r=json.loads(data)
    require((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==data,
            "Wróbel canonical aggregate differs")
    p=Path(pdf).absolute()
    require(p.is_file() and p.resolve()==p and p.stat().st_size==4145391,
            "Wróbel exact unlinked publisher source required")
    with p.open("rb") as f:
        b=f.read(4145392)
    require(len(b)==4145391 and b.startswith(b"%PDF-") and _digest(b)==PDF_SHA,
            "Wróbel source bytes differ")
    for name,sha in (PINS | {CODE:CODE_SHA}).items():
        require(_digest(_file(ROOT,name).read_bytes())==sha,"Wróbel reviewed code differs")
    return _aggregate(r)


def render_local_wrobel_observer_noise(r):
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="wrobel-observer-noise">',
        "<h4>Wróbel · 一级观测器共模测量扰动复增益</h4>",
        "<p>精确CC BY出版PDF。Eq11–18，a=.7，p75为台架相关条件，p120为Fig4仿真；"
        "500µs是源仿真Euler时长，台架T1/T2/Tc=.203/.203/.0026s，"
        "用于p120仅条件假设，原Fig4常数及真机采样未知。"
        "合成电机速度读数扰动峰值.001 p.u.，10/100/500Hz预定整周期，"
        "不是源实际噪声或ADC频谱；仅噪声差周期稳态初始化，保留源观测器初值。</p>",
        f"<p>源 <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>",
        "<p>共享理想机械模型从零初态、.05pu保持电矩、零负载；"
        "448原生RK4区间，4032编译一级观测器更新。"
        "同拍旧量、同发出电矩，独立Ackermann与H(z)=(zI−F)⁻¹hK核对；"
        "本次不重跑旧Fig7 MPC或Fig4/5。固定共权重 [.2,.5,.3] 的共同强迫分量不被抵消；"
        "作者自适应融合权重可能受噪声改变，未验证。</p>",
        "<table><thead><tr><th>p / Hz</th><th>电机速度</th><th>负载速度</th>"
        "<th>轴转矩</th><th>负载转矩</th><th>一拍噪声滞后相位°</th>"
        "<th>误当同拍复差</th></tr></thead><tbody>",
    ]
    for x in r["cases"]:
        vals="".join(f"<td>{v:.6f}</td>" for v in x["magnitude_per_unit"])
        parts.append(f"<tr><td>{x['p_per_s']}/{x['frequency_hz']}</td>{vals}"
                     f"<td>−{x['phase_if_mistaken_current_epoch_difference_deg']:g}</td>"
                     f"<td>{x['delayed_if_mistaken_current_epoch_complex_error']:.6f}</td></tr>")
    err=max(x["independent_resolvent_max_error_per_unit"] for x in r["cases"])
    native=max(x["independent_plant_max_error_pu"] for x in r["cases"])
    common=max(x["common_noise_difference_max_error_pu"] for x in r["cases"])
    parts.append(
        "</tbody></table><p>各增益为估计输出p.u./输入电机速度p.u.，并非实际噪声幅值。"
        "100Hz负载转矩估计p120增益高于p75六倍以上；但10Hz轴转矩反而较低，"
        "不能推出所有频率、分量均按同一趋势。"
        "仅延迟加入的噪声（不延迟物理速度），模相同但相位不同。"
        f"独立复参考最大差{err:.3e}pu/pu；共享原生机械参考差{native:.3e}pu，"
        f"共同噪声差{common:.3e}pu。"
        "不推断实际噪声、Q/R、完整MPC、作者测量或硬件，既有历史四门槛不变。</p></section>"
    )
    return "".join(parts)
