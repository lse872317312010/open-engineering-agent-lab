"""Private OLTEM derived source profile matching panel; no raw or model replay."""
import argparse
import itertools
import json
import os
from html import escape
from pathlib import Path

from benchmarks import oltem_source_profile_fingerprint as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RESULT_SHA = "36627d826efb36ab8e4f7f030c4c9268a1a69b6d33fc0376cd8dab16280e950a"
RECEIPT_SHA = "8aeb10eeac2f35e6f9210ac4fe2f51bff84d09dd14e374190de7be6e2513d5a5"
ENTRY_SHA = "e5c3dff056d916ebc94ddd75244d31913699399013ad8138fcc286b4000e7f3d"
ROOT = Path(__file__).resolve().parents[2]


def _json(root, name, size, digest):
    raw = _file(root, name).read_bytes()
    require(len(raw) == size and _digest(raw) == digest, "OLTEM summary identity mismatch")
    obj = json.loads(raw)
    require(type(obj) is dict and source.encode(obj) == raw, "noncanonical OLTEM JSON")
    return obj


def load_oltem_source_fingerprint_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted OLTEM receipt identity")
    root = Path(os.path.abspath(root))
    receipt = _json(root, "receipt.json", 273, RECEIPT_SHA)
    result = _json(root, "result.json", 248128, RESULT_SHA)
    entry = _file(ROOT, "benchmarks/oltem_source_profile_fingerprint.py")
    parser = _file(ROOT, "benchmarks/f_tnn_real_data.py")
    require(Path(source.__file__).resolve() == entry
            and _digest(entry.read_bytes()) == result["entry_sha256"] == ENTRY_SHA
            and Path(source.thermal.__file__).resolve() == parser
            and _digest(parser.read_bytes()) == source.BASE_ENTRY_SHA
            and receipt == {"result_sha256": RESULT_SHA, "source_pdf_sha256": source.PDF_SHA,
                            "source_data_sha256": source.thermal.DATA_SHA256},
            "OLTEM entry/parser/receipt identity mismatch")
    require(result["doi"] == source.DOI and result["source_pdf_sha256"] == source.PDF_SHA
            and result["source_pdf_bytes"] == source.PDF_BYTES
            and result["source_fig12_rgb_sha256"] == source.IMAGE_SHA
            and result["data_doi"] == source.thermal.DATA_DOI
            and result["data_sha256"] == source.thermal.DATA_SHA256
            and result["source_paper_license"] == "CC BY 4.0"
            and result["data_license"] == "CC BY-SA 4.0"
            and result["all_profile_count"] == 69 and result["all_sample_count"] == 1330816
            and result["candidate_matching_unique_under_guards"] is True
            and all(result[k] is False for k in ("author_profile_ids_explicit",
                    "author_model_weights_available", "author_train_validation_split_known",
                    "original_numerical_reproduction", "hardware_acceptance")),
            "OLTEM source/scientific scope mismatch")
    segments = result["source_fingerprint_segments"]
    require(len(segments) == 3 and result["candidate_profiles"] == [60, 62, 74]
            and result["candidate_profile_rows"] == 63904, "OLTEM profile inventory mismatch")
    rows = []
    for i, (seg, profile, samples) in enumerate(zip(segments, [60, 62, 74],
                                                 [14543, 25600, 23761], strict=True)):
        guards = seg["display_length_guard_samples"]
        nominal = seg["nominal_all_69_candidate_scores"]
        variants = seg["variants"]
        require(seg["segment_index"] == i and seg["candidate_profile"] == profile
                and seg["candidate_length"] == samples and seg["candidate_length_in_guard"] is True
                and guards[0] <= samples <= guards[1] and len(nominal) == 69
                and len({x["profile"] for x in nominal}) == 69 and len(variants) == 27
                and {(tuple(v["green_threshold"]), v["x_shift_px"], v["y_shift_px"])
                     for v in variants} == set(itertools.product(source.GREEN, source.SHIFT,
                                                                  source.SHIFT)),
                "OLTEM segment or registration variant mismatch")
        row = [i+1, profile, samples, f"{guards[0]:.1f}–{guards[1]:.1f}"]
        for key, top, winner, margin in (
                ("pm_discovery_score", "pm_top_two", "pm_winner_ids", "pm_min_runner_margin_C"),
                ("stator_corroboration_score", "stator_top_two", "stator_winner_ids",
                 "stator_min_runner_margin_C")):
            ordered = sorted(nominal, key=lambda x: x[key])
            gaps = [v[top][1][key]-v[top][0][key] for v in variants]
            require(ordered[0]["profile"] == profile and seg[winner] == [profile]
                    and all(v[top][0]["profile"] == profile for v in variants)
                    and min(gaps) == seg[margin] and min(gaps) > 0,
                    "OLTEM registration winner or separator gap mismatch")
            row.extend(["27/27", f"{ordered[0][key]:.3f} / {ordered[1][key]:.3f}",
                        f"{min(gaps):.3f}"])
        rows.append(row)
    metric = result["reported_metrics"]
    prior = result["prior_measured_baseline_context"]
    require(metric["figure12"] == {"mse_C2": list(source.FIG12_MSE),
                                  "maximum_C": list(source.FIG12_MAX)}
            and metric["table3"] == json.loads(json.dumps(source.TABLE3))
            and metric["same_split_and_run_for_fig12_table3_verified"] is False
            and prior["reviewed_baseline_summary_sha256"] == source.BASELINE_SHA
            and prior["prior_test_transitions"] == 63901
            and prior["training_split_and_model_equal_to_oltem_verified"] is False,
            "OLTEM metric comparability scope mismatch")
    return {"rows": rows, "metric": metric, "prior": prior}


