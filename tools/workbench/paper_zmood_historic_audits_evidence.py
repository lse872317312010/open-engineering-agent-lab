"""Private archived Zmood Fig9/11 and conditional Fig16 aggregate; no replay."""

import io
import json
import zipfile
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/tpel.2003.810852"
HISTORICAL_ROW = "a2270908e51f23686bbc15de9fb7ec3debd15cb25cdb06567886378c764c273f"
ROW_SHA = "89a79698db081ec94cfbe4a3ded9dd9e749a2c2a87f4179a132cc2adde2ae736"
MANIFEST_SHA = "7c8c3eaeba85cfda87312376837ce738fdf5cf190f9d09c5b119700b1ec0c324"
PDF_SHA = "b3bd83b4040d0365fec30c6e0639ee3ff6f18f476f517ad80fe70dc6a874221d"
BODE_SHA = "2d477081d34b9fb86b6ec3334478af9ee8dea4280a7cf66cd46ea4e5d968ab65"
RL_SHA = "bb2bbd971c9a3c980d92c11d181708c417fee40dc2a1e9aea3d673eea6929f79"
BODE_ARCHIVE_SHA = "3085a0d3245ac187d672b8e916b99f847859bcadb4bfd85f3aba28f7bdb60e1f"
RL_ARCHIVE_SHA = "e3ae06b35199cfba91cb7036219ab85fd336437e4f4057f3e17b18c0fac817c7"
PINS = {
    "benchmarks/classic_zmood_bode.py": (
        "082fbd5819e14e32c039bab54fdce2bc70d075fcfedc9e7096e0794e8c662030"
    ),
    "benchmarks/classic_zmood_switched_rl.py": (
        "6816b9edb1c508d9f9e0f410107f58e802b2488826f7b9a16dd07783342b3dfc"
    ),
}


def read_archive(path, size, digest, inventory, result_name, result_sha):
    p = Path(path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == size,
        "exact unlinked Zmood archive required",
    )
    raw = p.read_bytes()
    require(_digest(raw) == digest, "Zmood archive digest differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(
            len(z.infolist()) == len(inventory)
            and {a.filename: a.file_size for a in z.infolist()} == inventory,
            "Zmood archive inventory differs",
        )
        value = z.read(result_name)
    require(_digest(value) == result_sha, "Zmood archived aggregate differs")
    return json.loads(value)


def check_aggregates(b, r):
    for result, digest in ((b, BODE_SHA), (r, RL_SHA)):
        raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        require(_digest(raw) == digest, "reviewed Zmood canonical aggregate differs")
    require(
        b["schema"] == "oeal.classic-zmood-bode/1"
        and b["doi"].lower() == DOI
        and r["doi"].lower() == DOI
        and b["source_sha256"] == r["source_sha256"] == PDF_SHA
        and b["hardware_acceptance"] is False
        and b["original_experiment_reproduction"] is False
        and r["hardware_acceptance"] is False
        and r["original_scientific_acceptance"] is False
        and b["fig9_overlap_counts"]
        == {"printed_eq10": 1, "double_numerator": 14, "half_denominator_damping": 2}
        and b["fig11_text_crossover_hz"] == 3000
        and b["table_I_eq13_pwm_critical_kp"] == b["table_I_kp"] == 0.1
        and r["source_condition"]["table_ii"]
        == {"frequency_hz": 50, "l_h": 0.007, "r_ohm": 0.5, "switching_hz": 5000, "vdc_v": 580.0},
        "reviewed Zmood source scope differs",
    )
    cases = r["cases"]
    require(
        len(cases) == 15
        and sum(c["rk4_steps"] for c in cases) == 214290
        and all(c["controller_ticks"] == 1000 for c in cases)
        and len([c for c in cases if c["clipped_ticks"] == 994]) == 2
        and max(c["native_abc_max_a"] for c in cases) < 1e-10,
        "reviewed Zmood switched scope differs",
    )


def load_zmood_historic_audits_projection(
    bode_archive, rl_archive, pdf, catalog_row, manifest_row, historical_row
):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA
        and type(historical_row) is dict
        and document_hash(historical_row) == HISTORICAL_ROW,
        "canonical Zmood historic row differs",
    )
    p = Path(pdf).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == 924843,
        "exact unlinked Zmood source PDF required",
    )
    raw = p.read_bytes()
    require(raw.startswith(b"%PDF-") and _digest(raw) == PDF_SHA, "Zmood PDF identity differs")
    for name, digest in PINS.items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Zmood current code pin differs")
    b = read_archive(
        bode_archive,
        7133,
        BODE_ARCHIVE_SHA,
        {"zmood-bode.patch": 14387, "zmood-bode-aggregate.json": 2624, "ZMOOD-SHA256.txt": 175},
        "zmood-bode-aggregate.json",
        BODE_SHA,
    )
    r = read_archive(
        rl_archive,
        8832,
        RL_ARCHIVE_SHA,
        {"wave27-zmood.patch": 15933, "wave27-zmood-v2.json": 12675},
        "wave27-zmood-v2.json",
        RL_SHA,
    )
    check_aggregates(b, r)
    return b, r


