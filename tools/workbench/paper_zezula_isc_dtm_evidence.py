"""Private aggregate-only projection of the reviewed Zezula 2025 data replay."""

import json
import math
from pathlib import Path

from benchmarks import frontier_zezula_isc_dtm as z
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = z.DOI.lower()
ENTRY = "benchmarks/frontier_zezula_isc_dtm.py"
ROOT = Path(z.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "e7c6623222e1e269ae77222b5e0dedd7170b66ed4432cc4ef67390ed74ce28b3"
WINDOWS = (
    ("pre_20ms", "故障前 20 ms", 200, 16.552, 16.572),
    ("post_20ms", "故障后 20 ms", 200, 16.572, 16.592),
    ("settled_1s", "稳定后 1 s", 10000, 16.672, 17.672),
)
PORTS = (("idq", 2), ("if", 1), ("Te", 1))
BRANCHES = (
    ("issued_k_stationary", "k 电压 · 定子系保持"),
    ("issued_kminus1_stationary", "k−1 电压 · 定子系保持"),
    ("wrong_constant_dq", "错误：dq 常值保持"),
    ("without_wire_inductance", "负对照：忽略线缆电感"),
    ("euler_k_rmse_A", "前向 Euler · k 电压"),
)


def _json(raw):
    def unique(items):
        obj = {}
        for key, value in items:
            require(key not in obj, "duplicate Zezula DTM JSON key")
            obj[key] = value
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Zezula DTM result JSON",
    )
    return obj


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _vec(x, n):
    return type(x) is list and len(x) == n and all(_number(v) and v >= 0 for v in x)


