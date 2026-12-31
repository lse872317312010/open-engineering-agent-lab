"""Private exact Mai FEM current-coordinate and angle holdout aggregate."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/machines11080784"
ROW_SHA = "d6dcc23ca63077a2c6566ef96fe836cf20f5ec4eae9eec26ffce39f88b774e80"
MANIFEST_SHA = "0ace53d648231edfc0447dd63951d134983cc97102f03e0191c71f2273afa93b"
RESULT_SHA = "2600a52766e8767297dff2cb043860f2daab0da5d2607a417bc6b19afefb8298"
RESULT_BYTES = 6335
CODE_SHA = "3679df4177e778cc2a7a5ccfe1586ab08d9613fc6bd2abe2c69dcdfd914cef7f"
ENTRY = "benchmarks/mai_current_angle_holdout.py"
ASSETS = {
    "Flux_Toruqe_Maps_Matlab.mat": (
        9702772,
        "cc4d954788fe7115684fc0cef4a985cb52573a7ae91ca9bc98e15da1dafd09b1",
    ),
    "GammaDefinition.pdf": (
        46819,
        "4ce0aa070c88979896ded994f13dcabb72d4aca8909694e078aebfea14fdfb72",
    ),
    "Psi_d.csv": (2793620, "d38ddf6d46168557745f476835e435fa1cc80e2f5a197c086d577442195af2ad"),
    "ReadMeData.txt": (796, "95ee207918104f85055fef037b77381e690dce52b6d58876edfc77414a07d116"),
}
DEPENDENCIES = {
    "benchmarks/mai_fem_angle_holdout.py": (
        "721010e3b5d351e2a48cef80c64169673ec546bbc5b0ce9f63cfe0ead6507dae"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
}
NATIVE = {
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}


def canonical_result(raw):
    require(
        len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA,
        "reviewed Mai holdout aggregate differs",
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.mai.current-angle-holdout/1"
        and r["doi"] == DOI
        and r["dataset"] == "10.5281/zenodo.7866449"
        and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == DEPENDENCIES
        and r["native_sha256"] == NATIVE
        and r["source"]
        == {name: {"bytes": size, "sha256": digest} for name, (size, digest) in ASSETS.items()},
        "reviewed Mai holdout provenance differs",
    )
    s = r["split"]
    require(
        s["training_APs"] == 342
        and s["training_distinct_physical_current_coordinates"] == 324
        and s["training_raw_seam_duplicate_coordinates"] == 18
        and s["held_APs"] == 306
        and s["held_count"] == 9180
        and s["training_rotor_samples_per_AP"] == s["held_rotor_samples_per_AP"] == 30
        and s["linear_common_rotor_samples"] == 29
        and s["seam_adjacent_APs"] == 34
        and s["seam_excluded_APs"] == 272
        and r["native_voltage"]["count"] == 9180
        and r["native_voltage"]["conditional_bus_330V_circle_violations"] == 0
        and r["native_voltage"]["max_parity_V"] < 1e-10
        and r["scalar_coefficient_parity"] < 1e-10
        and [r["fit"][key]["harmonic_worse_APs"] for key in ("Psid_mat", "Psiq_mat", "Torque_mat")]
        == [19, 36, 94],
        "reviewed Mai holdout scope differs",
    )
    return r


def load_mai_current_angle_projection(
    result_path, result_sha, source_root, catalog_row, manifest_row
):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Mai holdout catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "exact reviewed Mai holdout result required")
    path = Path(result_path).absolute()
    r = canonical_result(_file(path.parent, path.name).read_bytes())
    root = Path(source_root).absolute()
    require(root.resolve() == root and root.is_dir(), "canonical private Mai data root required")
    for name, (size, digest) in ASSETS.items():
        f = root / name
        require(f.resolve() == f and f.is_file(), "exact unlinked Mai FEM file required")
        require(
            f.stat().st_size == size and _digest(f.read_bytes()) == digest,
            "Mai original FEM data identity differs",
        )
    for name, digest in (NATIVE | DEPENDENCIES | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Mai exact code pin differs")
    return r


def render_local_mai_current_angle(r):
    canonical_result((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
    out = [
        '<section class="local-paper-evidence" data-local-evidence="mai-current-angle-holdout">',
        "<h4>Mai · 电流坐标与电角度双重留出 FEM 栅格验证</h4>",
        "<p>四份精确原始 FEM 文件，Zenodo v1 CC BY 4.0。非实际测量，"
        "不展示原始数据、拟合磁图或源文件路径；不执行模型、数据解析或仿真。"
        "历史能量/混合闭环诊断的准入失败保留，本项只补充其缺少的电流与电角度留出。</p>",
        f"<p>运行器 <code>{CODE_SHA}</code><br>冻结聚合 <code>{RESULT_SHA}</code></p>",
        "<p>342个原始训练电流坐标行，实际324个不同物理坐标；±180°在18个电流半径上"
        "形成重复方向，但保持原始两端点独立。训练γ每20°、电流20–360A每20A，"
        "每点30个偶角度样本。306个留出电流坐标（γ−170°至170°、电流30–350A），"
        "每点30个奇角度样本，共9180个原始FEM目标。排除0/10A、超额定、重复转子端点，"
        "不环绕、不外推。34个接缝邻接与272个内部电流坐标分别统计，"
        "原始绝对时间单位冲突保留。</p>",
        "<p>四邻训练电流波形双线性插值，固定DC/6/12阶电角谐波投影。"
        "原始FEM转矩单独拟合，不由磁链势能推出；不使用留出调参。"
        "线性转子角插值仅比较共同的前29个奇角样本，最后奇角不借用未训练端点。"
        "以下均为数值误差，不是实测不确定性。</p>",
        "<table><thead><tr><th>量</th><th>谐波全30 RMS / 最大误差</th>"
        "<th>均值全30 RMS</th><th>共同29：谐波 / 线性 RMS</th>"
        "<th>逐电流点：改善 / 恶化 / 相同</th>"
        "<th>接缝邻接 / 内部 RMS</th><th>最后奇角 RMS</th></tr></thead><tbody>",
    ]
    for key, label in (("Psid_mat", "ψd Wb"), ("Psiq_mat", "ψq Wb"), ("Torque_mat", "T Nm")):
        a = r["fit"][key]
        out.append(
            f"<tr><td>{label}</td><td>{a['harmonic_all']['rmse']:.8g} / "
            f"{a['harmonic_all']['max_abs']:.8g}</td><td>{a['mean_all']['rmse']:.8g}</td>"
            f"<td>{a['harmonic_common_29']['rmse']:.8g} / "
            f"{a['linear_common_29']['rmse']:.8g}</td>"
            f"<td>{a['harmonic_better_APs']} / {a['harmonic_worse_APs']} / "
            f"{a['exact_tie_APs']}</td><td>{a['seam_adjacent_harmonic']['rmse']:.8g} / "
            f"{a['seam_excluded_harmonic']['rmse']:.8g}</td>"
            f"<td>{a['last_odd_angle_harmonic']['rmse']:.8g}</td></tr>"
        )
    v = r["native_voltage"]
    out.extend(
        [
            "</tbody></table>",
            f"<p>独立标量系数投影最大数值差 {r['scalar_coefficient_parity']:.3e}（混合单位）。"
            f"既有 OEAL Eq3/4 在820rpm、8极对共{v['count']}次固定速度静态电压计算，"
            f"独立静止坐标复数导数及反转误差 {v['max_parity_V']:.3e} V；"
            f"峰值 {v['max_magnitude_V']:.6f} V，条件330V母线圆约束超限 "
            f"{v['conditional_bus_330V_circle_violations']} 次。"
            "没有原始电压或磁链角导数独立真值，仅确认条件算术。</p>",
            "<p>未确认保守势能、原生物理动力学、闭环、原论文ILC/NN或独立硬件。"
            "局部留出不能据以宣称全域、源论文或物理模型验收。</p></section>",
        ]
    )
    return "".join(out)
