"""Derived-only local Marchal measured-input load torque evidence display."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1177/17298806241228371"
ENTRY = "benchmarks/frontier_marchal_load_torque.py"
MODULE = "benchmarks.frontier_marchal_load_torque"
CODE_SHA = "3c13162abaa8f142cdd1ac9f029d8fee777afa634f48f4268bed9a5b59205f95"
RESULT_SHA = "347a267b824ff319e1388b875176de054bab7bc7e0bba899f2887d73bc217a4d"
SOURCE_SHA = "96cfd9eb79a2bb045ecc833a60cd3a48ce6ed06eb26263460e656ef33ddf4849"
MODEL_SHA = "9a80e5902f698f5ceaefaa546dd2d24ece489eb6f272d238dc97976eedbbbb04"
TRACE_SHA = "fe66cb8905e6dac33f114e5ccd621314f1fd119f9e49e17dea1924d5c9184f03"
COMMIT = "673965f712ba8a03d75bab8d1db84c50e60c94d0"
ROOT = Path(__file__).resolve().parents[2]
BASE = "elastic_actuation_arm/calibration/environment/"
DATA = BASE+"real_world_data/version2/"
ASSETS = {
    BASE+"experiment_configuration_handler.py":
        "4fdf2f05b68101fa5abcb2b03e8337ae380d9f970558b79d4a70407166ebdcfa",
    "elastic_actuation_arm/entities/manipulator/elastic_actuation.py":
        "441428715f4ef2df4fad5688df7bc7ed4d19506aa7fda62f09487f0abf9139db",
    DATA + "data_file_2_Exp1.txt":
        "0cdfe6733bb36bc7bda1301429de9772ac79fa59c59bae4540b8a342952573b4",
    DATA + "data_file_2_Exp10.txt":
        "83b0d9b9c3ed69b31ad62d1e379d753d3bac764be3d07a3cae98085153e9a653",
    DATA + "data_file_2_Exp12.txt":
        "3c60d914854374b07b17dd3780847b041b28e060ad88be117c157b5a1924df88",
    DATA + "data_file_2_Exp3.txt":
        "33f62e51303bd3c16f5602e6c72ff3682c06368296f232e49336f6b3e3f315d0",
    DATA + "data_file_2_Exp4.txt":
        "746e5a4624924e0000765b9779aaf77bf90f9dcff77353768ae182ba751dc32e",
    DATA + "data_file_2_Exp6.txt":
        "ff51af6fda85df856c3d5cf82baf62e3e869ac093b85bba69d827309d2141473",
    DATA + "data_file_2_Exp7.txt":
        "c2bbdad9cb220a82811154ec2c145cf4c62980b6371c7e749bb26509e801e8c9",
    DATA + "data_file_2_Exp9.txt":
        "1b9ac30907d03680ff9686b504ff2fb836efba9665ea8784437a3f00868bf929",
    DATA + "data_file_3_Exp1.txt":
        "750281b348eb832b0890ec4fe22bfdfcf5af3c512d840bc7fd0339433175cf73",
    DATA + "data_file_3_Exp10.txt":
        "0c03e6a3e08e72febd022599218e8c8be2bf20a22de5dbc07b372ce9a0829e77",
    DATA + "data_file_3_Exp12.txt":
        "520396c7e9d0e6195effd215b661b0131bb2074fa52471a194582db86666af8e",
    DATA + "data_file_3_Exp3.txt":
        "154187649b1371001f1a08049be5b4727cd8113f9c8bb482c660b4106ee2fea9",
    DATA + "data_file_3_Exp4.txt":
        "a57531a5c2a67bd49fb22ff91df83d376c6754ada940b875e2746822a8d138e5",
    DATA + "data_file_3_Exp6.txt":
        "5cbd1bd6b23d2fedda7fb85abd6c80b41343b047d486f9e1a7d5d65e0dbcf11c",
    DATA + "data_file_3_Exp7.txt":
        "bb8c68efbb2dfaea2e3a87785bb4566e25c34a5d55c3ce0128a9b483cb78352f",
    DATA + "data_file_3_Exp9.txt":
        "aebec3e37ad7cde88aaf39c25bb096500dc25d75b4a863819fce0500f58dbcd1",
}
PINS = {
    ENTRY: CODE_SHA,
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
EXPS = (1,3,4,6,7,9,10,12)
COUNTS = (9529,9555,9510,9496,9503,9464,9568,9481)


def _num(v):
    return type(v) in (float,int) and math.isfinite(v)


def _bind(row):
    e=row.get("entrypoint")
    require(row.get("doi")==DOI and row.get("source_status")=="author_code_and_data_required"
            and row.get("input_policy")=="operator_local"
            and row.get("intake_cohort")=="frontier_dec30" and row.get("cohort_ref") is None
            and isinstance(e,dict) and e.get("path")==ENTRY and e.get("module")==MODULE
            and e.get("sha256")==CODE_SHA, "reviewed Marchal canonical entry differs")


def _validate(r):
    require(
        r["paper_doi"]==DOI and r["paper_source"]==(
            "https://backoffice.biblio.ugent.be/download/"
            "01HQJ8GBT51K01SHCQF1BD3C85/01HQJ8MC6Q85DGAGHNG89KPFQV")
        and r["author_repository"]=="https://github.com/Co-Evolve/elastic-actuation-arm"
        and r["author_commit"]==COMMIT and r["source_status"]==(
            "institutional paper PDF reviewed online; public source code/logs bytes pinned")
        and r["source_transcription_sha256"]==SOURCE_SHA
        and r["model_description_sha256"]==MODEL_SHA
        and r["native_aggregate_trace_sha256"]==TRACE_SHA
        and r["source_asset_hashes"]==ASSETS and len(ASSETS)==18
        and r["source_dataset_kind"]==(
            "real-world author calibration actuator torque and angular kinematics")
        and r["source_logged_joint_rows"]==152212 and r["native_evaluations"]==304424
        and r["source_experiments"]==8 and r["source_measured_load_torque_rows"]==0
        and r["data_license_unconfirmed"] is True
        and r["source_code_smoothing_not_applied"] is True
        and r["source_MuJoCo_calibration_rerun"] is False
        and r["source_CMA_ES_rerun"] is False
        and r["full_paper_acceptance"] is False and r["hardware_acceptance"] is False,
        "Marchal source identity or acceptance scope differs",
    )
    rows=r["per_file"]
    require(len(rows)==16, "Marchal file inventory differs")
    positive=("author_code_load_rms_Nm","author_code_load_peak_Nm","unsmoothed_full_integral_Nm2s",
              "unsmoothed_trimmed_integral_Nm2s","literal_sgn_difference_rms_Nm",
              "literal_sgn_difference_peak_Nm","near_zero_sign_difference_rms_Nm",
              "degrees_as_radians_difference_rms_Nm")
    for k,v in enumerate(rows):
        j=k%2+2
        require(v["experiment"]==EXPS[k//2] and v["joint"]==j
                and v["source_rows"]==COUNTS[k//2] and 59.9<v["duration_s"]<60.1
                and 0<v["source_dt_min_s"]<=v["source_dt_max_s"]
                and 0<v["relative_time_skew_max_s"]<=.004003
                and all(_num(v[x]) and v[x]>0 for x in positive)
                and v["author_code_load_peak_Nm"]>=v["author_code_load_rms_Nm"]
                and v["unsmoothed_full_integral_Nm2s"]>=v["unsmoothed_trimmed_integral_Nm2s"]
                and v["literal_sgn_difference_peak_Nm"]>=v["literal_sgn_difference_rms_Nm"]
                and v["near_zero_sign_difference_rms_Nm"]>v["literal_sgn_difference_rms_Nm"]
                and type(v["near_zero_count"]) is int and 0<v["near_zero_count"]<v["source_rows"]
                and v["degrees_as_radians_difference_rms_Nm"]>1000
                and _num(v["independent_native_max_Nm"]) and 0<=v["independent_native_max_Nm"]<1e-10
                and _num(v["independent_native_sign_max_Nm"])
                and 0<=v["independent_native_sign_max_Nm"]<1e-10,
                "Marchal per-file scope differs")
        frame=v["no_elbow_frame_reversal_difference_rms_Nm"]
        require(_num(frame) and ((j==2 and frame<1e-12) or (j==3 and 4.<frame<30.)),
                "Marchal source frame negative differs")
    require(sum(v["source_rows"] for v in rows)==r["source_logged_joint_rows"]
            and max(v["independent_native_max_Nm"] for v in rows)==r["original_author_code_diff_Nm"]
            and max(v["independent_native_sign_max_Nm"] for v in rows)
            ==r["literal_sgn_reference_diff_Nm"]
            and r["source_reported_calibration_NRMSE_max"]==.447
            and r["source_reported_stiff_pick_place_NRMSE"]==2.0031
            and r["source_reported_other_config_min_NRMSE"]==.7401,
            "Marchal aggregate or source figure differs")
    return r


def load_marchal_projection(result_path,result_sha,source_root,catalog_row):
    _bind(catalog_row)
    require(result_sha==RESULT_SHA,"reviewed Marchal result digest required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Marchal derived bytes differ")

    def unique(items):
        out={}
        for k,v in items:
            require(k not in out,"duplicate Marchal JSON key")
            out[k]=v
        return out

    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and
            (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Marchal result")
    _validate(r)
    root=Path(source_root).absolute()
    for name,digest in ASSETS.items():
        require(_digest(_file(root,name).read_bytes())==digest,"Marchal source bytes differ")
    for name,digest in PINS.items():
        require(_digest(_file(ROOT,name).read_bytes())==digest,
                "Marchal implementation bytes differ")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA)


def render_local_marchal(p):
    r=p["report"]
    rows=r["per_file"]
    graph=[
        '<svg viewBox="0 0 650 240" role="img" aria-label="原始测量输入上的派生负载力矩比较">',
        '<text x="8" y="14" font-size="12">由作者算法推算的负载力矩 RMS '
        '与 sign 替换差值（N·m）</text>',
    ]

    def x(i):
        return 44+37*i

    def y(v):
        return 202-170*v/35
    for value in (0,10,20,30):
        graph.append(f'<text x="4" y="{y(value)+3:.2f}" font-size="10">{value}</text>'
                     f'<line x1="40" x2="642" y1="{y(value)}" y2="{y(value)}" stroke="#ddd"/>')
    for i,row in enumerate(rows):
        xx=x(i)
        baseline=row["author_code_load_rms_Nm"]
        negative=row["literal_sgn_difference_rms_Nm"]
        color="#2878b5" if row["joint"]==2 else "#4c995d"
        graph.append(f'<rect x="{xx}" y="{y(baseline):.2f}" width="13" '
                     f'height="{y(0)-y(baseline):.2f}" fill="{color}"/>'
                     f'<rect x="{xx+14}" y="{y(negative):.2f}" width="8" '
                     f'height="{y(0)-y(negative):.2f}" fill="#d65b45"/>')
        if row["joint"]==2:
            graph.append(f'<text x="{xx+8}" y="219" font-size="10">E{row["experiment"]}</text>')
    graph.append('</svg>')
    parts=[
        '<div class="panel" data-local-evidence="marchal-derived">',
        '<h4>Marchal 2024 · 由真实关节标定日志推算的负载力矩，含坐标与符号反例</h4>',
        '<p>已核查作者公开仓库精确提交、16个标定日志和2个代码文件。'
        '原始记录是执行器力矩与关节运动学，负载力矩为算法派生估计，而非独立力矩传感器测量。'
        '原始数据、代码及图像不在此页面分发，未认定数据授权，未宣称硬件验收。</p>',
        f'<p>作者提交 <code>{COMMIT}</code><br>审核代码 <code>{_h(p["code_sha"])}</code><br>'
        f'派生结果 <code>{_h(p["result_sha"])}</code><br>'
        f'模型 <code>{MODEL_SHA}</code><br>派生轨迹 <code>{TRACE_SHA}</code></p>',
        f'<p>8个约60秒标定工况，152,212条原作者真实日志输入，304,424次原生方程计算；'
        f'作者代码约定的独立参考最大差 {r["original_author_code_diff_Nm"]:.3e} N·m。'
        f'字面 sign 替换分支参考最大差 {r["literal_sgn_reference_diff_Nm"]:.3e} N·m。'
        '这验证模型算术，不是对真实负载力矩的误差评估。</p>',
        '<p>原作者公开代码将执行器力矩转换为电流等效输入，用 tanh(20v) 代替'
        '论文式中的 sign(v)，且肘部负载坐标反向。两种符号函数和坐标约定分开测试。</p>',
        "".join(graph),
        '<p>蓝＝第2关节、绿＝第3关节，均为推算负载力矩 RMS；'
        '红＝仅替换 sign 后的差值 RMS（不是测量误差）。</p>',
        '<table><thead><tr><th>工况</th><th>关节</th><th>真实输入行</th>'
        '<th>推算 RMS</th><th>sign 差 RMS</th><th>近零速度差 RMS</th>'
        '<th>度误作弧度差 RMS</th><th>遗漏肘反向差 RMS</th></tr></thead><tbody>',
    ]
    for v in rows:
        parts.append(
            f'<tr><td>{v["experiment"]}</td><td>{v["joint"]}</td><td>{v["source_rows"]}</td>'
            f'<td>{v["author_code_load_rms_Nm"]:.3f}</td>'
            f'<td>{v["literal_sgn_difference_rms_Nm"]:.3f}</td>'
            f'<td>{v["near_zero_sign_difference_rms_Nm"]:.3f}</td>'
            f'<td>{v["degrees_as_radians_difference_rms_Nm"]:.1f}</td>'
            f'<td>{v["no_elbow_frame_reversal_difference_rms_Nm"]:.3f}</td></tr>'
        )
    skew=max(v["relative_time_skew_max_s"] for v in rows)*1000
    parts += [
        '</tbody></table>',
        f'<p>相同文件行号的两关节时间戳最大差 {skew:.3f} ms；'
        '每关节积分保留自己的真实时钟，不能据相同行数假定同步。'
        '角度单位及肘部方向反例是明确人为错误输入，不能当作实际摩擦或负载数据。</p>',
        '<h5>原论文报告的仿真标定/迁移指标（独立于上述运算）</h5>',
        f'<p>原作者报告标定工况最大 NRMSE {r["source_reported_calibration_NRMSE_max"]:.4f}，'
        f'刚性取放配置 NRMSE {r["source_reported_stiff_pick_place_NRMSE"]:.4f}，'
        f'其他迁移配置最低值 {r["source_reported_other_config_min_NRMSE"]:.4f}。'
        '论文采用滤波与边界裁剪；本实验仅对未滤波原始逐点输入回放，'
        '没有重跑 MuJoCo、CMA-ES 或真实机器人。未复现原文优化指标、'
        '未获得独立负载力矩测量，不能宣称完整论文或硬件验证。</p></div>',
    ]
    return "".join(parts)