def _table(headers, rows):
    def cells(tag, values):
        return "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)
    return ("<div style='overflow-x:auto'><table><thead><tr>"+cells("th", headers)
            +"</tr></thead><tbody>"+"".join("<tr>"+cells("td", row)+"</tr>" for row in rows)
            +"</tbody></table></div>")


def render_local_oltem_source_fingerprint(view):
    profiles = _table(["片段", "推断 ID", "样本数", "图宽保护", "PM唯一", "PM最佳/次优 RMSE (°C)",
                       "PM最小分离 (°C)", "定子唯一", "定子最佳/次优 RMSE (°C)",
                       "定子最小分离 (°C)"], view["rows"])
    m, prior = view["metric"], view["prior"]
    data = [["Fig12 OLTEM", *m["figure12"]["mse_C2"]],
            ["Table3 OLTEM", *m["table3"]["OLTEM"][0]]]
    for name, values in zip(prior["prior_baseline_order"],
                            prior["prior_baseline_sample_weighted_mse_C2"], strict=True):
        data.append([name, *(f"{v:.3f}" for v in values)])
    metrics = _table(["报告/独立基线 (°C²)", "PM", "定子轭", "定子齿", "绕组"], data)
    maxes = _table(["报告最大绝对误差 (°C)", "PM", "定子轭", "定子齿", "绕组"],
                   [["Fig12 OLTEM", *m["figure12"]["maximum_C"]],
                    *[[name, *values[1]] for name, values in m["table3"].items()]])
    return f"""<section id="local-oltem-source-fingerprint" class="local-paper-evidence">
<h2>OLTEM：真实温度数据与原图三段的身份指纹</h2>
<p>DOI {source.DOI}，论文 CC BY 4.0。温度数据 Wilhelm Kirchgässner、Oliver Wallscheid、
Joachim Böcker，DOI {source.thermal.DATA_DOI}，CC BY-SA 4.0。</p>
<p><strong>推断 ID 60/62/74，不是作者元数据，也不是作者模型复现或硬件验收。</strong></p>
<p>69个原始运行档案、1,330,816条真实测量记录，全部参加排序，无长度前置筛选。
每个片段用3种绿色墨迹阈值、3种横向及3种纵向注册偏移（−2/0/+2px）共27组；
排除图例及模糊竖向墨迹，按归一化位置最近原始样本评分。PM负责发现，三个定子通道
评分均值独立佐证（并非统计独立数据集）。图宽保护是可见分隔位置的样本数范围。</p>
{profiles}
<p>三段共63,904条原始样本。27/27表示本次有限保护变化下唯一，不证明全局图像不确定性。
图中可见墨迹受预测线遮挡。这里仅显示排名和聚合数值，不读取或嵌入原图、原始轨迹。</p>
<h3>原文及先前独立基线的上下文 MSE</h3>{metrics}
<p>先前独立正速率/互易速率模型在上述候选档案有63,901个转换点（排除三个初态）。
作者8:2训练/验证划分、预处理、权重和随机种子未知；不同训练协议，不能公平直接比较，
不能据此声称本实验复现或优于作者。Fig12与Table3是否同一次测试未证实。</p>
<h3>作者报告最大绝对误差保留</h3>{maxes}
<p>Table3中完整OLTEM的MSE均最低，但部分其他模型的节点最大误差更低。
不改写作者报告，不推断作者错误，不训练或重放模型。</p>
<p><small>PDF SHA-256：{source.PDF_SHA}<br>数据 SHA-256：{source.thermal.DATA_SHA256}<br>
结果 SHA-256：{RESULT_SHA}<br>收据 SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    view = load_oltem_source_fingerprint_projection(args.root)
    html = render_local_oltem_source_fingerprint(view)
    with args.out.open("x", encoding="utf-8") as f:
        f.write("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
                "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                "<title>OLTEM 本地证据</title><style>body{font:16px system-ui;"
                "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
                "margin:1rem 0}th,td{border:1px solid #ccc;padding:.4rem}th{background:#eee}"
                "small{overflow-wrap:anywhere}</style><body>"+html+"</body></html>")


if __name__ == "__main__":
    main()
