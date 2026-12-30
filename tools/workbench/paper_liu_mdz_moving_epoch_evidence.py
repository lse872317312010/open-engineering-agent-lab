"""Private numerical-only evidence projection for moving-epoch single-shunt diagnostics."""

import hashlib
import json
from pathlib import Path

from benchmarks import liu_mdz_moving_epoch as b
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = b.DOI
ENTRY = "benchmarks/frontier_liu_mdz.py"
ENTRY_SHA = "826703d5bd55993e49a4bc2d656fe7f73c65c356761cb114387eac0f7957164c"
NATIVE_ENTRY = "benchmarks/liu_mdz_moving_epoch.py"
CODE_SHA = "75659064a6834d06703e070e0dac5a5e8c33d410336e0dbc7970841a22a108b5"
RESULT_SHA = "72169a715fb9628069b7feee9cab9ca34ee8e5f84ca0ede4486cc545ccad419f"
ROOT = Path(b.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d = {}
        for key, v in items:
            require(key not in d, "duplicate Liu moving-epoch aggregate key")
            d[key] = v
        return d

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Liu moving-epoch aggregate",
    )
    return r


def _source_pin(pdf_path):
    p = Path(pdf_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == b.PDF_BYTES,
        "wrong exact Liu PDF path/size",
    )
    h = hashlib.sha256()
    count = 0
    with p.open("rb") as f:
        while count < b.PDF_BYTES:
            data = f.read(min(1024 * 1024, b.PDF_BYTES - count))
            require(bool(data), "truncated Liu PDF")
            if not count:
                require(data.startswith(b"%PDF-"), "wrong exact Liu PDF identity")
            h.update(data)
            count += len(data)
        require(not f.read(1), "oversized Liu PDF")
    require(count == b.PDF_BYTES and h.hexdigest() == b.PDF_SHA, "wrong exact Liu PDF identity")


