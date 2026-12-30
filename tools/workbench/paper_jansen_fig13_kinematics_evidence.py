"""Private Jansen classic5.5 Fig13 source display kinematic supplement."""

import json
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from oeal.paper_experiments import catalog
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/28.370269"
HISTORICAL_SHA = "f115b6da4a0db0a7899544dc6d1d581120c1ca29314df4e26aac62889b5bbcb1"
CATALOG_SHA = "9f0042d94fda5fd04e4e12eaaa90ee0e8fc59923aba8e697d7af10d7d459abdd"
LEGACY = "benchmarks/classic_jansen_fig10.py"
LEGACY_SHA = "b038d57120740100d0e54a3671c9422d2f67ecc3305476afe7a12b953f1e689d"
CODE = "benchmarks/classic_jansen_fig13_kinematics.py"
CODE_SHA = "4edc138e8e634a634f971b7585d19671f06fc4f0b4d1d763cdf7e68643c0696d"
CORE = "src/oeal/multiphysics.py"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PDF_SHA = "a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34"
RESULT_SHA = "67519e380607ea8a88a43d563472ed0b7ed0d87f3fcfc71419c3eefcb8aa4dba"
KEYS = ("positive_60", "positive_120", "negative_60", "negative_120", "measured_late_calibration")
LABELS = ("+2π60", "+2π120", "−2π60", "−2π120", "测量晚段校准宽盒")
CHANNELS = {"measured": "原文测量", "estimated": "原文估算"}


def load_jansen_fig13_kinematics_projection(result_path, result_sha, pdf_path, catalog_row):
    saved = catalog(doi=DOI)["entries"]
    hist = [a for a in classic_inventory()[0] if a.get("id") == "5.5"]
    require(
        isinstance(catalog_row, dict)
        and len(saved) == 1
        and document_hash(saved[0]) == CATALOG_SHA
        and document_hash(catalog_row) == CATALOG_SHA
        and len(hist) == 1
        and hist[0]["source_artifact_sha256"] == PDF_SHA
        and document_hash(hist[0]) == HISTORICAL_SHA,
        "Jansen canonical/historical identity differs",
    )
    for name, sha in ((CODE, CODE_SHA), (CORE, CORE_SHA), (LEGACY, LEGACY_SHA)):
        require(_digest(_file(ROOT, name).read_bytes()) == sha, "Jansen reviewed code/core differs")
    require(result_sha == RESULT_SHA, "exact reviewed Jansen Fig13 aggregate required")
    result = Path(result_path).absolute()
    raw = _file(result.parent, result.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Jansen Fig13 aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_flux_percent"] == 33
        and r["source_torque_percent"] == 10
        and r["source_position_unit"] == "electrical rad"
        and r["source_velocity_unit"] == "p.u."
        and r["source_pu_base_rad_s"] is None
        and r["source_direction_convention"] is None
        and r["source_raw_synchronized_samples"] is False
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Jansen reviewed Fig13 source/scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == 806131
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Jansen exact original PDF differs",
    )
    train = r["measured_training"]
    rows = r["held_rows"]
    require(
        train["training"] is True
        and train["channel"] == "measured"
        and len(rows) == 16
        and all(
            a["training"] is False and a["time_window_s"][1] < train["time_window_s"][0]
            for a in rows
        )
        and r["trained_scale_box_rad_per_pu_s"][1] < -390.0
        and sum(sum(a["native_steps"]) for a in [train] + rows) == 1731,
        "Jansen reviewed training/holdout scope differs",
    )
    for c, expected in (("measured", [1, 0, 2, 6, 7]), ("estimated", [1, 0, 5, 7, 8])):
        b = [a for a in rows if a["channel"] == c]
        require(
            len(b) == 8
            and [sum(a["predictions"][k]["overlaps_source"] for a in b) for k in KEYS] == expected,
            "Jansen reviewed held predictions differ",
        )
    return dict(
        report=r,
        pdf_sha=PDF_SHA,
        code_sha=CODE_SHA,
        core_sha=CORE_SHA,
        catalog_sha=CATALOG_SHA,
        historical_sha=HISTORICAL_SHA,
        legacy_sha=LEGACY_SHA,
        result_sha=RESULT_SHA,
    )


def box(v, digits=5):
    return f"[{v[0]:.{digits}f}, {v[1]:.{digits}f}]"


