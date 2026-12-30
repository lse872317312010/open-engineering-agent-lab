"""Additional historical Katz cross-block source-data evidence, no measured heat."""

import json
import subprocess
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
TITLE = "A Low Cost Modular Actuator for Dynamic Robots"
SOURCE_URL = "https://sce.nau.edu/capstone/projects/ME/2021/20F09_ExoskeletonActuator/Documents/1057343368-MIT.pdf"
PDF_SHA = "be6bf4780645b138c1a32fda45fb207ce1546ded4b8f7e6d3d7f326ea47ad8d1"
CODE = "benchmarks/classic_katz_cross_block.py"
CODE_SHA = "762a4c25ccad77f064c78a8b691b4badc470b1920fb7d675b5faf7ca8b241507"
THERMAL_CODE = "benchmarks/classic_katz_measured_thermal.py"
THERMAL_SHA = "ba25d5c69de58d00723b2d3bc744cdfdcab3a8ab82c1f3e486148475d8b3acfa"
RESULT_SHA = "59ac66ee9e0882cc8e2549f48a9eeab9a5a19303eac56d56d562830306420819"
COMMIT = "de121f7d1f2b97f93e59c13f808778333ce42d49"
TREE = "6c3d319b470ea7500a9cc9cc5c844f1584b876b0"
PINS = {
    "README.txt": "68ef72e5f8b9cd35ec98f2f4a56822b516bb3475dcdd56b57b91c339a2bf5cfd",
    "ex8_emap_raw.csv": "c6b5fea82d6ff438903ee2eff99c66e2af761a643cbdf1bc6e22fa5189fe68fd",
    "get_motor_performance.m": "de6a958a7e4e39131740e6be0e5945b68a1a5d6ce8b757f08f64bee72da37742",
    "lookup.mat": "1ad6b79e55b40e719572b64961db1729650643ac25cf47927c6d5bcc19307e85",
    "motor_tester.m": "44d109c2ac9a414f1044b8856410778e72d0af899936010fcfe0e3b3d252c4c6",
}


def load_katz_cross_block_projection(result_path, result_sha, historical_row, author_repo=None):
    require(
        historical_row.get("id") == "8.3"
        and historical_row.get("title") == TITLE
        and historical_row.get("source_pointer") == SOURCE_URL
        and historical_row.get("source_artifact_sha256") == PDF_SHA,
        "Katz historical identity differs",
    )
    require(
        _digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Katz cross-block benchmark differs"
    )
    require(
        _digest(_file(ROOT, THERMAL_CODE).read_bytes()) == THERMAL_SHA,
        "Katz underlying thermal benchmark differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Katz cross-block aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Katz cross-block aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["author_commit"] == COMMIT
        and r["author_tree"] == TREE
        and r["author_source_pins"] == PINS
        and r["historical_thesis_pdf_sha256"] == PDF_SHA
        and r["historical_thesis_pdf_supplied_this_run"] is False
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Katz cross-block source/acceptance identity differs",
    )
    rows = r["rows"]
    require(
        r["raw_rows"] == 67320
        and r["reset_row_1indexed"] == 33589
        and len(rows) == 6
        and [a["supported"] for a in rows] == [4352, 2632, 4, 5190, 2838, 3]
        and sum(a["native_thermal_intervals"] for a in rows) == 25410,
        "Katz cross-block conditions differ",
    )
    checked = False
    if author_repo is not None:
        from benchmarks.classic_katz_measured_thermal import verify_author

        checkout = Path(author_repo).absolute()
        require(checkout.resolve() == checkout, "linked Katz author checkout")
        try:
            pins = verify_author(checkout)
        except (OSError, subprocess.CalledProcessError, ValueError):
            raise ValueError("Katz actual source differs") from None
        require(pins == PINS, "Katz actual author source differs")
        checked = True
    return dict(report=r, code_sha=CODE_SHA, result_sha=result_sha, local_author_checked=checked)


