"""Kim/Han Fig21 exact-source finite-angle aggregate; no carrier replay or raw traces."""

import itertools
import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/electronics15163510"
ROW_SHA = "5d7bf9f8c67012679ce66d7d8901489f1d67a28f2062895a7afc7a8c358fe85b"
MANIFEST_SHA = "26385a190a03686062a1938e924c506e3a2ecc20b422dec7283fc76b3fd9eaff"
RESULT_SHA = "a320ed161357e4b8b5a393421a0953bdf23408d2f4b885e8ee8ab8dc74bc457c"
CODE_SHA = "ea09dc62e5500019376a1319fc13bab5a971b5bd8ced0659270e348368d97093"
PDF_SHA = "345fd38cb15071fea865b29f75afbd8cddc6a41247f23628bcaf595796604d3b"
ENTRY = "benchmarks/kim_fig21_angle.py"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    "benchmarks/kim_carrier_sequence.py": (
        "4fc613e551e749ad5e2f6c22a9f098c803ef73e8e73e15dba5298592b6f2618a"
    ),
    "benchmarks/kim_single_shunt_hfi.py": (
        "15c347e05127409b09df4dd42d950e895b26b13299d574f30ef0ef9cc3a3db0d"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "benchmarks/jakobeit_stratified.py": (
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
OFFSETS = (-90, -50, -45, -30, -10, 0, 10, 30, 45, 50, 90)
ESTIMATORS = (
    "endpoint",
    "midpoint",
    "late",
    "rec_mid",
    "rec_late",
    "rec_mid_stale_increment",
    "rec_mid_wrong_sign",
    "rec_mid_2Ts",
)
GROUPS = (
    (OFFSETS, True, "torque"),
    ((-50, 0, 50), False, "torque"),
    ((-50, 50), True, "current"),
)


def _finite(v):
    return type(v) in (int, float) and math.isfinite(v)


def _close(a, b):
    return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)


def _aggregate(r):
    require(
        r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["runner_sha256"] == CODE_SHA
        and r["core_pins"] == PINS
        and r["runtime"] == {"numpy": "2.3.5", "python": "3.12.16"}
        and r["source_fig21_page"] == 18
        and r["source_angle_injection_deg"] == [-50, 50]
        and r["source_approx_estimate_rad"] == [0.8, -0.8]
        and r["source_rpm"] == 90
        and r["source_HF_amplitude_V"] == 50
        and r["source_switching_hz"] == 5000
        and r["source_injection_hz"] == 2500
        and r["source_rated_load_Nm"] == 2.3
        and r["conditional_source_rated_current_rms_A"] == 2.97
        and r["finite_angle_theoretical_limit_rad"] == 0.5
        and all(
            r[k] is True
            for k in ("source_MVI_timing_demod_PLL_unknown", "source_waveform_unavailable")
        )
        and all(r[k] is False for k in ("source_scientific_acceptance", "independent_hardware")),
        "Kim Fig21 source identity or scope differs",
    )
    expected = [
        (d, p, c, a, offset, policy)
        for angles, offset, policy in GROUPS
        for d, p, c, a in itertools.product(
            angles, range(0, 360, 60), ("below", "above_inverted_threshold"), (1.0, 3.0)
        )
    ]
    rows = r["rows"]
    require(
        len(rows) == len(expected) == 384
        and sum(v["periods"] for v in rows) == 6528
        and sum(v["native_subholds"] for v in rows) == 59976
        and sum(v["above_rated_vector_periods"] for v in rows) == 408,
        "Kim Fig21 inventory differs",
    )
    groups = {}
    for row, key in zip(rows, expected, strict=True):
        observed = (
            row["degrees"],
            row["initial_actual_phase_deg"],
            row["polarity"],
            row["adc_us"],
            row["measurement_offset"],
            row["iq_policy"],
        )
        require(
            observed == key
            and row["periods"] == 17
            and row["rejected"] is None
            and 0 <= row["above_rated_vector_periods"] <= 17
            and 0 <= row["max_independent_local_A"] < 1e-10
            and 0 <= row["max_volt_second_error_Vs"] < 1e-12
            and _close(
                row["ideal_finite_angle_rad"], -math.sin(2 * math.radians(row["degrees"])) / 2
            )
            and set(row["estimates"]) == set(ESTIMATORS),
            "Kim Fig21 condition evidence differs",
        )
        e = row["estimates"]
        for name, v in e.items():
            lo, hi = v["pair_range_rad"]
            slo, shi = v["signed_range_rad"]
            require(
                v["pairs"] == (7 if name == "rec_mid_stale_increment" else 8)
                and all(
                    _finite(a) for a in (lo, hi, slo, shi, v["pair_mean_rad"], v["signed_mean_rad"])
                )
                and lo <= v["pair_mean_rad"] <= hi
                and slo <= v["signed_mean_rad"] <= shi,
                "Kim Fig21 opposite-sign pair data differs",
            )
        m = e["rec_mid"]["pair_mean_rad"]
        require(
            _close(e["rec_mid_wrong_sign"]["pair_mean_rad"], -m)
            and _close(e["rec_mid_2Ts"]["pair_mean_rad"], m / 2),
            "Kim Fig21 sign or 2Ts negative differs",
        )
        groups.setdefault((row["iq_policy"], row["measurement_offset"], row["degrees"]), []).append(
            row
        )
    summary = []
    for (policy, offset, d), group in groups.items():
        require(len(group) == 24, "Kim Fig21 stratum count differs")

        def bounds(name, group=group):
            v = [r["estimates"][name]["pair_mean_rad"] for r in group]
            return min(v), max(v)

        summary.append(
            dict(
                policy=policy,
                offset=offset,
                degrees=d,
                theoretical=group[0]["ideal_finite_angle_rad"],
                estimates={k: bounds(k) for k in ESTIMATORS},
                above=sum(v["above_rated_vector_periods"] for v in group),
            )
        )
    return dict(
        groups=summary,
        native_error=max(v["max_independent_local_A"] for v in rows),
        volt_error=max(v["max_volt_second_error_Vs"] for v in rows),
    )


def load_kim_fig21_projection(result_path, result_sha, pdf_path, catalog_row, manifest_row):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Kim Fig21 catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Kim Fig21 result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 1483080 and _digest(raw) == RESULT_SHA, "Kim Fig21 result bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Kim Fig21 aggregate",
    )
    p = _aggregate(r)
    path = Path(pdf_path).absolute()
    require(
        path.is_file() and path.resolve() == path and path.stat().st_size == 9045336,
        "Kim Fig21 VOR PDF missing, linked or wrong size",
    )
    pdf = path.read_bytes()
    require(pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA, "Kim Fig21 VOR identity differs")
    for name, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Kim Fig21 runtime pin differs")
    return p


