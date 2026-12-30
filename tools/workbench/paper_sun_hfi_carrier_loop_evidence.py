"""Private numerical-only Sun HFI carrier and native phase-loop projection."""

import hashlib
import json
from pathlib import Path

from benchmarks import sun_hfi_carrier_loop as b
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = b.DOI
ENTRY = "benchmarks/frontier_sun_presync.py"
ENTRY_SHA = "3e0314d8ff38fa95e5166e1e585ebfa8a7aa66ea837c95aa9e6fe8eb520aec50"
NATIVE_ENTRY = "benchmarks/sun_hfi_carrier_loop.py"
CODE_SHA = "7618be48b31e1435c75e30a90f3c0a4b7ac13436e9670153abebcac3984e929a"
RESULT_SHA = "16589ccf689fbcebb1d52277fed4b240c52e4e044ac6bf01b9db1aa238323479"
ROOT = Path(b.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d = {}
        for k, v in items:
            require(k not in d, "duplicate Sun HFI aggregate key")
            d[k] = v
        return d

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Sun HFI aggregate",
    )
    return r


def _source_pin(pdf_path):
    p = Path(pdf_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == b.PDF_BYTES,
        "wrong exact Sun HFI PDF path/size",
    )
    h = hashlib.sha256()
    count = 0
    with p.open("rb") as stream:
        while count < b.PDF_BYTES:
            data = stream.read(min(1024 * 1024, b.PDF_BYTES - count))
            require(bool(data), "truncated Sun HFI PDF")
            if not count:
                require(data.startswith(b"%PDF-"), "wrong Sun HFI PDF identity")
            h.update(data)
            count += len(data)
        require(not stream.read(1), "oversized Sun HFI PDF")
    require(count == b.PDF_BYTES and h.hexdigest() == b.PDF_SHA, "wrong Sun HFI PDF identity")


