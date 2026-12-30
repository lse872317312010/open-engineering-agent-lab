"""Operator-local aggregate four-bar evidence, exact source and reviewed output."""

import json
import math
from pathlib import Path

from benchmarks import frontier_wohlleben_fourbar as fourbar
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = fourbar.DOI.lower()
ENTRY = "benchmarks/frontier_wohlleben_fourbar.py"
ROOT = Path(fourbar.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "7651d8b56587797d7fd672691d7f51043b187c0ad69121bd73daff505928f7e2"
PORTS = {"signed": "有符号实测", "goal": "目标电流", "raw": "原始未解码（负证）"}
KINDS = {"base": "基线", "continuous": "加速度残差", "discrete": "速度残差"}
FAMILIES = ("Stair_0", "Sine_0")


def _json(raw):
    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate Wohlleben JSON key")
            obj[k] = v
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Wohlleben JSON",
    )
    return obj


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def load_wohlleben_fourbar_projection(result_path, result_sha, source_root, catalog_row):
    """Bind exact local source identities and aggregate; do not decode or refit."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Wohlleben result identity required")
    e = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and e is not None
        and e["path"] == ENTRY,
        "catalog does not bind reviewed Wohlleben entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(e["sha256"] == code_sha, "reviewed Wohlleben entrypoint bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Wohlleben aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == fourbar.DOI
        and r["dataset"] == fourbar.DATASET
        and r["source"] == fourbar.SOURCE
        and r["manual"] == fourbar.MANUAL
        and r["pdf_sha"] == fourbar.PDF_SHA
        and r["metadata_sha"] == fourbar.METADATA_SHA
        and r["assets"] == {k: v[3] for k, v in fourbar.PINS.items()}
        and all(
            r[k] is False
            for k in (
                "original_model_recovered",
                "original_split_recovered",
                "original_closed_loop_acceptance",
                "independent_hardware_acceptance",
            )
        ),
        "Wohlleben source/run/scope identity differs",
    )
    source_root = Path(source_root).absolute()
    require(
        source_root.is_dir() and source_root.resolve() == source_root,
        "linked or invalid Wohlleben source root",
    )
    fourbar.source_identity(source_root)
    reports = []
    by_name = r["source_metrics"]
    require(
        set(by_name) == {k for k in fourbar.PINS if k.startswith("output")}
        and len(by_name) == 12
        and r["source_rows"] == 149963
        and sum(a["rows"] for a in by_name.values()) == r["source_rows"]
        and sum(a["wrap_count"] for a in by_name.values()) == r["signed_wraps"] == 19
        and sum(a["wrap_count"] > 0 for a in by_name.values()) == 5,
        "Wohlleben source record counts differ",
    )
    for load in ("empty", "honey"):
        for fam in FAMILIES:
            for rep in range(3):
                name = f"output_{load}-{fam}_output_{rep:02}.txt"
                a = by_name[name]
                s = a["schedule"]
                require(
                    10000 <= a["rows"] <= 15000
                    and 0.00399 < a["dt_median_s"] < 0.00401
                    and 0 < a["dt_min_s"] <= a["dt_median_s"] <= a["dt_max_s"] < 0.007
                    and a["raw_position_wraps"] > 0
                    and a["wrap_count"]
                    == (
                        0
                        if fam == "Stair_0"
                        else {"empty": (6, 6, 4), "honey": (0, 1, 2)}[load][rep]
                    )
                    and s["beyond_count"] == 0
                    and s["max_goal_diff_mA"] < 0.011
                    and 0 < s["rows_outside_transition"] <= a["rows"]
                    and 0 <= a["corrected_goal_rmse_mA"] < 4
                    and a["raw_goal_rmse_mA"] >= 0
                    and (a["wrap_count"] == 0 or a["raw_goal_rmse_mA"] > 1400),
                    "Wohlleben source port/timestamp summary differs",
                )
                reports.append(
                    dict(
                        load=load,
                        family=fam,
                        repeat=rep,
                        rows=a["rows"],
                        wrap_count=a["wrap_count"],
                        raw_rmse=a["raw_goal_rmse_mA"],
                        corrected_rmse=a["corrected_goal_rmse_mA"],
                        dt_min_s=a["dt_min_s"],
                        dt_max_s=a["dt_max_s"],
                        raw_position_wraps=a["raw_position_wraps"],
                        schedule=s["rows_outside_transition"],
                    )
                )
    probes = r["compiler_probes"]
    require(
        len(probes) == 2
        and sum(x["probes"] for x in probes) == 1996
        and all(
            x["train"] == fam
            and x["probes"] == 998
            and SHA.fullmatch(x["compiler_sha"])
            and 0 <= x["max_accel_abs"] < 1e-12
            for x, fam in zip(probes, FAMILIES, strict=True)
        ),
        "Wohlleben compiler probe summary differs",
    )
    rows = r["results"]
    keys = [
        (p, tr, b, te, h)
        for p in PORTS
        for tr in FAMILIES
        for b in KINDS
        for te in FAMILIES
        for h in (1, 10, 100)
    ]
    require(
        len(rows) == len(keys) == 108
        and sum(x["windows"] for x in rows) == 19836
        and all(x["out_of_domain"] == 0 for x in rows),
        "Wohlleben replay aggregate count differs",
    )
    by_key = {}
    for a, (port, train, branch, test, horizon) in zip(rows, keys, strict=True):
        require(
            (a["port"], a["train"], a["branch"], a["test"], a["horizon"])
            == (port, train, branch, test, horizon)
            and a["windows"] == a["accepted"] + a["out_of_domain"]
            and a["windows"] > 0
            and len(a["rmse"]) == 2
            and all(_num(x) and x >= 0 for x in a["rmse"]),
            "Wohlleben replay branch differs",
        )
        by_key[(port, train, branch, test, horizon)] = a

    def k(p, b):
        return by_key[(p, "Stair_0", b, "Sine_0", 100)]["rmse"][0]

    require(
        k("signed", "base") > 7
        and k("signed", "continuous") < 1
        and k("raw", "continuous") > 4.9
        and k("goal", "continuous") < k("signed", "continuous"),
        "Wohlleben adverse port comparison differs",
    )
    summaries = []
    for port, tr, branch, te in (k[:4] for k in keys if k[-1] == 1):
        summaries.append(
            dict(
                port=port,
                train=tr,
                branch=branch,
                test=te,
                horizons=[by_key[(port, tr, branch, te, h)] for h in (1, 10, 100)],
            )
        )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        pdf_sha=r["pdf_sha"],
        metadata_sha=r["metadata_sha"],
        source_hashes=[dict(file_id=v[0], sha256=v[3]) for v in fourbar.PINS.values()],
        rows=r["source_rows"],
        wraps=r["signed_wraps"],
        reports=reports,
        probes=probes,
        summaries=summaries,
    )


def render_local_wohlleben_fourbar(p):
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Wohlleben 四杆机构实际数据与混合模型</h4>",
        "<p>已核对公开论文 VOR（CC BY-NC）与作者 DaRUS V1 数据（CC BY 4.0），"
        "12 组原日志和 2 个输入时序。只展示派生汇总，不重新拟合、不分发原数据。</p><dl>",
        f"<dt>论文 DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>数据集 DOI</dt><dd>{_h(fourbar.DATASET)}</dd>",
        f"<dt>论文 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>数据元信息 SHA-256</dt><dd><code>{_h(p['metadata_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd></dl>",
        "<details><summary>14 个源数据 ID 与核对摘要</summary><dl>",
    ]
    for s in p["source_hashes"]:
        parts.append(f"<dt>ID {s['file_id']}</dt><dd><code>{_h(s['sha256'])}</code></dd>")
    parts += [
        "</dl></details><h5>真实采样和端口编码异常</h5>",
        f"<p>{p['rows']} 行，时间中位间隔 4 ms（250 Hz 遥测，"
        "不是 PWM 或电流环频率）；±π 角度跳变需展开。"
        "所有目标电流在 ±12 ms 切换区间以外与作者时序差小于 0.011 mA。"
        "本文 Section4 使用 Stair0/Sine0，不是 Fig3 的 Stair1。</p>",
        f"<p>Sine0 五份记录含 {p['wraps']} 个实测电流字段异常："
        "176251.5–176289.15625 mA，零目标电流。"
        '<a href="https://emanual.robotis.com/docs/en/dxl/x/xh430-w350/">官方 ROBOTIS '
        "XH430-W350 手册</a>：寄存器 126 长度 2 字节，2.69 mA/count，负值为二进制补码。"
        "65536 × 2.69=176291.84 mA，按高半区有符号解码候选为 −40.35 至 −2.69 mA。"
        "保留未解码负证；拒绝非量化、超字长及超过手册系列最大 648 count。"
        "具体硬件限流与作者采集/预处理签名实现未知，不能认定论文模型用了未解码数据。</p>",
        "<table><thead><tr><th>条件</th><th>重复</th><th>点数</th><th>异常数</th>"
        "<th>未解码/目标 RMS mA</th><th>有符号/目标 RMS mA</th></tr></thead><tbody>",
    ]
    for a in p["reports"]:
        label = ("空载" if a["load"] == "empty" else "蜂蜜负载") + " " + a["family"]
        parts.append(
            f"<tr><td>{_h(label)}</td><td>{a['repeat']:02}</td><td>{a['rows']}</td>"
            f"<td>{a['wrap_count']}</td><td>{a['raw_rmse']:.6f}</td>"
            f"<td>{a['corrected_rmse']:.6f}</td></tr>"
        )
    maxerr = max(z["max_accel_abs"] for z in p["probes"])
    parts += [
        "</tbody></table><h5>独立分组留出验证（非原作者模型）</h5>",
        "<p>10 Hz 离线分箱均值，原始记录电流作为外部已知输入，非实时因果滤波。"
        "基线仅拟合两种空载信号各 00/01；蜂蜜负载残差按 Stair0/Sine0 分别拟合 00/01；"
        "留出测试两类 repeat02。基线已见两种空载信号，不能夸称整模型跨信号未见。"
        "独立周期性线性代理模型，未恢复 Neweul-M2 质量/惯量、原 GPR 权重与原始划分。</p>",
        f"<p>1996 个实际留出状态的 OEAL 编译器加速度探针，最大差 {maxerr:.6g} rad/s²。"
        "108 个聚合条件，19836 个非重叠分段预测窗，无超域停止；"
        "0.1/1/10 s 展开（10 s 仅 Stair0 3 窗、Sine0 5 窗）。"
        "表中每格为位置 RMS rad / 速度 RMS rad/s，未解码分支仅作非物理负证。</p>",
        "<table><thead><tr><th>输入端口</th><th>拟合残差</th><th>测试信号</th><th>分支</th>"
        "<th>0.1 s</th><th>1 s</th><th>10 s</th></tr></thead><tbody>",
    ]
    for row in p["summaries"]:
        vals = "".join(f"<td>{x['rmse'][0]:.6f} / {x['rmse'][1]:.6f}</td>" for x in row["horizons"])
        parts.append(
            f"<tr><td>{_h(PORTS[row['port']])}</td><td>{_h(row['train'])}</td>"
            f"<td>{_h(row['test'])}</td><td>{_h(KINDS[row['branch']])}</td>{vals}</tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>Stair0 拟合、Sine0 留出 10 s：有符号实测连续残差改善相对基线，"
        "未解码负证显著恶化；目标电流代理也可能优于有符号实测代理。"
        "不能宣称任何一种普遍最优，也不等同于原文模型复现。未独立硬件验证，"
        "未恢复原作者 GPR/Neweul 模型、未运行原闭环。</p></div>",
    ]
    return "\n".join(parts)
