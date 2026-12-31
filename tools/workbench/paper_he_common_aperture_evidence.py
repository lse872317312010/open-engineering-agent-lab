"""Read-only private He common sample epoch diagnostic, no source or native replay."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_he_table4_excitation_evidence import table
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/s26031072"
ROOT = Path(__file__).resolve().parents[2]
ROW_SHA = "b1af3136b7279803100cc682c1e35368675b5c9d580ac1617c4409263f0cb971"
MANIFEST_SHA = "156a4100ccb6b8e9dc0e6032c16467e48cdd4fb6dbfd3c59d599dd681c9e25ec"
HISTORICAL_SHA = "e7b47a701b69641b90a686da15c1bf4221c5c9bab181f9858c24af84c79c505a"
RESULT_SHA = "b8481f711eb40621ff1fac9a50d86f680dcf98a8c2cfdbb2facf0765346365b2"
CODE_SHA = "1535512d14b08b4e80e69f5dbc962cd99470f2f9fcee765dcf1a6a539a1e0837"
PDF_SHA = "f0116f04b08066bb0f9ff0f844ec847cb3f33cb7b68a8c79c46ee2d2f843591e"


def load_he_common_aperture_projection(result_path, result_sha, historical, row, manifest):
    require(
        type(historical) is dict
        and document_hash(historical) == HISTORICAL_SHA
        and type(row) is dict
        and document_hash(row) == ROW_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA,
        "He reviewed historical/catalog/manifest differs",
    )
    require(result_sha == RESULT_SHA, "He reviewed aperture aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 38245 and _digest(raw) == RESULT_SHA, "He aperture aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "He canonical aperture aggregate differs",
    )
    require(
        r["doi"] == DOI
        and r["runner_sha256"] == CODE_SHA
        and r["previous_exact_pdf_sha256"] == PDF_SHA
        and all(
            r[k] is False
            for k in (
                "source_pdf_reverified",
                "original_4800_holds_replayed",
                "original_numerical_acceptance",
                "independent_hardware",
            )
        )
        and r["new_native_segments"] == 600
        and r["aperture_delay_over_half_period"] == 0.125
        and r["aperture_delay_s"] == 0.000015625
        and r["conditional_10hz_carryover"] is True,
        "He aperture source/conditional scope differs",
    )
    require(
        _digest(_file(ROOT, "benchmarks/he_common_aperture.py").read_bytes()) == CODE_SHA,
        "He reviewed aperture runner differs",
    )
    # Dependency identities are fixed by the exact reviewed aggregate digest.
    for name, pin in r["dependency_sha256"].items():
        require(_digest(_file(ROOT, name).read_bytes()) == pin, "He reviewed aperture core differs")
    require(
        [(v["rpm"], v["injection_a"]) for v in r["rows"]]
        == [(rpm, a) for rpm in (500, 1500, 3000) for a in (0.0, 0.5)]
        and all(
            v["segments"] == 100
            and v["max_native_exact_error_a"] < 1e-9
            and v["max_analytic_fd_column_error_a"] < 2e-8
            and v["groups"]["dual"]["shared_offset_unknown"]["rank"] == 4
            for v in r["rows"]
        ),
        "He reviewed aperture condition inventory differs",
    )
    return r


def render_local_he_common_aperture(r):
    ranks = []
    biases = []
    for v in r["rows"]:
        f, d = v["groups"]["full"], v["groups"]["dual"]

        def rank_cond(x):
            cond = x["relative_condition"]
            return f"{x['rank']} / " + ("秩亏" if cond is None else f"{cond:.2f}")

        ranks.append(
            [
                v["rpm"],
                v["injection_a"],
                rank_cond(f["known_time"]),
                rank_cond(f["shared_offset_unknown"]),
                rank_cond(d["known_time"]),
                rank_cond(d["shared_offset_unknown"]),
                f"{d['wrong_zero_offset']['rms_a']:.6f}",
            ]
        )
        q = d["nonlinear_check_at_wrong_time_and_tangent_shift"]
        biases.append(
            [
                v["rpm"],
                v["injection_a"],
                *(f"{x:.6g}" for x in d["tangent_minimum_norm_log_parameter_shift"]),
                "拒绝外推" if q is None else f"{q['rms_a']:.6f}",
            ]
        )
    return (
        '<section class="local-paper-evidence" data-local-evidence="he-common-aperture">'
        "<h4>He · 共同时偏作为未知量：双采样局部条件诊断</h4>"
        "<p>源为已索引正式版§2.2、Fig2和先前Table4证据；"
        "本轮原版PDF字节未重新核验，保留以前的严格源门槛与公式差异。"
        "论文假定控制延迟已补偿，实际ADC时偏、PWM边沿、逆变器及FFRLS参数未知。"
        "本面板只核冻结聚合和代码，不重跑仿真。</p>"
        "<p>条件名义Table1 R=.64Ω、L=5.5mH、ψ=.142Wb，4极对、4kHz；"
        "Table4 3Nm、0/.5A注入，10Hz仍从不同工况§4.1沿用。"
        "四个重置短段各8周期，共6工况、600个新原生电压分段含24个初始时偏段，"
        "不是原4800保持或连续实验轨迹。预排定名义ZOH逆解oracle，不是实际控制器或测量电压。</p>"
        "<p>共同正时偏δ/H=.125，即15.625µs，H=125µs。实际同步dq样本在"
        "t+δ、t+H+δ、t+T+δ。第一半段旧电压；第二半段H−δ旧电压、"
        "到真实PWM边沿才切换为δ新电压，不能把未来样本当已施加新电压。"
        "绝对PWM时钟、转子相位轨迹已知，不另用编码器时标残差；"
        "独立时标、负时偏、各通道不同孔径或抖动不在范围内。</p>"
        "<p>相对参数logR/logL/logψ和δ/H局部Jacobian，"
        "时间列H(f_end−Φf_start)按固定中间边沿，解析/差分最大差1.252e−8A，"
        "OEAL原生/精确ZOH最大差4.337e−10A。秩相对阈值1e−8并检查1e−6；"
        "列缩放、行数、已知时钟及共享采样噪声影响条件数，"
        "未做白化或一般结构/实际可辨识性及收敛证明。</p>"
        + table(
            [
                "rpm",
                "注入A",
                "整/已知秩 κ",
                "整/时偏未知秩 κ",
                "双/已知秩 κ",
                "双/时偏未知秩 κ",
                "双/忽略时偏 RMS A",
            ],
            ranks,
        )
        + "<p>整周期零注入时偏未知联合秩2包含时偏列，不代表两个物理参数可辨识。"
        "双采样零注入虽呈数值秩4，条件数极差；0.5A注入改善本条件，"
        "不能据此认定真实参数能够唯一辨识。下表是错误固定δ=0时的局部切空间"
        "最小范数对数偏移，不是拟合参数。仅已知时间满秩且|log偏移|≤.2的工程条件"
        "允许有限非线性检查；其余保留大偏移及拒绝结果，不截断、不修正。</p>"
        + table(["rpm", "注入A", "ΔlogR", "ΔlogL", "Δlogψ", "条件非线性检查 RMS A"], biases)
        + "<p>未复现作者真实ADC时序、完整辨识算法、原论文数值或独立硬件，"
        "历史四门槛不变。</p></section>"
    )
