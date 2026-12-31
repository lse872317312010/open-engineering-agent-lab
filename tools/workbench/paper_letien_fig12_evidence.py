"""Private restored Le Tien Fig12 exact archival receipt, no source replay."""
import io
import json
import math
import zipfile
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

# Exact archive and source identities; archived and current runner are distinct.
# ruff: noqa: E501
ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/iros.2008.4651049"
ROW_SHA = "545cbd7735979b1e0876400f0fa381cb03c7d979b4d7662a7436e577e436e9d8"
MANIFEST_SHA = "bfc14e503e983b76bbd90ebc10fef142b09528d296d70ff70e4b0f651ad84b94"
HISTORICAL_SHA = "c8a7746a68c566c49dfaf62a5278d1f081cd4367208475f9c8035b80db367106"
PDF_SHA = "1e30d6505df0dcaf8c68d7fefc80a8f96ff0a5275c1636b6f4a429b9a044646f"
ARCHIVE_SHA = "cf22ebde75428980f5ce44fa79122fdaa022d9389ed61a6a2f49d0cf9aff2d28"
PATCH_SHA = "3bb5624e0663ace5a5dca3f7600bb52fcd31223c7d2a41f84189803bb6e4af9f"
RESULT_SHA = "504d2f91d478464a5769ac400302a455169050b49e5f73fb895d29c1a1f69635"
ARCHIVED_RUNNER_SHA = "9836bb02baf8e7063d7fa4ea3c36a846ad5149205123665cfdebb2ade1a027ca"
CURRENT_RUNNER_SHA = "25b231465df45b1fc6eef113f815815d553b0279d0b7e2a7e31582aa801b8956"
PINS = {
    "benchmarks/classic_letien_fig12.py": CURRENT_RUNNER_SHA,
    "docs/classic-letien-fig12.md": "8550de0855f95283eecb25db628db9b95c60bbba0d8cc5022fd7e5c333cb7c65",
}


def _number(v):
    return type(v) in (float, int) and math.isfinite(v)


def _interval(pair, signed=False):
    require(type(pair) is list and len(pair) == 2 and all(_number(v) for v in pair)
            and pair[0] <= pair[1] and (signed or pair[0] >= 0), "invalid display interval")