def load_sun_hfi_carrier_loop_projection(result_path, result_sha, pdf_path, catalog_row):
    require(result_sha == RESULT_SHA, "reviewed Sun HFI result identity required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("source_status") == "exact_source_pdf_required"
        and catalog_row.get("intake_cohort") == "frontier_dec30",
        "Sun HFI catalog identity differs",
    )
    e = catalog_row.get("entrypoint")
    require(
        type(e) is dict
        and e.get("module") == "benchmarks.frontier_sun_presync"
        and e.get("path") == ENTRY
        and e.get("sha256") == ENTRY_SHA,
        "Sun HFI canonical entrypoint differs",
    )
    require(
        _digest(_file(ROOT, NATIVE_ENTRY).read_bytes()) == CODE_SHA and b.CORE[ENTRY] == ENTRY_SHA,
        "Sun HFI code identity differs",
    )
    for k, h in b.CORE.items():
        require(_digest(_file(ROOT, k).read_bytes()) == h, "Sun HFI core identity differs")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Sun HFI aggregate identity differs")
    _source_pin(pdf_path)
    r = _json(raw)
    require(
        r["doi"] == DOI
        and r["source_pdf_sha256"] == b.PDF_SHA
        and r["source_pdf_bytes"] == b.PDF_BYTES
        and r["code_sha256"] == CODE_SHA
        and r["core_sha256"] == b.CORE
        and r["scientific_acceptance"] is False
        and r["independent_hardware"] is False,
        "Sun HFI source/scope differs",
    )
    s = r["source"]
    require(
        s
        == dict(
            R_ohm=b.R,
            Ld_H=b.LD,
            Lq_H=b.LQ,
            flux_Wb=b.PSI,
            pole_pairs=b.P,
            bus_V=b.BUS,
            period_s=b.TS,
            hfi_frequency_Hz=5000,
            injection_V=b.INJ,
            low_speed_rpm=60,
            HFI_position_error_reported_max_deg=3.0,
            source_normalized_PI=[60, 2000],
            carrier_separator_no_cutoff=True,
        ),
        "Sun HFI source parameters differ",
    )
    a = r["assumptions"]
    require(
        a
        == dict(
            current_loop_bandwidth_rad_s=b.BW,
            angle_kp_per_s=b.KP,
            angle_ki_per_s2=b.KI,
            conditional_q_ref_A=[1.0, 2.0],
            known_fixed_speed=True,
            conditional_carrier_algebra=True,
            source_normalized_PI_not_converted=True,
            source_exact_carrier_algebra_unknown=True,
            source_demod_lpf_cutoff_unknown=True,
            source_actual_adc_pwm_epoch_unknown=True,
            source_raw_unavailable=True,
            conditional_angle_integrator_clip_rad_s=100.0,
            circular_headroom_reserve=True,
        ),
        "Sun HFI conditional assumption scope differs",
    )
    static = r["static"]
    require(
        static["conditions"] == 1083
        and static["max_independent_A"] < 1e-15
        and static["slope_A_per_rad"] == b.SLOPE
        and all(
            abs(static[k]) < 1e-15
            for k in ("aligned_A", "anti_aligned_A", "quadrature_A", "nonsalient_A")
        ),
        "Sun HFI ideal saliency witness differs",
    )
    rows = r["cases"]
    require(
        [
            (
                v["rpm"],
                v["initial_error_deg"],
                v["branch"],
                v["demod_lpf_Hz"],
                v["source_saliency"],
                v["bus_V"],
                v["injection_V"],
            )
            for v in rows
        ]
        == list(b.CASES),
        "Sun HFI case inventory differs",
    )
    require(
        all(
            q["completed"] == 2500
            and q["rejected"] is None
            and q["actual_rk4_substeps"] == 10000
            and q["tracking_tail_count"] == 500
            and q["max_native_exact_A"] < 1e-9
            and q["max_compiled_detector_A"] < 1e-15
            and q["max_total_voltage_V"] < q["bus_V"] / 3**0.5
            and q["fundamental_voltage_clips"] == q["conditional_integrator_clips"] == 0
            for q in rows[:10]
        )
        and [q["rejected"] for q in rows[10:]]
        == [
            "nonsalient ideal model: zero HFI angle slope",
            "injection alone outside circular voltage headroom",
            "zero injected voltage: angle unobservable",
        ]
        and all(q["completed"] == 0 for q in rows[10:]),
        "Sun HFI native/pre-run witness differs",
    )
    require(
        rows[4]["tail_angle_RMS_deg"] == rows[5]["tail_angle_RMS_deg"] > 90.0
        and rows[8]["tail_angle_RMS_deg"] > 170.0
        and rows[8]["tail_detector_RMS_A"] < 1e-4
        and rows[8]["tail_dq_mean_tracking_RMS_A"][1] > 3.9
        and rows[6]["tail_angle_RMS_deg"] < rows[0]["tail_angle_RMS_deg"]
        and rows[7]["tail_angle_RMS_deg"] > rows[0]["tail_angle_RMS_deg"],
        "Sun HFI adverse witness differs",
    )
    return dict(
        report=r,
        pdf_sha=b.PDF_SHA,
        result_sha=RESULT_SHA,
        code_sha=CODE_SHA,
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


def render_local_sun_hfi_carrier_loop(projection):
    r = projection["report"]
    rows = r["cases"]
    return "".join(
        [
            '<div class="panel" data-local-evidence="selected-artifact-binding">',
            "<h4>Sun 2026 HFI：实际高频载波、时标与原生角度反馈条件实验（既有论文）</h4>",
            f"<dl><dt>DOI</dt><dd>{_h(DOI)}</dd>",
            f"<dt>原始期刊 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
            f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
            f"<dt>新实验代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd>",
            "<dt>既有预同步代码 SHA-256</dt><dd><code>"
            f"{_h(projection['canonical_code_sha'])}</code>"
            "</dd></dl>",
            "<p>正式期刊 8月11日更新 PDF 19 页，CC BY4；保留既有 Fig12/13、"
            "理想 HFI 角度代理、预同步和融合边界面板。本次只验证低速 HFI，"
            "不宣称完整宽速域过渡。源70 V母线、5极对、10 kHz采样与电流环、"
            "5 kHz、±20 V方波，R=3.69 Ω、Ld=9.141 mH、Lq=13.742 mH、磁链 .034 Wb。"
            "源 Eq4/8 使用高频增量电感 Ldh/Lqh，Table1 为通用 Ld/Lq；"
            "条件假设 Ldh=Ld、Lqh=Lq，未取得高频增量电感或实测斜率。考虑的"
            ".0732552 A/rad 为条件推导，不是原作者高频实测斜率。源归一化离散 HFI PI 60,2000，"
            "电流 PI .1,.0875，"
            "未换算为物理连续增益。实际载波代数、解调 LPF、ADC/PWM 时标、"
            "原作者软件及原始测量未知。</p>",
            "<p>源高/低频分离为载波法，无 cutoff；Eq9 HPF 是一般形式。"
            "本次假设双样本均值/差分，Eq10连采高频增量，Eq11使用已完成周期"
            "注入极性，Eq12投影。编译 HF/LF及解调输出实际接入反馈，"
            "独立向量检查。解调后 LPF 300/50Hz或旁路为条件假设，"
            "不是高低频分离器 cutoff。固定已知转速、100Hz电流PI、dq参考0/1→2 A、"
            "条件归一化角PI 80/s、1000/s²，积分速率限幅±100rad/s。"
            "源电子负载0.4 A不是 dq 参考。保留20 V载波电压余量，"
            "不模拟真实 PWM 和速度/机械闭环。</p>",
            "<h5>理想凸极检测和原生数值证据</h5>",
            "<p>1083 角度/扇区检查，矩阵与正弦二倍角独立结果最大4.164e−17 A；"
            "源参数条件小信号斜率 .0732552 A/rad。对齐、反对齐和正交角检测皆零，"
            "无凸极模型无方向信息。10×2500实际原生周期、100000 RK4子步，"
            "独立精确保持最大5.902e−11 A，编译差1.388e−17 A，"
            "实际总电压最大28.25694 V，条件PI/角积分无裁剪。"
            "无凸极、零注入、12 V母线不足以产生20 V载波，三条运行前拒绝。"
            "所有后缀指标末500周期；dq为真实角中点两样本均值，不是高频纹波峰值。</p>",
            _table(
                [
                    "rpm",
                    "初始角误差°",
                    "解调分支",
                    "解调LPF Hz",
                    "凸极",
                    "母线V",
                    "注入V",
                    "周期",
                    "拒绝",
                    "末角 RMS °",
                    "末角最大°",
                    "检测 RMS A",
                    "真 dq 均值跟踪 RMS A",
                ],
                [
                    (
                        q["rpm"],
                        q["initial_error_deg"],
                        q["branch"],
                        q["demod_lpf_Hz"],
                        "是" if q["source_saliency"] else "否",
                        q["bus_V"],
                        q["injection_V"],
                        q["completed"],
                        q["rejected"],
                        q.get("tail_angle_RMS_deg"),
                        q.get("tail_angle_max_deg"),
                        q.get("tail_detector_RMS_A"),
                        _pair(q.get("tail_dq_mean_tracking_RMS_A")),
                    )
                    for q in rows
                ],
            ),
            "<p>60 rpm 正确符号 +15°初始，300Hz末段RMS3.49773°，"
            "旁路 .86777°，50Hz18.77129°；120rpm 6.86787°。"
            "错用下一载波符号与反向调节律的结果完全相同，93.17919°假锁定。"
            "179°初始末 RMS176.66605°、检测RMS仅3.5115e−5 A，"
            "真 q 跟踪RMS3.99661 A。近零检测不证明正确磁极。"
            "90°初始理想检测为零，条件原生扰动下末4.92402°，非可靠启动保证。"
            "源 Fig7 文本60rpm稳态最大误差≤3°，与条件 RMS 不同统计；"
            "不推断原作者错误或最优滤波。无原始测量/硬件或完整作者过渡/科学验收。"
            "原始硬件记录 0 行。</p></div>",
        ]
    )
