"""Private numerical-only projection of Wang sampled IASMO angle feedback evidence."""

import json
from pathlib import Path

from benchmarks import wang_iasmo_sampled as b
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = b.DOI
ENTRY = "benchmarks/frontier_wang_fps.py"
ENTRY_SHA = "c007c842753bcb03d02e040823d1fa4a8d5eca56dcb0c044ab30578e90a1eaa8"
NATIVE_ENTRY = "benchmarks/wang_iasmo_sampled.py"
CODE_SHA = "cdde99d5d4fc77bd74f0f3e7264d34a443a2cb43315d8ecf3e602e113c8d8869"
RESULT_SHA = "fd7670839db6240f9e5dbd087bbe9844a98be1de768493ea273315ddcdfdf717"
ROOT = Path(b.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d = {}
        for k, v in items:
            require(k not in d, "duplicate Wang IASMO aggregate key")
            d[k] = v
        return d

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Wang IASMO aggregate",
    )
    return r


def load_wang_iasmo_sampled_projection(result_path, result_sha, pdf_path, catalog_row):
    require(result_sha == RESULT_SHA, "reviewed Wang IASMO result identity required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("source_status") == "exact_source_pdf_required"
        and catalog_row.get("intake_cohort") == "frontier_dec30",
        "Wang IASMO catalog identity differs",
    )
    e = catalog_row.get("entrypoint")
    require(
        type(e) is dict
        and e.get("module") == "benchmarks.frontier_wang_fps"
        and e.get("path") == ENTRY
        and e.get("sha256") == ENTRY_SHA,
        "Wang IASMO canonical entrypoint differs",
    )
    require(
        _digest(_file(ROOT, NATIVE_ENTRY).read_bytes()) == CODE_SHA and b.CORE[ENTRY] == ENTRY_SHA,
        "Wang IASMO code identity differs",
    )
    for k, h in b.CORE.items():
        require(_digest(_file(ROOT, k).read_bytes()) == h, "Wang IASMO core identity differs")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Wang IASMO aggregate identity differs")
    p = Path(pdf_path).absolute()
    pdf = _file(p.parent, p.name).read_bytes()
    require(
        len(pdf) == b.PDF_BYTES and pdf.startswith(b"%PDF-") and _digest(pdf) == b.PDF_SHA,
        "wrong exact Wang IASMO PDF identity",
    )
    r = _json(raw)
    require(
        r["doi"] == DOI
        and r["source_pdf_sha256"] == b.PDF_SHA
        and r["source_pdf_bytes"] == b.PDF_BYTES
        and r["code_sha256"] == CODE_SHA
        and r["core_sha256"] == b.CORE
        and r["scientific_acceptance"] is False
        and r["independent_hardware"] is False,
        "Wang IASMO source/scope differs",
    )
    require(
        r["source_parameters"] == dict(R=b.R, L=b.L, flux_Wb=b.PSI, period_s=b.TS),
        "Wang IASMO source parameter scope differs",
    )
    a = r["assumptions"]
    require(
        a
        == dict(
            bus_V=b.BUS,
            conditional_pi_bandwidth_rad_s=b.BW,
            conditional_gains={k: list(v) for k, v in b.GAINS.items()},
            chi_per_s=b.CHI,
            lambda_=b.LAM,
            eta_per_A=b.ETA,
            tanh_per_A=b.A,
            warmup_ticks=b.WARM,
            fixed_known_speed=True,
            source_observer_gains_unknown=True,
            source_pole_pairs_unknown=True,
            source_bus_unknown=True,
            source_filter_unknown=True,
            source_raw_unknown=True,
            known_angle_warmup_not_source_startup=True,
            observer_explicit_euler_conditional=True,
        ),
        "Wang IASMO conditional assumption scope differs",
    )
    t = r["source_table1"]
    require(
        t["execution_us"] == [6.12, 101.61, 61.26]
        and t["position_std"] == [0.0975, 0.017, 0.0136]
        and t["speed_std"] == [5.4053, 3.0875, 3.0251],
        "Wang IASMO source Table1 differs",
    )
    rows = r["cases"]
    require(
        [
            (
                q["rpm"],
                q["pole_pairs"],
                q["branch"],
                q["gain_label"],
                q["emf_lpf_Hz"],
                q["stale_voltage"],
                q["observer_model_mismatch"],
            )
            for q in rows
        ]
        == list(b.CASES)
        and len(rows) == 18,
        "Wang IASMO case inventory differs",
    )
    completed = [q for q in rows if q["completed"]]
    require(
        [
            sum(q[k] for q in completed)
            for k in ("completed", "actual_rk4_substeps", "feedback_ticks", "pi_clips")
        ]
        == [7912, 126592, 6500, 210]
        and sum(q["completed"] == 600 for q in rows) == 13
        and all(
            q["max_native_exact_A"] < 4e-9
            and q["max_compiled_observer_current_A"] < 1e-10
            and q["max_compiled_observer_adapt_V"] < 1e-10
            and q["max_compiled_observer_integral_As"] == 0.0
            and q["max_compiled_emf_V"] == 0.0
            and q["max_compiled_search_cost_V"] == 0.0
            for q in completed
        ),
        "Wang IASMO native witness differs",
    )
    require(
        all(
            q["linearization"]["continuous_max_real_per_s"] < 0.0
            and q["linearization"]["independent_root_difference_per_s"] < 1e-8
            for q in rows
        )
        and [rows[i]["completed"] for i in (9, 10, 13, 14, 17)] == [86, 26, 0, 0, 0]
        and all(
            rows[i]["linearization"]["admitted"] and rows[i]["feedback_ticks"] == 0 for i in (9, 10)
        )
        and all(not rows[i]["linearization"]["admitted"] for i in (13, 14))
        and rows[17]["rejected"] == "no rotating PM EMF, angle unobservable"
        and rows[11]["angle_rms_rad"] > 1.0
        and rows[15]["angle_rms_rad"] > 3.0
        and rows[12]["filtered_emf_error_rms_V"] < rows[4]["filtered_emf_error_rms_V"]
        and rows[12]["angle_rms_rad"] > rows[4]["angle_rms_rad"],
        "Wang IASMO adverse witness differs",
    )
    return dict(
        report=r,
        result_sha=RESULT_SHA,
        code_sha=CODE_SHA,
        pdf_sha=b.PDF_SHA,
        canonical_code_sha=ENTRY_SHA,
    )