def render_local_katz_cross_block(p):
    rows = p["report"]["rows"]
    status = (
        "本次面板已重新核验作者本地数据/代码"
        if p["local_author_checked"]
        else "本次面板未重读作者数据/代码"
    )
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Katz 2018 经典8.3 · 跨记录块留出补充</h4>",
        "<p>追加既有时序热回放，不替换其入口或结果；绑定同一历史学位论文身份，"
        f"本次未重新提供论文 PDF。{status}，"
        "已绑定实际原作者数据运行结果与补充代码。</p><dl>",
        f"<dt>历史论文 SHA-256</dt><dd><code>{PDF_SHA}</code></dd>",
        f"<dt>实际跨块代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>底层原生热回放代码 SHA-256</dt><dd><code>{THERMAL_SHA}</code></dd>",
        f"<dt>实际聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>作者 commit / tree</dt><dd><code>{COMMIT}</code> / <code>{TREE}</code></dd>",
    ]
    for name, digest in PINS.items():
        parts.append(f"<dt>{_h(name)} SHA-256</dt><dd><code>{digest}</code></dd>")
    parts.extend(
        [
            "</dl><p>67320原始行，第33589行时间重置。两块分别20256/21380唯一时间戳；"
            "先计算电压×电流及扭矩×速度再按重复时间戳平均。只用另一整块训练，"
            "五个最近邻中须至少3个处于归一化半径1内（严格小于），预测取训练邻居中位数。"
            "不使用留出功率拟合，不外推；重复邻居不视为独立抽样，标志语义未知。</p>",
            "<table><thead><tr><th>留出块</th><th>匹配尺度 Nm/rad·s⁻¹/V</th>"
            "<th>支持时刻/总数</th><th>支持比率%</th><th>支持点|扭矩|95分位 Nm</th>"
            "<th>最近邻母线中位差 V</th><th>训练唯一时刻数</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a in rows:
        scale = "/".join(str(v) for v in a["scale"])
        parts.append(
            f"<tr><td>{a['held_block']}</td><td>{scale}</td>"
            f"<td>{a['supported']}/{a['total']}</td>"
            f"<td>{100 * a['supported'] / a['total']:.3f}</td>"
            f"<td>{a['supported_abs_torque_p95_Nm']:.3f}</td>"
            f"<td>{a['nearest_bus_abs_delta_median_V']:.3f}</td>"
            f"<td>{a['training_unique_used']}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>紧扭矩/速度尺度下可比点多在约零扭矩；"
            "仍有约1.82V母线中位差。加入0.5V母线尺度后，双方向只剩4/3个时刻，"
            "没有连续支持的正时间区间，不能声称广泛跨工况验证。</p>",
            "<h4>留出误差 · 不是同源查表训练误差</h4>",
            "<table><thead><tr><th>留出块/尺度</th><th>训练邻居输入功率MAE W</th>"
            "<th>净功率代理MAE W</th><th>查表共同子集数</th>"
            "<th>同子集训练邻居MAE W</th><th>同子集作者表MAE W</th></tr></thead><tbody>",
        ]
    )
    for a in rows:
        scale = "/".join(str(v) for v in a["scale"])
        parts.append(
            f"<tr><td>{a['held_block']}/{scale}</td>"
            f"<td>{a['input_power']['mae_W']:.3f}</td><td>{a['net_proxy']['mae_W']:.3f}</td>"
            f"<td>{a['author_lookup_common_subset_count']}</td>"
            f"<td>{a['train_only_on_author_subset']['mae_W']:.3f}</td>"
            f"<td>{a['author_lookup_on_same_subset']['mae_W']:.3f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>作者查表只在同一支持且严格域内的子集比较，"
            "其生成不具备本次训练/留出隔离，故不是独立留出证据。"
            "稀疏母线匹配组误差样本数不足，不能用其小误差替代覆盖门槛。</p>",
            "<h4>同时间区间条件热功率代理（不是测温）</h4>",
            "<p>仅连续支持区间逐段25°C初始化，Rθ=1.23K/W、Cθ=32J/K。"
            "比较训练预测净功率与实际测功机电输入减轴功率代理；不填空缺，不跨记录块。</p>",
            "<table><thead><tr><th>留出块/尺度</th><th>连续段</th><th>支持时长 s</th>"
            "<th>预测代理能量 J</th><th>实际代理能量 J</th><th>原生积分步</th></tr></thead><tbody>",
        ]
    )
    for a in rows:
        scale = "/".join(str(v) for v in a["scale"])
        energy = (
            f"{a['predicted_net_energy_J']:.3f}</td><td>{a['actual_net_proxy_energy_J']:.3f}"
            if a["thermal_segments"]
            else "无连续区间</td><td>无连续区间"
        )
        parts.append(
            f"<tr><td>{a['held_block']}/{scale}</td><td>{a['thermal_segments']}</td>"
            f"<td>{a['matched_duration_s']:.3f}</td><td>{energy}</td>"
            f"<td>{a['native_thermal_intervals']}</td></tr>"
        )
    maxerror = max(a.get("max_native_exact_K", 0.0) for a in rows)
    parts.append(
        "</tbody></table><p>25410原生积分步，107选点独立全量距离核对精确一致；"
        f"独立仿射输入热参考最大差{maxerror:.3e}K。"
        "数据未测真实绕组温度，热功率分配、测量校准和实际热状态未知。"
        "<strong>原文完整科学及独立硬件门槛未通过。</strong></p></div>"
    )
    return "".join(parts)
