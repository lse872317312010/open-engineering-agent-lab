"""Read-only reviewed aggregate for Ma ARR indexed-source conditional prediction."""

import json
import math
from pathlib import Path

from benchmarks import frontier_ma_arr as ma
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = ma.DOI.lower()
ENTRY = "benchmarks/frontier_ma_arr.py"
ROOT = Path(ma.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "5594773f7d4b30b5c640040e4280809a3dfa22f9e02dc8661e31aa04a93241e9"
REVIEWED_CODE_SHA = "5d789e8802afee2ecf2228c726dc539b8f73596368c2fd6930911edff1272c32"
BRANCHES = ("ls", "eq26", "clamp1", "mV", "free_intercept", "stale_voltage")
LABELS = dict(
    ls="LS",
    eq26="Eq26 ARR",
    clamp1="λ 限幅 1",
    mV="mV 单位替代",
    free_intercept="截距不惩罚",
    stale_voltage="上一拍电压端口",
)


def _json(raw):
    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate Ma ARR JSON key")
            obj[k] = v
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Ma ARR JSON",
    )
    return obj


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def load_ma_arr_projection(result_path, result_sha, catalog_row):
    """Validate actual reviewed local output and bundled mathematical notes, never rerun."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Ma ARR result identity required")
    e = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "bundled"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and e is not None
        and e["path"] == ENTRY,
        "catalog does not bind reviewed Ma ARR entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(e["sha256"] == code_sha == REVIEWED_CODE_SHA, "reviewed Ma ARR entrypoint bytes differ")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Ma ARR aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == ma.DOI
        and r["source_url"] == ma.URL
        and r["source_note_sha256"] == ma.TRANSCRIPTION_SHA == ma.sha(ma.TEXT.encode())
        and r["source_binary"] is False
        and r["original_author_data"] is False
        and r["author_table_context"] == ma.SOURCE_TABLE,
        "Ma ARR source/note/scope identity differs",
    )
    cases = r["cases"]
    require(
        len(cases) == 48
        and {(x["rpm"], x["excitation"], x["noise_variance_A2"], x["N"]) for x in cases}
        == {
            (rpm, mode, noise, n)
            for rpm in (100, 300)
            for mode in ("rich", "correlated", "constant")
            for noise in (0.0, 0.05, 0.1, 0.15)
            for n in (20, 40)
        },
        "Ma ARR conditions differ",
    )
    native = {}
    for c in cases:
        key = (c["rpm"], c["excitation"])
        a = c["native"]
        require(
            a["periods"] == 400
            and 0 <= a["native_exact_max_A"] < 1e-9
            and a["reversed_hold_max_A"] > 1e-5
            and a["peak_voltage_V"] > 0,
            "Ma ARR native holds differ",
        )
        require(key not in native or native[key] == a, "Ma ARR native trace identity differs")
        native[key] = a
        require(set(c["branches"]) == set(BRANCHES), "Ma ARR branches differ")
        expected = 390 - c["N"]
        for b in c["branches"].values():
            require(
                type(b["predictions"]) is int
                and type(b["rejected"]) is int
                and b["predictions"] + b["rejected"] == expected,
                "Ma ARR window count differs",
            )
            for metric in ("truth_rmse_A", "noisy_observation_rmse_A"):
                x = b[metric]
                require(
                    (x is None and b["predictions"] == 0)
                    or (
                        b["predictions"] > 0
                        and type(x) is list
                        and len(x) == 2
                        and all(_number(v) and v >= 0 for v in x)
                    ),
                    "Ma ARR metric differs",
                )
            if c["excitation"] != "rich":
                require(
                    c["minimum_raw_rank"] < 5 and b["predictions"] == 0,
                    "Ma ARR rank deficient branch admitted",
                )
    passed = sum(c["branches"]["eq26"]["predictions"] for c in cases)
    rejected = sum(c["branches"]["eq26"]["rejected"] for c in cases)
    domain_count = sum(c["lambda_above_one"] for c in cases)
    require(
        r["native_unique_periods"] == sum(x["periods"] for x in native.values()) == 2400
        and r["compiler_probes"] == 344
        and 0 <= r["compiler_difference_max_A"] < 1e-12
        and 0 <= r["independent_augmented_lstsq_max_A"] < 1e-8
        and (passed, rejected, domain_count) == (5760, 11520, 3669),
        "Ma ARR aggregate totals differ",
    )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        source_note_sha=r["source_note_sha256"],
        cases=cases,
        native=native,
        periods=r["native_unique_periods"],
        compiler_probes=r["compiler_probes"],
        compiler_error=r["compiler_difference_max_A"],
        independent_error=r["independent_augmented_lstsq_max_A"],
        passed=passed,
        rejected=rejected,
        domain_count=domain_count,
    )


def render_local_ma_arr(p):
    rows = p["cases"]
    native = p["native"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Ma 自适应岭回归电流预测</h4>",
        "<p>IEEE TIE 2026，核对作者公开索引文本及数值数学笔记；未取得论文 VOR 字节、"
        "原始电流/电压记录或作者 MPC 激励。本证据为独立条件化实验，无原波形重建，"
        "不宣称原闭环或独立硬件验证。原论文表 II–IV 指标仅供定位，不与本页 RMS 直接比较。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>数学笔记 SHA-256（非论文 PDF）</dt><dd><code>{_h(p['source_note_sha'])}</code></dd>",
        "</dl><h5>实际 OEAL 原生电气条件</h5>",
        "<p>源表 R=.71 Ω，Ld=Lq=9.5 mH，磁链 .421 Wb，4 极对，Ts=100 µs。"
        "100/300 rpm 固定速度、独立合成电压激励。直流母线和原 PWM 时钟未绑定；"
        "每个独立条件 400 次静止坐标电压保持。没有机械闭环或源实验同工况声明。</p>",
        f"<p>{p['periods']} 次原生保持；{p['compiler_probes']} 个 Eq4 编译器探针，"
        f"最大差 {p['compiler_error']:.6g} A；独立增广最小二乘最大差 "
        f"{p['independent_error']:.6g} A。原生 RK4 对独立矩阵指数误差与旋转反向负例见下表。</p>",
        "<table><thead><tr><th>rpm</th><th>激励</th><th>保持数</th><th>峰值电压 V</th>"
        "<th>独立精确最大差 A</th><th>反向旋转最大差 A</th></tr></thead><tbody>",
    ]
    for (rpm, mode), a in sorted(native.items()):
        parts.append(
            f"<tr><td>{rpm}</td><td>{_h(mode)}</td><td>{a['periods']}</td>"
            f"<td>{a['peak_voltage_V']:.6f}</td><td>{a['native_exact_max_A']:.6g}</td>"
            f"<td>{a['reversed_hold_max_A']:.6g}</td></tr>"
        )
    parts += [
        "</tbody></table><h5>48 条滚动因果预测与负例</h5>",
        f"<p>仅用过去 N=20/40 个转移及当前已测电流，对下一步预测。Eq26 分支 "
        f"{p['passed']} 个有效预测、{p['rejected']} 个拒绝；"
        f"{p['domain_count']} 个窗口 λ&gt;1（包括被拒绝的窗口）。"
        "Eq18 文本 [0,1] 与 Eq26 的 (0,10) 范围不同；"
        "保留限幅分支，不认定为作者本意。标准中心化 q VIF 是索引公式的条件实现。"
        "相关和恒定激励秩亏，岭正则可求逆不等于可辨识，拒绝输出。</p>",
        "<p>mV 单位重编码、截距不惩罚、上一拍电压均为独立负例。"
        "混合 A/V 原坐标惩罚非单位不变。噪声为合成独立高斯方差 A²；"
        "下表真值与带噪观测 RMS 分列，非独立整条轨迹、非原论文实验。</p>",
        "<table><thead><tr><th>rpm</th><th>激励</th><th>N</th><th>噪声方差 A²</th>"
        "<th>最小秩</th><th>分支</th><th>有效 / 拒绝</th><th>真值 d/q RMS A</th>"
        "<th>带噪观测 d/q RMS A</th></tr></thead><tbody>",
    ]

    def pair(v):
        return "拒绝" if v is None else " / ".join(f"{x:.6g}" for x in v)

    for c in rows:
        for name in BRANCHES:
            b = c["branches"][name]
            parts.append(
                f"<tr><td>{c['rpm']}</td><td>{_h(c['excitation'])}</td>"
                f"<td>{c['N']}</td><td>{c['noise_variance_A2']}</td>"
                f"<td>{c['minimum_raw_rank']}</td><td>{_h(LABELS[name])}</td>"
                f"<td>{b['predictions']} / {b['rejected']}</td>"
                f"<td>{pair(b['truth_rmse_A'])}</td>"
                f"<td>{pair(b['noisy_observation_rmse_A'])}</td></tr>"
            )
    parts += [
        "</tbody></table><p>无噪且丰富激励下 LS 接近零误差，而 Eq26 岭惩罚反而恶化。"
        "合成有噪数据改善不代表作者表现。反向保持也不是原论文旋转约定错误的证明。"
        "未取得作者原电压、数据、参数、运行时序与闭环实验，不确认原文性能或硬件。</p></div>"
    ]
    return "\n".join(parts)