def load_liu_mdz_moving_epoch_projection(result_path, result_sha, pdf_path, catalog_row):
    require(result_sha == RESULT_SHA, "reviewed Liu moving-epoch result identity required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("source_status") == "exact_source_pdf_and_data_required"
        and catalog_row.get("intake_cohort") == "frontier_dec30",
        "Liu moving-epoch catalog identity differs",
    )
    e = catalog_row.get("entrypoint")
    require(
        type(e) is dict
        and e.get("module") == "benchmarks.frontier_liu_mdz"
        and e.get("path") == ENTRY
        and e.get("sha256") == ENTRY_SHA,
        "Liu moving-epoch canonical entrypoint differs",
    )
    require(
        _digest(_file(ROOT, NATIVE_ENTRY).read_bytes()) == CODE_SHA and b.CORE[ENTRY] == ENTRY_SHA,
        "Liu moving-epoch code identity differs",
    )
    for name, digest in b.CORE.items():
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest,
            "Liu moving-epoch core identity differs",
        )
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Liu moving-epoch aggregate identity differs")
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
        "Liu moving-epoch source/scope differs",
    )
    s = r["author_context"]
    require(
        s["speed_rpm"] == [150, 1000]
        and s["load_current_A"] == 1.0
        and s["transient_load_change_A"] == 2.0
        and s["xblind"] == 0.08
        and s["Table3"] == [b.R, b.LD, b.LQ, b.FLUX, b.P, b.TS, 2e-6, 1e-6]
        and s["Table4_rms_A"] == [0.69873, 0.22409, 0.21316, 0.16701]
        and s["Table5_rms_A"] == [0.23009, 0.50869, 0.18586, 0.17297],
        "Liu moving-epoch source values differ",
    )
    a = r["assumptions"]
    require(
        a
        == dict(
            bus_V=b.BUS,
            q_ref_A=[1.0, 3.0],
            pi_bandwidth_rad_s=b.BW,
            fixed_speed=True,
            ideal_switches=True,
            midpoint_first_half=True,
            no_ADC_raw_or_author_gains=True,
            RACS_omission_PI_updates=False,
            command_selected_at_period_start_no_additional_compute_delay=True,
            oracle_true_end_current_is_nondeployable=True,
            lifted_observer_is_new_conditional_diagnostic_not_author_algorithm=True,
        ),
        "Liu moving-epoch assumptions differ",
    )
    rows = r["cases"][:-1]
    require(
        [(q["rpm"], q["mode"], q["branch"]) for q in rows]
        == [(rpm, *case) for rpm in (150, 1000) for case in b.CASES]
        and r["cases"][-1]
        == dict(
            rpm=1000,
            mode="IDCS",
            branch="lifted",
            bus_V=48.0,
            completed=0,
            rejected="EMF outside declared circular linear limit",
        ),
        "Liu moving-epoch case inventory differs",
    )
    require(
        all(
            q["completed"] == (800 if q["rpm"] == 150 else 400)
            and q["rejected"] is None
            and q["bus_V"] == 150.0
            and q["samples"] == 2 * (q["completed"] - q["omitted_cycles"])
            and q["max_native_independent_A"] < 1e-10
            and q["max_phase_projection_A"] < 1e-10
            and q["max_compiler_pu"] == 0.0
            and q["max_stationary_dwell_mean_error_V"] < 1e-10
            and q["max_observation_condition"] < 2.0
            and q["max_frozen_pair_debt_pu"] < 1e-12
            and 6.928e-6 <= q["aperture_separation_s"][0] <= q["aperture_separation_s"][1] < 25e-6
            for q in rows
        ),
        "Liu moving-epoch native witness differs",
    )
    require(
        [
            sum(q[key] for q in rows)
            for key in (
                "completed",
                "pwm_segments",
                "half_holds",
                "samples",
                "omitted_cycles",
                "pi_clips",
            )
        ]
        == [12000, 84000, 168000, 19308, 2346, 40],
        "Liu moving-epoch inventory differs",
    )
    x = {(q["rpm"], q["mode"], q["branch"]): q for q in rows}
    require(
        all(
            x[(rpm, m, "lifted")]["reconstruction_rms_A"] < 1e-11
            for rpm in (150, 1000)
            for m in ("IDCS", "RACS")
        )
        and x[(150, "RACS", "hold_omitted")]["pending_unexecuted_pair"]
        and x[(1000, "RACS", "mixed")]["dq_tracking_rms_A"][1]
        < x[(1000, "RACS", "lifted")]["dq_tracking_rms_A"][1]
        and x[(1000, "RACS", "mixed")]["reconstruction_rms_A"]
        > x[(1000, "RACS", "lifted")]["reconstruction_rms_A"]
        and x[(1000, "RACS", "model_mismatch")]["omitted_epoch_rms_A"] > 0.34,
        "Liu moving-epoch adverse witness differs",
    )
    return dict(
        report=r,
        result_sha=RESULT_SHA,
        code_sha=CODE_SHA,
        pdf_sha=b.PDF_SHA,
        canonical_code_sha=ENTRY_SHA,
    )


def _table(headers, rows):
    out = ["<table><thead><tr>"]
    out.extend(f"<th>{_h(h)}</th>" for h in headers)
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.extend(f"<td>{_h(f'{v:.7g}' if type(v) is float else v)}</td>" for v in row)
        out.append("</tr>")
    return "".join(out) + "</tbody></table>"


def _pair(v, scale=1.0):
    return f"[{v[0] * scale:.7g}, {v[1] * scale:.7g}]"


