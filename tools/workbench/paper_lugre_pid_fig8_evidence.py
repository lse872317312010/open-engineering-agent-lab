"""Additive LuGre Fig8 source simulation anchors and native PID negative."""

import json
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/9.376053"
HISTORICAL_SHA = "beb49d4dcc79efdeaae290b0107f12004b2924bc1f3d8bc7dcaf5d5af79f6e1c"
CODE = "benchmarks/classic_lugre_pid_fig8.py"
CODE_SHA = "3c7cbd8aba538c6ec871a985bf9aee716e9c9ed5f4b3c8e766b65b9267816dea"
CORE = "src/oeal/multiphysics.py"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
FRICTION = "benchmarks/classic_lugre_velocity.py"
FRICTION_SHA = "8af9c3afde080e6c2602cddcdf4514d95a08b1175b2f0bc34f759addefb47242"
PDF_SHA = "f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a"
RESULT_SHA = "c2d6ee090e7f6268ae15a07b1ddce82a6f5df4e7350f90cc3d4bcb09fa9d0f09"
KEYS = ("nominal_coarse", "nominal_fine", "integral_disabled")


def load_lugre_pid_fig8_projection(result_path, result_sha, pdf_path, historical_row):
    saved = [a for a in classic_inventory()[0] if a.get("id") == "6.1"]
    require(
        isinstance(historical_row, dict)
        and len(saved) == 1
        and saved[0]["source_artifact_sha256"] == PDF_SHA
        and document_hash(saved[0]) == HISTORICAL_SHA
        and document_hash(historical_row) == HISTORICAL_SHA,
        "LuGre historical classic6.1 identity differs",
    )
    for name, sha in ((CODE, CODE_SHA), (CORE, CORE_SHA), (FRICTION, FRICTION_SHA)):
        require(_digest(_file(ROOT, name).read_bytes()) == sha, "LuGre reviewed code/core differs")
    require(result_sha == RESULT_SHA, "exact LuGre Fig8 reviewed aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "LuGre Fig8 aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_pid"] == dict(mass_kg=1, kv=6, kp=3, ki=4, reference_m=1)
        and r["conditional_zero_initial_state"] is True
        and r["source_sampling_clock_s"] is None
        and r["reference_runtime"]["blas_threads"] == 1
        and r["reference_nfev"] == 51607
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "LuGre Fig8 source or scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == 2783197
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "LuGre exact original source differs",
    )
    rows = r["source_fig8"]
    b = r["branches"]
    require(
        len(rows) == 10
        and all(set(a["predictions"]) == set(KEYS) for a in rows)
        and tuple(a["branch"] for a in b) == KEYS
        and [a["anchor_matches"] for a in b] == [10, 10, 0]
        and [sum(a["predictions"][k]["center_in_source_box"] for a in rows) for k in KEYS]
        == [10, 10, 0]
        and sum(a["native_steps"] for a in b) == 1768319
        and b[1]["max_position_error_m"] < b[0]["max_position_error_m"] / 10,
        "LuGre Fig8 reviewed numerical result differs",
    )
    return dict(
        report=r,
        pdf_sha=PDF_SHA,
        code_sha=CODE_SHA,
        core_sha=CORE_SHA,
        friction_sha=FRICTION_SHA,
        historical_sha=HISTORICAL_SHA,
        result_sha=result_sha,
    )


def render_local_lugre_pid_fig8(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · LuGre 1995 经典6.1 · Fig.8 PID极限环仿真补充</h4>",
        "<p>保持既有 Fig.8 七个源特征/100s PID历史结果、Fig.3/4/6及观察器证据，"
        "本次另以10个直接可见图形锚点、双网格及禁用积分反例补充。"
        "p.423 Fig.8是原论文仿真位置轨迹，不是实测。"
        "300dpi固定图形标定，跳过参考线、标注箭头；位置和时刻±3px盒，"
        "只比较时间中心，未联合传播标定和时间误差。图形盒不是统计置信区间。</p><dl>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>原历史条目 SHA-256</dt><dd><code>{_h(p['historical_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>原生核心 SHA-256</dt><dd><code>{_h(p['core_sha'])}</code></dd>",
        f"<dt>摩擦函数 SHA-256</dt><dd><code>{_h(p['friction_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>原 Eq.10/11，Table I：m=1kg、Kv6、Kp3、Ki4、xd=1m；"
        "σ0=1e5、σ1=√1e5、σ2=.4、Fc1、Fs1.5、Vs=.001。"
        "位置、速度、鬃毛状态及积分初值均为零是本次条件假设；"
        "原作者真实初值、求解器和时钟未给出，未以图形反拟合。</p>",
        "<table><thead><tr><th>时间中心 s（盒）</th><th>原仿真位置 m（中心/盒）</th>"
        "<th>名义粗网格</th><th>名义细网格</th><th>Ki=0负例</th></tr></thead><tbody>",
    ]
    for a in r["source_fig8"]:
        t0, t1 = a["time_box_s"]
        lo, hi = a["position_box_m"]
        cells = []
        for k in KEYS:
            b = a["predictions"][k]
            cells.append(
                f"{b['position_m']:.6f} · " + ("盒内" if b["center_in_source_box"] else "不匹配")
            )
        parts.append(
            f"<tr><td>{a['time_s']:.4f} [{t0:.4f}, {t1:.4f}]</td>"
            f"<td>{a['position_m']:.6f} [{lo:.6f}, {hi:.6f}]</td>"
            f"<td>{cells[0]}</td><td>{cells[1]}</td><td>{cells[2]}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table>",
            "<h4>实际原生RK4 / 独立力坐标Radau</h4>",
            "<table><thead><tr><th>条件</th><th>步长上限</th><th>原生步数</th>"
            "<th>位置误差 m</th><th>40s后采样位置范围 m</th><th>源锚点盒内</th>"
            "</tr></thead><tbody>",
        ]
    )
    labels = ("名义粗", "名义细", "禁用积分")
    for label, a in zip(labels, r["branches"], strict=True):
        lo, hi = a["late_position_span_m"]
        parts.append(
            f"<tr><td>{label}</td><td>{a['dt_cap_s'] * 1000:.0f}ms</td>"
            f"<td>{a['native_steps']}</td><td>{a['max_position_error_m']:.6e}</td>"
            f"<td>[{lo:.8f}, {hi:.8f}]</td><td>{a['anchor_matches']}/10</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>1,768,319实际原生RK4步，2ms/1ms上限并按鬃毛状态衰减率限步，"
            "不是原控制器采样率。独立Radau采用力坐标 b=σ0z 和解析Jacobian；"
            "初期默认数值Jacobian参考曾出现非有限中间值，改用解析Jacobian后完成。"
            "独立参考限定单线程BLAS，51,607次RHS计算；先前未限定线程的9线程结果为51,556次，"
            "误差差异约6.33e−11m；保留未舍入数值，不保证跨数值库版本字节一致。"
            "两种名义网格均10/10，Ki=0负例0/10；"
            "禁用积分时后段采样位置约.6620735m，"
            "而名义后段位置约.9360…1.0650m。"
            "这仅支持所选原仿真显示位置的条件复现，不认证整个波形、"
            "真实采样闭环、全局稳定性、原作者完整实验或独立硬件。</p></div>",
        ]
    )
    return "".join(parts)
