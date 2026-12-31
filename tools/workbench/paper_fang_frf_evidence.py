"""Private Fang Table2 numerical aggregate; no rerun or original reproduction."""
import json
from pathlib import Path

from benchmarks import fang_table2_frf as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = b.DOI
RESULT_SHA = "52a6448de36cac55b65fd66e9331ccd7eb23741914a1b5b4bf19b32febdb52da"
CODE_SHA = "51876f49c07f65ddcf87f1468d60ff8d6ae56e7f607494d18e5703c7585d5613"
ROW_SHA = "b23339bf84a7780509e6bb256b62398f2abb9fd5f3efeb86578b501d90cde62f"
MANIFEST_SHA = "b58433c6d0ee2279fd1c5647e039c06dc1c19592eba305d70a69f05424417ada"
HISTORICAL_ROW = "c645fe2f0f7c2378c08e5e7ae5f06077b0ee7db96aea8042f365ef985d3d361b"


def validate(r):
    require(r["doi"] == DOI and r["source_sha256"] == b.PDF_SHA
            and r["source_license"] == "CC BY 4.0" and r["runner_sha256"] == CODE_SHA
            and r["core_pins"] == b.PINS
            and r["peak_is_sampled_lower_bound_not_norm_certificate"] is True
            and r["stationary_extrema_numerical_not_certified"] is True
            and all(r[k] is False for k in (
                "source_table_speed_known","source_ratio_orientation_confirmed",
                "source_bus_known","source_original_numerical_reproduced",
                "source_scientific_acceptance","independent_hardware")),
            "Fang exact source and scope differs")
    rows = r["cases"]
    expected = [(g,w,ratio,s) for g in ("P1","P2","P3")
                for w in (0.,500.,1000.) for ratio in (2.,.5) for s in (False,True)]
    require([(x["gain"],x["omega_e_rad_s"],x["controller_to_motor_L"],
              x["actual_R_flux_stress"]) for x in rows] == expected,
            "Fang exact branch inventory differs")
    require(all(x["literal_stable"] is True and x["physical_stable"] is True
                and x["literal_peak_target_rounds"] is False
                and x["literal_radius_target_rounds"] is False
                and x["independent_euler_check"]["complex_gain_error"] < 1e-8
                and abs(x["independent_stationary_peak"]["numerical_stationary_candidate"]
                        -x["literal_sampled_peak"]["sampled_peak"]) < 1e-6 for x in rows),
            "Fang Table2 mismatch and numerical agreement differs")
    cases = [q for x in rows for q in x["native"]]
    require(r["native_cases"] == r["native_completed"] == len(cases) == 102
            and r["native_holds"] == sum(q["holds"] for q in cases) == 26112
            and sum(q["rk4_steps"] for q in cases) == 208896
            and all(q["status"] == "complete" and q["holds"] == 256
                    and q["complex_gain_error"] < 2e-5 for q in cases),
            "Fang native coherent scope differs")
    neg = r["negatives"]
    require(neg["wrong_load_clock"]["status"] == "complete"
            and neg["wrong_load_clock"]["holds"] == 256
            and neg["wrong_load_clock"]["wrong_epoch_held_voltage_delta_V"] > 0
            and neg["low_bus"]["status"] == "voltage_guard"
            and neg["low_bus"]["holds"] == neg["out_of_source_ratio8_unstable"]["holds"] == 0
            and neg["out_of_source_ratio8_unstable"]["status"] == "unstable_linear_guard"
            and neg["out_of_source_ratio8_unstable"]["radius"] > 1,
            "Fang negative guard inventory differs")