def render_local_liu_mdz_moving_epoch(projection):
    r = projection["report"]
    rows = r["cases"][:-1]
    s = r["author_context"]
    out = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>Liu 2026 单电阻跨周期采样：运动时标与原生条件闭环（既有论文）</h4>",
        f"<dl><dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>原始期刊 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
        f"<dt>新实验代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd>",
        f"<dt>既有几何代码 SHA-256</dt><dd><code>{_h(projection['canonical_code_sha'])}</code>"
        "</dd></dl>",
        "<p>公开正式期刊 PDF 21 页，CC BY；复用既有 Eq2/Table2、Eq6–18 "
        "几何及 IDCS/RACS 编译递推，不替换旧几何、零速 162 周期及原图证据。"
        "源 150/1000 rpm，1 A 负载电流及 2 A 负载电流阶跃。原始电机 "
        "R=.425 Ω、Ld=7.8 mH、Lq=10.5 mH、磁链 .12475 Wb、5 极对、10 kHz。"
        "2 µs 死区与 1 µs ADC 转换时间不等于实际采样孔径。实际母线、ADC "
        "孔径、边沿稳定时间、计算及 PWM 装载时标、PI 增益、原数据未给出。</p>",
        "<p>条件实验假设 150 V 母线、固定机械转速、理想开关、周期开始生成命令、"
        "无额外计算延迟、300 Hz PI、已知初始 dq [0,1] A，将源负载电流解释为 "
        "q 参考 1→3 A（不是作者归一化结论）。RACS 补偿周期省略样本和 PI 更新，"
        "后续 PI 按已过时间积分；PI 更新策略亦为条件假设。源 200 V 是电机额定电压。</p>",
        "<h5>双时标线性观测与原生保持</h5>",
        "<p>每周期两个不同首半周期有效矢量中点样本；已知模型/角度/物理保持，"
        "两观测行对初始 dq 电流求解后传播至周期末端。只有第二样本实际存在后"
        "才求解；先检查秩和条件数。独立五状态增广矩阵指数对照原生 RK4，"
        "不复用原生 RHS/变换。新观测器是本次条件诊断，不是原作者算法；"
        "真实末端电流 oracle 不可部署。混合时标分支用两个不同样本当作同一中点"
        "并使用已知后半保持传播；过期角度为滞后一周期。参数失配 R×2、"
        "Ld×.5、Lq×1.5、磁链×.8；RACS 无样本槽比较已知模型传播或保持旧 dq。</p>",
        "<p>20 个原生条件全部完成，12000 周期、84000 物理段、168000 半段保持、"
        "672000 RK4 子步、19308 样本、2346 个省略采样周期、40 次 PI 限幅。"
        "独立最大差 3.023e−12 A，编译递推差 0，物理均值误差 2.93e−14 V，"
        "条件数最大 1.85143，孔径间隔 6.928–24.930 µs。"
        "48 V/1000 rpm 在理想圆形线性电压限制下反电势超限，0 周期拒绝。</p>",
        _table(
            [
                "rpm",
                "补偿",
                "估计分支",
                "周期",
                "省略",
                "限幅",
                "重构 RMS A",
                "采样周期 RMS A",
                "省略周期 RMS A",
                "d/q 跟踪 RMS A",
                "孔径间隔 µs",
                "末端未执行配对",
            ],
            [
                (
                    q["rpm"],
                    q["mode"],
                    q["branch"],
                    q["completed"],
                    q["omitted_cycles"],
                    q["pi_clips"],
                    q["reconstruction_rms_A"],
                    q["measured_epoch_rms_A"],
                    q["omitted_epoch_rms_A"] if q["omitted_epoch_rms_A"] is not None else "—",
                    _pair(q["dq_tracking_rms_A"]),
                    _pair(q["aperture_separation_s"], 1e6),
                    "是" if q["pending_unexecuted_pair"] else "否",
                )
                for q in rows
            ],
        ),
        "<p>真实已知模型下估计接近零并不等同鲁棒。150/1000 rpm RACS 保持旧 dq "
        "在省略周期 RMS .14355/.07304 A；失配 .06775/.34557 A。150 rpm "
        "hold_omitted 末尾尚有一个未来补偿周期未执行，不补写数据。冻结 αβ "
        "配对残差 ≤5.56e−17 pu，但假设第二周期仍为同 dq 旋转参考，"
        "残差达 .02556 pu；两者不能混同。1000 rpm 混合时标 RACS q 跟踪 "
        ".25772 A 反而小于理想 lifted .28692 A，尽管重构较差。"
        "同速理想 IDCS q 跟踪 .26059 A 亦低于理想 RACS；"
        "不能从单一重构误差将控制器全序排名，也不是作者错误结论。</p>",
        "<h5>原作者 Table4/5 实验重构误差（不同统计端口）</h5>",
        _table(
            ["rpm", "传统 RMS A", "SSPS RMS A", "IDCS RMS A", "RACS RMS A"],
            [(150, *s["Table4_rms_A"]), (1000, *s["Table5_rms_A"])],
        ),
        "<p>源实验值与本次周期末端 dq 向量范数 RMS 不是同一测量端口或统计定义，"
        "不比较比例，不生成源 ADC 波形、原始测量或 THD。源硬件记录 0 行；"
        "没有完整原作者闭环、原始硬件或科学验收。</p></div>",
    ]
    return "".join(out)