def _bounds(v):
    return f"[{v[0]:.6f}, {v[1]:.6f}]"


def render_local_kim_fig21(p):
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="kim-fig21-angle">',
        "<h4>Kim/Han Fig.21 · 固定估计角偏差的有限角度 Eq.5 条件原生对照</h4>",
        "<p>精确出版VOR第18页；原文90rpm额定负载、50V高频PVI，"
        "5kHz PWM、2.5kHz注入；+50°/−50° 分别约 −0.8/+0.8rad。"
        "这些为论文近似标量，非恢复波形或统计区间。"
        "Eq.5 采用 Ld·Lq·Δiq_est/[Ts·(Lq−Ld)·signed Vh]，Ts为PWM周期。"
        "理想静态磁阻有限角度比值 −sin(2δ)/2，δ=估计−实际电角，"
        "±50° 对应 ∓0.492404rad，±90° 为零（磁阻歧义），不是任意动态估计量的通用上界。"
        "不裁定作者错误，不反推非线性映射或PLL增益。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>审核运行器 <code>{CODE_SHA}</code><br>"
        f"派生汇总 <code>{RESULT_SHA}</code></p>",
        "<p>384/384组条件完成：264组主转矩等效、72组关闭偏移、48组额定电流替换，"
        "每个角度/策略组24条件：6个实际初始电角相位、2比较器极性、2个1/3µs ADC分割。"
        "每例17载波周期，"
        "总6,528周期、59,976原生分段保持（每段4细分）；实际dq初值及基波不随估计角旋转，"
        "仅注入/解调坐标旋转。主负载2.3 N·m以磁链换算初始iq约2.0947A；替代√2×2.97 A并非相同负载。"
        "既有条件MVI几何、理想开关和无真实死区压降；"
        "没有作者采样时序、PLL、真实负载、实测电流或原始波形。展示仅冻结均值范围，不重跑。</p>",
        "<h5>主条件 · 24组每角度，重建中点及负对照的成对均值范围 (rad)</h5>",
        "<table><thead><tr><th>偏角 (deg)</th><th>理想静态</th><th>真端点</th>"
        "<th>真中点</th><th>真第二ADC</th><th>重建中点</th><th>重建晚端</th>"
        "<th>旧增量</th><th>反符号</th><th>2Ts</th></tr></thead><tbody>",
    ]
    for g in p["groups"]:
        if not (g["policy"] == "torque" and g["offset"]):
            continue
        parts.append(
            f"<tr><td>{g['degrees']}</td><td>{g['theoretical']:.6f}</td>"
            + "".join(f"<td>{_bounds(g['estimates'][k])}</td>" for k in ESTIMATORS)
            + "</tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>主条件±50°的重建中点约 ∓0.495rad 而非源 ∓0.8；"
        "2Ts使估计减半，反符号/旧增量造成方向逆转；旧增量仅7完整对，其他8对。"
        "±90°接近零并不表示角度正确；±45°条件动态稍超理想0.5。"
        "范围是跨24个离散条件的成对均值范围，不是误差条或置信区间。</p>",
        "<h5>偏移/电流假设敏感性与条件电流阈值</h5>",
        "<table><thead><tr><th>条件</th><th>偏角</th><th>重建中点均值范围 (rad)</th>"
        "<th>超过示意额定向量阈值的周期</th></tr></thead><tbody>",
    ]
    for g in p["groups"]:
        if g["degrees"] not in (-50, 0, 50):
            continue
        label = (
            "额定电流替换"
            if g["policy"] == "current"
            else "转矩等效·偏移开"
            if g["offset"]
            else "转矩等效·偏移关"
        )
        parts.append(
            f"<tr><td>{label}</td><td>{g['degrees']}</td>"
            f"<td>{_bounds(g['estimates']['rec_mid'])}</td><td>{g['above']}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>全案例408个周期超过示意额定dq向量幅值√2×2.97A，"
        "不是实测RMS过载；无双倍护栏或采样拒绝。"
        f"原生独立局部最大差 {p['native_error']:.3e} A，伏秒差 {p['volt_error']:.3e} V·s。"
        "未恢复作者源轨迹、未拟合、未评价PLL/实际硬件或论文完整科学验收。</p></section>",
    ]
    return "".join(parts)
