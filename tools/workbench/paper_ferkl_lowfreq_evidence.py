"""Private reviewed Ferkl inertia/low-frequency display, with no replay or fit."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/machines14121511"
ROW_SHA = "c51d4a3008e5838ad52cb407f179f757adeee7d2515d65b5125c9f4490f89032"
MANIFEST_SHA = "fa9d170151db5ffd18ddf75f056100e726f3903b773c5a4d21bbaaa3e6e1d985"
RESULT_SHA = "9b0546c19e1a38d19a7c1bbc12fd9c70c130e5d0db70785e34670cdd8ebe9bdd"
CODE_SHA = "e7fb842cdc9894eda27574b211dbf37d4e2959679fbbfc37d9ff69b3528c70d4"
SOURCE_SHA = "6642f3c1c56c346a7f930f008a33d41ca549dac88dbe673f90be314b67165bfc"
PINS = {
    "benchmarks/ferkl_preload_frf.py": (
        "e0a9b1798616d40b533147760940d671dbd8e71925dd31cd630f7754ca65312b"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
ALTERNATIVES = (
    "正确来源端口", "误用总力矩分母", "误用电机未折算rpm", "错误重复折算rpm",
    "误用rad/s输出", "错误以Hz代替rad/s",
)


def canonical(v):
    return (json.dumps(v, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def load_ferkl_lowfreq_projection(result_path, result_sha, row, manifest):
    require(type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA,
            "Ferkl canonical catalog/manifest differs")
    require(result_sha == RESULT_SHA, "reviewed Ferkl result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 21607 and _digest(raw) == RESULT_SHA,
            "Ferkl exact aggregate differs")
    r = json.loads(raw)
    require(canonical(r) == raw and r["schema"] == "oeal.ferkl.lowfreq-source/1"
            and r["source"]["doi"] == DOI and r["source_transcription_sha256"] == SOURCE_SHA
            and _digest(canonical(r["source"])) == SOURCE_SHA
            and r["runner_sha256"] == CODE_SHA and r["dependencies"] == PINS
            and r["local_tangent_frequency_point_count"] == 30
            and all(r[k] is False for k in (
                "source_pdf_binary_verified", "raw_data_verified",
                "actual_lp_filter_and_estimator_verified", "original_numerical_acceptance",
                "independent_hardware_acceptance", "native_physical_time_replay")),
            "Ferkl reviewed source/code/scope differs")
    for rel, digest in {
        "benchmarks/ferkl_lowfreq_source.py": CODE_SHA, **PINS,
    }.items():
        require(_digest(_file(ROOT, rel).read_bytes()) == digest,
                "Ferkl reviewed local dependency differs")
    require([q["frequency_Hz"] for q in r["rows"]] == [1, 2, 5]
            and [q["rigid_inside_whole_union"] for q in r["rows"]] == [False, False, True]
            and [sum(x["master_inside_whole_union"] for x in
                     q["existing_local_linear_candidates"]) for q in r["rows"]] == [0, 0, 10],
            "Ferkl reviewed comparison inventory differs")
    return r


def render_local_ferkl_lowfreq(r):
    a = r["inertia_budget"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="ferkl-lowfreq">',
        "<h4>Ferkl · 惯量预算及低频显示区间（无拟合）</h4>",
        "<p>新增核验与既有5–400 Hz局部高Q反例独立；不重跑时域模型。"
        "来源为精确出版版本Table1–3及Fig6第8页网页显示转写，"
        "本次仅核验冻结数值和程序指纹，未核验PDF原件字节或原始日志。</p>",
        "<p>输入/输出速比按平方折算惯量。"
        f"总惯量 {a['eq2_total_kg_m2']:.9f} kg·m²，"
        f"原始台侧占比 {100*a['eq3_initial_table_fraction']:.3f}% ，"
        "有效模型调整为93.5%；总量守恒，"
        f"有效台侧变化 {a['effective_table_shift_kg_m2']:.6f} kg·m²"
        "不是实际转台质量改变。三个轴速度条件下独立动能求和残差均零。"
        "Table2/3共8个打印数值的舍入匹配。</p>",
        "<p>注意Fig6来源定义：两电机同相各1 N·m，分母取单电机1 N·m，"
        "Master电机编码器转速折算为台侧rpm，不是实际转台编码器。"
        "位置/速度环关闭，电流/预紧环仍启用。驱动实际力矩、"
        "5 Hz力矩滤波状态、时钟及估计器未知。</p>",
        "<table><thead><tr><th>Hz</th><th>全色宽显示带 dB</th><th>刚体 dB</th>"
        "<th>局部模型Master范围 dB</th><th>落入显示带</th>"
        "<th>条件表观刚体惯量 kg·m²</th></tr></thead><tbody>",
    ]
    for q in r["rows"]:
        lo, hi = q["visible_union_dB"]
        vals = [x["master_rpm_per_Nm_dB"] for x in q["existing_local_linear_candidates"]]
        n = sum(x["master_inside_whole_union"] for x in q["existing_local_linear_candidates"])
        jl, jh = q["apparent_rigid_inertia_if_source_port_and_hypothesis_kg_m2"]
        parts.append(f"<tr><td>{q['frequency_Hz']}</td><td>[{lo},{hi}]</td>"
                     f"<td>{q['rigid_source_port_dB']:.3f}</td>"
                     f"<td>[{min(vals):.3f},{max(vals):.3f}]</td>"
                     f"<td>{n}/{len(vals)}</td><td>[{jl:.2f},{jh:.2f}]</td></tr>")
    parts += [
        "</tbody></table><p>全色显示带是视觉宽并集，不是单条曲线、"
        "统计置信区间或原始样本；1/2 Hz全部不重叠，5 Hz重叠不能辨识。"
        "0%预紧不在Fig9已辨识动态范围。表观惯量仅在假设刚体及来源端口下成立，"
        "不可作物理惯量辨识或论文错误证据。</p>",
        "<table><thead><tr><th>端口/单位对照</th><th>1 Hz dB</th><th>2 Hz dB</th>"
        "<th>5 Hz dB</th></tr></thead><tbody>",
    ]
    for i, label in enumerate(ALTERNATIVES):
        parts.append(f"<tr><td>{label}</td>")
        for q in r["rows"]:
            v = q["alternative_normalizations"][i]
            status = "重叠" if v["inside_whole_union"] else "不重叠"
            parts.append(f"<td>{v['dB']:.3f}（{status}）</td>")
        parts.append("</tr>")
    parts += [
        "</tbody></table><p>错误端口的偶然重叠不能作为归一化拟合纠正。"
        "局部线性模型现有30频点代数比较及独立消元，非新增时域积分、"
        "控制环、原论文完整复现或硬件验证；不推断作者错误。"
        "不发布源图、原始日志或本机路径，不改变四级门槛。</p></section>",
    ]
    return "".join(parts)
