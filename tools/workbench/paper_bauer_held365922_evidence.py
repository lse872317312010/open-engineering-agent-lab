"""Private exact Bauer newly held validation rejection; no replay."""

import hashlib
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/icit63637.2025.10965256"
ROW_SHA = "6c3622fbca19f348b61928811cda8b8b636a185013381526c58ca32dcb9d3aa9"
MANIFEST_SHA = "227ab7cdf7d313cd50724ea602e8b6aaf162bf81e9189fa9e7f0e22b7d59422f"
RESULT_SHA = "09072de1046296fc2b11014ee574e7e5fde6af7a7e086e8a7938800d74dd4a7b"
TRAIN_SHA = "03d17fa2ee183f528736b904de32447653079b6a8357cc0a828f022ed109ce86"
TRAIN_RUNNER = "f8723dd4525ba60f8791c3a5828747eb6301145ba662431f82a6aea3c5c5d540"
CODE_SHA = "b809288d39be2ed65fe92fd8883e61b66282ee2a67169246fd71c4e9786a260d"
ENTRY = "benchmarks/bauer_transmission_held365922.py"
PINS = {
    "benchmarks/bauer_transmission_subset.py": (
        "f6d4618420bb7ba91b8417b9ac35a0de8d033c2b100edcc976e3c80d5ffa3f52"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
}
NATIVE = {
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
}
ASSETS = {
    "metadata.json": [235865, "9c8601f911a93d1aea8dd58a4da687406f453e31d0cda1bde7d2163fe89292e5"],
    "validation-365922.csv": [
        5750009,
        "ac4f0e3fae77732be33b1e88e4f915a8ba81cafe5a38343ac12883e250fce311",
    ],
    "OEAL-Bauer-DaRUS-4454-subset-author-inputs.zip": [
        24972813,
        "a6d7600aec05c5ba1c0896cf68d4c31e8695a2214305f9fc524e458a21661e4a",
    ],
}


def canonical_result(raw):
    require(
        len(raw) == 4173 and _digest(raw) == RESULT_SHA,
        "reviewed Bauer held trial aggregate differs",
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.bauer.held365922/1"
        and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == PINS
        and r["frozen_train_sha256"] == TRAIN_SHA
        and r["train_runner_sha256"] == TRAIN_RUNNER
        and r["metadata"] == ASSETS["metadata.json"]
        and r["record"][0] == 365922
        and r["record"][1] == "validation"
        and r["record"][3] == [500.0, 0.0873, 30.3]
        and [r["record"][4], r["record"][6]] == ASSETS["validation-365922.csv"]
        and r["record"][7] == 143945
        and r["official_split"] == {"identification": 224, "validation": 19}
        and r["training_count"] == 12
        and r["validation_count"] == 1
        and r["inside_selected_hull"] is True
        and r["old_validation_replayed"] is False
        and r["native_attempted_conditions"] == r["native_rejected_conditions"] == 1
        and r["native_guarded_points"] == 0
        and r["offset_applied"] is False
        and r["native_rejection"] == "Unphysical negative amplitude from partial fit"
        and [v["harmonic"] for v in r["negative_harmonics"]] == [13, 276]
        and r["nearest_training_id"] == 366057,
        "reviewed Bauer primary rejection/source scope differs",
    )
    return r


def load_bauer_held_projection(
    result_path, result_sha, source_root, frozen_path, catalog_row, manifest_row
):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Bauer held trial catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "exact reviewed Bauer held trial result required")
    p = Path(result_path).absolute()
    r = canonical_result(_file(p.parent, p.name).read_bytes())
    p = Path(frozen_path).absolute()
    frozen = _file(p.parent, p.name).read_bytes()
    require(
        len(frozen) == 56194 and _digest(frozen) == TRAIN_SHA,
        "temporal frozen Bauer training receipt differs",
    )
    f = json.loads(frozen)
    require(
        f["runner_sha256"] == TRAIN_RUNNER
        and f["validation_records_read"] == 0
        and f["training_count"] == 12
        and f["dependency_sha256"] == PINS,
        "reviewed Bauer training scope differs",
    )
    root = Path(source_root).absolute()
    require(root.resolve() == root and root.is_dir(), "canonical private Bauer source required")
    for name, (size, digest) in ASSETS.items():
        path = root / name
        require(
            path.resolve() == path and path.is_file() and path.stat().st_size == size,
            "exact unlinked Bauer input required",
        )
        data = path.read_bytes()
        require(_digest(data) == digest, "Bauer input identity differs")
        if name == "validation-365922.csv":
            require(hashlib.md5(data).hexdigest() == r["record"][5], "Bauer original MD5 differs")
    for name, digest in (PINS | NATIVE | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Bauer exact code pin differs")
    return r


def render_local_bauer_held(r):
    canonical_result((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="bauer-held365922">',
        "<h4>Bauer · 新留出试验365922：原生幅值守卫拒绝</h4>",
        "<p>DaRUS v1.1 CC BY4.0，原始224识别/19验证及2脚本元数据已核验。"
        "新留出+500Nm、+0.0873rad/s、30.3°C，原始143945行、完整约2π负载等效角度。"
        "原样本处理过、不等于本次新硬件实测；只展示汇总，不展示原始波形或路径。</p>",
        f"<p>新验证运行器 <code>{CODE_SHA}</code><br>冻结汇总 <code>{RESULT_SHA}</code><br>"
        f"预验证训练运行器 <code>{TRAIN_RUNNER}</code><br>"
        f"时间冻结训练记录 <code>{TRAIN_SHA}</code></p>",
        "<p>12份原始训练文件及原样fit_models严格重建系数，在新预测之前冻结；"
        "不是历史系数哈希，不复跑旧3验证文件、不调参。当前训练程序可重新生成数值相同"
        "（同数值环境）的新记录并比较，不能冒充此前冻结记录或事后改变准入。</p>",
        "<p><strong>主要结果：选定凸域内仍因负谐波幅值拒绝，1个运行条件、0个合格原生输出。</strong>"
        "守卫先于角度判断；不是65个独立失败。最近标准化训练点366057，"
        "+1000Nm/0.0873rad/s/27.6°C，距离0.643118。以下是离线诊断，不绕过守卫。</p>",
        "<table><thead><tr><th>谐波</th><th>新条件预测幅值rad</th>"
        "<th>最近训练原始FFT幅值rad</th><th>最近训练模型幅值rad</th>"
        "<th>差值新−训练FFT rad</th></tr></thead><tbody>",
    ]
    for a in r["negative_harmonics"]:
        parts.append(
            f"<tr><td>{a['harmonic']}</td><td>{a['predicted_amplitude_rad']:.8e}</td>"
            f"<td>{a['nearest_training_fft_amplitude_rad']:.8e}</td>"
            f"<td>{a['nearest_training_model_amplitude_rad']:.8e}</td>"
            f"<td>{a['difference_to_nearest_training_fft_rad']:.8e}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>不截断负幅值、不改相位、不重新拟合。"
            "以下误差来自冻结代数表达式离线重建，周期误差分别去除预测偏置与实测均值。</p>",
            "<table><thead><tr><th>离线分支</th><th>周期RMSE mrad</th>"
            "<th>完整RMSE mrad</th><th>DC误差 mrad</th></tr></thead><tbody>",
        ]
    )
    labels = {
        "source_like_fft_ap": "源式FFT/AP",
        "literal_printed_phase_fft_ap": "印刷相位字面",
        "ls_ap_alternative": "LS/AP",
        "direct_cos_sin_polynomial_alternative": "直接cos/sin",
    }
    for k, label in labels.items():
        a = r["models"][k]
        parts.append(
            f"<tr><td>{label}</td><td>{a['offset_excluded_rmse_rad'] * 1000:.8f}</td>"
            f"<td>{a['full_rmse_rad'] * 1000:.8f}</td>"
            f"<td>{a['offset_diagnostic_error_rad'] * 1000:.8f}</td></tr>"
        )
    wrong_angle = r["wrong_double_ratio_offset_excluded_rmse_rad"] * 1000
    own_fit = r["source_single_trial_diagnostic"]["single_fft_position_rmse_rad"] * 1000
    lower = r["fixed_point_derivative_sufficient_lower_bound"]
    parts.extend(
        [
            "</tbody></table>",
            f"<p>去均值源RMS {r['measured_centered_rms_rad'] * 1000:.8f}mrad，"
            f"错误二次传动比角度 {wrong_angle:.8f}mrad；"
            f"源内自身FFT/AP {own_fit:.8f}mrad"
            "只是同一数据描述，不是预测。偏置未应用、反向及域外均拒绝。</p>",
            f"<p>诊断分量静态代数误差 {r['diagnostic_component_max_parity']:.3e}（混合单位），"
            f"固定条件有符号表达式充分导数下界 {lower:.8g}，"
            "均不能覆盖负幅值守卫、更非全域证书。无动态闭环、新硬件或整篇论文验收。</p></section>",
        ]
    )
    return "".join(parts)
