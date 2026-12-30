"""Private TNN source protocol display; exact author code inspection only."""
import hashlib
import json
from pathlib import Path

from benchmarks import tnn_source_protocol as source
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require
from tools.workbench.paper_oltem_source_fingerprint_evidence import _table

DOI = "10.1016/j.engappai.2022.105537"
RESULT_SHA = "6a5b046f71287e93e2cd7cb4e333f827b0d4cf74ee5a2456c5e98c0b5358a0fc"
ENTRY_SHA = "45a5e736c849ad97933cd53c8e4373a26583a2e3d621ff09f0f28b7038dc739f"
HISTORICAL_SHA = "9bb7d844a972fd9e1e4711e704a80981933afa56ee3c9e8a6911d3667999716f"
MANIFEST_SHA = "9d6804f30fe711a65cad2d105aca902fd1dcae908daee28af9d0c12ada004e79"
RECIPROCAL_SHA = "d759dc859d2b71b9397221b0e0a70a8b9119ab941070a8aef005f6c6fe731cf8"
ROOT = Path(__file__).resolve().parents[2]


def _bind(historical, manifest):
    require(
        historical.get("doi") == DOI and document_hash(historical) == HISTORICAL_SHA
        and manifest.get("doi") == DOI and document_hash(manifest) == MANIFEST_SHA,
        "canonical TNN fixed24/raw manifest row differs",
    )


def _data_digest(path):
    p = Path(path).absolute()
    size = 300061411
    require(p.resolve() == p and p.is_file() and p.stat().st_size == size,
            "exact TNN local measured CSV path/size mismatch")
    h = hashlib.sha256()
    count = 0
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            count += len(block)
            require(count <= size, "TNN measured CSV grew during hash")
            h.update(block)
    require(count == size and h.hexdigest() == source.measured.DATA_SHA256,
            "exact TNN measured CSV digest mismatch")


def _validate(r):
    require(
        r["doi"] == DOI and r["article_vor_indexed_pdf_url"] == source.ARTICLE
        and r["article_local_pdf_bytes_verified"] is False
        and r["article_two_folds_swap_V1_V2"] is True
        and r["article_HPO_repeats_per_fold"] == 10
        and r["article_HPO_optimum_tbptt_steps"] == 1227
        and r["article_HPO_optimum_initial_lr"] == 0.011
        and r["article_HPO_optimum_optimizer"] == "Nadam"
        and r["author_demo_commit"] == source.AUTHOR_COMMIT
        and r["source_data_sha256"] == source.measured.DATA_SHA256
        and r["source_data_doi"] == source.measured.DATA_DOI
        and r["source_data_license"] == "CC BY-SA 4.0"
        and r["runner_sha256"] == ENTRY_SHA
        and all(r[k] is False for k in (
            "article_exact_train_scaler_or_seed_values_known", "author_weights_available",
            "author_notebooks_executed", "author_article_training_reproduced",
            "full_paper_acceptance", "hardware_acceptance",
        )),
        "TNN result identity or source scope mismatch",
    )
    notes = r["notebook_protocols"]
    require(len(notes) == 2, "TNN notebook count differs")
    for n, name, opt, half in zip(
        notes, ("pytorch", "tensorflow"), ("Adam", "Nadam"), (True, False), strict=True,
    ):
        require(
            n["name"] == name and n["optimizer"] == opt
            and n["notebook_sha256"] == source.NOTEBOOKS[name][1]
            and n["demo_test_profiles"] == [60, 62, 74]
            and n["demo_has_validation"] is False and n["author_notebook_executed"] is False
            and n["temperature_divisor_C"] == 200
            and n["non_temperature_scale_fit_scope"] == "all_rows_before_split"
            and n["derived_features_after_scaling"] == ["i_s", "u_s"]
            and n["sample_time_s"] == 0.5 and n["epoch_count"] == 100
            and n["tbptt_steps"] == 512 and n["initial_learning_rate"] == 0.001
            and n["lr_halved_after_zero_based_epoch75"] is half,
            "TNN author demo protocol mismatch",
        )
    a = r["actual_measured_protocol"]
    require(
        a["dataset_sample_count"] == 1330816 and a["dataset_profile_count"] == 69
        and a["article_V1_V2_G_one_decimal_hours_match"] == [True, True, True]
        and a["demo_effective_test_scale_changes"] == 0
        and a["demo_scaling_code_has_test_input_access"] is True
        and a["demo_actual_scale_difference_on_test_exclusion"] is False,
        "TNN measured split/scaling scope differs",
    )
    g = a["profile_groups"]
    require(
        [v["label"] for v in g] == [
            "article_V1", "article_V2", "article_G", "article_two_fold_shared_train_conditional",
            "demo_train", "OEAL_prior_train", "OEAL_prior_validation",
        ]
        and [v["samples"] for v in g] == [67660,53907,63904,1145345,1266912,1233488,33424]
        and [v["profiles"] for v in g] == [4,3,3,59,66,65,1]
        and [v["ids"] for v in g[:3]] == [list(source.V1), list(source.V2), list(source.G)],
        "TNN measured group identity differs",
    )
    rows = a["six_raw_non_temperature_scales"]
    require(
        [v["feature"] for v in rows] == ["u_q", "u_d", "motor_speed", "i_d", "i_q", "torque"]
        and all(v["all_max_abs"] == v["demo_train_max_abs"]
                and v["demo_test_changes_denominator"] is False
                and v["all_max_abs"] >= v["demo_test_max_abs"] > 0
                for v in rows)
        and [v["feature"] for v in rows if v["conditional_hpo_train_changes_denominator"]]
            == ["motor_speed"]
        and rows[2]["max_profile_ids"] == [4]
        and rows[2]["all_max_abs"] == 6000.01513671875
        and rows[2]["hpo_shared_train_conditional_max_abs"] == 5999.966796875,
        "TNN measured scale witness mismatch",
    )


