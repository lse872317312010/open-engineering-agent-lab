"""Private TNN article-fold measured OEAL holdout; no raw traces."""
import hashlib
import json
from pathlib import Path

from benchmarks import tnn_article_fold_holdout as source
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require
from tools.workbench.paper_oltem_source_fingerprint_evidence import _table

DOI = "10.1016/j.engappai.2022.105537"
RESULT_SHA = "2435e5b514b1adf6cb9c8723adaf0f6d9293f1cdf4e06f0dfd54a226025d7a29"
ENTRY_SHA = "fe76ab8693c98cc7308cd99d4924bb2f093ee2601efb3ceb4c8e4b353a541140"
HISTORICAL_SHA = "9bb7d844a972fd9e1e4711e704a80981933afa56ee3c9e8a6911d3667999716f"
MANIFEST_SHA = "9d6804f30fe711a65cad2d105aca902fd1dcae908daee28af9d0c12ada004e79"
ROOT = Path(__file__).resolve().parents[2]


def _bind(historical,manifest):
    require(
        historical.get("doi") == DOI and document_hash(historical) == HISTORICAL_SHA
        and manifest.get("doi") == DOI and document_hash(manifest) == MANIFEST_SHA,
        "canonical TNN fixed24/raw manifest row differs",
    )


def _data_digest(path):
    p=Path(path).absolute()
    size=300061411
    require(p.resolve()==p and p.is_file() and p.stat().st_size==size,
            "exact measured CSV path/size mismatch")
    h=hashlib.sha256()
    count=0
    with p.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            count+=len(block)
            require(count<=size,"measured CSV grew during hash")
            h.update(block)
    require(count==size and h.hexdigest()==source.base.DATA_SHA256,
            "exact measured CSV digest mismatch")


def _validate(r):
    require(
        r["doi"]==DOI and r["runner_sha256"]==ENTRY_SHA
        and r["source_protocol_result_sha256"]==source.PROTOCOL_SHA
        and r["prior_OEAL_result_sha256"]==source.OLD_SHA
        and r["source_dataset_sha256"]==source.base.DATA_SHA256
        and r["source_dataset_doi"]==source.base.DATA_DOI
        and r["source_dataset_license"]=="CC BY-SA 4.0"
        and r["train_rows"]==1145345 and len(r["train_ids"])==59
        and len(set(r["train_ids"]))==59
        and not set(r["train_ids"])&set().union(*map(set,source.GROUPS.values()))
        and r["conditional_source_article_HPO_training_complement"] is True
        and all(r[k] is False for k in (
            "source_pdf_binary_verified","heldout_model_selection_or_tuning",
            "heldout_used_for_scaling","source_author_model_or_training_reproduced",
            "hardware_acceptance","prior_65_train_context_same_training",
        ))
        and r["model_order"]==list(source.MODELS) and r["node_order"]==list(source.base.NAMES)
        and r["sample_time_s"]==0.5
        and len(r["one_sided_edges"])==4
        and "stator_tooth" in r["reciprocal_fit"]["near_lower_or_upper_capacity_bound"]
        and .01<=r["relative_capacity"][2]<.01001
        and r["reciprocal_fit"]["training_sse"]>=r["positive_training_sse"]
        and max(r["max_stable_eigenvalue_real_per_s"])<0
        and r["reciprocal_balance_gap"]<1e-12
        and max(r["native_independent_transition_max"])<1e-12,
        "TNN heldout/calibration/source scope mismatch",
    )
    groups=r["heldout_measured_groups"]
    require([g["label"] for g in groups]==list(source.GROUPS)
            and [g["transitions"] for g in groups]==[67656,53904,63901],
            "TNN actual heldout group counts differ")
    for g in groups:
        require(g["profiles"]==list(source.GROUPS[g["label"]])
                and [v["profile"] for v in g["per_profile"]]==g["profiles"]
                and sum(v["transitions"] for v in g["per_profile"])==g["transitions"]
                and len(g["sample_weighted_rmse_C"])==3 and len(g["max_abs_C"])==3
                and all(len(v)==4 for v in g["sample_weighted_rmse_C"]+g["max_abs_C"])
                and all(all(x<y for x,y in zip(
                    row,g["sample_weighted_rmse_C"][2],strict=True,
                )) for row in g["sample_weighted_rmse_C"][:2])
                and all(max(v["exact_series_max_C"])<1e-8 for v in g["per_profile"]),
                "TNN measured group/independent replay mismatch")
    require(groups[1]["max_abs_C"][1][3]>16,"TNN adverse winding witness absent")


