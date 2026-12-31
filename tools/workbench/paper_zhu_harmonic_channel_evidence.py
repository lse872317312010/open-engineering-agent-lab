"""Exact private Zhu frozen channel and source metric projection; no replay."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/en19235925"
ROW_SHA = "74f04ad581bc0a411a4a960a579205f6fba52ae7ecb6778e9f588981b373981b"
MANIFEST_SHA = "0b12d2c137f324daa8f77f365a5e3bedda8541c2d018573b438491521f4b25fb"
RESULT_SHA = "ad0231efafb1ff965fade9ff778f9382dfc5d5cd49944c547f4d7fa63fe278a3"
RESULT_BYTES = 11370
CODE_SHA = "00d12dc058dc801291cbe61df0dfa963a9e48d2a35a060684323e00fa1e460e3"
CODE = "benchmarks/zhu_harmonic_channel.py"
PINS = {
    "benchmarks/frontier_zhu_harmonic.py": (
        "8c3793801450275f7d50b5e3e947311101e91907b7adbefca6fed50d85961e6d"
    ),
    "benchmarks/frontier_zhu_harmonic.md": (
        "3aa262c3da4eb2ec4e2ed6e3e39aa1e0342bfad0622578d479d343d6252e6278"
    ),
}
PHYSICAL = {
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}


def _aggregate(r):
    require(
        r["doi"] == DOI and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == PINS and r["physical_dependency_sha256"] == PHYSICAL
        and r["source_status"] == "official_VOR_HTML_reviewed" and r["source_pdf_sha256"] is None
        and r["original_numerical_acceptance"] is False and r["hardware_acceptance"] is False
        and r["source_table3_pp_A"] == [1.1,.5,.2]
        and r["source_table4_sixth_amplitude_A"] == [.21,.168,.075],
        "Zhu reviewed source or scope differs",
    )
    channels=r["channels"]
    native=r["native_single_hold_port_probes"]
    require(
        [(x["rpm"],x["reproject"],x["seq"]) for x in channels]
        == [(rpm,re,seq) for rpm in (50,100,250) for re in (False,True) for seq in (-1,1)]
        and all(0 < x["gain_real_A_per_V"] <= x["gain_abs_A_per_V"]
                and x["spectral_radius"] < 1 and x["scalar_parity_A_per_V"] < 1e-12
                and x["periodic_state_residual"] < 1e-10 for x in channels)
        and [(x["rpm"],x["holds"],x["substeps"]) for x in native]
        == [(rpm,3,12) for rpm in (50,100,250)],
        "Zhu frozen response or native port inventory differs",
    )
    require(
        all(math.isclose(x["coherent"]["literal_X_eigenvalues"][-1],1,rel_tol=1e-12)
            and x["noncoherent"]["literal_X_eigenvalues"][-1] >= 1-1e-12
            for x in r["apertures"]),
        "Zhu covariance witness differs",
    )
    return dict(
        channels=channels,apertures=r["apertures"],ideal=r["ideal_deadtime"],
        parity=max(x["scalar_parity_A_per_V"] for x in channels),
        native_error=max(max(x["initial_current_port_error_A"],x["issued_prior_port_error_A"])
                         for x in native),
    )


def load_zhu_harmonic_channel_projection(path,result_sha,raw,row):
    require(
        type(raw) is dict and document_hash(raw) == MANIFEST_SHA
        and type(row) is dict and document_hash(row) == ROW_SHA,
        "canonical Zhu frontier identities differ",
    )
    require(result_sha == RESULT_SHA, "reviewed Zhu harmonic aggregate required")
    p=Path(path).absolute()
    data=_file(p.parent,p.name).read_bytes()
    require(len(data)==RESULT_BYTES and _digest(data)==RESULT_SHA, "Zhu aggregate differs")
    r=json.loads(data)
    require(
        (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==data,
        "Zhu canonical aggregate differs",
    )
    for name,d in (PINS | PHYSICAL | {CODE:CODE_SHA}).items():
        require(_digest(_file(ROOT,name).read_bytes())==d,"Zhu reviewed code differs")
    return _aggregate(r)


def render_local_zhu_harmonic_channel(p):
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="zhu-harmonic-channel">',
        "<h4>Zhu · 六次谐波冻结通道、采样与协方差诊断</h4>",
        "<p>官方期刊HTML已核对，PDF二进制未取得。源100µs采样/PWM、2µs死区；"
        "50/100/250rpm的六次频率20/40/100Hz。源1/1.5s速度阶跃，"
        "0.5/1s负载0.32/0.64Nm。既有0.4s固定0.64Nm的15组、51396拍"
        "（低速变差、6组保护停止）未读取或重跑。本轮不可当作源实验。</p>",
        f"<p>聚合 <code>{RESULT_SHA}</code><br>运行器 <code>{CODE_SHA}</code></p>",
        "<p>源Table3 250rpm峰峰值1.1/0.5/0.2A，减少81.8%；"
        "Table4 100rpm六次幅值0.21/0.168/0.075A，减少64.3%。"
        "不同指标，轴/范数/FFT窗口未确，不等于本条件向量RMS。</p>",
        "<p>§4.1定义R=E[XXᵀ]后给λmax≈0.6036，另归一化步长。"
        "字面X含常数1，任意非空窗口Rayleigh商≥1；"
        "完整周期X特征值0.5/0.5/1，Y为0.5/0.5，能量归一X为0.25/0.25/0.5。"
        "加权、去均值或其他归一化口径未知，不判定作者错误。"
        "源有效步长上限约0.5仍低于字面整周期标量界1/λ=1，歧义不证明失稳。"
        "4000采样覆盖8/16/40整周期，3999非整周期仍不改变DC下界。</p>",
        "<table><thead><tr><th>rpm</th><th>ESO先前电压</th><th>序</th>"
        "<th>实部 A/V</th><th>模 A/V</th><th>相位°</th><th>谱半径</th></tr></thead><tbody>",
    ]
    for x in p["channels"]:
        epoch="重投影" if x["reproject"] else "发出"
        parts.append(
            f"<tr><td>{x['rpm']}</td><td>{epoch}</td><td>{x['seq']:+d}</td>"
            f"<td>{x['gain_real_A_per_V']:.7f}</td><td>{x['gain_abs_A_per_V']:.7f}</td>"
            f"<td>{x['phase_deg']:.3f}</td><td>{x['spectral_radius']:.7f}</td></tr>"
        )
    v=p["ideal"]
    parts.append(
        "</tbody></table><p>12组冻结复数四状态通道，外加补偿，非在线ADALINE适应。"
        f"独立标量消元差≤{p['parity']:.3e}A/V；9次新的原生单保持/36 RK4步只验证"
        f"初始电流与先前发出电压端口，差≤{p['native_error']:.3e}A。"
        "低速增益较小、实部均正，不是符号反转；只能提示较慢修正，"
        "未证明既有低速变差原因或自适应闭环稳定性。</p>"
        f"<p>理想零压降及无额外开关时差假设Vdt={v['vdt_V']:.3f}V，"
        f"Eq4 δ=0 d/q幅值{v['d_amplitude_V']:.6f}/{v['q_amplitude_V']:.6f}V，"
        "既有合成1/0.2V的幅相均不同；实际器件及近零电流导通未知。"
        "无作者实际VSI、原论文数值复现或独立硬件验收，保持历史四门槛。</p></section>"
    )
    return "".join(parts)
