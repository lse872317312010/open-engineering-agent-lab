"""Private aggregate exact author Liu LPTN and notebook diagnostics."""

import json
import math
from pathlib import Path

from benchmarks import frontier_liu_lptn as lptn
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = lptn.DOI.lower()
ENTRY = "benchmarks/frontier_liu_lptn.py"
ROOT = Path(lptn.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "5005bd431ee718cf4be958d55170eaba9132a22a7f82168b488c92e80e823663"


def _json(raw):
    def unique(items):
        obj = {}
        for key, val in items:
            require(key not in obj, "duplicate Liu LPTN JSON key")
            obj[key] = val
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Liu LPTN JSON",
    )
    return obj


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def load_liu_lptn_projection(result_path, result_sha, source_root, catalog_row):
    """Verify exact reviewed aggregate and source bytes, no data parsing/replay."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Liu LPTN result identity required")
    e = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and e is not None
        and e["path"] == ENTRY,
        "catalog does not bind reviewed Liu LPTN entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(e["sha256"] == code_sha, "reviewed Liu LPTN entrypoint bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Liu LPTN aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == lptn.DOI
        and r["repo"] == lptn.REPO
        and r["commit"] == lptn.COMMIT
        and r["source_sha256"] == {k: v[2] for k, v in lptn.PINS.items()}
        and SHA.fullmatch(r["compiler_sha"])
        and r["source_period_assumed_s"] == 1
        and all(
            r[k] is False
            for k in (
                "source_clock_timestamp_available",
                "source_vor_bytes_recovered",
                "source_lstm_weights_recovered",
                "original_closed_loop_acceptance",
                "independent_hardware_acceptance",
            )
        ),
        "Liu LPTN source/run/scope identity differs",
    )
    root = Path(source_root).absolute()
    require(root.is_dir() and root.resolve() == root, "linked or invalid Liu LPTN source root")
    lptn.source_identity(root)
    rows = r["rows"]
    require(
        r["samples"] == 97725
        and len(rows) == 16
        and sum(x["rows"] for x in rows) == r["samples"]
        and r["train_profiles"] == list(lptn.TRAIN)
        and r["test_profiles"] == list(lptn.TEST) == [6, 15]
        and r["excluded_profiles"] == list(lptn.EXCLUDED) == [14]
        and sum(x["source"]["compiler_probes"] for x in rows) == 1284,
        "Liu LPTN profile/split evidence differs",
    )
    for i, a in enumerate(rows):
        src = a["source"]
        require(
            a["profile"] == i
            and type(a["rows"]) is int
            and a["rows"] > 0
            and 0 <= src["saved_max_abs_C"] < 1e-12
            and 0 <= src["compiler_max_abs_C"] < 1e-12
            and 0 <= src["energy_balance_max_W"] < 1e-10
            and 0 < src["compiler_probes"] < 100
            and all(
                len(src[k]) == 3 and all(_num(x) and x >= 0 for x in src[k])
                for k in ("rmse", "max_error", "saved_truth_rmse_C")
            )
            and all(
                math.isclose(x, y, abs_tol=1e-12)
                for x, y in zip(src["rmse"], src["saved_truth_rmse_C"], strict=True)
            )
            and set(a["branches"]) == {"duplicate_d", "feedback", "speed_exponent_raw"},
            "Liu LPTN source replay evidence differs",
        )
        for b in a["branches"].values():
            require(
                len(b["rmse"]) == 3
                and all(_num(x) and x >= 0 for x in b["rmse"])
                and _num(b["max_vs_source_C"])
                and b["max_vs_source_C"] >= 0,
                "Liu LPTN alternative branch differs",
            )
    z = r["scaling"]
    scalers = z["scalers"]
    require(
        z["pure_q_low_d_count"] == 7
        and z["wrong_current_rms_A"] > 49
        and z["wrong_current_max_abs_A"] == 311.76
        and set(scalers)
        == {*(f"input:{x}" for x in lptn.INPUTS), *(f"target:{x}" for x in lptn.TARGETS)}
        and sum(
            x["global_min"] != x["train_min"] or x["global_max"] != x["train_max"]
            for x in scalers.values()
        )
        == z["changed_global_scalers"]
        == 9
        and sum(x["test_outside_train"] > 0 for x in scalers.values())
        == z["test_changed_train_scalers"]
        == 2
        and sum(x["excluded_outside_train"] > 0 for x in scalers.values())
        == z["excluded_changed_train_scalers"]
        == 7
        and scalers["input:rotor_est"]["test_outside_train"] == 40
        and scalers["target:rotor"]["test_outside_train"] == 22,
        "Liu LPTN preprocessing summary differs",
    )
    changed = []
    for k, a in scalers.items():
        require(
            all(_num(a[n]) for n in ("global_min", "global_max", "train_min", "train_max"))
            and a["global_min"] <= a["train_min"] < a["train_max"] <= a["global_max"]
            and a["outside_train"] == a["test_outside_train"] + a["excluded_outside_train"]
            and a["test_outside_train"] >= 0
            and a["excluded_outside_train"] >= 0,
            "Liu LPTN scaler bounds differ",
        )
        if a["outside_train"]:
            changed.append(dict(name=k, **a))
    skip = z["skip_zero_residual_scaling"]
    for t, i in (
        ("rotor", "rotor_est"),
        ("active_wind", "active_wind_est"),
        ("stator", "stator_est"),
    ):
        a = skip[t]
        tar, inp = scalers["target:" + t], scalers["input:" + i]
        gain = (tar["global_max"] - tar["global_min"]) / (inp["global_max"] - inp["global_min"])
        bias = tar["global_min"] - gain * inp["global_min"]
        require(
            math.isclose(a["gain"], gain, abs_tol=1e-12)
            and math.isclose(a["bias_C"], bias, abs_tol=1e-12)
            and 0 <= a["heldout_rms_C"] <= a["heldout_max_abs_C"],
            "Liu LPTN normalized skip coordinate summary differs",
        )
    require(
        skip["active_wind"]["heldout_max_abs_C"] > 12
        and rows[15]["branches"]["duplicate_d"]["max_vs_source_C"] > 15,
        "Liu LPTN adverse replay summary differs",
    )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        source_hashes=r["source_sha256"],
        compiler_sha=r["compiler_sha"],
        samples=r["samples"],
        rows=rows,
        train=r["train_profiles"],
        test=r["test_profiles"],
        excluded=r["excluded_profiles"],
        wrong_current_rms=z["wrong_current_rms_A"],
        wrong_current_max=z["wrong_current_max_abs_A"],
        pure_q=z["pure_q_low_d_count"],
        changed_scalers=changed,
        skip=skip,
    )


def render_local_liu_lptn(p):
    rows = p["rows"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Liu 三节点热网络与 LSTM 预处理</h4>",
        "<p>IEEE TPEL 2024，作者 MIT 软件仓库与 16 份原始温度/工况数据、"
        "保存的 LPTN 预测、Notebook 已核对。未取得论文 VOR 字节或原 LSTM 权重；"
        "作者公开数据独立许可证未确认，原始数据不分发。本页只读取审核汇总，"
        "不重新训练或运行 Notebook。</p><dl>",
        f"<dt>作者 Git 提交</dt><dd><code>{_h(lptn.COMMIT)}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd></dl>",
        "<details><summary>20 个核对源文件摘要</summary><dl>",
    ]
    for n, h in sorted(p["source_hashes"].items()):
        parts.append(f"<dt>{_h(n)}</dt><dd><code>{_h(h)}</code></dd>")
    parts += [
        "</dl></details><h5>实际 16 份记录和三节点热网络</h5>",
        f"<p>{p['samples']} 行。Notebook 数值步长假设 1 s，原 CSV 没有时间戳，"
        "名义 27.15 h 不等于已核实的采集时钟，也不等同于 README 报告 23.8 h。"
        "按作者代码使用首个实测温度初始化，右端点输入进行 Euler 更新；"
        "真实控制时序未确认。</p>",
        f"<p>独立原始三节点回放对作者保存温度最大差 "
        f"{max(x['source']['saved_max_abs_C'] for x in rows):.6g} °C；"
        f"互易热链接的功率平衡最大残差 "
        f"{max(x['source']['energy_balance_max_W'] for x in rows):.6g} W；"
        f"1284 个实际 OEAL 编译器探针最大差 "
        f"{max(x['source']['compiler_max_abs_C'] for x in rows):.6g} °C。"
        "不是复现原 LSTM 训练，也不保证物理参数仅在训练集拟合。</p>",
        "<table><thead><tr><th>profile</th><th>记录数</th><th>原 LSTM 声明划分</th>"
        "<th>绕组 RMS °C</th><th>定子 RMS °C</th><th>转子 RMS °C</th>"
        "<th>保存值最大差 °C</th></tr></thead><tbody>",
    ]
    for a in rows:
        i = a["profile"]
        role = "留出" if i in p["test"] else "排除" if i in p["excluded"] else "训练"
        s = a["source"]
        parts.append(
            f"<tr><td>{i}</td><td>{a['rows']}</td><td>{role}</td>"
            + "".join(f"<td>{x:.6f}</td>" for x in s["rmse"])
            + f"<td>{s['saved_max_abs_C']:.6g}</td></tr>"
        )
    parts += [
        "</tbody></table><h5>留出 6 / 15：输入及速度尺度条件敏感度</h5>",
        "<p>下列为作者源热网络与独立替代输入，不是原 LSTM；"
        "反馈电流、重复 d 轴负证、原始速度指数替代均未认定为作者预期。</p>",
        "<table><thead><tr><th>profile</th><th>分支</th><th>绕组 RMS °C</th>"
        "<th>定子 RMS °C</th><th>转子 RMS °C</th><th>与源最大差 °C</th>"
        "</tr></thead><tbody>",
    ]
    labels = {
        "duplicate_d": "重复 d 轴（反事实）",
        "feedback": "实测反馈电流",
        "speed_exponent_raw": "原始速度指数（替代）",
    }
    for i in p["test"]:
        a = rows[i]
        for k, label in labels.items():
            b = a["branches"][k]
            parts.append(
                f"<tr><td>{i}</td><td>{_h(label)}</td>"
                + "".join(f"<td>{x:.6f}</td>" for x in b["rmse"])
                + f"<td>{b['max_vs_source_C']:.6f}</td></tr>"
            )
    parts += [
        "</tbody></table><h5>公开 Notebook 预处理：重复 d 轴、留出范围</h5>",
        "<p>源热网络 Cell 4 使用正确 dq 参考电流模；Cell 7 的 LSTM 输入"
        "使用 sqrt(IdRef²+IdRef²)，不是 dq 模。全部记录中二者差 "
        f"{p['wrong_current_rms']:.6f} A RMS、最大 {p['wrong_current_max']:.6g} A，"
        f"|d|&lt;1 A / |q|&gt;20 A 有 {p['pure_q']} 个样本。"
        "热网络反事实替代不等于原 LSTM 推断，并不证明修正后网络性能提升。</p>",
        "<p>Cell 8 声明留出 6/15、排除14；Cell 9 全量计算输入与目标的 min/max，"
        "18 个比例范围中9个偏离训练专属范围，其中2个受留出测试记录影响，"
        "7个受排除14影响。以下原始值范围仅为聚合统计，不是网络误差。</p>",
        "<table><thead><tr><th>变量</th><th>训练最小</th><th>全量最小</th>"
        "<th>测试超训练域点</th><th>排除超训练域点</th></tr></thead><tbody>",
    ]
    for a in p["changed_scalers"]:
        parts.append(
            f"<tr><td>{_h(a['name'])}</td><td>{a['train_min']:.6f}</td>"
            f"<td>{a['global_min']:.6f}</td><td>{a['test_outside_train']}</td>"
            f"<td>{a['excluded_outside_train']}</td></tr>"
        )
    parts += [
        "</tbody></table><h5>归一化残差跳接坐标</h5>",
        "<p>源 Notebook 将输入尺度下的 LPTN 温度直接加至独立目标尺度。"
        "若网络残差设为零，解码后并非原物理 LPTN 温度。"
        "表中为此条件在 6/15 上的差值，不是原已学习网络的预测误差。</p>",
        "<table><thead><tr><th>节点</th><th>解码增益</th><th>偏移 °C</th>"
        "<th>条件 RMS °C</th><th>条件最大差 °C</th></tr></thead><tbody>",
    ]
    for k, label in (("active_wind", "绕组"), ("stator", "定子"), ("rotor", "转子")):
        a = p["skip"][k]
        parts.append(
            f"<tr><td>{label}</td><td>{a['gain']:.6f}</td><td>{a['bias_C']:.6f}</td>"
            f"<td>{a['heldout_rms_C']:.6f}</td><td>{a['heldout_max_abs_C']:.6f}</td></tr>"
        )
    parts += [
        "</tbody></table><p>训练残差可能补偿坐标差。上述为已公开 Notebook 的"
        "确定性行为与独立条件检验，不宣称是论文原始实现、"
        "不宣称数据泄漏解释论文指标。未恢复原 LSTM 权重，未独立硬件验证。</p></div>",
    ]
    return "\n".join(parts)