def load_tnn_article_fold_holdout_projection(
    result_path,result_sha,dataset,protocol_result,prior_result,historical_row,manifest_row,
):
    _bind(historical_row,manifest_row)
    require(result_sha==RESULT_SHA,"untrusted TNN holdout result identity")
    # Existing source protocol+prior result pins and code, no fitting/replay.
    declared,_=source.pinned_inputs(protocol_result,prior_result)
    _data_digest(dataset)
    entry=ROOT/"benchmarks/tnn_article_fold_holdout.py"
    require(Path(source.__file__).resolve()==entry and entry.resolve()==entry
            and source.sha(entry.read_bytes())==ENTRY_SHA,"reviewed TNN holdout entry differs")
    raw=source.exact(result_path,28913,RESULT_SHA)
    r=json.loads(raw)
    require(type(r) is dict and source.encode(r)==raw and r["train_ids"]==declared["ids"],
            "noncanonical or misbound TNN holdout result")
    _validate(r)
    return r


def render_local_tnn_article_fold_holdout(r):
    _validate(r)
    models=("独立正速率","互易约束速率","初值保持")
    table=[]
    per=[]
    for g in r["heldout_measured_groups"]:
        for name, values, worst in zip(models,g["sample_weighted_rmse_C"],g["max_abs_C"],
                                      strict=True):
            table.append([g["label"],g["transitions"],name,
                          *[f"{x:.3f}" for x in values],f"{max(worst):.3f}"])
        for v in g["per_profile"]:
            for name,values,worst in zip(models,v["rmse_C"],v["max_abs_C"],strict=True):
                per.append([g["label"],v["profile"],v["transitions"],name,
                            *[f"{x:.3f}" for x in values],f"{max(worst):.3f}"])
    prior=[[name,*[f"{x:.3f}" for x in row]]
           for name,row in zip(models[:2],r["prior_65_train_context_G_rmse_C"],strict=True)]
    return (
        "<section id='local-tnn-article-fold-holdout' class='local-paper-evidence'>"
        "<h2>TNN：原论文双折条件下的真实温度留出验证</h2>"
        f"<p>DOI <a href='https://doi.org/{DOI}'>{DOI}</a>。"
        "正式论文在线索引PDF，原PDF字节核验仍待完成。"
        "依据已核对V1=4/67/71/78、V2=10/48/63、G=60/62/74，"
        "条件共用训练补集59组、1,145,345行。"
        "V1/V2/G共185,461个真实留出转换点；无留出参数选择、训练或尺度拟合，"
        "每个档案仅初始温度使用测量，后续按既有OEAL左保持递推。"
        "两个模型是独立正速率和互易约束模型，不是原论文TNN训练或权重复现。</p>"
        "<h3>真实温度各组RMSE与最大误差（°C）</h3>"
        +_table(["组","转换数","模型","PM","定子轭","定子齿","绕组","最大绝对误差"],table)
        +"<p>V2绕组最大绝对误差16.362/16.416°C，保留该反例。所有组整体优于"
        "初值保持，但不证明小误差或作者模型性能。</p>"
        "<h3>完整10档案留出结果（°C）</h3>"
        +_table(["组","档案ID","转换数","模型","PM","定子轭","定子齿","绕组","最大绝对误差"],per)
        +"<h3>既有65训练组G档案上下文RMSE（°C）</h3>"
        +_table(["原模型","PM","定子轭","定子齿","绕组"],prior)
        +"<p>旧65训练组与本条件59训练组划分不同，不宣称公平作者对照或全面改善。"
        "四条单侧正速率边仍存在；互易模型定子齿相对热容触及0.01下限。"
        "相对热容不等于实测热容，输入代理不是实测损耗，物理辨识尚未完成。"
        "条件矩阵稳定，独立矩阵级校验最大1.11e−16，全部留出独立递推误差<1e−8°C。"
        "没有原作者权重、完整论文或硬件验收。只显示聚合结果，不发布温度序列。</p>"
        f"<p><small>数据SHA-256: {source.base.DATA_SHA256}<br>"
        f"源协议结果SHA-256: {source.PROTOCOL_SHA}<br>旧结果SHA-256: {source.OLD_SHA}<br>"
        f"结果SHA-256: {RESULT_SHA}<br>代码SHA-256: {ENTRY_SHA}</small></p></section>"
    )
