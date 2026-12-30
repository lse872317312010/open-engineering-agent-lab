"""Private exact Hu Fig15 vector/archived DFT aggregate, no image or raw trace."""

import json
from pathlib import Path

from benchmarks import hu_fig15_vector_archive as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = b.DOI
RESULT_SHA = "e46c98a6df83daba29bc0fc06b60173e59c455d428d7471abeb584688eac4a0a"
CODE_SHA = "dc285497fa40ebe0441dfd370e749aa65faf9cf0e22f14e807487a64aed5f3e0"
ROW_SHA = "7277f2d041fe05ee2ae5e2233f304862ad116179627bfdca576bb2a4beafadf6"


def load_hu_fig15_vector_projection(result_path, result_sha, pdf_path, archive_root, manifest_row):
    require(result_sha == RESULT_SHA, "reviewed Hu Fig15 result required")
    require(document_hash(manifest_row) == ROW_SHA, "canonical Hu fixed24 manifest row differs")
    require(b.sha(Path(b.__file__).read_bytes()) == CODE_SHA, "reviewed Hu Fig15 runner differs")
    b.source(Path(pdf_path).absolute())
    b.archive(Path(archive_root).absolute())
    p = Path(result_path).absolute()
    raw = b.exact(p, (25396, RESULT_SHA))
    r = json.loads(raw)
    require(
        b.encode(r) == raw
        and r["schema"] == "oeal.hu-fig15-vector-archive/1"
        and r["doi"] == DOI
        and (r["pdf_bytes"], r["pdf_sha"], r["pdf_text_sha"]) == (*b.PDF, b.PDF_TEXT[1])
        and r["archive_sha"] == b.ARCHIVE[1]
        and r["archive_manifest_sha"] == b.MANIFEST[1]
        and r["archive_member_hashes"] == [list(x) for x in b.TRACES]
        and r["runner_sha"] == CODE_SHA
        and r["accepted_manuscript_personal_use_only"] is True
        and r["caption_prose_vs_display_ambiguity"] is True
        and all(
            r[k] is False
            for k in (
                "source_figure_reconstructed",
                "raster_rendered",
                "old_native_simulation_rerun",
                "actual_author_spectrum_known",
                "actual_author_time_waveform_known",
                "hardware_acceptance",
                "scientific_acceptance",
            )
        ),
        "reviewed Hu Fig15 evidence scope differs",
    )
    rows = r["selected_frequency_comparisons"]
    readable = [x for x in rows if x["status"] == "vector_display_interval"]
    peaks = r["display_peak_comparisons"]
    require(
        len(rows) == 48
        and len(readable) == 42
        and sum(x["status"] == "unresolved_plot_floor" for x in rows) == 3
        and sum(x["status"] == "unresolved_visible_support" for x in rows) == 3
        and sum(x["narrow_overlap"] is True for x in readable) == 6
        and sum(x["wide_overlap"] for x in readable) == 19
        and len(peaks) == 8
        and sum(x["archive_peak_amplitude_overlap"] for x in peaks) == 3
        and all(x["archive_peak_frequency_overlap"] for x in peaks)
        and all(
            x["archive_peaks_strict"] and x["display_wide_intervals_strict"]
            for x in r["peak_rank"].values()
        )
        and len(r["archived_dft_check"]) == 4
        and all(
            x["samples"] == 211
            and x["frequencies"] == 301
            and x["independent_dft_max_abs_A_per_V"] < 1e-12
            for x in r["archived_dft_check"].values()
        ),
        "reviewed Hu Fig15 evidence inventory differs",
    )
    return r


def render_local_hu_fig15_vector(r):
    peaks = r["display_peak_comparisons"]
    max_dft = max(x["independent_dft_max_abs_A_per_V"] for x in r["archived_dft_check"].values())
    bands = "".join(
        f"<tr><td>{p['m']}/{p['side']:+d}</td>"
        f"<td>{p['center_db']:.3f}</td><td>{p['archive_peak_db']:.3f}</td>"
        f"<td>{'相交' if p['archive_peak_amplitude_overlap'] else '不相交'}</td>"
        f"<td>{'相交' if p['archive_peak_frequency_overlap'] else '不相交'}</td></tr>"
        for p in peaks
    )
    return (
        '<section class="local-paper-evidence" data-local-evidence="hu-fig15-vector-archive">'
        "<h4>Hu FSCD · Fig.15 源显示与既有频率实验</h4>"
        "<p>12页接受稿仅限个人使用；本地原文精确锁定。原图不分发、不重构、不生成栅格。"
        "旧 AB R3 报告和其 SHA 清单已锁定，独立提取四个原有数值时间记录与频率记录的摘要。"
        "未执行历史 HTML，未恢复整个原始账本，未重跑物理模型。</p>"
        "<p>原文 Fig.15 文字描述注入20V的电流响应，而相邻矢量图显示有符号频率和分贝数值刻度；"
        "轴标题为轮廓，非可提取文本。沿用此前 R3 频率读法作条件比较，"
        "不认定为作者实测频谱、原始电流响应或实际传递函数。</p>"
        "<p>历史条件分支：n=4、m=1–4、Ts=200µs、Th=50µs、10kHz、K=.3、αA=.2。"
        "注入起点2ms及持续时间、0.03Wb磁链为历史假设。四组211拍、301频率格；"
        f"从历史电流增量独立DFT最大幅值差{max_dft:.3e} A/V。</p>"
        "<p>48个预定频点：42个可读，3个图底截尾、3个缺失支持；窄区间6/42，宽区间19/42相交，"
        "23个宽区间失配保留。矢量线宽、坐标锚与横向窗口的不确定度非测量误差。</p>"
        "<table><thead><tr><th>m/频率符号</th><th>显示峰值 dB</th><th>历史峰值 dB</th>"
        "<th>宽幅值区间</th><th>宽近峰频率范围</th></tr></thead><tbody>"
        + bands
        + "</tbody></table>"
        "<p>两侧显示峰值 m1&lt;m2&lt;m3&lt;m4，宽区间与历史排序一致。幅值仅3/8相交；"
        "8/8历史峰值落在宽近峰显示频率范围内，非原连续频响峰值或精确峰频。"
        "原始ADC、母线、端电压注入时刻、作者频谱、完整闭环及独立硬件均未确认；保留失配、不重新调参。"
        "</p></section>"
    )