def load_tnn_source_protocol_projection(
    result_path, result_sha, torch_notebook, tf_notebook, source_csv, historical_row, manifest_row,
):
    _bind(historical_row, manifest_row)
    require(result_sha == RESULT_SHA, "untrusted TNN protocol result identity")
    source.exact(torch_notebook, *source.NOTEBOOKS["pytorch"])
    source.exact(tf_notebook, *source.NOTEBOOKS["tensorflow"])
    _data_digest(source_csv)
    for name, digest in (
        ("tnn_source_protocol.py", ENTRY_SHA), ("f_tnn_real_data.py", source.PARSER_SHA),
        ("tnn_reciprocal_rates.py", RECIPROCAL_SHA),
    ):
        p = ROOT / "benchmarks" / name
        require(p.resolve() == p and p.is_file() and source.sha(p.read_bytes()) == digest,
                "reviewed TNN current/prior code pin differs")
    require(Path(source.__file__).resolve() == ROOT/"benchmarks/tnn_source_protocol.py",
            "TNN runner import identity differs")
    raw = source.exact(result_path, 10812, RESULT_SHA)
    r = json.loads(raw)
    require(type(r) is dict and source.encode(r) == raw, "noncanonical TNN protocol result")
    _validate(r)
    return r


def render_local_tnn_source_protocol(r):
    _validate(r)
    a = r["actual_measured_protocol"]
    groups = []
    for i, v in enumerate(a["profile_groups"]):
        ids = "/".join(map(str, v["ids"])) if i in (0,1,2,6) else "见划分定义"
        groups.append([v["label"], ids, v["profiles"], v["samples"],
                       f"{v['duration_hours_samples_times_Ts']:.5f}"])
    scales = [
        [v["feature"], "/".join(map(str, v["max_profile_ids"])),
         f"{v['all_max_abs']:.8g}", f"{v['demo_train_max_abs']:.8g}",
         f"{v['demo_test_max_abs']:.8g}", f"{v['hpo_shared_train_conditional_max_abs']:.8g}"]
        for v in a["six_raw_non_temperature_scales"]
    ]
    return (
        "<section id='local-tnn-source-protocol' class='local-paper-evidence'>"
        "<h2>TNN：原论文与作者公开示例的真实数据协议核对</h2>"
        f"<p>DOI <a href='https://doi.org/{DOI}'>{DOI}</a>。"
        "<a href='https://www.sciencedirect.com/science/article/pii/S0952197622005279/pdf'>"
        "出版社正式版本在线索引PDF</a> §3.1.2/Fig.7/Table2已核对；"
        "本地PDF原件字节未取得，精确PDF哈希门槛仍待完成。"
        "Wilhelm Kirchgässner、Oliver Wallscheid、Joachim Böcker真实温度数据，"
        "DOI 10.34740/KAGGLE/DSV/2161054，CC BY-SA 4.0。</p>"
        "<p>69组档案、1,330,816条测量。原论文V1/V2交替验证与测试，"
        "G=60/62/74排除于HPO，训练共用补集59组为条件推导；"
        "每折十个随机种子，具体权重与随机种子未知。"
        "实际样本数×0.5s核算9.39722/7.48708/8.87556小时，"
        "均与原文9.4/7.5/8.9小时舍入吻合；非显式时间戳。</p>"
        + _table(["划分", "档案ID", "组数", "样本数", "小时"], groups)
        + "<p>作者公开示例66组训练、无验证；既有OEAL65组训练/验证4，"
        "两者均不能等同于原文双折。原文最优Nadam、TBPTT1227、初始LR0.011；"
        "示例100轮、512步、初始LR0.001，PyTorch Adam在零基epoch75后学习率减半，"
        "尽管介绍称无调度；TF Nadam无此减半。"
        "温度按200°C归一化，电流及电压模长在归一化后计算。仅静态读取示例，未执行。</p>"
        "<h3>真实样本的原始六特征尺度核对</h3>"
        + _table(["特征", "全局最大值档案", "全数据max", "示例训练max", "G测试max",
                  "条件HPO训练max"], scales)
        + "<p>示例代码先观察全数据输入再划分，但当前真实数据排除G以后"
        "0/6归一化分母发生变化：结构性测试输入访问，不等于观察到的有效尺度泄漏，"
        "更不能推断性能偏差。条件HPO训练补集仅速度尺度从6000.01513671875"
        "降为5999.966796875；原论文实际归一化未确认，不将此前OEAL原始特征"
        "反事实尺度视为既有工程特征分母。无作者模型权重、训练、完整论文或硬件验收。</p>"
        f"<p><small>作者repo commit: {source.AUTHOR_COMMIT}<br>"
        f"PyTorch notebook SHA-256: {source.NOTEBOOKS['pytorch'][1]}<br>"
        f"TF notebook SHA-256: {source.NOTEBOOKS['tensorflow'][1]}<br>"
        f"CSV SHA-256: {source.measured.DATA_SHA256}<br>"
        f"结果 SHA-256: {RESULT_SHA}<br>代码 SHA-256: {ENTRY_SHA}</small></p></section>"
    )
