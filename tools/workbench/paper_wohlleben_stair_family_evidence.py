"""Local aggregate whole-family Wohlleben evidence, not an original-model replay."""

import json
import math
from pathlib import Path

from benchmarks import wohlleben_stair_family as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = m.prior.DOI
RESULT_SHA = "308bb4089711a9b394880e4e6bf4e99e25de9245969b26d1f1c271e561a0cff8"
CODE_SHA = "914926996323c9d907cef8b4e1d02ed4061846d9b6b166cd58860793eebbbc02"
ROW_SHA = "eafc8d32b9dd875e901b3fb698c4aa1b9928961821396173c4e0b50dd8e60c98"


def load_wohlleben_stair_family_projection(
    result_path, result_sha, source_root, prior_result, manifest_row
):
    require(result_sha == RESULT_SHA, "reviewed Stair1 result required")
    require(document_hash(manifest_row) == ROW_SHA, "canonical Wohlleben row differs")
    m.exact_file(m.__file__, CODE_SHA)
    m.exact_file(m.prior.__file__, m.PRIOR_CODE_SHA)
    m.exact_file(prior_result, m.PRIOR_SHA)
    root = Path(source_root).absolute()
    m.prior.source_identity(root)
    m.test_source(root)
    raw = m.exact_file(result_path, RESULT_SHA)
    r = json.loads(raw)
    require(m.canonical(r) == raw, "noncanonical Stair1 result")
    require(
        r["doi"] == DOI
        and r["dataset"] == m.prior.DATASET
        and r["pdf_sha"] == m.prior.PDF_SHA
        and r["metadata_sha"] == m.prior.METADATA_SHA
        and r["prior_result_sha"] == m.PRIOR_SHA
        and r["prior_code_sha"] == m.PRIOR_CODE_SHA
        and r["assets"] == {n: p[3] for n, p in m.NEW_PINS.items()}
        and r["frozen_sha"] == m.sha(m.canonical(r["frozen_coefficients"]))
        and all(
            r[k] is False
            for k in (
                "new_family_fit_or_selection",
                "original_model_recovered",
                "original_split_recovered",
                "original_closed_loop_acceptance",
                "independent_hardware_acceptance",
            )
        ),
        "Stair1 source and scope identity differs",
    )
    test_names = sorted(n for n in m.NEW_PINS if n.startswith("output"))
    train_names = sorted(
        n for n in m.prior.PINS if n.startswith("output") and "_02" not in n
    )
    require(
        r["test_names"] == test_names and r["train_names"] == train_names,
        "family split differs",
    )
    metrics = r["source_metrics"]
    require(
        set(metrics) == set(test_names)
        and r["source_rows"] == 92994
        and all(
            x["rows"] == 15499
            and x["wrap_count"] == 0
            and x["schedule"]["beyond_count"] == 0
            and x["schedule"]["max_goal_diff_mA"] < 0.011
            for x in metrics.values()
        ),
        "Stair1 measurement summary differs",
    )
    expected = {
        (name, port, tr, branch, h)
        for name in test_names
        for port in m.PORTS
        for tr, branch in (
            [(None, "base")]
            + (
                [(t, k) for t in m.TRAIN for k in ("continuous", "discrete")]
                if "honey" in name
                else []
            )
        )
        for h in m.HORIZONS
    }
    rows = r["results"]
    keys = {(a["file"], a["port"], a["train"], a["branch"], a["horizon"]) for a in rows}
    require(
        len(rows) == len(keys) == 162
        and keys == expected
        and sum(x["windows"] for x in rows) == 36990
        and all(
            x["accepted"] == x["windows"] > 0
            and x["out_of_domain"] == 0
            and len(x["rmse"]) == 2
            and all(
                type(y) in (float, int) and math.isfinite(y) and y >= 0
                for y in x["rmse"]
            )
            for x in rows
        ),
        "Stair1 trajectory summary differs",
    )
    probes = r["compiler_probes"]
    require(
        len(probes) == 12
        and sum(p["probes"] for p in probes) == 7428
        and all(0 <= p["max_accel_abs"] < 1e-12 for p in probes),
        "Stair1 native probes differ",
    )
    groups = {}
    for a in rows:
        key = (
            "honey" if "honey" in a["file"] else "empty",
            a["port"],
            a["train"],
            a["branch"],
            a["horizon"],
        )
        groups.setdefault(key, []).append(a)
    result = []
    for (load, port, train, branch, h), vals in groups.items():
        require(len(vals) == 3, "Stair1 repeated-family coverage differs")
        result.append(
            {
                "load": load,
                "port": port,
                "train": train,
                "branch": branch,
                "h": h,
                "accepted": sum(v["accepted"] for v in vals),
                "failed": sum(v["out_of_domain"] for v in vals),
                "angle": [
                    min(v["rmse"][0] for v in vals),
                    max(v["rmse"][0] for v in vals),
                ],
                "speed": [
                    min(v["rmse"][1] for v in vals),
                    max(v["rmse"][1] for v in vals),
                ],
            }
        )
    return {"groups": result, "max_probe": max(p["max_accel_abs"] for p in probes)}


def render_local_wohlleben_stair_family(projected):
    ports = {"signed": "实测有符号", "goal": "目标", "raw": "原始未解码（负证）"}
    branches = {"base": "基线", "continuous": "加速度残差", "discrete": "速度残差"}
    loads = {"empty": "空载", "honey": "蜂蜜"}
    train = {None: "旧空载", "Stair_0": "Stair0", "Sine_0": "Sine0"}
    rows = []
    for g in projected["groups"]:
        a, b = g["angle"]
        c, d = g["speed"]
        rows.append(
            f"<tr><td>{loads[g['load']]}</td><td>{ports[g['port']]}</td>"
            f"<td>{train[g['train']]}</td><td>{branches[g['branch']]}</td>"
            f"<td>{g['h'] / 10:g}</td><td>{a:.6f}–{b:.6f}</td><td>{c:.6f}–{d:.6f}</td>"
            f"<td>{g['accepted']}/{g['failed']}</td></tr>"
        )
    return (
        '<section class="paper-evidence"><h4>Wohlleben Stair1 完整信号族独立留出</h4>'
        "<p>92994 条实测记录、六次轨迹、162 组条件、36990 个窗口；"
        "旧 Stair0/Sine0 的训练及残差参数先冻结，新 Stair1 没有重新拟合或选择。"
        "实测电流在本留出族没有无符号回绕；旧 Sine0 训练集中存在回绕，"
        "原始未解码端口的反例保留，不等同于作者错误或因果归因。</p>"
        "<p>7428 次 OEAL 加速度核对，最大差异 "
        f"{projected['max_probe']:.3g} rad/s²。10 rad/s 域保护失败为零；"
        "各行是三次实测重复的 RMSE 范围，非置信区间。未来实测电流外生回放，"
        "并非在线控制；Fig.3 的 Stair1 是原始物理模型图例，未恢复作者 Neweul/GPR "
        "及原始分组、未独立硬件验证。原证据面板保留。</p>"
        "<table><thead><tr><th>负载</th><th>电流端口</th><th>残差训练</th><th>模型</th>"
        "<th>窗口 s</th><th>角度 RMSE rad</th><th>速度 RMSE rad/s</th>"
        "<th>接受/失败</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></section>"
    )
