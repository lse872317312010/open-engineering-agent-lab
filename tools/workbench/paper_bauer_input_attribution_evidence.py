"""Private two-record Bauer input attribution panel; no source CSV parsing/replay."""

import hashlib
import io
import json
import zipfile
from pathlib import Path

from benchmarks import bauer_lubricant_input_attribution as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = m.DOI.lower()
ROW_SHA = "feef343ed17db45e7bb5fbe37417466930d282c9b62e38369acb3f142fb3afac"
MANIFEST_SHA = "e4fb29bc32fdc0b20e9e019d957e81ec00c7aa175a23734d927d05d4fb85271b"
RESULT_SHA = "64a5a05603ff343aea3623127682d3a164edf9d5099f6b668113c07a8930142d"
CODE_SHA = "a4e533599f798ee2965b74b50cc3cf9b6752c8d94a5b0950e7bafed92bf9c19b"
SOURCE_SHA = "0b1bbd6eb1430bc511d3f42881432b90a4dfc7a6aaeeb0c256d373523dc9a5fa"
ENTRY = "benchmarks/bauer_lubricant_input_attribution.py"


def validate(r):
    require(
        r["doi"].lower() == DOI
        and r["schema"] == "oeal.bauer-lubricant-input-attribution/1"
        and r["runner_sha256"] == CODE_SHA
        and r["runtime_pins"] == m.PINS
        and r["dataset_doi"] == "10.18419/DARUS-5015"
        and r["dataset_version"] == "1.0"
        and r["dataset_license"] == "CC BY 4.0"
        and r["registry_sha256"] == m.v.REGISTRY_SHA
        and r["archive_pin"] == list(m.ARCHIVE)
        and r["selected_heatup_file_count"] == 2
        and r["measured_housing_is_observer_input"] is True
        and all(
            r[k] is False
            for k in (
                "full_eight_log_replayed",
                "original_table_II_reproduced",
                "actual_friction_law_recovered",
                "original_kalman_reproduced",
                "independent_hardware",
            )
        ),
        "Bauer reviewed source/attribution scope differs",
    )
    require([v["file_id"] for v in r["records"]] == list(m.IDS), "Bauer selected file set differs")
    for rec in r["records"]:
        require(
            rec["source_sha256"] == m.v.FILES[rec["file_id"]][4]
            and rec["period_s"] == 0.025
            and rec["rows"] == 86401
            and rec["measured_intervals"] == 86400
            and [v["mode"] for v in rec["modes"]] == ["model", "luenberger"],
            "Bauer selected source/cadence differs",
        )
        for a, n in zip(rec["modes"], (3, 4), strict=True):
            require(
                len(a["component_contributions"]) == n
                and ("housing_measurement_delta" in a["component_contributions"]) == (n == 4)
                and a["native_affine_component_advances"] == 86400 * n
                and a["exact_zoh_reference_advances"] == 172800
                and a["direct_native_actual_state_probes"] == 32
                and a["max_exact_zoh_parity_K"] < 1e-6
                and a["max_direct_native_parity_K"] < 1e-8
                and a["exact_zoh_component_anchor_and_initial_endpoint_max_K"] < 1e-6
                and a["heat_omitted_same_other_inputs_metrics"]["mae_K"][0]
                > a["full_measured_input_metrics"]["mae_K"][0],
                "Bauer attribution component or negative scope differs",
            )
    return r