def render_local_jansen_fig13_kinematics(p):
    r = p["report"]
    t = r["measured_training"]
    scale = r["trained_scale_box_rad_per_pu_s"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Jansen/Lorenz 1995 经典5.5 · Fig.13 "
        "角度/速度图形运动学一致性补充</h4>",
        "<p>保留原Fig.8负载、Fig.10调制归一化、Fig.12 PWM与采样时钟证据；"
        "Fig.13为原文低/零速测量与估算曲线（33%磁通、10%转矩），"
        "不是本次实际硬件试验或原观察器复现。Eq.16后正文指出求和后的估算速度与角度具有导数关系；"
        "图中角度为电角rad、速度p.u.，实际归一化基准、方向约定、同步记录均未确定。</p><dl>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>历史条目 SHA-256</dt><dd><code>{_h(p['historical_sha'])}</code></dd>",
        f"<dt>规范Fig.10条目 SHA-256</dt><dd><code>{_h(p['catalog_sha'])}</code></dd>",
        f"<dt>原Fig.10代码 SHA-256</dt><dd><code>{_h(p['legacy_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>原生RK4 SHA-256</dt><dd><code>{_h(p['core_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>300dpi原PDF第7页；唯一最大8连通墨迹、轴轻微倾斜校正，"
        "手选不跨2π复位的时窗，±2列/行图形盒，离散端点25种组合。"
        "网格触碰与墨迹扫描阶梯保留，图形盒不是统计或连续时间不确定度，"
        "图形速度积分并非恢复原16kHz同步采样。</p>",
        "<h4>仅一个测量晚段时窗校准，16个留出（与校准时窗不重叠）</h4>",
        f"<p>原文测量校准窗 {box(t['time_window_s'], 4)}s；"
        f"角增量中心{t['angle_delta_center_rad']:.6f}rad，盒{box(t['angle_delta_box_rad'])}；"
        f"速度积分中心{t['velocity_integral_center_pu_s']:.9f}p.u.·s，"
        f"盒{box(t['velocity_integral_box_pu_s'], 7)}。"
        f"中心比例{r['trained_scale_center_rad_per_pu_s']:.4f}rad/(p.u.·s)，"
        f"宽比例盒{box(scale, 4)}。这个宽盒不能辨识真实归一化，"
        "没有使用任何估算通道或其他时窗调参。</p>",
        "<table><thead><tr><th>比例假设 rad/(p.u.·s)</th><th>原文测量8个留出</th>"
        "<th>原文估算8个留出</th></tr></thead><tbody>",
    ]
    rows = r["held_rows"]
    for k, label in zip(KEYS, LABELS, strict=True):
        counts = [
            sum(a["predictions"][k]["overlaps_source"] for a in rows if a["channel"] == c)
            for c in CHANNELS
        ]
        parts.append(f"<tr><td>{label}</td><td>{counts[0]}/8</td><td>{counts[1]}/8</td></tr>")
    parts.extend(
        [
            "</tbody></table><h4>完整16个留出时窗的数值比较</h4>",
            "<p>各比例预测角增量盒与源角增量盒是否重合；固定±60/120Hz基准只是待检假设，"
            "不是作者给出的基准或符号。</p>",
            "<table><thead><tr><th>通道</th><th>时间 s</th><th>源Δθ rad盒</th>"
            "<th>速度积分 p.u.·s盒</th>",
        ]
    )
    parts.extend(f"<th>{label}</th>" for label in LABELS)
    parts.append("</tr></thead><tbody>")
    for a in rows:
        cells = []
        for k in KEYS:
            b = a["predictions"][k]
            cells.append(
                box(b["angle_delta_box_rad"], 4)
                + " · "
                + ("重合" if b["overlaps_source"] else "不匹配")
            )
        parts.append(
            f"<tr><td>{CHANNELS[a['channel']]}</td><td>{box(a['time_window_s'], 4)}</td>"
            f"<td>{box(a['angle_delta_box_rad'], 4)}</td>"
            f"<td>{box(a['velocity_integral_box_pu_s'], 7)}</td>"
            + "".join(f"<td>{v}</td>" for v in cells)
            + "</tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>近零速失配仍然保留</h4>",
            "<p>测量1.3089–1.4640s：源Δθ[−.25333,.31254]rad，"
            "即使采用宽校准盒候选[−2.87709,−.28865]仍不重合。"
            "固定负120Hz比例另有测量1.5346–1.6756s和估算.2934–.4203s失配。"
            "负向120Hz候选相对较好，不足以认定作者方向符号、极数或归一化错误。"
            "原文称死区及低电流调节带宽产生失真，但这里不鉴别误差成因。</p>",
            "<p>1,731原生RK4步积分图示中心速度分段线性值（每像素段1/2子步），"
            "独立梯形积分最大粗/细误差8.67e−19/1.73e−18p.u.·s。"
            "这是图形运动学/坐标一致性核对，不是自由求解原电机、原Luenberger观察器或真实采样。"
            "原数据、采样对齐、基准、观察器增益及独立硬件仍未验证。</p></div>",
        ]
    )
    return "".join(parts)
