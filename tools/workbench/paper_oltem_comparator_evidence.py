"""Private numeric OLTEM comparator evidence; no source images/raw data output."""
import hashlib
import json
from math import isfinite
from pathlib import Path

from benchmarks import oltem_comparator_profiles as source
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require
from tools.workbench.paper_oltem_source_fingerprint_evidence import _table

DOI = "10.3390/ai6080173"
RESULT_SHA = "a79cf7ada37311a3336c8acdc6688035c8765eb2d427e08c300e997f97a3fc5d"
ENTRY_SHA = "5d5e6ae8bd7a75bd0d3367810c648cab3aca99b51de83f444a6e6802335cc039"
HISTORICAL_ROW_SHA = "5d858e40b2cc57276e6e1b73c68f7bb6646fbd0c6035b360b4cd41636b707ebc"
MANIFEST_ROW_SHA = "8826060526ce909ba5829e2ef1dbc334b69986524b9906f22265d0cf6bb0c3f0"
ROOT = Path(__file__).resolve().parents[2]


def _bind(row, manifest):
    require(
        row.get("doi") == DOI and document_hash(row) == HISTORICAL_ROW_SHA
        and manifest.get("doi") == DOI and document_hash(manifest) == MANIFEST_ROW_SHA,
        "canonical OLTEM fixed24/raw manifest row differs",
    )


def _file_digest(path, expected_size, expected_sha):
    """Hash a constrained regular operator-local input, without retaining its data."""
    p = Path(path).absolute()
    require(p.resolve() == p and p.is_file() and p.stat().st_size == expected_size,
            "exact OLTEM local input path/size mismatch")
    h = hashlib.sha256()
    count = 0
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            count += len(block)
            require(count <= expected_size, "OLTEM input grew during hash")
            h.update(block)
    require(count == expected_size and h.hexdigest() == expected_sha,
            "exact OLTEM local input digest mismatch")


def _validate(r):
    require(
        r["doi"] == DOI and r["source_pdf_sha256"] == source.prior.PDF_SHA
        and r["source_data_sha256"] == source.data_reader.DATA_SHA256
        and r["source_data_doi"] == source.data_reader.DATA_DOI
        and r["source_data_license"] == "CC BY-SA 4.0"
        and r["prior_fig12_result_sha256"] == source.PRIOR_RESULT
        and r["prior_fig12_profiles"] == [60, 62, 74]
        and r["all_profile_count"] == 69 and r["all_sample_count"] == 1330816
        and r["runner_sha256"] == ENTRY_SHA
        and all(r[k] is False for k in (
            "author_training_split_known", "author_weights_available",
            "exact_source_samples_or_metric_aperture_verified",
            "full_paper_acceptance", "hardware_acceptance",
        )), "OLTEM evidence source or scope mismatch",
    )
    entries = r["source_comparator_results"]
    require([v["figure"] for v in entries] == [14, 16, 17], "OLTEM figure identity mismatch")
    for v in entries:
        f = source.FIGURES[v["figure"]]
        require(
            v["label"] == f["label"] and v["source_rgb_sha256"] == f["sha"]
            and v["source_rgb_size"] == list(f["size"])
            and v["candidate_profiles"] == [60, 62, 74]
            and v["matches_prior_fig12_candidates"] is True
            and v["printed_mse_C2"] == list(f["mse"])
            and v["printed_max_abs_scalar"] == list(f["max"])
            and len(v["table3_scalar_matches"]) == 8
            and all(x is True for x in v["table3_scalar_matches"])
            and v["max_abs_pm_printed_unit"] == ("C2" if v["figure"] == 17 else "C"),
            "OLTEM figure source, printed metric or unit mismatch",
        )
        sections = v["source_figure_segments"]
        require(len(sections) == 3, "OLTEM segment count mismatch")
        for i, (s, pid) in enumerate(zip(sections, (60, 62, 74), strict=True)):
            require(
                s["segment"] == i and s["variant_count"] == 27
                and s["pm_candidate_ids"] == s["stator_candidate_ids"] == [pid]
                and s["common_unique_id"] == pid
                and len(s["visible_columns_min"]) == 4
                and all(type(n) is int and n >= 40 for n in s["visible_columns_min"])
                and all(isfinite(s[k]) and s[k] > 0 for k in (
                    "pm_min_runner_margin_C", "stator_min_runner_margin_C",
                )), "OLTEM guard summary mismatch",
            )


