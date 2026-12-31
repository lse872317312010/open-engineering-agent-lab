"""Private fixed24 Zhu review observation contracts; no controller or raw data."""

import json
from pathlib import Path

from benchmarks import zhu_observed_ports as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = m.DOI.lower()
ROW_SHA = "b36e69b45d304e7439c77409a8630b9ef51c0595531092e1aa032898831d4d5b"
RESULT_SHA = "136c5ba02979f69a51058cf14927b0a0b19b345eabf9238ee466a7619b63cb50"
CODE_SHA = "c04718b56e447ae3711c014e88f087a38a526f4114a0b64aa3e0db4bc3c96847"
SOURCE_SHA = "d6392d2e7060a7a775a15e38c13516c5b98ef06341f1cfdfa66826626b5da09c"
ENTRY = "benchmarks/zhu_observed_ports.py"


def validate(r):
    require(
        r["doi"].lower() == DOI
        and r["schema"] == "oeal.zhu-observed-ports/1"
        and r["runner_sha256"] == CODE_SHA
        and r["runtime_pins"] == m.PINS
        and r["source_indexed_review"] is True
        and all(
            r[k] is False
            for k in (
                "source_pdf_binary_verified_this_gate",
                "source_raw_records_available",
                "native_replayed",
                "original_controller_applicable",
                "original_experiment_acceptance",
                "independent_hardware",
            )
        ),
        "Zhu review scope/source differs",
    )
    require(
        r["conditional_points"] == [list(v) for v in m.PTS]
        and r["parameter_order"] == list(m.LABELS)
        and [v["mode"] for v in r["rows"]] == list(m.MODES)
        and [v["motor_rank"] for v in r["rows"]] == [4, 2, 3, 0, 2, 0]
        and [v["projection_rank"] for v in r["rows"]] == [4, 2, 3, 0, 2, 0]
        and len(r["witnesses"]) == 5
        and all(
            v["max_observation_difference"] < 1e-11 and min(v["alternate_params"]) > 0
            for v in r["witnesses"]
        )
        and r["witnesses"][1]["mode"] == "radial_unknown_each"
        and r["witnesses"][1]["alternate_params"][0] == 0.25
        and r["witnesses"][-1]["max_mechanical_balance_observation_Nm"] < 1e-11,
        "Zhu review structural rank and counterexample differs",
    )
    return r


def load_zhu_observed_ports_projection(path, result_sha, historical):
    require(
        type(historical) is dict and document_hash(historical) == ROW_SHA,
        "canonical Zhu fixed24 review row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Zhu structural aggregate required")
    p = Path(path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 8678 and _digest(raw) == RESULT_SHA, "Zhu structural aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical aggregate",
    )
    for rel, pin in (m.PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, rel).read_bytes()) == pin, "reviewed Zhu source/code differs")
    return validate(r)


def render_local_zhu_observed_ports(r):
    validate(r)
    labels = (
        ("两轴实际端电压已知", "无（仅这4个设计点）"),
        ("d实际端电压已知，q任意未知误差", "Ld、ψ；仅R、Lq可辨"),
        ("每工况独立未知径向误差", "R"),
        ("每工况独立任意dq误差", "全部4项"),
        ("任意dq误差＋独立实测电磁转矩", "R及Ld/Lq共同变化；仅ψ和Ld−Lq"),
        ("任意dq误差＋仅转速平衡/未知负载", "全部4项"),
    )
    out = [
        '<section class="local-paper-evidence" data-local-evidence="zhu-observed-ports" '
        'data-evidence-scope="indexed-source structural-mathematics diagnostic">',
        "<h4>Zhu 固定24 D组综述 · 观测端口与不可辨识参数族</h4>",
        "<p>已核索引综述Eq10/11及旧Eq14技术转写，未重新获取原PDF字节/原始数据。"
        "不把综述变成作者控制器；既有cd/cd3固定径向损失、秩/分辨率和原生迁移实验"
        "不重复、不改四级历史状态。</p>",
        f"<p>源说明 <code>{SOURCE_SHA}</code><br>代码 <code>{CODE_SHA}</code>"
        f"<br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>这里仅4个设计稳态点：id、iq、ωe精确已知，四极对，"
        "共享常参数R/Ld/Lq/ψ，无磁饱和、角度误差或未观测动态电流导数。"
        "观察 y=A p+N n；n按下列假设分别自由，"
        "精确有理增广秩减干扰秩，独立投影交叉核验。"
        "混合电压/转矩奇异值仅供数学秩，不是工程噪声条件数。</p>",
        "<table><thead><tr><th>已知端口与未知输入</th><th>电机秩</th>"
        "<th>不可辨识方向</th></tr></thead><tbody>",
    ]
    for v, (label, unident) in zip(r["rows"], labels, strict=True):
        out.append(f"<tr><td>{label}</td><td>{v['motor_rank']}</td><td>{unident}</td></tr>")
    radial = r["witnesses"][1]
    alt = "/".join(f"{x:.2f}" for x in radial["alternate_radial_amplitudes_V"])
    out += [
        "</tbody></table>",
        "<p>明确反例：仅当d实际端电压已知，且这4点的d方程独立时，"
        "即使q电压未知仍可辨R、Lq。每工况独立径向误差与旧单一固定径向损失不同："
        f"R=.2→.25Ω，径向电压.4/.4/.4/.4→{alt}V，"
        "全部正值且请求电压相同。多电流幅值不再保证R可辨。"
        "任意dq误差可吸收所有4个参数变化，并非断言真实VSI有该任意误差。</p>",
        "<p>另一个反例仅在真正独立测量电磁转矩时增加Eq10行："
        "R增加.05Ω、Ld/Lq各增加.1mH不改转矩，ψ和Ld−Lq不变；"
        "用同一未知模型算出的转矩不是额外传感器。"
        "若仅转速平衡且负载未测，独立有符号负载可吸收转矩变化，"
        "例中已知零摩擦/零加速度保持机械平衡。</p>",
        f"<p>5组显式正参数替代及干扰重分配，最大观测差"
        f"{max(v['max_observation_difference'] for v in r['witnesses']):.3g}"
        "（混合电压/转矩数值）。仅条件结构数学与反例，不认定实际设备辨识可行性；"
        "新原生、控制器、原论文完整实验或硬件均未声称。</p></section>",
    ]
    return "".join(out)