def _table(headers, rows):
    def f(x):
        return "—" if x is None else f"{x:.7g}" if type(x) is float else x

    out = ["<table><thead><tr>"]
    out.extend(f"<th>{_h(h)}</th>" for h in headers)
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.extend(f"<td>{_h(f(v))}</td>" for v in row)
        out.append("</tr>")
    return "".join(out) + "</tbody></table>"


def _pair(v):
    return f"[{v[0]:.7g}, {v[1]:.7g}]" if v is not None else "—"


def render_local_wang_iasmo_sampled(projection):
    r = projection["report"]
    rows = r["cases"]
    t = r["source_table1"]
    return "".join(
        [
            '<div class="panel" data-local-evidence="selected-artifact-binding">',
            "<h4>Wang 2026 IASMO/FPS-PLL：采样观测器与角度反馈条件闭环（既有论文）</h4>",
            f"<dl><dt>DOI</dt><dd>{_h(DOI)}</dd>",
            f"<dt>原始期刊 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
            f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
            f"<dt>新实验代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd>",
            f"<dt>既有搜索代码 SHA-256</dt><dd><code>{_h(projection['canonical_code_sha'])}</code>"
            "</dd></dl>",
            "<p>公开正式期刊 PDF 17 页，CC BY4；保留既有搜索、理想端口、Lyapunov "
            "反例与源计时面板。实际源 R=.27 Ω、L=.68 mH、磁链 .012475 Wb、"
            "4 kHz，1200/1400/1600 rpm，额定 400 W。原作者 IASMO 数值增益、"
            "极对数、母线、LPF、速度/电流 PI、ADC/PWM 时标、原始波形未取得。</p>",
            "<p>条件 48 V、2/4 假定极对、固定已知速度、200 Hz 原生 PI、q 参考 2→3 A，"
            "前100周期已知角度预热，非源 IF 启动。源 Eq3、6–9 以旧状态显式 Euler "
            "实现，非已确认作者固件；tanh、指数外部计算，源编译状态与独立标量对照。"
            "条件 χ=R/(2L)、λ=.5、η=1/A、a=2/A，a1 V/A、a2 V、k V/(A·s)。"
            "正常候选来自独立模型探索，不是作者增益。</p>",
            _table(
                ["增益分支", "a1", "a2", "k"],
                [(k, *v) for k, v in r["assumptions"]["conditional_gains"].items()],
            ),
            "<h5>零滑面局部极点和真实条件闭环</h5>",
            "<p>独立特征多项式与矩阵特征值比对，显式 Euler 局部谱半径严格小于1才进入"
            "运行。这不是全局稳定性或真实转动 EMF 下的充分条件。18 条条件："
            "13 完整600周期，弱/快增益在预热第86/26周期守卫停止，2 个极点拒绝，"
            "1 个零速无 EMF 拒绝。共7912 周期、126592 RK4 子步、6500 后预热周期、"
            "210 PI 限幅。独立精确静止坐标保持最大差3.52e−9 A，"
            "编译电流及自适应电压差各≤5.69e−14 A/V，积分/EMF/搜索算术差0。</p>",
            _table(
                [
                    "rpm",
                    "极对(假设)",
                    "搜索",
                    "增益",
                    "EMF LPF Hz",
                    "旧电压",
                    "失配",
                    "局部谱半径",
                    "完成周期",
                    "后预热",
                    "守卫",
                    "角 RMS rad",
                    "观测电流 RMS A",
                    "滤后 EMF RMS V",
                    "真 d/q 跟踪 RMS A",
                    "差分速度 RMS rpm",
                ],
                [
                    (
                        q["rpm"],
                        q["pole_pairs"],
                        q["branch"],
                        q["gain_label"],
                        q["emf_lpf_Hz"],
                        "是" if q["stale_voltage"] else "否",
                        "是" if q["observer_model_mismatch"] else "否",
                        q["linearization"]["explicit_euler_radius"],
                        q["completed"],
                        q.get("feedback_ticks"),
                        q["rejected"],
                        q.get("angle_rms_rad"),
                        q.get("observer_current_error_rms_A"),
                        q.get("filtered_emf_error_rms_V"),
                        _pair(q.get("true_dq_tracking_rms_A")),
                        q.get("raw_speed_error_rms_rpm"),
                    )
                    for q in rows
                ],
            ),
            "<p>局部通过的弱/快增益谱半径 .94883/.94997 却在预热发散，"
            "高 Z/K 极点 1.17204/1.09961 拒绝。实际作者参数未知，不是作者不稳定的证明。"
            "1600rpm 的1000Hz/200Hz/旁路角 RMS .01533/.36794/.04626 rad，"
            "观测与滤波相位可部分抵消，不能从单点推出最优滤波。模型失配的滤后 EMF "
            "RMS .28589 V 小于正常 .60362 V，但角 RMS .03294 rad 反而更高。"
            "旧电压整周期错配角 RMS1.08958 rad，真 dq 跟踪 [4.80538,1.926] A。"
            "负转速未校正3.13285 rad/真 q RMS5.22623 A，已知符号校正 .014389 rad/"
            ".040411 A；该符号外部已知，不是自主反转速度估计。速度列为未经源 LPF "
            "的差分诊断，未作为控制反馈。</p>",
            "<h5>原作者 Table1 报告（不同统计和运行条件）</h5>",
            _table(
                ["方法", "执行 µs", "位置标准差 rad", "速度标准差"],
                [
                    (m, ex, pos, sp)
                    for m, ex, pos, sp in zip(
                        ("SMO", "64-position", "20-position"),
                        t["execution_us"],
                        t["position_std"],
                        t["speed_std"],
                        strict=True,
                    )
                ],
            ),
            "<p>表值来自公开源，未取得原始测量；本次 RMS 不等于原作者标准差。"
            "真实角度 oracle 不可部署；固定已知转速试验不是源速度闭环，"
            "没有原始硬件/启动/完整作者实验或科学验收。原始硬件记录 0 行。</p></div>",
        ]
    )