def load_letien_fig12_projection(archive, archive_sha, row, manifest):
    old = [x for x in classic_inventory()[0] if x.get("id") == "6.4"]
    require(type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA
            and len(old) == 1 and document_hash(old[0]) == HISTORICAL_SHA
            and old[0]["source_artifact_sha256"] == PDF_SHA,
            "Le Tien canonical/historical identity differs")
    require(archive_sha == ARCHIVE_SHA, "exact reviewed Le Tien archive required")
    p = Path(archive).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 8476 and _digest(raw) == ARCHIVE_SHA, "Le Tien archive differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require({i.filename: i.file_size for i in z.infolist()} == {
            "letien-fig12.patch": 12390, "letien-result.json": 16849, "LETIEN-SHA256.txt": 170,
        } and len(z.infolist()) == 3, "Le Tien archive inventory differs")
        patch_bytes, result_bytes, sums = [
            z.read(name) for name in ("letien-fig12.patch", "letien-result.json", "LETIEN-SHA256.txt")]
    require(_digest(patch_bytes) == PATCH_SHA and _digest(result_bytes) == RESULT_SHA
            and sums.decode().splitlines() == [
                f"{PATCH_SHA}  letien-fig12.patch", f"{RESULT_SHA}  letien-result.json"],
            "Le Tien archived receipt identity differs")
    chunk = patch_bytes.split(b"diff --git ")[1]
    src = chunk[chunk.index(b"\n+++ "):].split(b"\n@@", 1)[1]
    archived_runner = b"".join(x[1:]+b"\n" for x in src.splitlines() if x.startswith(b"+"))
    require(_digest(archived_runner) == ARCHIVED_RUNNER_SHA,
            "Le Tien prior archived numerical runner differs")
    for rel, digest in PINS.items():
        require(_digest(_file(ROOT, rel).read_bytes()) == digest,
                "Le Tien current reviewed implementation differs")
    r = json.loads(result_bytes)
    require((json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == result_bytes
            and r["schema"] == "oeal.classic-letien-fig12-display/1"
            and r["doi"].lower() == DOI and r["source_sha256"] == PDF_SHA
            and r["time_grid_seconds"] == [2.2, 7.4, 521]
            and r["metric_scope"] == "PDF display paths; not original time series; separate experiment runs"
            and r["hardware_acceptance"] is False and r["original_experiment_reproduction"] is False,
            "Le Tien reviewed aggregate scope differs")
    panels = r["panels"]
    require([x["joint"] for x in panels] == list(range(1,8)), "Le Tien axis inventory differs")
    for a in panels:
        for name in ("uncompensated","observer"):
            v = a[name]
            require(v["coverage"] == 521 and v["late_display_window"]["coverage"] == 91,
                    "Le Tien display coverage differs")
            for metrics in (v,v["late_display_window"]):
                _interval(metrics["rms_interval_deg"])
                _interval(metrics["peak_interval_deg"])
                _interval(metrics["signed_mean_interval_deg"],signed=True)
            require(0 <= v["subdivision_rms_difference_deg"] < 1e-5,
                    "Le Tien subdivision sensitivity differs")
        require(a["observer_rms_separated_lower"] is True
                and a["observer"]["rms_interval_deg"][1] < a["uncompensated"]["rms_interval_deg"][0],
                "Le Tien display separation differs")
    require([x["joint"] for x in panels if x["observer"]["late_display_window"]
             ["signed_mean_interval_deg"][1] < 0] == [2,3],
            "Le Tien negative late-window means differ")
    return r


def render_local_letien_fig12(r):
    def interval(v):
        return f"[{v[0]:.5f}, {v[1]:.5f}]"

    parts = [
        '<section class="local-paper-evidence" data-local-evidence="letien-fig12">',
        "<h4>Le Tien · Fig12七轴点到点位置误差（原冻结凭证）</h4>",
        "<p>恢复精确旧审计ZIP、数值JSON、原运行器补丁并核验现行代码、"
        "历史目录及其PDF摘要。旧与现行运行器仅来源验证和CLI防覆盖/核验差异，"
        "不是本次重跑；PDF原件字节本次未重新取得或核验。"
        "Fig7–9周期稳态、单轴条件观察器和连续能量反例的历史证据单独保留。</p>",
        "<p>蓝色无摩擦补偿、红色观察器补偿，7轴×2曲线；"
        "2.2–7.4s各521点为共同显示网格，不是原始控制时钟。"
        "16/64三次曲线细分、保留各可见交点，半PDF点及10%纵尺度敏感性形成显示区间，"
        "非统计置信区间。两条曲线来自不同实验，不能配对逐点作差。</p>",
        "<table><thead><tr><th>轴</th><th>无补偿RMS °</th><th>观察器RMS °</th>"
        "<th>无补偿峰值 °</th><th>观察器峰值 °</th>"
        "<th>6.5–7.4s观察器有符号均值 °</th></tr></thead><tbody>",
    ]
    for a in r["panels"]:
        u, o = a["uncompensated"], a["observer"]
        parts.append(f"<tr><td>{a['joint']}</td>"
                     f"<td>{interval(u['rms_interval_deg'])}</td><td>{interval(o['rms_interval_deg'])}</td>"
                     f"<td>{interval(u['peak_interval_deg'])}</td><td>{interval(o['peak_interval_deg'])}</td>"
                     f"<td>{interval(o['late_display_window']['signed_mean_interval_deg'])}</td></tr>")
    parts += [
        "</tbody></table><p>7/7观察器RMS显示区间低于无补偿，但轴2、3在晚窗口"
        "有符号均值仍为负。晚窗口各91显示点，不是已知稳态片段。"
        "作者报告纯摩擦模型补偿因终点极限环无法用于该运动，"
        "该失败轨迹未提供，不补造或当成零误差。</p>",
        "<p>原七轴MIMO控制器增益、实际关节扭矩/传感器尺度、"
        "采样时钟、原始记录和失败轨迹缺失；不推出Eq18修正、"
        "全系统无源性、安全性、闭环原实验复现或硬件验证。"
        "不公开矢量路径/PDF/机器路径，不改变原四级门槛。</p></section>",
    ]
    return "".join(parts)
