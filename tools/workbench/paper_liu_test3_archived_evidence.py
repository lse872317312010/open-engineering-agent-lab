"""Private frozen Test3 archive comparison, with no native replay."""
import hashlib
import json
from pathlib import Path

from benchmarks import liu_test3_archived_receipt as b
from oeal.ir import document_hash
from tools.workbench.paper_he_table4_excitation_evidence import table
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = b.DOI
ROW_SHA = "d4ac8cec65caf94d9cca342d1e888ba6c7ecff99a814b7c76a3a51122e6a72fb"
MANIFEST_SHA = "68f19f9d1a841274b08c58a688c4024b019156bc61cfb9792881658294a8e0b5"
HISTORICAL_SHA = "0e4a2110c99fc39dba204742275371c17861c593130f82e779c5255399383c3f"
RESULT_SHA = "dcdc06b1475e020fdd3ceef75391f71e906ad1f7a879983f34f25bed4dd98601"
CODE_SHA = "b01b41aa6e2ee40affeb79d2632f3a45839e8ea32ad990802c0128af82884ad1"


def pinned(path, desc):
    p = Path(path).absolute()
    f = p
    require(f.resolve() == f and f.is_file() and f.stat().st_size == desc[0],
            "exact unlinked Liu archive and size required")
    digest = hashlib.sha256()
    remaining = desc[0]
    with f.open("rb") as stream:
        while remaining:
            chunk = stream.read(min(remaining, 1024 * 1024))
            require(bool(chunk), "incomplete Liu archive")
            digest.update(chunk)
            remaining -= len(chunk)
        require(not stream.read(1), "oversized Liu archive")
    require(digest.hexdigest() == desc[1], "exact Liu archive differs")


def load_liu_test3_archived_projection(path, digest, track, source, display, row, manifest, hist):
    require(
        all(type(v) is dict and v.get("doi") == DOI and document_hash(v) == h
            for v, h in ((row, ROW_SHA), (manifest, MANIFEST_SHA), (hist, HISTORICAL_SHA))),
        "Liu Test3 canonical fixed24 identity differs",
    )
    require(digest == RESULT_SHA, "reviewed Liu Test3 aggregate required")
    p = Path(path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 22644 and _digest(raw) == RESULT_SHA, "Liu Test3 aggregate differs")
    require(
        _digest(_file(b.ROOT, "benchmarks/liu_test3_archived_receipt.py").read_bytes()) == CODE_SHA,
        "Liu Test3 reviewed runner differs",
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI and r["runner_sha256"] == CODE_SHA
        and r["archive_sha256"] == b.ZIP[1] and r["source_wrapper_sha256"] == b.SOURCE[1]
        and r["display_wrapper_sha256"] == b.DISPLAY[1] and r["source_pdf_sha256"] == b.PDF
        and r["display_result_sha256"] == b.DISPLAY_RESULT
        and r["display_receipt_sha256"] == b.DISPLAY_RECEIPT
        and r["new_native_steps"] == 0
        and all(r[k] is False for k in (
            "full_grid_digest_recomputed", "prior_archive_code_executed",
            "original_numerical_acceptance", "independent_hardware",
        ))
        and [(v["mode"], v["branch"]) for v in r["rows"]] ==
        [("average", x) for x in b.AVG_BRANCHES] + [("switched", x) for x in b.SW_BRANCHES],
        "Liu Test3 scope differs",
    )
    for mode, (_, _, ledger, result) in b.RECORDS.items():
        require(r["ledger_identities"][mode]["ledger_id"] == ledger
                and r["ledger_identities"][mode]["result_sha256"] == result,
                "Liu Test3 historical ledger binding differs")
    # Whole-byte pins bind the reviewed member contents; do not decompress/replay raw streams.
    for f, desc in ((track, b.ZIP), (source, b.SOURCE), (display, b.DISPLAY)):
        pinned(f, desc)
    return r