def load_fang_frf_projection(result_path,result_sha,pdf_path,historical_row,row,manifest):
    require(type(historical_row) is dict and document_hash(historical_row) == HISTORICAL_ROW
            and type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA,
            "Fang canonical fixed24 identities differ")
    require(result_sha == RESULT_SHA,"reviewed Fang Table2 result required")
    path = Path(result_path).absolute()
    raw = _file(path.parent,path.name).read_bytes()
    require(len(raw) == 120130 and _digest(raw) == RESULT_SHA,"Fang aggregate identity differs")
    r = json.loads(raw)
    require((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode() == raw,
            "Fang aggregate canonical bytes differ")
    validate(r)
    pdf = Path(pdf_path).absolute()
    require(pdf.is_file() and pdf.resolve() == pdf and pdf.stat().st_size == 7655586,
            "exact unlinked Fang source required")
    require(_digest(pdf.read_bytes()) == b.PDF_SHA,"Fang source identity differs")
    for name,digest in (b.PINS | {"benchmarks/fang_table2_frf.py":CODE_SHA}).items():
        require(_digest(_file(b.ROOT,name).read_bytes()) == digest,"Fang reviewed code differs")
    return r


def render_local_fang_frf(r):
    validate(r)
    p = [
        '<section class="local-paper-evidence" data-local-evidence="fang-table2-frf">',
        "<h4>Fang · Table 2 复数 FRF 与极点数值对照</h4>",
        "<p>正式版CC BY 4.0。源Table2 P1/P2/P3 H∞: 2.2257/2.1986/3.518；"
        "最大极点模 .9235/.9913/.9712；源述2倍L/10倍R/2倍磁链。"
        "Eq14不含R/磁链；控制器/电机L比2与倒数.5并列，"
        "0/500/1000电气rad/s是预设假设（500为历史工程值），不拟合源表。"
        "源10kHz为PWM；100µs控制同步周期为条件假设。源表真实速度、比值方向、母线、采样及发出时刻未知。</p>",
        f"<p>PDF <code>{b.PDF_SHA}</code><br>聚合 <code>{RESULT_SHA}</code><br>"
        f"运行器 <code>{CODE_SHA}</code></p>",
        "<p>Eq11–13独立欧拉状态空间与原印刷Eq14复数传递核查；"
        "按完整正负频域网格细化和独立数值驻点核查，仅数值极值，非严格H∞证明；数值多项式根精度依运行环境。"
        "正频域峰值单列；复d+jq旋转激励非仅q轴标量正弦。</p>"
        "<p>18个不同印刷模型条件，源峰值和极点模各0/18达到印刷精度。"
        "不是作者错误结论。物理原生另为先前发出静止坐标电压保持，"
        "含R/磁链；R×10/ψ×2是物理参数压力假设，不等于源误差注入方式。</p>",
        "<p>36物理条件，102个相干频点运行全部完成，26,112保持/208,896 RK4步；"
        "初始化为解析平衡加旋转频点稳态0.01A，"
        "非启动、收敛时间或作者实测。100V是假设母线；源速度为固定电速度，"
        "不包含机械/开关动态。最近相干频点和固定625Hz均保留。</p>",
        "<table><thead><tr><th>增益</th><th>电气rad/s</th><th>Lc/Lm</th>"
        "<th>物理R/ψ</th><th>印刷式全/正频峰</th><th>印刷/物理极点模</th>"
        "<th>物理数值峰</th><th>原生频率Hz:增益</th></tr></thead><tbody>",
    ]
    for x in r["cases"]:
        frequency = "; ".join(f"{q['tone_Hz']:.3f}:{q['gain']:.6f}" for q in x["native"])
        p.append(
            f"<tr><td>{x['gain']}</td><td>{x['omega_e_rad_s']:g}</td>"
            f"<td>{x['controller_to_motor_L']:g}</td>"
            f"<td>{'10/2' if x['actual_R_flux_stress'] else '1/1'}</td>"
            f"<td>{x['literal_sampled_peak']['sampled_peak']:.6f}/"
            f"{x['positive_frequency_peak']['sampled_peak']:.6f}</td>"
            f"<td>{x['literal_radius']:.6f}/{x['physical_radius']:.6f}</td>"
            f"<td>{x['physical_sampled_peak']['sampled_peak']:.6f}</td>"
            f"<td>{frequency}</td></tr>")
    p += [
        "</tbody></table><p>独立欧拉复数误差≤5.184e−13；"
        "驻点候选与细化网格≤9.69e−14；原生电流误差≤7.982e−10 A，"
        "复增益误差≤3.288e−8。错用装载角：P1 625Hz .500942→.495666，"
        "另256个实际保持；与发出角相比电压差.159749V。"
        "0.5V母线与源外比值8/极点模1.13865均在首保持前拒绝。"
        "没有源波形、实际源时序或作者硬件复现；独立硬件及科学验收未知。"
        "本次不重跑模型、不展示原始轨迹，不改变原24篇历史门槛。</p></section>",
    ]
    return "".join(p)
