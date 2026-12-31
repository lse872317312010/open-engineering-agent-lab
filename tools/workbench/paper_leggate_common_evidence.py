"""Private aggregate projection for Leggate classic 1.3 common-carrier support."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/41.564157"
HISTORICAL_SHA = "f381fb357d42b29db78de6156c724ea6ece67496c39aa229e3f28e44f9d63f9f"
CATALOG_SHA = "5c79955c61dd9c03091305476e43d47ae7dda8df14bef1b8a2630927585ec4fb"
MANIFEST_ROW_SHA = "314e145d89a2a5112ee88d26d7bf7b83f431574c186b9eb0e2c62e91e94736cc"
RESULT_SHA = "0abd2adf8a89c9fde2651897c1d54d4dcf920324e55945e9b45d4abf887f8454"
RESULT_BYTES = 278851
CODE = "benchmarks/leggate_common_support.py"
CODE_SHA = "cedff9bc2bc603a59d92564873faf221a40c43a47759d061e00c0732061f3f98"
TRANS_SHA = "844e90a30da0cecc47a85cfaa7f7bf766795b83d2fde9f3681237b3677bfc747"
PINS = {
    "benchmarks/leggate_pbdtc.py": (
        "e333a2d5c3638ac0a8e9dc07459a4797bb386125b829ae26adfdae217b0329c5"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
ORDERS = (1, -1, -5, 5, 7, -7)
BRANCHES = tuple(
    f"{m}/{s}" for m in ("none", "PBDTC_TCR", "CR_author_draft") for s in ("oracle", "reload")
)
COMMON_COUNTS = (400, 400, 152, 176, 999, 998, 0, 68)


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def _window(w, count):
    n = w["carriers"]
    require(
        type(n) is int and 0 <= n <= count and w["missing_carriers"] == count - n,
        "Leggate carrier window inventory differs",
    )
    require(
        math.isclose(
            w["full_period_omitted_error_bound_normalized"],
            2 * (1 - n / count),
            rel_tol=0,
            abs_tol=1e-14,
        ),
        "Leggate missing bound differs",
    )
    if n == 0:
        require(
            w["status"] == "no_complete_carrier_support"
            and all(
                w[x] is None
                for x in (
                    "projections",
                    "fundamental_amplitude_ratio_on_mask",
                    "fundamental_phase_error_rad_on_mask",
                    "independent_edge_integral_max_s",
                )
            ),
            "Leggate empty mask must stay null",
        )
        return
    require(
        w["status"] == ("complete_support" if n == count else "partial_support")
        and all(
            _num(w[x])
            for x in (
                "fundamental_amplitude_ratio_on_mask",
                "fundamental_phase_error_rad_on_mask",
                "independent_edge_integral_max_s",
            )
        )
        and 0 <= w["independent_edge_integral_max_s"] <= 1e-14,
        "Leggate projection scope differs",
    )
    require(
        [q["order"] for q in w["projections"]] == list(ORDERS), "Leggate order inventory differs"
    )
    for q in w["projections"]:
        require(
            all(
                _num(q[k]) and q[k] >= 0
                for k in (
                    "actual_magnitude_normalized",
                    "ideal_magnitude_normalized",
                    "residual_magnitude_normalized",
                )
            ),
            "Leggate projection numeric domain differs",
        )
        e = q["residual_magnitude_normalized"]
        missing = w["full_period_omitted_error_bound_normalized"]
        require(
            q["full_period_error_possible_magnitude"] == [max(0.0, e - missing), e + missing],
            "Leggate conditional error range differs",
        )


def _aggregate(r):
    require(
        r["doi"] == DOI
        and r["runner_sha256"] == CODE_SHA
        and r["code_pins"] == PINS
        and r["source_transcription_sha256"] == TRANS_SHA
        and r["exact_pdf_binary_available"] is False
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False
        and r["total_native_attempted_pulses"] == 100800
        and r["complete_common_support_cases"] == 2
        and r["limited_common_support_cases"] == 5
        and r["empty_common_support_cases"] == 1
        and 0 <= r["independent_edge_integral_max_s"] < 1e-14,
        "Leggate report source or reviewed scope differs",
    )
    cases = r["cases"]
    require(
        [
            (c["carrier_hz"], c["modulation_normalized"], c["imposed_current_phase_rad"])
            for c in cases
        ]
        == [(fc, a, p) for fc in (4000, 10000) for a in (0.2, 0.57) for p in (0.17, 1.2)]
        and tuple(c["common_carriers"] for c in cases) == COMMON_COUNTS,
        "Leggate case inventory differs",
    )
    for c in cases:
        n = c["total_carriers"]
        require(
            n == c["carrier_hz"] // 10
            and c["native_attempted_pulses"] == 18 * n
            and tuple(b["method"] for b in c["branches"]) == BRANCHES,
            "Leggate native ledger scope differs",
        )
        for b in c["branches"]:
            require(
                sum(
                    b[k] for k in ("prior_pulse_mask_admitted", "prior_rejected", "prior_uncertain")
                )
                == 3 * n,
                "Leggate pulse counts differ",
            )
            w, own = b["common"], b["own_full_carrier"]
            _window(w, n)
            _window(own, n)
            require(
                w["carriers"] == c["common_carriers"] <= own["carriers"]
                and 3 * own["carriers"] <= b["prior_pulse_mask_admitted"],
                "Leggate common/own support differs",
            )
            x, y = (
                own["fundamental_amplitude_ratio_on_mask"],
                w["fundamental_amplitude_ratio_on_mask"],
            )
            require(
                b["own_minus_common_fundamental_ratio"]
                == (None if x is None or y is None else x - y),
                "Leggate mask ratio comparison differs",
            )
    empty = cases[6]
    require(
        empty["branches"][2]["own_full_carrier"]["carriers"] == 0
        and empty["branches"][2]["prior_pulse_mask_admitted"] == 1282
        and empty["branches"][3]["prior_pulse_mask_admitted"] == 1282,
        "Leggate empty common-support counterexample differs",
    )
    return dict(
        cases=cases,
        parity=r["independent_edge_integral_max_s"],
        ratio_difference=r["maximum_own_minus_common_fundamental_ratio"],
    )


def load_leggate_common_projection(
    result_path, result_sha, historical_row, manifest_row, catalog_row
):
    """Verify exact identity, never run native benchmark or load raw waveform."""
    for row, h in (
        (historical_row, HISTORICAL_SHA),
        (manifest_row, MANIFEST_ROW_SHA),
        (catalog_row, CATALOG_SHA),
    ):
        require(type(row) is dict and document_hash(row) == h, "canonical Leggate row differs")
    require(result_sha == RESULT_SHA, "reviewed Leggate aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(
        len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA, "Leggate exact aggregate differs"
    )
    for name, digest in (PINS | {CODE: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Leggate reviewed code differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "Leggate noncanonical aggregate",
    )
    return _aggregate(r)


def render_local_leggate_common(p):
    parts = [
        '<section class="paper-local-evidence" data-local-evidence="leggate-common-support">',
        "<h4>Leggate · 三相共同完整载波窗与频域投影</h4>",
        "<p>1997正式刊版索引技术转写、另保留作者稿CR；原刊PDF字节和真实波形仍缺。"
        "2µs死区、10Hz基波，4/10kHz载波、归一化母线和外加强制正弦电流；"
        "不是实测三相电流或物理逆变器。回放100800个相脉冲、8工况×6分支。"
        "各分支先要求同一载波三相均通过，再取六分支交集。2/8完整、5/8部分、1/8空，"
        "空集保持null，不能视为零误差。<strong>源论文/独立硬件未验收</strong>。</p>",
        f"<p>冻结聚合 <code>{RESULT_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"源转写 <code>{TRANS_SHA}</code></p>",
        f"<p>独立复指数积分最大差 <strong>{p['parity']:.3e}s</strong>；"
        f"自身完整载波掩码与共同掩码幅值比最大差 {p['ratio_difference']:.6g}。"
        "归一化复αβ投影按完整0.1s基波周期归一化；不补缺失载波，不是THD或作者谱线。"
        "在缺失窗仅假设每相极点输出0…1，缺失复误差幅值三角不等式上界为2×缺失比例。"
        "这是条件弱界而非估计的真实波形。</p>",
        "<table><thead><tr><th>载波Hz</th><th>幅值/电流相位rad</th><th>共同载波窗</th>"
        "<th>缺失复误差上界</th><th>状态</th></tr></thead><tbody>",
    ]
    for c in p["cases"]:
        n, k = c["total_carriers"], c["common_carriers"]
        status = "完整" if n == k else "空集，不计算" if k == 0 else "部分，共同投影非完整谱"
        bound = c["branches"][0]["common"]["full_period_omitted_error_bound_normalized"]
        parts.append(
            f"<tr><td>{c['carrier_hz']}</td><td>{c['modulation_normalized']:.2f}/"
            f"{c['imposed_current_phase_rad']:.2f}</td><td>{k}/{n}</td><td>{bound:.6g}</td>"
            f"<td>{status}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>10kHz/.57/.17：TCR两分支各1282/3000相脉冲通过，"
        "但三相完整载波均为0；共同频域投影不可计算。4kHz/.57部分共同窗内TCR"
        " reload可显示与理想相等，不能把已拒绝载波算成成功。</p>"
    )
    for c in p["cases"]:
        parts.append(
            f"<details><summary>{c['carrier_hz']}Hz / {c['modulation_normalized']:.2f} / "
            f"{c['imposed_current_phase_rad']:.2f}rad：各分支实际聚合</summary>"
            "<table><thead><tr><th>方法/极性时点</th><th>通过/拒绝/不确定相脉冲</th>"
            "<th>自身完整载波</th><th>极性失配</th><th>旧独立相掩码基波幅值比</th>"
            "<th>共同基波幅值比/相位误差rad</th>"
        )
        for h in ORDERS:
            parts.append(f"<th>{h:+d}阶共同误差幅值 [全周期条件界]</th>")
        parts.append("</tr></thead><tbody>")
        for b in c["branches"]:
            w = b["common"]
            v = (
                "null（空集）"
                if w["projections"] is None
                else (
                    f"{w['fundamental_amplitude_ratio_on_mask']:.8g} / "
                    f"{w['fundamental_phase_error_rad_on_mask']:.5g}"
                )
            )
            parts.append(
                f"<tr><td>{_h(b['method'])}</td><td>{b['prior_pulse_mask_admitted']}/"
                f"{b['prior_rejected']}/{b['prior_uncertain']}</td>"
                f"<td>{b['own_full_carrier']['carriers']}</td><td>{b['prior_sign_mismatches']}</td>"
                f"<td>{b['prior_pulse_mask_ratio']:.8g}</td><td>{v}</td>"
            )
            if w["projections"] is None:
                parts.extend("<td>null</td>" for _ in ORDERS)
            else:
                for q in w["projections"]:
                    a, z = q["full_period_error_possible_magnitude"]
                    parts.append(
                        f"<td>{q['residual_magnitude_normalized']:.4g} [{a:.4g}, {z:.4g}]</td>"
                    )
            parts.append("</tr>")
        parts.append("</tbody></table></details>")
    parts.append(
        "<p>理想边沿极性oracle不等于真实检测器、reload时点极性可能过期。"
        "保留CR作者稿与TCR正式稿差异、物理桥路/电流环/实测频谱缺失；"
        "当前只读取审核聚合及代码，不执行仿真。</p></section>"
    )
    return "".join(parts)
