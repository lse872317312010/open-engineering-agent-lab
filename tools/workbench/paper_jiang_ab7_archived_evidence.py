"""Private fixed24 Jiang AB7 archive evidence; no model execution or trace rendering."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_jiang_fig7_evidence import HISTORICAL_SHA, MANIFEST_SHA, ROW_SHA
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/machines13110995"
RESULT_SHA = "13fd18781b8e8a996917ab5e2669e3f9e147858b8793842df363e570d80fd681"
RESULT_BYTES = 22030
ARCHIVE_SHA = "2663d50a29b5e8c598e0fbc3f109a9dbe0ac5e1a2ad1f2934a299b1c42b58458"
ARCHIVE_BYTES = 6182947
LEDGER_SHA = "3cfb18ccd81fff1a4790c23d444b3a8158b9e23ea13039c62681befcacaf4f9c"
RUNNER = "benchmarks/jiang_ab7_archived_scope.py"
RUNNER_SHA = "67e61477e695ac9ff201cc8eed7ea0ad429bafda05c73b99b7d9b4b5a08956d7"
MODES = ("standard", "printed", "corrected", "flux")
LABELS = {
    "standard": "常规",
    "printed": "印刷式",
    "corrected": "仅改R",
    "flux": "旋转磁链候选",
}
CASES = tuple(f"f{fs}_{m}" for fs in (10000, 2000, 1000) for m in MODES) + (
    "f2000_standard_1284", "f2000_standard_1285",
)


def load_jiang_ab7_archived_projection(result_path, result_sha, archive, historical, row, manifest):
    require(all(type(v) is dict and document_hash(v) == pin for v, pin in (
        (historical, HISTORICAL_SHA), (row, ROW_SHA), (manifest, MANIFEST_SHA),
    )), "canonical Jiang fixed24 identities differ")
    require(result_sha == RESULT_SHA, "reviewed Jiang AB7 aggregate required")
    p = Path(result_path).absolute()
    b = _file(p.parent, p.name).read_bytes()
    require(len(b) == RESULT_BYTES and _digest(b) == RESULT_SHA, "Jiang AB7 aggregate differs")
    r = json.loads(b)
    require((json.dumps(r, sort_keys=True, indent=2, allow_nan=False)+"\n").encode() == b,
            "Jiang AB7 canonical aggregate differs")
    p = Path(archive).absolute()
    require(p == p.resolve() and p.is_file() and p.stat().st_size == ARCHIVE_BYTES,
            "exact unlinked Jiang AB7 archive required")
    with p.open("rb") as f:
        raw = f.read(ARCHIVE_BYTES+1)
    require(len(raw) == ARCHIVE_BYTES and _digest(raw) == ARCHIVE_SHA,
            "Jiang AB7 archive identity differs")
    require(_digest(_file(ROOT, RUNNER).read_bytes()) == RUNNER_SHA, "Jiang AB7 runner differs")
    require(r["doi"] == DOI and r["schema"] == "oeal.jiang-ab7-archived-diagnostic/1"
            and r["runner_sha256"] == RUNNER_SHA and r["archive_sha256"] == ARCHIVE_SHA
            and r["ledger_sha256"] == LEDGER_SHA and r["total_rows"] == 54070
            and set(r["cases"]) == set(CASES)
            and {k for k,v in r["cases"].items() if v["window"] is None} ==
            {"f1000_standard", "f2000_standard_1285"}, "Jiang AB7 scope differs")
    return r


def render_local_jiang_ab7_archived(r):
    rows = r["cases"]
    text = [
        '<section class="local-paper-evidence" data-local-evidence="jiang-ab7-archived">',
        "<h4>Jiang · AB7 原生闭环历史账本与预测/跟踪误差核验</h4>",
        "<p>本地原AB7封存归档与Jiang账本：14条条件固速电气轨迹，54,070行完整保留记录，"
        "不是作者原始采样。已核验归档标识、账本和全部CSV内容哈希，"
        "独立按保存行重算相邻拍预测误差、已加载电压和一秒统计；本次不执行原模型、"
        "作者代码或任何求解器，不展示原始波形。400V母线、17A端点监测、"
        "370rpm/22极对为历史条件；实际额定电流峰值/RMS与母线/采样未知。</p>",
        f"<p>归档 <code>{ARCHIVE_SHA}</code><br>账本 <code>{LEDGER_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code><br>校验器 <code>{RUNNER_SHA}</code></p>",
        "<p>原AB7封存来源读数 Fig11(b) 蓝色<strong>给定</strong>，未重新核验原PDF：",
    ]
    for fs in (10000, 2000, 1000):
        x = r["source_reference"][str(fs)]
        lo, hi = x["archive_hypothesis_band_a"]
        text.append(f"{fs}Hz {x['archive_display_reference_a']:.6f}A（条件带"
                    f"[{lo:g},{hi:g}]A）；")
    text += [
        "此带是历史±0.5A参考假设，不是作者实测电流置信区间。Fig12下栏CR7.4与正文10/2kHz"
        "计时解释仍不一致。Eq13为上一拍同步预测减本拍采样的有符号均值；"
        "向量RMS与有符号均值分开，20ms预热后完整一秒统计，停止前缀不填零。</p>",
        "<table><thead><tr><th>Hz / 分支 / q给定A</th><th>保留拍</th><th>峰端点A</th>"
        "<th>发令/实载裁剪</th><th>signed d/q A</th><th>预测RMS A</th><th>跟踪RMS A</th>"
        "<th>平均q A</th><th>参考假设带内</th></tr></thead><tbody>",
    ]
    for k in CASES:
        x = rows[k]
        w = x["window"]
        text.append(
            f"<tr><td>{x['fs_hz']} / {LABELS[x['mode']]} / {x['reference_q_a']:g}</td>"
            f"<td>{x['ticks']}</td><td>{x['peak_a']:.6f}</td>"
            f"<td>{x['clips']}/{int(x['applied_clips'])}</td>"
        )
        if w is None:
            text.append('<td colspan="5">端点监测停止；无完整窗口统计</td></tr>')
        else:
            match = "是" if x["mean_q_within_reference_hypothesis"] else "否"
            text.append(
                f"<td>{w['signed_d_a']:.6f}/{w['signed_q_a']:.6f}</td>"
                f"<td>{w['forecast_rms_a']:.6f}</td><td>{w['tracking_rms_a']:.6f}</td>"
                f"<td>{w['current_q_a']:.6f}</td><td>{match}</td></tr>"
            )
    text += [
        "</tbody></table><p>1000Hz常规第二端点超过条件监测，1个裁剪字只发出尚未加载；"
        "2000Hz常规12.84A完成而12.85A第8端点停止。留存原独立参考差与线性极点，"
        "不重新积分，不将历史解析包络冒充本次验证。2kHz磁链候选预测RMS较小，"
        "但10kHz印刷式比常规差；1kHz印刷分支平均q显著低于给定。"
        "这些是条件模型反例，不是作者错误、实物过流或原论文闭环数值验收。"
        "无独立硬件结论，保持历史四门槛与先前Fig7/13/15证据不变。</p></section>",
    ]
    return "".join(text)
