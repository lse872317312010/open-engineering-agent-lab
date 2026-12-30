"""Derived-only private projection of the reviewed TNN reciprocity experiment."""
import argparse
import json
import math
import os
from html import escape
from pathlib import Path

from benchmarks import f_tnn_real_data as base
from benchmarks import paper_replay_evidence as evidence
from benchmarks import tnn_reciprocal_rates as source
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

RESULT_SHA = "e152cb275c833f667786892645394891c89f06ef7130bc47aa42278a809c3102"
EVIDENCE_SHA = "29efb4e08e692a95dc9c6fe8b0ec8b223c4aaabb4cc7ac485ca939f6d69170ef"
LEDGER_SHA = "47d6d067abd9aee0bf185fc47d35a3b9422b00a30b6ee16d117b0a1475a2b262"
LEDGER_BYTES_SHA = "97478a329cc6bd589365dffaa079b8829f1a15565280dd97fe3d6b240a7f15b5"
ENTRY_SHA = "d759dc859d2b71b9397221b0e0a70a8b9119ab941070a8aef005f6c6fe731cf8"
BASE_SHA = "e13a89f6aaed991dd2b00b4b78b4d4f89d615af0757caf3ef2301ab2e342d73f"
NODES = ("永磁体 PM", "定子轭", "定子齿", "定子绕组")
PROFILE_ROWS = {"4": 33424, "60": 14543, "62": 25600, "74": 23761}
ROOT = Path(__file__).resolve().parents[2]


def _json(root, file, size, digest):
    raw = _file(root, file).read_bytes()
    require(len(raw) == size and _digest(raw) == digest, "TNN summary byte identity mismatch")

    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate TNN summary key")
            obj[k] = v
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(type(obj) is dict, "invalid TNN summary object")
    return obj


