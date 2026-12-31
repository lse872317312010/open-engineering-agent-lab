"""Exact private Xiang Fig12 and bounded coordinate evidence, no vector parse or replay."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/app15052548"
ROW_SHA = "5450a9a6fa07cc2952e58c2294d1512a1d0e6b17b6eae42e89b973de3b83522f"
MANIFEST_SHA = "d88f95e6f34797fe032e80cbcdb75997a8096453ba159ab44af767400ed1ad1c"
PDF_SHA = "2799b27617e29d88c50a7c86d107fc6dc8b44cbe13f1149e2d521cc7d8af0d10"
RESULT_SHA = "72ea4fea6a8a5668ffd1f7dbd7f737dcaa72f873ee637dc4c084feea42e32e79"
CODE_SHA = "8c9dcc6e121f1fbcd6c2f99775a8e839fff21af04c96b3ae4def1381ab75f804"
CODE = "benchmarks/xiang_decel_coordinate_scope.py"
PINS = {
    "benchmarks/frontier_xiang_dual_encoder.py": (
        "3fdf6bfc97b236e0454d9d9fda7ee49e0744751a1a9f270eb9d863cbfb78acf1"
    ),
    "benchmarks/track_e/joint.py": (
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/studies.py": "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
}
LABELS = {"common": "共坐标", "output_equivalent": "等价输出折算",
          "output_unscaled_hypothesis": "未折算输出参数假设"}


def _aggregate(r):
    require(r["doi"] == DOI and r["schema"] == "oeal.xiang-decel-coordinate-scope/1"
            and r["source_pdf_sha256"] == PDF_SHA and r["code_sha256"] == CODE_SHA
            and r["dependency_sha256"] == PINS
            and r["source_ratio_example_from_teeth"] == 109
            and r["source_ratio_not_test_identity"] is True,
            "Xiang reviewed source and coordinate scope differs")
    display = r["display"]
    require([x["case"] for x in display] == ["single", "dual"]
            and all([w["window_ticks"] for w in x["windows"]] == [[600,800],[800,950]]
                    for x in display), "Xiang display aperture differs")
    for single, dual in zip(display[0]["windows"], display[1]["windows"], strict=True):
        require(0 <= dual["center_rpm_s"] < single["center_rpm_s"]
                and dual["graphical_sensitivity_rpm_s"][1]
                >= single["graphical_sensitivity_rpm_s"][0]
                and all(w["graphical_sensitivity_rpm_s"][0] <= w["center_rpm_s"]
                        <= w["graphical_sensitivity_rpm_s"][1] for w in (single, dual)),
                "Xiang graphical envelope distinction differs")
    native = r["native"]
    require(set(native) == set(LABELS)
            and all(x["native_steps"] == 200 and 0 <= x["energy_work_error_j"] < 1e-9
                    for x in native.values())
            and max(abs(a-b) for a,b in zip(
                native["common"]["endpoint_common_coordinates"],
                native["output_equivalent"]["endpoint_common_coordinates"],
                strict=True)) < 1e-12
            and abs(native["output_unscaled_hypothesis"]["endpoint_common_coordinates"][3]
                    - native["common"]["endpoint_common_coordinates"][3]) > 100,
            "Xiang native coordinate distinction differs")
    return r


def load_xiang_decel_coordinate_projection(path, result_sha, pdf, raw, row):
    require(type(raw) is dict and document_hash(raw) == MANIFEST_SHA
            and type(row) is dict and document_hash(row) == ROW_SHA,
            "canonical Xiang frontier identities differ")
    require(result_sha == RESULT_SHA, "reviewed Xiang deceleration aggregate required")
    p = Path(path).absolute()
    data = _file(p.parent,p.name).read_bytes()
    require(len(data) == 4425 and _digest(data) == RESULT_SHA, "Xiang aggregate differs")
    r = json.loads(data)
    require((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == data,
            "Xiang canonical aggregate differs")
    p = Path(pdf).absolute()
    require(p.is_file() and p.resolve() == p and p.stat().st_size == 4471704,
            "Xiang exact unlinked publisher PDF required")
    with p.open("rb") as f:
        b = f.read(4471705)
    require(len(b) == 4471704 and b.startswith(b"%PDF-") and _digest(b) == PDF_SHA,
            "Xiang source bytes differ")
    for name, sha in (PINS | {CODE: CODE_SHA}).items():
        require(_digest(_file(ROOT,name).read_bytes()) == sha, "Xiang reviewed code differs")
    return _aggregate(r)


def render_local_xiang_decel_coordinate(r):
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="xiang-decel-coordinate">',
        "<h4>Xiang · Fig12 减速双端速度差与条件齿轮坐标</h4>",
        "<p>精确CC BY期刊PDF。Fig12 p15仅使用可见矢量图，500–1000的5ms刻度、"
        "300–550rpm轴。预定600–800/800–950窗口内部互斥；双端差绝对值积分"
        "不依赖颜色交换，不是各自目标跟踪误差或原始样本。"
        "合并线段结点与零交叉三角形积分，±1.2pt通道和轴锚、"
        "±2.4pt横向邻域及轴跨度，条件图形敏感区间非统计置信。</p>",
        f"<p>源 <code>{PDF_SHA}</code><br>代码 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>",
        "<table><thead><tr><th>窗口刻度</th><th>单编码器差面积 rpm·s</th>"
        "<th>双编码器差面积 rpm·s</th><th>单/双图形区间 rpm·s</th></tr></thead><tbody>",
    ]
    for s,d in zip(*(x["windows"] for x in r["display"]), strict=True):
        a,b=s["graphical_sensitivity_rpm_s"]
        c,e=d["graphical_sensitivity_rpm_s"]
        parts.append(
            f"<tr><td>{s['window_ticks'][0]}–{s['window_ticks'][1]}</td>"
            f"<td>{s['center_rpm_s']:.6f}</td><td>{d['center_rpm_s']:.6f}</td>"
            f"<td>[{a:.6f},{b:.6f}] / [{c:.6f},{e:.6f}]</td></tr>"
        )
    parts.append(
        "</tbody></table><p>双方案中心较低，但两窗口图形区间都重叠，"
        "不能严格确认降幅。只有两端已同步且同一反射坐标时，速度差绝对面积乘2π/60"
        "才对应相对角总变差；非净扭角、弹簧力矩或测得能量。"
        "源§2举例218/220齿比109，§7.2要求减速器速度折算；实际实验齿比、J2/Ks口径"
        "以及采样同步仍未证实。源±180°、500rpm上限、500ms加减速；"
        "若两个线性斜坡实际达到上限，输出速度口径斜坡合计"
        f"{r['trajectory_conditional_output_linear_ramp_pair_deg']:.0f}°，"
        "109反射条件"
        f"{r['trajectory_conditional_motor_reflected_linear_ramp_pair_deg']:.6f}°；"
        f"理想360°梯形{r['trajectory_conditional_reflected_trapezoid_duration_s']:.3f}s。"
        "上限不代表实际达到，不认定作者矛盾。</p>"
        "<p>若Table1 J2/Ks为电机共坐标，则Jout=n²J2、Kout=n²Ks、"
        "Tload_out=n Tload_common。0初态、外加.02Nm电机与.01Nm共坐标反力，"
        "每组200×100µs；3分支600次原生RK4，既有joint_rhs与独立受迫相对模态/共动量。"
        "外加理想力矩非作者驱动器、增益或实际负载。</p>"
        "<table><thead><tr><th>条件</th><th>条件模态 Hz</th><th>独立角/速度差 rad / rad/s</th>"
        "<th>能量/功差 J</th></tr></thead><tbody>"
    )
    for key,label in LABELS.items():
        a=r["native"][key]
        parts.append(
            f"<tr><td>{label}</td><td>{a['conditional_frequency_hz']:.6f}</td>"
            f"<td>{a['reference_angle_error_rad']:.3e} / "
            f"{a['reference_speed_error_rad_s']:.3e}</td>"
            f"<td>{a['energy_work_error_j']:.3e}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>正确条件坐标变换端点等价；同一打印数值若采用未折算输出坐标，"
        "则不同条件模型，而非已认定原作者错误。无真实硬件、源控制器/增益、"
        "作者波形/测量同步或原论文完整验收；保持既有Fig11/Fig13证据和四门槛。</p></section>"
    )
    return "".join(parts)
