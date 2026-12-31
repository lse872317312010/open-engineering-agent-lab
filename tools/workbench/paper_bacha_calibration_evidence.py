"""Private exact Bacha record calibration aggregate, no author script execution."""
import json
from pathlib import Path

from benchmarks import bacha_calibration_groups as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = b.old.DOI
ROW_SHA = "cfce361ffb352195d4a84a40a589cb6f7b6756ed9c9f9b202fdb9b40ac5b48f0"
MANIFEST_SHA = "a57c141866698999e4a6882eb59835c7e363ef6ae637c1b98e136f4476bd54d5"
RESULT_SHA = "20694226c1e960e6ed161954fbc5641e4973fbbeaf0bc587fd847af0af9f7207"
CODE_SHA = "9d64c9d1772cdc63bf0b74be7f9c850bf798fd2ef762b8456c7102c79529ee79"


def load_bacha_calibration_projection(result_path, result_sha, source, row, manifest):
    require(type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA,
            "Bacha canonical catalog/manifest differs")
    require(result_sha == RESULT_SHA, "reviewed Bacha calibration aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 17937 and _digest(raw) == RESULT_SHA,
            "Bacha exact aggregate differs")
    r = json.loads(raw)
    require((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
            "Bacha canonical aggregate differs")
    require(r["doi"] == DOI and r["dataset_doi"] == b.old.DATASET
            and r["runner_sha256"] == CODE_SHA and r["runtime_pins"] == b.PINS
            and r["archive_sha256"] == b.old.ARCHIVE_SHA
            and r["source_files"] == {k: list(v) for k, v in b.FILES.items()}
            and r["alias_temperature_data_is_setpoint30"] is True
            and r["combined_is_exact_union"] is True
            and r["documented_divider_ohm"] == 10000
            and r["hypothetical_negative_divider_ohm"] == 1000
            and all(r[k] is False for k in (
                "calibration_independent_of_author_fit_verified",
                "source_reference_calibration_verified", "same_sensor_as_fault_verified",
                "classifier_trained", "native_replayed", "independent_hardware",
                "original_numerical_acceptance")),
            "Bacha reviewed source/scope differs")
    require(_digest(_file(b.ROOT, "benchmarks/bacha_calibration_groups.py").read_bytes())
            == CODE_SHA, "Bacha reviewed runner differs")
    b.verify_source(source)
    require(r["unique_calibration_rows"] == 3067 and len(r["groups"]) == 4
            and r["fault_acquisition_records"] == r["fault_labels"]
            == r["held_fault_class_unseen_in_training"] == 9,
            "Bacha reviewed record inventory differs")
    return r


def render_local_bacha_calibration(r):
    def fmt(value):
        return "无样本" if value is None else f"{value:.3f}"

    parts = [
        '<section class="local-paper-evidence" data-local-evidence="bacha-calibration-groups">',
        "<h4>Bacha · 实测参考传感器转换的四记录留出</h4>",
        "<p>CC BY作者Zenodo精确归档，版本2.0/文件3.0，并核验7个校准及3个元数据/转换成员、"
        "冻结聚合及代码；非文章PDF（文章CC BY-NC）。本次不执行作者脚本、不拟合或解码"
        "原始温度记录、不重复此前17通道转换。9个故障类各只有1个采集记录，"
        "留出整记录则9/9留出类训练未见，没有有效独立同类故障分类验证，不训练分类器。</p>",
        "<p>四个时序互不重叠记录3067条，排除temperature_data重复30文件与"
        "combined四记录精确并集；共同台架、日期与采集来源相关性仍未知。"
        "文件名50其实13条指令40°C、796条指令50°C，"
        "参考Dallas读数0.5°C量化不是设定值也非已标定物理真温度。</p>",
        "<p>UTF-16元数据、README及转换代码均为10k；早期1k元数据误读在此更正，"
        "不修改旧哈希绑定资产。1k仅是假设反例、同系数非源元数据；"
        "作者标定训练来源未知；"
        "独立候选仅其余3记录按组等权拟合3系数，在整个留出记录验证。"
        "留出参考+1°C变动不改变其拟合系数；没有故障标签、时间或跨记录历史输入。"
        "分开训练ADC范围内/外及近设定值描述子集；近设定值非热平衡或部署准则。</p>",
        "<table><thead><tr><th>记录文件标签</th><th>模型假设</th>"
        "<th>全记录数量/RMSE°C</th><th>范围内数量/RMSE</th>"
        "<th>范围外数量/RMSE</th><th>近设定数量/RMSE</th></tr></thead><tbody>",
    ]
    labels = ("30", "40", "50", "60")
    models = ("作者10k", "假设反例1k", "训练3记录10k")
    for q, label in zip(r["groups"], labels, strict=True):
        for model, name in zip(q["curves"], models, strict=True):
            cells = "".join(f"<td>{model[k]['count']}/{fmt(model[k]['rmse_C'])}</td>"
                            for k in ("all_rows", "train_adc_range",
                                      "outside_train_adc_range", "near_setpoint_rows"))
            parts.append(f"<tr><td>{label}</td><td>{name}</td>{cells}</tr>")
    parts += [
        "</tbody></table><p>留出训练模型四折皆秩3，但缩放条件数约528–1012；"
        "留出60文件全记录RMSE约16.208°C，弱泛化及范围外样本保留，"
        "不能以训练拟合替代验证。没有作者实际电阻、传感器真温标定、"
        "同故障测量传感器确认、物理热模型或硬件验收；原论文与原生动态未知。"
        "不公开原始记录、不更改历史验证门槛。</p></section>",
    ]
    return "".join(parts)
