"""Private fixed gain source/diagnostic panel, no MAT decode, author code, or replay."""

import json
from pathlib import Path

from benchmarks import lizarraga_validation_labels as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = b.DOI
ROW_SHA = "0b57755d0763b57e9c759169437dbb330acaaa8890f841ad0b29957409fb1d18"
MANIFEST_SHA = "e0e08828983d7bf8cb919f2b617f7cbbbdd8033b3b0b1a52a43b1d86b153ba76"
RESULT_SHA = "1965e074e5a7059786f69c7eaeaf3cd08f7890bafebd977700127d3461dc76c3"
CODE_SHA = "f92a9375f28dd55f0f52d920ae7e26d772516e43753cf6f68234bf1b200427bb"


def load_lizarraga_validation_labels_projection(result_path, result_sha, source, row, manifest):
    require(
        type(row) is dict
        and document_hash(row) == ROW_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA,
        "Lizarraga reviewed catalog/manifest differs",
    )
    require(result_sha == RESULT_SHA, "Lizarraga reviewed validation aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 6361 and _digest(raw) == RESULT_SHA, "Lizarraga reviewed aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "Lizarraga canonical validation aggregate differs",
    )
    require(
        r["doi"] == DOI
        and r["author_commit"] == b.COMMIT
        and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == b.PINS
        and r["source_sha256"] == {k: v[1] for k, v in b.SOURCES.items()}
        and r["source_git_blob_sha1"] == {k: v[2] for k, v in b.SOURCES.items()}
        and r["new_native_dynamic_steps"] == 0
        and all(
            r[k] is False
            for k in (
                "source_signed_configuration_confirmed",
                "published_figure_identity_confirmed",
                "entire_validation_raw_replayed",
                "author_code_executed",
                "original_numerical_acceptance",
                "independent_hardware",
            )
        ),
        "Lizarraga reviewed source/diagnostic scope differs",
    )
    require(
        _digest(_file(b.ROOT, "benchmarks/lizarraga_validation_labels.py").read_bytes())
        == CODE_SHA,
        "Lizarraga reviewed validation runner differs",
    )
    require(len(b.pinned(source)) == 6, "Lizarraga reviewed source subset differs")
    s = r["summary"]
    require(
        s["rows"]
        == s["valid_completed"]
        == s["infinite_reported_settling"]
        == s["penalty_ge_jfail"]
        == 201
        and s["amplitudes"] == 67
        and s["negative_amplitude_labels"] == {"divergence": 102}
        and s["positive_amplitude_labels"] == {"divergence": 6, "no_settling": 93}
        and r["selected_csv_eval"] == 91
        and r["selected_amplitude_deg"] == -100,
        "Lizarraga exact scope inventory differs",
    )
    return r


def render_local_lizarraga_validation_labels(r):
    s = r["summary"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="lizarraga-validation-labels">',
        "<h4>Lizarraga · 固定控制器验证摘要与负阶跃标签诊断</h4>",
        "<p>作者MIT Git精确commit、验证摘要CSV及预先选定2条MAT日志；"
        "本面板只核源文件、代码和冻结聚合，不执行作者代码或解码MAT。"
        "独立于既有学习20条、固件28条证据。"
        "论文Fig14无发散描述，实际图表/批次与档案关系仍未证实。</p>",
        "<p>Eq57固定K*一致（6位舍入），67个请求幅值−1000至+980°、各3次。"
        "全部201采集标记有效且status ok，但全部记录Ts=Inf且P≥Jfail=1e12。"
        "负向102/102标签divergence；正向6/99 divergence、93/99 no_settling。"
        "数据有效不等于控制成功或物理发散；这些是归档摘要标签。"
        f"201/201目标函数、201/201总成本和的Decimal刊印区间相容，"
        f"中心最大差{s['objective_max_decimal_defect']} / {s['total_max_decimal_defect']}。</p>",
        "<p>预先选定−100°早晚时间组的各首条日志，均121点、25ms/3s、0.5s阶跃，"
        "RUN/ACK及1336CPR量化检查通过。实际采样抖动、PWM桥臂、端电压、电流未知。"
        "早组不同K；晚组K*且7项指标、Inf调节时间匹配CSV eval91 rep1，"
        "不自动绑定其余200条或论文图像。</p>",
        "<table><thead><tr><th>两条日志</th><th>|y|最大°</th><th>Jobj</th>"
        "<th>原定义超调%</th><th>方向超调%</th><th>绝对150°限值触发</th>"
        "<th>匹配eval91</th></tr></thead><tbody>",
    ]
    for key, label in (("predeclared_early_session", "早组"), ("predeclared_late_session", "晚组")):
        x = r[key]
        parts.append(
            f"<tr><td>{label}</td><td>{x['measured_position_max_abs_deg']:.6f}</td>"
            f"<td>{x['metrics']['Jobj']:.6f}</td>"
            f"<td>{x['literal_source_overshoot_percent']:.3f}</td>"
            f"<td>{x['directional_overshoot_percent']:.3f}</td>"
            f"<td>{'是' if x['absolute_bound_divergence'] else '否'}</td>"
            f"<td>{'是' if x['exact_csv_eval91_metric_binding'] else '否'}</td></tr>"
        )
    x = r["predeclared_late_session"]
    parts.extend(
        [
            "</tbody></table>",
            f"<p>晚组源P在条件Jfail=1e12、λy=50000时，与签名限值1.5A=−150°"
            f"计算{x['signed_hypothesis_penalty']:.2f}一致，"
            f"总J={x['signed_hypothesis_total']:.2f}亦与归档相容。"
            "正的1.5|A|=150°幅值保护则未触发。"
            "真实验证配置未恢复，不判定作者设置错误或物理发散；"
            "原定义max(y)对负参考给100%，方向比较32.615%，两者分别保留。"
            "两种2%调节判据均未找到末端稳定区间，无控制成功、独立硬件或论文复现宣称。</p>",
            "</section>",
        ]
    )
    return "".join(parts)