def load_bauer_input_attribution_projection(path, result_sha, archive, catalog_row, manifest_row):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Bauer lubricant source row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Bauer input attribution aggregate required")
    p = Path(path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 25636 and _digest(raw) == RESULT_SHA, "Bauer aggregate bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Bauer aggregate",
    )
    for rel, pin in (m.PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, rel).read_bytes()) == pin, "reviewed Bauer source/code differs")
    m.v.base.verify_native()
    with zipfile.ZipFile(io.BytesIO(m.v.exact(archive, *m.ARCHIVE))) as z:

        def get(name, size, digest):
            members = [x for x in z.infolist() if x.filename == m.PREFIX + name]
            require(
                len(members) == 1 and members[0].file_size == size,
                "reviewed archive member inventory differs",
            )
            b = z.read(members[0])
            require(_digest(b) == digest, "reviewed source member differs")
            return b

        get("registry.json", 24681, m.v.REGISTRY_SHA)
        for fid in m.IDS:
            _, _, size, md5, digest, _, _ = m.v.FILES[fid]
            require(
                hashlib.md5(get(f"{fid}.csv", size, digest)).hexdigest() == md5,
                "official selected file MD5 differs",
            )
    return validate(r)


def render_local_bauer_input_attribution(r):
    validate(r)
    out = [
        '<section class="local-paper-evidence" data-local-evidence="bauer-input-attribution">',
        "<h4>Bauer 润滑温度 · 两组实际升温记录的初值/测量输入贡献</h4>",
        "<p>DaRUS-5015 v1.0 CC BY4.0，原作者arXiv文字，未取得会议VOR字节。"
        "仅核验381729、381730两原CSV及registry，不重跑既有8文件或−10K初值分支。"
        "每组86400个实际25ms左保持区间，共172800。实测摩擦转矩×速度替代未知拟合摩擦律。</p>",
        f"<p>私有原资料ZIP <code>{m.ARCHIVE[1]}</code><br>源说明 <code>{SOURCE_SHA}</code>"
        f"<br>代码 <code>{CODE_SHA}</code><br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>相对于记录初始实测环境温度，线性叠加初始齐次响应、实测热输入、环境温度变化，"
        "Luenberger另外接受实测壳体温度反馈。各项是选定坐标下的计算K增量，"
        "不是独立物理传热通道或零温参考；壳体通道是传感器反馈，不是额外热功率。"
        "下表2160s润滑温度贡献；环境项负值可能来自反馈分解。"
        "以同一实测壳温/环境/初值仅省略热功率是算法条件反事实，不是真实停机或无功率实验。</p>",
        "<table><thead><tr><th>文件/模型</th><th>齐次初值 K</th><th>热输入 K</th>"
        "<th>环境输入 K</th><th>实测壳温输入 K</th><th>润滑MAE完整→省略热 K</th>"
        "</tr></thead><tbody>",
    ]
    for rec in r["records"]:
        for a in rec["modes"]:
            c = a["component_contributions"]
            h = c.get("housing_measurement_delta")
            hval = "—" if h is None else f"{h['end_K'][0]:.6f}"
            out.append(
                f"<tr><td>{rec['file_id']}/{a['mode']}</td>"
                f"<td>{c['initial']['end_K'][0]:.6g}</td>"
                f"<td>{c['measured_heat']['end_K'][0]:.6f}</td>"
                f"<td>{c['ambient_delta']['end_K'][0]:.6f}</td><td>{hval}</td>"
                f"<td>{a['full_measured_input_metrics']['mae_K'][0]:.6f}→"
                f"{a['heat_omitted_same_other_inputs_metrics']['mae_K'][0]:.6f}</td></tr>"
            )
    out += [
        "</tbody></table>",
        "<p>开环实际热贡献8.185/20.346K；观测器热贡献仅.132/.336K，"
        "但实测壳温反馈贡献6.594/18.180K。保留不利结果：两记录完整输入时"
        "观测器润滑MAE均高于开环；省略热输入仍使观测器误差增加，"
        "只是比开环增幅小，不证明摩擦模型准确或壳体可独立预测。</p>",
        "<p>1209600仿射分量推进，691200独立精确ZOH完整/省热对照，128实际状态原生探针，"
        "各分量独立ZOH锚点及齐次终点核验。非每个区间直接RK4，不新拟合或执行八文件。"
        "原Table II的实现与统计权重、原拟合摩擦律、Kalman及完整论文/新硬件验收"
        "仍未确认。</p></section>",
    ]
    return "".join(out)