def load_zezula_isc_dtm_projection(result_path, result_sha, source_root, catalog_row):
    """Verify reviewed source and aggregate identity, without MAT or SciPy decoding."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Zezula DTM result identity required")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and entry is not None
        and entry["path"] == ENTRY,
        "catalog does not bind reviewed Zezula DTM entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(entry["sha256"] == code_sha, "reviewed Zezula DTM entrypoint bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Zezula DTM aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == z.DOI
        and r["dataset"] == z.DATASET
        and r["source"] == z.SOURCE
        and r["vor_index"] == z.VOR
        and r["vor_bytes_sha"] is None
        and r["asset_sha256"] == {n: v[1] for n, v in z.PINS.items()}
        and r["archive"] == z.ARCHIVE
        and r["named_timeseries"] == 14
        and r["samples"] == 250001
        and r["period_s"] == z.TS
        and r["original_closed_loop_acceptance"] is False
        and r["independent_hardware_acceptance"] is False,
        "Zezula DTM source/model/scope differs",
    )
    source_root = Path(source_root).absolute()
    require(
        source_root.is_dir() and source_root.resolve() == source_root,
        "linked or invalid Zezula DTM source root",
    )
    z.verify_inputs(source_root)
    m = r["source_metrics"]
    require(
        m["fault_index"] == 165720
        and m["fault_s"] == 16.572
        and 1400 < m["sin_cos_speed_rad_s"] < 1401
        and m["swapped_cos_sin_speed_rad_s"] == -m["sin_cos_speed_rad_s"]
        and set(m["windows"]) == {n for n, *_ in WINDOWS},
        "Zezula DTM clock/angle summary differs",
    )
    for n, _, count, lo, hi in WINDOWS:
        w = m["windows"][n]
        require(
            w["count"] == count
            and len(w["interval_s"]) == 2
            and all(
                math.isclose(a, b, abs_tol=1e-12)
                for a, b in zip(w["interval_s"], (lo, hi), strict=True)
            )
            and 1390 < w["mean_electrical_rad_s"] < 1410,
            "Zezula DTM window epoch differs",
        )
        for port, cols in PORTS:
            for mode in ("new", "eul"):
                stats = w[f"{port}_{mode}"]
                require(
                    _vec(stats["rmse"], cols)
                    and len(stats["bias"]) == cols
                    and all(
                        _number(b) and abs(b) <= a
                        for a, b in zip(stats["rmse"], stats["bias"], strict=True)
                    ),
                    "Zezula DTM original error summary differs",
                )
                if mode == "eul":
                    require(
                        all(
                            a <= b
                            for a, b in zip(w[f"{port}_new"]["rmse"], stats["rmse"], strict=True)
                        ),
                        "Zezula DTM original comparison differs",
                    )
    require(
        m["windows"]["pre_20ms"]["if_new"]["rmse"] == m["windows"]["pre_20ms"]["if_eul"]["rmse"]
        and m["windows"]["pre_20ms"]["if_new"]["rmse"][0] > 0.8,
        "Zezula DTM pre-fault FIU negative differs",
    )
    steps = r["one_step"]
    require(set(steps) == {"new", "eul", "meas"}, "Zezula DTM recurrence sets differ")
    for a in steps.values():
        require(
            all(_vec(a[n], 3) for n, _ in BRANCHES)
            and _number(a["torque_rmse_Nm"])
            and a["torque_rmse_Nm"] >= 0
            and 0 <= a["rk4_8_vs_16_max_A"] < 1e-8,
            "Zezula DTM recurrence aggregate differs",
        )
    n = steps["new"]
    require(
        n["torque_rmse_Nm"] < 1e-7
        and steps["eul"]["torque_rmse_Nm"] < 1e-7
        and steps["meas"]["torque_rmse_Nm"] > 0.05
        and max(n["issued_kminus1_stationary"]) < 0.003
        and all(
            a < b
            for a, b in zip(n["issued_kminus1_stationary"], n["issued_k_stationary"], strict=True)
        )
        and n["wrong_constant_dq"][0] > 0.05
        and n["without_wire_inductance"][2] > 0.06
        and steps["meas"]["issued_k_stationary"][2] > 0.3,
        "Zezula DTM independent epoch and physical data negatives differ",
    )
    c = r["compiler"]
    require(
        c["points"] == 1000
        and SHA.fullmatch(c["model_sha"])
        and 0 <= c["healthy_max_A"] < 1e-12
        and 0 <= c["torque_max_Nm"] < 1e-12,
        "Zezula DTM compiler evidence differs",
    )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        source_hashes=r["asset_sha256"],
        source_metrics=m,
        steps=steps,
        compiler=c,
        samples=r["samples"],
    )


def render_local_zezula_isc_dtm(p):
    """Render measured/model aggregate metrics only, never original waveform arrays."""
    m, steps, c = p["source_metrics"], p["steps"], p["compiler"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Zezula 2025 匝间短路离散模型</h4>",
        "<p>IEEE TIE 73(1), 1425–1436（区别于 2026 故障抑制论文）。"
        "核对作者 arXiv v1 PDF，Zenodo CC BY 4.0 README 与原始稳定工况 MAT 文件；"
        "VOR 仅核对官方索引，未取得原 PDF 字节。ZIP 仅验证选定成员，未验证整包 MD5。"
        "此页不解码 MAT、不运行模型、不展示原始轨迹。</p><dl>",
        f"<dt>结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>数据 DOI</dt><dd>{_h(z.DATASET)}</dd></dl>",
        "<details><summary>3 个核对的原始文件摘要</summary><dl>",
    ]
    for name, digest in sorted(p["source_hashes"].items()):
        parts.append(f"<dt>{_h(name)}</dt><dd><code>{_h(digest)}</code></dd>")
    parts += [
        "</dl></details><h5>作者实测 vs 两种作者模型输出</h5>",
        f"<p>14 个命名时间序列 × {p['samples']} 样本，100 µs 同步时钟；"
        f"故障标志 {m['fault_s']:.3f} s，1400 rad/s 电角速度、1 Nm 负载、10/25 匝、16.14 mΩ。"
        f"sin,cos 原顺序反算速度 {m['sin_cos_speed_rad_s']:.6f} rad/s；"
        f"交换顺序 {m['swapped_cos_sin_speed_rad_s']:.6f} rad/s（负对照）。</p>",
        "<table><thead><tr><th>时间窗</th><th>作者模型</th><th>i_d RMSE A</th>"
        "<th>i_q RMSE A</th><th>i_f RMSE A</th><th>Te RMSE Nm</th></tr></thead><tbody>",
    ]
    for n, label, count, _, _ in WINDOWS:
        w = m["windows"][n]
        for mode, desc in (("eul", "Euler"), ("new", "新离散模型")):
            v = w[f"idq_{mode}"]["rmse"] + w[f"if_{mode}"]["rmse"] + w[f"Te_{mode}"]["rmse"]
            parts.append(
                f"<tr><td>{_h(label)}（{count}）</td><td>{_h(desc)}</td>"
                + "".join(f"<td>{x:.6f}</td>" for x in v)
                + "</tr>"
            )
    parts += [
        "</tbody></table>",
        "<p>故障前 i_f 实测保留非零噪声，两个模型误差相同约 0.85 A。"
        "Te 是作者滤波及后处理的电磁转矩，非瞬时转矩原始测量。</p>",
        "<h5>独立 Eq. (28) RK4 单步证据（每步以相应记录状态重新初始化）</h5>",
        "<table><thead><tr><th>记录初始状态</th><th>输入保持/分支</th><th>i_d,h RMSE A</th>"
        "<th>i_q,h RMSE A</th><th>i_f RMSE A</th></tr></thead><tbody>",
    ]
    for mode, desc in (("new", "作者新模型"), ("eul", "作者 Euler"), ("meas", "作者实测")):
        for key, label in BRANCHES:
            parts.append(
                f"<tr><td>{_h(desc)}</td><td>{_h(label)}</td>"
                + "".join(f"<td>{v:.6f}</td>" for v in steps[mode][key])
                + "</tr>"
            )
    parts += [
        "</tbody></table>",
        "<p>k−1 对新模型记录残差较低，并不确认实际硬件电压加载时点；记录为控制算法"
        "发出的电压，不是实测端电压。实测状态 i_f 单步残差仍超 0.30 A。"
        "这里不是从初始状态自由演化的闭环仿真。</p>",
        f"<p>RK4 8 vs 16 子步最大差 {max(x['rk4_8_vs_16_max_A'] for x in steps.values()):.6g} A。"
        "Eq. (14)/(15) 电磁转矩反算 RMSE Nm："
        f"新模型 {steps['new']['torque_rmse_Nm']:.6g}，"
        f"Euler {steps['eul']['torque_rmse_Nm']:.6g}，"
        f"后处理实测 {steps['meas']['torque_rmse_Nm']:.6g}；"
        f"编译器 {c['points']} 个实际数据探针，健康电流残差 {c['healthy_max_A']:.6g} A，"
        f"转矩残差 {c['torque_max_Nm']:.6g} Nm。</p>",
        "<p>未重新编译；未独立硬件验证，未完整复现原文离散近似或闭环，"
        "仅验证 Fig.5 的一个原始工况，不能推及其余六个文件。</p></div>",
    ]
    return "\n".join(parts)
