"""Private NAD matched-command diagnostic; no force prediction or replay."""
import json
from pathlib import Path

from benchmarks import neuralactuator_command_match as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

# ruff: noqa: E501
DOI = b.DOI.lower()
ROW_SHA = "0bd0fb3969f0178f657f6b2735cec910f30002a78f98deaeae2fcdd9bca0d619"
MANIFEST_SHA = "5d73665f926f97db392db413c66c5784a345da91b08f9d644ed72a752a5fba99"
RESULT_SHA = "40a8e768925ed71fc9fdbc58deb09548d098330161e4e40c9716c71813da7d27"
CODE_SHA = "d535bd3e66de9e78b3d2f43ccb507fbffa52f314910bf8fc038b498db28eebc6"


def load_neuralactuator_command_projection(result_path, result_sha, archive, row, manifest):
    require(type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA,
            "NAD canonical catalog/manifest differs")
    require(result_sha == RESULT_SHA, "exact reviewed NAD result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent,p.name).read_bytes()
    require(len(raw)==7545 and _digest(raw)==RESULT_SHA, "NAD reviewed result differs")
    require(_digest(_file(b.ROOT,"benchmarks/neuralactuator_command_match.py").read_bytes())==CODE_SHA,
            "NAD reviewed runner differs")
    r=json.loads(raw)
    require(b.canonical(r)==raw and r["schema"]=="oeal.neuralactuator.command-match/1"
            and r["doi"].lower()==DOI and r["runner_sha256"]==CODE_SHA
            and r["archive_sha256"]==b.ARCHIVE_SHA and r["prior_runner_sha256"]==b.PRIOR_SHA
            and r["author_commit"]==b.prior.AUTHOR_REF
            and r["source_members"]=={k:list(v) for k,v in b.prior.SOURCES.items()},
            "NAD reviewed source identity differs")
    # This validates source archive/member bytes only; no CSV parsing, model, fit or replay.
    require(set(b.source(archive))==set(b.prior.SOURCES),"NAD reviewed source inventory differs")
    require(r["reference_sentinel_axis_values"]==1626 and r["reference_measured_force_rows"]==0
            and r["matching_candidate_pairs"]==3958
            and r["contact_rows"]==r["reference_rows"]==542
            and r["single_candidate_rows"]+r["ambiguous_rows"]==542
            and r["independent_key_membership_exact"] is True
            and all(r[k] is False for k in (
                "conference_pdf_binary_verified","external_model_loaded","reference_force_truth_available",
                "paired_force_difference_available","force_classifier_or_estimator_trained",
                "native_replayed","original_numerical_acceptance","independent_hardware")),
            "NAD reviewed diagnostic scope differs")
    return r


def render_local_neuralactuator_command(r):
    t=r["row_timestamp_difference_s"]
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="neuralactuator-command">',
        "<h4>NeuralActuator · 同指令参考轨迹不唯一性（无拟合）</h4>",
        "<p>精确MIT作者数据子集ZIP及五个源文件字节/Git身份，本次仅核验冻结结果和源文件。"
        "RSS会议身份一致但PDF原件未核验，外部Transformer权重/源码不加载、不执行。"
        "既有独立标量OLS诊断保留，未重跑或升级。</p>",
        "<p>接触与无接触参考各542行，五轴目标角和夹爪目标开度"
        "在1e−12 rad/mm孔径内逐行匹配，但并不是同步采样的实测状态。"
        f"244种指令，{r['matching_candidate_pairs']}个候选对；"
        f"175行唯一、367行多候选，最多{r['max_candidate_count']}个参考候选，"
        f"参考候选时间跨度最大{r['maximum_candidate_reference_time_span_s']:.4f}s。"
        f"时间戳无完全一致行；逐行时间差RMS {1000*t['rmse']:.3f}ms、"
        f"最大 {1000*t['max_abs']:.3f}ms。"
        "最近印刷时间仅540/542对应同指令，反序0；均不是实际同步或时间拟合。</p>",
        "<p>参考三轴共1626个−999均为无测量标签，不能以0N作为真值；"
        "绝对接触力或参考力差都不从指令/当前数据推断。</p>",
        "<table><thead><tr><th>臂通道</th><th>逐行差RMS</th><th>同指令全部候选差范围</th>"
        "<th>最大单行候选宽</th><th>必正/必负/包含零</th>"
        "<th>逐行非零但候选含零</th></tr></thead><tbody>",
    ]
    for data, label, unit in ((r["current_delta_A"],"电流","A"),(r["position_delta_rad"],"位置","rad")):
        for i,v in enumerate(data,1):
            parts.append(f"<tr><td>{label}{i} ({unit})</td><td>{v['row_pair']['rmse']:.6f}</td>"
                         f"<td>[{v['all_matching_delta_min']:.6f},{v['all_matching_delta_max']:.6f}]</td>"
                         f"<td>{v['max_matching_aperture_width']:.6f}</td>"
                         f"<td>{v['definite_positive_count']}/{v['definite_negative_count']}"
                         f"/{v['includes_zero_count']}</td>"
                         f"<td>{v['row_nonzero_but_zero_in_aperture']}</td></tr>")
    parts += [
        "</tbody></table><p>差为实测电流/位置接触记录减同指令参考记录；严格必正/必负"
        "或包含零仅表示该参考集合内的数值范围，并非物理力、扭矩或功率的标定。"
        "所有重复指令均保留，不择优对齐、不训练、无原生动态、无完整论文/硬件验证。"
        "无原始CSV、模型权重或路径在页面公开，不改变四级门槛。</p></section>",
    ]
    return "".join(parts)
