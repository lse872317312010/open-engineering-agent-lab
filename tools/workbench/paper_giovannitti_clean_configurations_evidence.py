"""Private exact workbook aggregate, no workbook decoding, optimizer or replay."""

import json
from pathlib import Path

from benchmarks import giovannitti_clean_configurations as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = b.DOI
ROW_SHA = "ab787f71f61e65d912b3f4859d3e9e83044f82e3454816b9d7726aab7ca4c2ce"
MANIFEST_SHA = "1c2bf88e52c7bd02c880147db5309a22ccd40285f3bd20f5a3be5fc39b61db5d"
RESULT_SHA = "12e59c8ed49399b9abd5f7a2dadee7e1c6791283265ac291c67564aeeecac0c2"
CODE_SHA = "3a60f30249615531bc48b3ff69e58ff6e6bb40cec07c5cb54ef9cced4e2095ae"


def load_giovannitti_clean_projection(result_path, result_sha, source, row, manifest):
    require(
        type(row) is dict
        and document_hash(row) == ROW_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA,
        "Giovannitti reviewed catalog/manifest differs",
    )
    require(result_sha == RESULT_SHA, "Giovannitti reviewed clean aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(
        len(raw) == 19281 and _digest(raw) == RESULT_SHA, "Giovannitti reviewed aggregate differs"
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "Giovannitti canonical clean aggregate differs",
    )
    require(
        r["doi"] == DOI
        and r["source_commit"] == b.COMMIT
        and r["source_tree"] == b.TREE
        and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == b.PINS
        and r["source_sha256"] == {k: v[1] for k, v in b.SOURCES.items()}
        and r["source_git_blob_sha1"] == {k: v[2] for k, v in b.SOURCES.items()}
        and r["new_native_dynamic_steps"] == 0
        and r["simulation_record_scope_only"]
        and all(
            r[k] is False
            for k in (
                "workbook_label_to_paper_backlash_confirmed",
                "any_exact_amplitude_match",
                "original_numerical_acceptance",
                "independent_hardware",
                "original_optimizer_replayed",
                "noise_comparisons_replayed",
            )
        ),
        "Giovannitti reviewed source/diagnostic scope differs",
    )
    require(
        _digest(_file(b.ROOT, "benchmarks/giovannitti_clean_configurations.py").read_bytes())
        == CODE_SHA,
        "Giovannitti reviewed runner differs",
    )
    require(len(b.pinned(source)) == 13, "Giovannitti exact source subset differs")
    require(
        r["workbook_count"] == 11
        and r["new_workbooks"] == 10
        and r["prior_reference_workbook"] == 12
        and r["source_paper_positive_backlash_levels"] == 10
        and r["source_paper_noise_only_no_backlash_evaluation_reported"] is True
        and [q["workbook_id"] for q in r["rows"]] == list(b.IDS)
        and all(q["rows"] == 2401 and q["common_lag_rows"] == 2197 for q in r["rows"]),
        "Giovannitti reviewed workbook inventory differs",
    )
    return r


def render_local_giovannitti_clean(r):
    parts = [
        '<section class="local-paper-evidence" '
        'data-local-evidence="giovannitti-clean-configurations">',
        "<h4>Giovannitti · 11份洁净作者工作簿的固定时钟与形态诊断</h4>",
        "<p>核验EUPL-1.2作者精确Git commit、13个blob（11份洁净工作簿、"
        "LICENSE与README）、冻结聚合和代码。本面板不解析工作簿或重跑拟合。"
        "旧Speeddata12仅作固定锚点，另10份新源记录；不执行旧30拟合或15噪声族。"
        "均2401条、0–4.8s、2ms；单位按论文100rps条件解释，无逐文件背隙、"
        "工况、载荷或实际硬件标签。来源为仿真元数据，不等于独立物理配置。</p>",
        "<p>论文10个正背隙水平，另有零背隙纯噪声评价；11份洁净文件与10个"
        "正水平的数量本身不构成冲突。六种样本幅值定义（相对100rps正峰、"
        "负峰幅值、绝对峰、半峰峰值、中位基线正峰/绝对峰）与Table2十个正理论A"
        "在0.00005rps刊印保护内均无匹配，最近差0.0004rps。"
        "无唯一文件到δ映射，不按文件编号、幅值排名或拟合新多项式推定真实背隙。</p>",
        "<p>共同2197起始样本的固定半周期反号与整周期同号比较；"
        "所有11份记录更支持归档.2/.4s，而非打印.204/.408s。"
        "这不是论文实际实验时钟的裁决。</p>",
        "<table><thead><tr><th>文件编号</th><th>正峰/绝对峰 rps</th>"
        "<th>半重复.2/.204 RMS</th><th>整重复.4/.408 RMS</th>"
        "<th>同网格相关</th><th>相位不敏感谱距</th></tr></thead><tbody>",
    ]
    for q in r["rows"]:
        a = q["amplitudes"]
        v = q["lag_rms_rps"]
        parts.append(
            f"<tr><td>{q['workbook_id']}</td>"
            f"<td>{a['positive_peak_rps']:.3f}/{a['absolute_peak_rps']:.3f}</td>"
            f"<td>{v['notebook_antirepeat']:.6f}/{v['paper_antirepeat']:.6f}</td>"
            f"<td>{v['notebook_repeat']:.6f}/{v['paper_repeat']:.6f}</td>"
            f"<td>{q['fixed_grid_correlation']:.5f}</td>"
            f"<td>{q['phase_invariant_fft_unit_magnitude_l2_distance']:.6f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>同网格绝对幅值归一化与旧12号的相关不同，可能部分来自初相位；"
            "无移时拟合。固定前2400点去均值（12个名义整周期，舍弃最后边界点不宣称重复），"
            "单侧DFT内部频点√2能量加权、单位L2谱距。固定17样本循环移位及2.3倍幅值"
            "反例距3.13e−16；十份新记录谱距.02105–.23043。"
            "拒绝同一有限窗口仅经比例/循环移位的精确假设，不代表任意物理时移、"
            "特定物理模态或背隙参数改变；边界、非周期性和不同未知工况仍未辨明。"
            "无真实背隙标定、原生动力学、原论文指标或独立硬件验收。</p></section>",
        ]
    )
    return "".join(parts)