def load_oltem_comparator_projection(
    result_path, result_sha, source_pdf, source_csv, prior_result, historical_row, manifest_row,
):
    _bind(historical_row, manifest_row)
    require(result_sha == RESULT_SHA, "untrusted OLTEM result identity")
    _file_digest(source_pdf, source.prior.PDF_BYTES, source.prior.PDF_SHA)
    _file_digest(source_csv, 300061411, source.data_reader.DATA_SHA256)
    _file_digest(prior_result, 248128, source.PRIOR_RESULT)
    for mod, digest in (
        (source, ENTRY_SHA), (source.prior, source.PRIOR_CODE),
        (source.data_reader, source.prior.BASE_ENTRY_SHA),
    ):
        p = ROOT / "benchmarks" / Path(mod.__file__).name
        require(Path(mod.__file__).resolve() == p and p.is_file()
                and source.sha(p.read_bytes()) == digest,
                "reviewed OLTEM entry/parser mismatch")
    raw = source.exact(result_path, 7265, RESULT_SHA)
    r = json.loads(raw)
    require(type(r) is dict and source.encode(r) == raw, "noncanonical OLTEM result")
    _validate(r)
    return r


def render_local_oltem_comparator(r):
    _validate(r)
    segments, metrics = [], []
    for v in r["source_comparator_results"]:
        figure = f"Fig.{v['figure']} {v['label']}"
        for s in v["source_figure_segments"]:
            segments.append([
                figure, s["segment"]+1, s["common_unique_id"],
                "27/27", "27/27", min(s["visible_columns_min"]),
                f"{s['pm_min_runner_margin_C']:.3f}", f"{s['stator_min_runner_margin_C']:.3f}",
            ])
        metrics.append([figure, *v["printed_mse_C2"], *v["printed_max_abs_scalar"], "8/8"])
    return (
        "<section id='local-oltem-comparator' class='local-paper-evidence'>"
        "<h2>OLTEM：原图对照与消融组的真实温度档案身份核对</h2>"
        f"<p>DOI <a href='https://doi.org/{DOI}'>{DOI}</a>。"
        "数据集 Wilhelm Kirchgässner、Oliver Wallscheid、Joachim Böcker，"
        "DOI 10.34740/KAGGLE/DSV/2161054，CC BY-SA 4.0。</p>"
        "<p>Fig.14 CNN-RNN、Fig.16 去SC-SE、Fig.17 去增强损耗模块。"
        "69组原始档案、1,330,816条真实测量样本参与完整排序；"
        "9片段 × 27图像保护变化 = 243组，PM与三定子通道分别排序。"
        "每组图像校准不同，绿色参考线部分被预测线遮挡，未补齐缺失墨迹。"
        "全部支持同一顺序60/62/74，与此前Fig.12推断档案一致。"
        "这是档案身份的图示佐证，不是作者明示元数据或独立新实验。</p>"
        + _table(["原图", "片段", "推断ID", "PM唯一", "定子唯一", "最少参考列",
                  "PM分离°C", "定子分离°C"], segments)
        + "<h3>Table3 与印刷指标的逐项数值核对</h3>"
        + _table(["原图", "MSE PM", "MSE轭", "MSE齿", "MSE绕组",
                  "最大PM", "最大轭", "最大齿", "最大绕组", "标量一致"], metrics)
        + "<p>24/24标量与Table3对应条目一致。Fig.17 PM最大误差图注6.3°C²，"
        "Table3单位°C；保留单位差异，不猜测作者意图。此前Fig.12与Table3完整模型"
        "数值差异仍保留，不据此证明同一次测试、同训练/验证划分、预处理、"
        "权重或误差计算时间窗一致。无逐样本误差复现，不宣称完整论文或硬件验收。"
        "只显示聚合证据，不发布源图、真实数据行、坐标流或预测轨迹。</p>"
        f"<p><small>PDF SHA-256: {source.prior.PDF_SHA}<br>"
        f"CSV SHA-256: {source.data_reader.DATA_SHA256}<br>"
        f"Fig.12 SHA-256: {source.PRIOR_RESULT}<br>"
        f"结果 SHA-256: {RESULT_SHA}<br>代码 SHA-256: {ENTRY_SHA}</small></p></section>"
    )