def render_local_liu_test3_archived(r):
    rows = []
    witness = []
    primary = [v for v in r["rows"] if v["primary"]]
    for v in r["rows"]:
        g = v["display_comparisons"]
        d = v["diagnostics"]
        rows.append([
            v["mode"], v["branch"], "主要" if v["primary"] else "替代条件",
            f'{v["recorded_peak_deg"]:.6f} / {v["displayed_table_peak_deg"]:.2f}',
            f'{v["recorded_settle_s"]:.6f} / {v["displayed_table_settle_s"]:.2f}',
            f'{int(g[0]["peak_in_display"])}/{int(g[1]["peak_in_display"])}',
            f'{int(g[0]["settling_in_display"])}/{int(g[1]["settling_in_display"])}',
            v["recorded_dq_magnitude_gt4_ticks"],
        ])
        witness.append([
            v["mode"], v["branch"], d["retained_rows"], d["adjacent_pairs"],
            d["fully_covered_flux_pairs"], d["gate_rows"], d["complete_sampled_carriers"],
            f'{d["max_residual"]["flux_V"]:.3g}', f'{d["max_residual"]["momentum_Nm"]:.3g}',
        ])
    return (
        '<section class="local-paper-evidence" data-local-evidence="liu-test3-archived">'
        "<h4>Liu CTA Test3 · 历史全时程凭证与留存样本独立核验</h4>"
        "<p>本次加载三份私有归档的完整字节指纹与冻结聚合、审计代码指纹；"
        "不解压或展示历史原始流，不重跑原生仿真或旧审计。原审计逐条核对CSV与ledger、"
        "源Fig/Table显示凭证；旧代码未执行。历史证据不是本次新仿真。</p>"
        f"<p>轨迹归档 <code>{r['archive_sha256']}</code><br>"
        f"源PDF（内层） <code>{r['source_pdf_sha256']}</code><br>"
        f"显示聚合（内层） <code>{r['display_result_sha256']}</code><br>"
        f"审计聚合 <code>{RESULT_SHA}</code></p>"
        f"<p>平均模型 ledger <code>{r['ledger_identities']['average']['ledger_id']}</code><br>"
        f"开关模型 ledger <code>{r['ledger_identities']['switched']['ledger_id']}</code></p>"
        "<p>历史条件：0–19s，5µs，3→0.5N·m@13s，J×1.5、磁链×.9、B×2；"
        "每分支3,800,000周期。6平均、3开关分支；其中3平均为Fig2电流或5s字面周期替代条件，"
        "不混入主要6项。开关历史采用100µs载波、20个5µs控制时拍；作者实际更新相位未知。</p>"
        + table(["历史模型", "控制分支", "身份", "峰值° 历史/源", "稳定时间s 历史/源",
                 "峰值窄/宽", "时间窄/宽", "dq幅值>4A历史计数"], rows)
        + "<p>4A铭牌峰值/RMS约定未知，不能等同超额定或保护失效。"
        "主要6项峰值源打印舍入0/6、时间4/6。源显示区间0.35/0.60pt笔迹孔径，"
        "不是统计置信区间；峰值窄1/6、宽4/6，时间窄/宽各4/6。"
        "改进STA两模型峰值与稳定时间均未进入宽显示范围，仍未匹配。</p>"
        + table(["模型", "分支", "留存点", "相邻对", "完整磁链覆盖对", "门状态行",
                 "完整载波", "磁链残差V", "动量残差N·m"], witness)
        + f"<p>主要{len(primary)}项和替代3项的历史摘要与留存峰值/时间见证相符；"
        "但每个开关分支有1相邻对缺完整门覆盖，不能纳入磁链核验。"
        "开关边沿的梯形积分仅近似，平均与开关残差不作同精度比较。"
        "全网格摘要指纹是历史记录，未重新计算；缺失样本不能独立验证所有峰值或最后越界。"
        "本次新增原生步数0；历史门槛不变，原论文完整数值/独立硬件均未验收。</p></section>"
    )