def render_local_zmood_historic_audits(projection):
    b, r = projection
    check_aggregates(b, r)
    parts = [
        '<section class="paper-local-evidence" data-local-evidence="zmood-fig9-11-16-archive">',
        "<h4>Zmood · Fig9/11原图历史审计及Fig16条件三相R-L</h4>",
        "<p>精确授权PDF和两份既存归档摘要重新核验字节身份；"
        "本次未重跑图像提取、模型计算或原生仿真，也未展示原图/原始波形。"
        "Fig9/11仅恢复摘要，原完整逐特征回执未附；旧代码归档与当前加固入口分开固定。</p>",
        f"<p>Fig9/11 摘要 <code>{BODE_SHA}</code><br>Fig16条件结果 <code>{RL_SHA}</code></p>",
        "<p>Fig9 源标Kp=1、Ki=10、50Hz、ωc=9rad/s，±4像素显示敏感度（非统计置信区间）。"
        "6幅值+8相位，共14个特征区间：</p>",
        "<table><thead><tr><th>候选</th><th>峰值 dB</th><th>覆盖显示区间</th></tr></thead><tbody>",
    ]
    for key, label in (
        ("printed_eq10", "印刷Eq10"),
        ("double_numerator", "分子翻倍"),
        ("half_denominator_damping", "分母阻尼减半"),
    ):
        parts.append(
            f"<tr><td>{label}</td><td>{b['fig9_peak_predictions_db'][key]:.6f}</td>"
            f"<td>{b['fig9_overlap_counts'][key]}/14</td></tr>"
        )
    lo, hi = b["fig9_peak_display_db"]
    parts.extend(
        [
            "</tbody></table>",
            f"<p>实际显示峰值 {lo:.6f}–{hi:.6f}dB；"
            "两候选峰值相同但相位/幅值特征覆盖不同，不能单凭峰值确定修改。"
            f"独立振子状态空间最大算术误差 {b['max_state_reference_error']:.3e}。"
            "Fig12独立固定K归一化审计仍保留，不把Fig9分子翻倍推广到其他式子。</p>",
            "<p>Fig11 源横轴rad/s，显示交越1885.811–2028.389rad/s（300.136–322.828Hz），"
            "正文3kHz；低频平台18.196–21.647dB。源Table I R=2Ω、L=5mH、Vdc=200V、Kp=.1、"
            "100kHz仅为建模传感器截止频率，非传感器实测。</p>",
            "<table><thead><tr><th>条件</th><th>交越 rad/s / Hz</th>"
            "<th>平台预测 dB</th><th>交越/平台覆盖</th><th>条件相位裕度 °</th></tr></thead><tbody>",
        ]
    )
    for key, label in (
        ("paper_table_5mH_full_bus", "表I 5mH全母线"),
        ("full_bus_10mH_sensitivity", "10mH全母线敏感度"),
        ("half_bus_5mH_sensitivity", "5mH半母线敏感度"),
    ):
        a = b["fig11_cases"][key]
        low, high = a["plateau_prediction_db"]
        yes = lambda v: "是" if v else "否"  # noqa: E731
        parts.append(
            f"<tr><td>{label}</td><td>{a['crossover_rad_s']:.3f} / "
            f"{a['crossover_hz']:.3f}</td><td>{low:.3f}–{high:.3f}</td>"
            f"<td>{yes(a['overlap_display_crossover'])} / "
            f"{yes(a['overlap_display_plateau'])}</td><td>{a['phase_margin_deg']:.3f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>10mH、半母线均为非源实际参数敏感度，未认定作者错误。"
            "Table I Kp=.1等于Eq13模拟正弦三角PWM临界增益，线性图不证明PWM调度稳定性。</p>",
            "<p>Table II三相R-L（R=.5Ω、L=7mH、580V、50Hz、PWM5kHz），"
            "Fig16约6A峰值为可见图估计，有限PI误差/滞后仅定性；原始载波、更新时序、"
            "传感器、三相控制增益缺失。Fig17是感应电机，未建模。"
            "条件隔离中性点、中心SVPWM、周期起点采样、0/1拍延迟；PR状态每控制拍4×50µs旧状态，"
            "Ki/Kp=100每秒及Kp10/20/58V/A均为假设，非表II识别；PR无抗饱和，PI含回算。"
            "15条件×1000控制拍、214290原生RK4子步；独立abc最大差7.336e−13A，"
            "脉冲平均电压差≤1.14e−13V，PR状态差≤9.27e−14A。"
            "末40ms采样基波拟合与按实际区间加权的波形RMS分别报告。</p>",
            "<table><thead><tr><th>PI/PR</th><th>频率 Hz</th><th>Kp V/A</th>"
            "<th>开关/平均</th><th>延迟拍</th><th>基波误差 A</th><th>滞后 ms</th>"
            "<th>波形RMS A</th><th>残差峰峰 A</th><th>削顶拍</th></tr></thead><tbody>",
        ]
    )
    for a in r["cases"]:
        parts.append(
            f"<tr><td>{a['mode'].upper()}</td><td>{a['frequency_hz']:.0f}</td>"
            f"<td>{a['kp_v_per_a']:.0f}</td><td>{'开关' if a['switched'] else '平均'}</td>"
            f"<td>{a['delay_samples']}</td><td>{a['fundamental_error_a']:.8g}</td>"
            f"<td>{1000 * a['phase_a_fundamental_lag_s']:.6g}</td>"
            f"<td>{a['waveform_rms_error_a']:.6g}</td><td>{a['residual_peak_to_peak_a']:.6g}</td>"
            f"<td>{a['clipped_ticks']}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>58V/A一拍PR基波误差约.01216A却波形RMS6.31478A、"
        "残差峰峰20.4884A及994削顶拍；PI亦994削顶。平均电压隐藏开关残差，"
        "55Hz失谐保留。残差兼含非基波失真，不是纯开关纹波。"
        "不是原始实验数值验收、感应电机闭环或独立硬件验收。</p></section>"
    )
    return "".join(parts)