def load_tnn_reciprocity_projection(root, ledger_sha=LEDGER_SHA):
    """Read three small summaries only; never open measured source or trace CSV."""
    require(ledger_sha == LEDGER_SHA, "untrusted TNN ledger identity")
    root = Path(os.path.abspath(root))
    result = _json(root, "result.json", 7740, RESULT_SHA)
    record = _json(root, "evidence.json", 13806, EVIDENCE_SHA)
    ledger = _json(root, "ledger/"+LEDGER_SHA+".json", 8939, LEDGER_BYTES_SHA)
    require(
        record.pop("ledger_object_sha256") == LEDGER_SHA
        and record == ledger and document_hash(ledger) == LEDGER_SHA
        and record["settings"] == result and record["checks"] == result["checks"]
        and record["doi"] == source.DOI
        and record["scientific_acceptance"] == "not_evaluated"
        and record["closed_loop_admission"] == record["full_paper_admission"] == "blocked"
        and record["evidence_level"] == "model_simulated"
        and record["status"] == "component_checks_passed"
        and all(record["checks"].values())
        and not record["models"] and not record["runs"],
        "TNN receipt/scope identity mismatch",
    )
    for module, relative, digest in (
        (source, "benchmarks/tnn_reciprocal_rates.py", ENTRY_SHA),
        (base, "benchmarks/f_tnn_real_data.py", BASE_SHA),
        (evidence, "benchmarks/paper_replay_evidence.py", record["replay_binding_sha256"]),
    ):
        file = _file(ROOT, relative)
        require(Path(module.__file__).resolve() == file and _digest(file.read_bytes()) == digest,
                "TNN canonical code binding mismatch")
    require(
        record["binding_sha256"] == ENTRY_SHA and result["baseline_entry_sha256"] == BASE_SHA
        and result["source_doi"] == base.DATA_DOI and result["source_sha256"] == base.DATA_SHA256
        and result["source_license"] == "CC BY-SA 4.0"
        and tuple(result["node_order"]) == base.NAMES
        and result["test_ids"] == sorted(base.TEST) and result["validation_ids"] == sorted(base.VAL)
        and len(result["train_ids"]) == 65 and len(set(result["train_ids"])) == 65
        and not (set(result["train_ids"]) & (base.TEST | base.VAL))
        and result["dt_s"] == base.DT and result["author_model"] is False
        and result["full_hardware_acceptance"] is False
        and result["absolute_capacity_identification"] == "blocked"
        and result["baseline_then_reciprocal"] is True,
        "TNN source/split/identification scope mismatch",
    )
    require(set(result["metrics"]) == set(record["streams"]) == set(PROFILE_ROWS),
            "TNN held-out profile inventory mismatch")
    for pid, rows in PROFILE_ROWS.items():
        item = result["metrics"][pid]
        require(item["samples"] == record["streams"][pid]["rows"] == rows
                and item["partition"] == ("validation" if pid == "4" else "test")
                and item["independent_max_C"] < 1e-8,
                "TNN held-out profile count/partition mismatch")
    count = sum(PROFILE_ROWS[p]-1 for p in ("60", "62", "74"))
    for branch in range(2):
        for i in range(4):
            combined = math.sqrt(sum(
                (PROFILE_ROWS[p]-1)*result["metrics"][p]["rmse_C"][branch][i]**2
                for p in ("60", "62", "74"))/count)
            require(math.isclose(combined, result["test_sample_weighted_rmse_C"][branch][i],
                                 rel_tol=1e-12), "TNN pooled RMSE identity mismatch")
    require(count == result["test_transitions"] == 63901, "TNN heldout transition count mismatch")
    a, c, g = result["A"], result["relative_c"], result["relative_g"]
    for i in range(4):
        require(c[i] > 0, "nonpositive relative thermal capacity")
        for j in range(4):
            if i != j:
                require(g[i][j] >= 0 and math.isclose(g[i][j], g[j][i], abs_tol=1e-12)
                        and math.isclose(c[i]*a[i][j], g[i][j], abs_tol=1e-12),
                        "nonreciprocal fitted conductance")
    baseline = result["baseline_A"]
    one_sided = [[base.NAMES[i], base.NAMES[j]] for i in range(4) for j in range(i+1, 4)
                 if (baseline[i][j] > 1e-12) != (baseline[j][i] > 1e-12)]
    require(one_sided == result["baseline_reciprocity"]["one_sided_edges"]
            and len(one_sided) == 4,
            "TNN baseline one-sided edge evidence mismatch")
    tight = result["training_only_tighter_capacity_sensitivity"]
    require(result["fit"]["near_lower_or_upper_capacity_bound"] == ["stator_tooth"]
            and tight["near_lower_or_upper_capacity_bound"] == ["stator_yoke", "stator_tooth"]
            and result["fit"]["capacity_bound"] == 100 and tight["capacity_bound"] == 10
            and result["baseline_training_sse"] <= result["fit"]["training_sse"]
            <= tight["training_sse"], "TNN capacity sensitivity evidence mismatch")
    # Deliberately omit stream descriptors, raw paths and measured trajectory samples.
    return {key: result[key] for key in (
        "relative_c", "baseline_reciprocity", "baseline_A", "fit",
        "training_only_tighter_capacity_sensitivity", "baseline_training_sse", "metrics",
        "test_transitions", "test_sample_weighted_rmse_C",
    )}


def _table(headers, rows):
    return ("<table><thead><tr>" + "".join(f"<th>{escape(str(x))}</th>" for x in headers)
            + "</tr></thead><tbody>" + "".join(
                "<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in row) + "</tr>"
                for row in rows) + "</tbody></table>")


def render_local_tnn_reciprocity(view):
    """Derived metrics only; no source plots, no trace points, no local path."""
    pooled = view["test_sample_weighted_rmse_C"]
    rmse = _table(["温度节点", "原独立正速率 RMSE (°C)", "互易约束 RMSE (°C)", "变化 (°C)"],
                  [[NODES[i], f"{pooled[0][i]:.5f}", f"{pooled[1][i]:.5f}",
                    f"{pooled[1][i]-pooled[0][i]:+.5f}"] for i in range(4)])
    b = view["baseline_A"]
    edges = []
    for left, right in view["baseline_reciprocity"]["one_sided_edges"]:
        i, j = base.NAMES.index(left), base.NAMES.index(right)
        edges.append([NODES[i]+" ↔ "+NODES[j], f"{b[i][j]:.8g}", f"{b[j][i]:.8g}"])
    edge_table = _table(["违反互易性的边", "Aij (1/s)", "Aji (1/s)"], edges)
    fit = view["fit"]
    tight = view["training_only_tighter_capacity_sensitivity"]
    caps = _table(["训练范围", *NODES, "训练残差平方和"], [
        ["独立正速率（无互易性）", "—", "—", "—", "—", f"{view['baseline_training_sse']:.8f}"],
        ["0.01–100", *[f"{x:.8f}" for x in view["relative_c"]], f"{fit['training_sse']:.8f}"],
        ["0.1–10（仅训练敏感性）", *[f"{x:.8f}" for x in tight["relative_c"]],
         f"{tight['training_sse']:.8f}"],
    ])
    per = []
    for pid in PROFILE_ROWS:
        item = view["metrics"][pid]
        for label, values in zip(("原基线", "互易约束"), item["rmse_C"], strict=True):
            per.append([pid, "验证" if pid == "4" else "测试", label, item["samples"],
                        *[f"{x:.5f}" for x in values]])
    per_table = _table(["Profile", "分区", "模型", "实测样本", *NODES], per)
    gap = max(item["independent_max_C"] for item in view["metrics"].values())
    return f"""<section id="local-tnn-reciprocity" class="local-paper-evidence">
<h2>TNN 实测温度：相对热容与互易条件独立验证</h2>
<p>论文 DOI: {source.DOI}；原始数据 DOI: {base.DATA_DOI}。
数据许可证 CC BY-SA 4.0；署名 Wilhelm Kirchgässner、Oliver Wallscheid、Joachim Böcker (2021)。
本面板仅展示本地复核的派生聚合结果，不加载或展示源数据及温度轨迹。</p>
<p><strong>不是作者 TNN 权重复现；完整论文、独立硬件、闭环控制和绝对热容辨识均未验收。</strong></p>
<ul><li>实测数据 1,330,816 行，69 个独立过程；65 个训练，验证 4，测试 60 / 62 / 74。</li>
<li>固定 60 s 训练窗口、0.5 s 相对采样、左保持；仅用初始实测温度，不进行后续目标反馈。</li>
<li>测试 {view['test_transitions']:,} 步；精确指数与独立级数最大差 {gap:.3g} °C。</li></ul>
<h3>独立正速率基线存在四条单向热边</h3>
<p>若 C_i&gt;0，互易热网络必须满足 C_i A_ij = C_j A_ji；单向正边与反向零边不可能同时满足。
这是对独立基线的约束检查，不是作者模型错误。</p>{edge_table}
<h3>施加互易约束后的实测留出误差</h3>{rmse}
<p>互易性约束仅使数值误差略变；精度接近并不代表热参数唯一或真实。</p>
<h3>相对热容（固定 C_PM=1）与边界敏感性</h3>{caps}
<p>宽范围拟合的定子齿触及下界；缩紧范围后定子轭与定子齿触及下界。
训练目标变化小但热容比例明显变化，不能宣称 SI 热容、热导及损耗已辨识。
更紧范围只做训练敏感性，不采用留出结果选择参数。</p>
<details><summary>按原始留出过程的 RMSE 聚合（°C）</summary>{per_table}</details>
<p>已核验本地代码、结果和内容寻址证据摘要。未读取受许可证约束的原始温度轨迹。</p>
<p><small>证据摘要 SHA-256: {EVIDENCE_SHA}<br>结果摘要 SHA-256: {RESULT_SHA}
<br>账本对象 SHA-256: {LEDGER_SHA}</small></p>
</section>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    fragment = render_local_tnn_reciprocity(load_tnn_reciprocity_projection(args.root))
    with args.out.open("x", encoding="utf-8") as handle:
        handle.write("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
                     "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                     "<title>TNN 本地互易验证</title><style>body{font:16px system-ui;"
                     "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
                     "margin:1rem 0}th,td{border:1px solid #ccc;padding:.45rem}th{background:#eee}"
                     "small{overflow-wrap:anywhere}</style><body>"+fragment+"</body></html>")


if __name__ == "__main__":
    main()
