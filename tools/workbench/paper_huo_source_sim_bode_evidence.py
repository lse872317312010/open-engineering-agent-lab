"""Operator-local Huo simulation Bode evidence, separate from experimental DAC panels."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.15938/j.emc.2024.09.014"
ENTRY = "benchmarks/huo_source_sim_bode.py"
CODE_SHA = "a5a1f9754768821343107676c7f2b49bfb4027e9746229a7b3b03316d4d3d352"
RESULT_SHA = "9b8afa8f5ba0694772489cdb97c324a9eeae1850a3746a99e397e4bb23b413d1"
PDF_SHA = "840e691c5528b51bad8f3c7c7fba9cc621bf63cf60fad1a6a0a417584c0234a9"
PDF_BYTES = 11010582
FIG_SHA = "cad59d96eb555333da04a636252958988b405ad019223deb5fd3f9e7a094e52b"
MODEL_SHA = "165dfc4233b5433bb7bafc63e19aeea2045ad7dbacd28058bc9e4b1e875bab0f"
TEXT_SHA = "12932999e08ba6a63cde3d9ce0988956f8131637b46825d80715707659b9b77e"
ROW_SHA = "2e10097b9c557285addbf616baa2e52ad04dc541ab70cb4bd26aecf9fa8754f5"
MANIFEST_SHA = "3bc1f0c84b2bbcfb9df44fd8ed7fd580258ddeeb824b12809d3360938badfb69"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: CODE_SHA,
    "benchmarks/huo_source_dac.py":
        "99326e6dc0b0cf6e4770c87214e39bcf552109b7c3f1d715482e35b8f63e9eb1",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
}
MODES = ("asynchronous", "synchronous", "reconstruction")
LABELS = (653, 821, 1370)


def _bind(historical, manifest):
    # Caller must separately validate the public projection and use this raw manifest row.
    require(
        type(historical) is dict
        and historical.get("doi") == DOI
        and historical.get("group") == "B"
        and historical.get("in_fixed_24") == 1
        and document_hash(historical) == ROW_SHA,
        "reviewed Huo fixed24 identity differs",
    )
    require(
        type(manifest) is dict
        and manifest.get("doi") == DOI
        and manifest.get("intake_cohort") == "fixed24"
        and document_hash(manifest) == MANIFEST_SHA,
        "reviewed Huo DAC manifest differs",
    )


def _close(a, b):
    return type(a) in (int, float) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10)


def _interval(v):
    require(
        type(v) is list
        and len(v) == 2
        and all(type(x) in (float, int) and math.isfinite(x) for x in v)
        and v[0] <= v[1],
        "Huo display interval differs",
    )
    return v


def _contains(v, x):
    return v[0] <= x <= v[1]


def _validate(r):
    require(
        r["paper_doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["source_pages"] == 8
        and r["source_Fig8_RGB_sha256"] == FIG_SHA
        and r["source_Fig8_size"] == [1890, 1167]
        and r["source_nominal_sim_bus_V"] == 48
        and r["source_nominal_sim_pwm_hz"] == 20000
        and r["native_model_sha256"] == MODEL_SHA
        and r["source_transcription_sha256"] == TEXT_SHA
        and r["source_raw_measurement_rows"] == 0
        and all(
            r[k] is False
            for k in ("author_Simulink_replay", "full_paper_acceptance", "hardware_acceptance")
        ),
        "Huo simulation scope differs",
    )
    cases = r["source_Fig8_display_cases"]
    require(
        [(v["mode"], v["frequency_hz"]) for v in cases]
        == [
            (m, f)
            for m, label in zip(MODES, LABELS, strict=True)
            for f in (250, 300, label, 2000, 5000, 8000)
        ],
        "Huo Fig8 case inventory differs",
    )
    grid = {(v["mode"], v["frequency_hz"]): v for v in cases}
    for v in cases:
        for kind in ("phase_deg", "gain_dB"):
            item = v[kind]
            if kind == "gain_dB" and v["frequency_hz"] >= 2000:
                require(item is None, "Huo gain outside display scope")
                continue
            require(
                type(item["variants"]) is int
                and type(item["missing"]) is int
                and item["variants"] + item["missing"] == 9
                and 0 <= item["variants"] <= 9,
                "Huo display variant count differs",
            )
            if kind == "gain_dB" and (v["mode"], v["frequency_hz"]) == (MODES[0], LABELS[0]):
                require(
                    item["interval"] is None and item["variants"] == 0,
                    "Huo unresolved ASM gain differs",
                )
            else:
                require(item["variants"] >= 6, "Huo display recovery support differs")
                _interval(item["interval"])
    labels = r["source_bandwidth_labels"]
    require(
        [(v["mode"], v["source_reported_hz"]) for v in labels]
        == list(zip(MODES, LABELS, strict=True))
        and r["source_reported_Bode_labels_hz"] == list(LABELS),
        "Huo cutoff identity differs",
    )
    for v in labels:
        c = grid[v["mode"], v["source_reported_hz"]]
        gain = c["gain_dB"]["interval"]
        require(
            _contains(c["phase_deg"]["interval"], -45)
            and v["source_display_phase_contains_minus45"] is True
            and v["source_display_gain_interval_dB"] == gain
            and v["source_display_gain_contains_minus3"] is (None if gain is None else False)
            and (gain is None or not _contains(gain, -3)),
            "Huo cutoff semantics differ",
        )
    checks = r["fig8_fig9_phase_cross_checks"]
    require(
        [(v["mode"], v["frequency_hz"], v["fig9_reported_phase_deg"]) for v in checks]
        == [
            (m, f, p)
            for m, ps in zip(
                MODES, ((-21.76, -23.9), (-13.52, -18.55), (-7.05, -12.37)), strict=True
            )
            for f, p in zip((250, 300), ps, strict=True)
        ],
        "Huo separate Fig9 inventory differs",
    )
    for v in checks:
        interval = grid[v["mode"], v["frequency_hz"]]["phase_deg"]["interval"]
        require(
            v["fig8_display_phase_interval_deg"] == interval
            and not _contains(interval, v["fig9_reported_phase_deg"])
            and v["fig8_interval_contains_fig9"] is False,
            "Huo cross-check gap differs",
        )
    recovery = r["source_phase_recovery_cases"]
    require([v["mode"] for v in recovery] == list(MODES), "Huo recovery inventory differs")
    for v, expected in zip(recovery, (False, True, False), strict=True):
        a, b = [grid[v["mode"], f]["phase_deg"]["interval"] for f in (5000, 8000)]
        require(
            v["phase_5kHz_deg"] == a
            and v["phase_8kHz_deg"] == b
            and v["definite_phase_recovery"] is expected
            and (b[0] > a[1]) is expected,
            "Huo phase recovery witness differs",
        )
    responses = r["conditional_eq3_responses"]
    delays = [1e-4, 7.5e-5] + [(math.sqrt(3) - 1) / (4 * math.pi * f) for f in LABELS]
    require(
        [v["mode"] for v in responses]
        == ["asynchronous_2Ts", "synchronous_1p5Ts", "inferred_ASM", "inferred_SSM", "inferred_CRM"]
        and r["native_frequency_evaluations"] == 35,
        "Huo scalar Eq3 inventory differs",
    )
    for v, t in zip(responses, delays, strict=True):
        require(
            _close(v["Td_s"], t)
            and _close(v["phase45_hz"], (math.sqrt(3) - 1) / (4 * math.pi * t))
            and _close(v["magnitude3dB_hz"], 1 / (2 * math.pi * math.sqrt(2) * t))
            and _close(v["gain_at_phase45_dB"], -0.30112443794602956)
            and _close(v["phase_at_magnitude3dB_deg"], -90)
            and 0 <= v["native_reference_error"] < 1e-10,
            "Huo scalar cutoff arithmetic differs",
        )
        rows = v["frequency_points"]
        require(
            [x["frequency_hz"] for x in rows] == [250, 300, 2000, 5000, 8000],
            "Huo scalar frequency inventory differs",
        )
        for x in rows:
            w = 2 * math.pi * x["frequency_hz"]
            d = complex(1 - 2 * t * t * w * w, 2 * t * w)
            require(
                _close(x["gain_dB"], -20 * math.log10(abs(d)))
                and _close(x["phase_deg"], -math.degrees(math.atan2(d.imag, d.real)))
                and 0 <= x["reference_error"] < 1e-10,
                "Huo scalar response differs",
            )
    require(
        _close(r["source_sim_bandwidth_increase_ASM_percent"], (1370 / 653 - 1) * 100)
        and _close(r["source_sim_bandwidth_increase_SSM_percent"], (1370 / 821 - 1) * 100),
        "Huo source bandwidth ratio differs",
    )
    return r


def load_huo_bode_projection(result_path, result_sha, source_pdf, historical_row, manifest_row):
    _bind(historical_row, manifest_row)
    require(result_sha == RESULT_SHA, "reviewed Huo Bode result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Huo Bode result bytes differ")

    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate Huo Bode JSON key")
            out[k] = v
        return out

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Huo Bode aggregate",
    )
    _validate(r)
    pdf = Path(source_pdf).absolute()
    require(
        pdf.is_file() and pdf.resolve() == pdf and pdf.stat().st_size == PDF_BYTES,
        "Huo exact unlinked paper required",
    )
    with pdf.open("rb") as f:
        data = f.read(PDF_BYTES + 1)
    require(len(data) == PDF_BYTES and _digest(data) == PDF_SHA, "Huo source identity differs")
    for name, digest in PINS.items():
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest, "Huo Bode implementation differs"
        )
    return dict(report=r, result_sha=RESULT_SHA, code_sha=CODE_SHA)


def _fmt(v):
    return "未分离" if v is None else f"[{v[0]:.2f}, {v[1]:.2f}]"


def render_local_huo_bode(p):
    r = p["report"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="huo-simulation-bode">',
        "<h4>Huo 单采双更 · Fig.8 仿真Bode与Fig.9 相位核对</h4>",
        "<p>原作者48V、20kHz仿真图形，与既有Fig.11/12实验DAC审计分开。"
        "仅比较源图显示区间及独立Eq.3条件响应，不是作者Simulink全环重放，不分发原图。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>源图身份 <code>{FIG_SHA}</code><br>"
        f"审核代码 <code>{CODE_SHA}</code><br>原生模型 <code>{MODEL_SHA}</code><br>"
        f"派生结果 <code>{RESULT_SHA}</code></p>",
        "<h5>源Fig.8 标注截止与幅相判据</h5>",
        "<table><thead><tr><th>模式</th><th>源标注 Hz</th><th>相位含−45°</th>"
        "<th>显示增益 dB</th></tr></thead><tbody>",
    ]
    for mode, v in zip(("ASM", "SSM", "CRM"), r["source_bandwidth_labels"], strict=True):
        parts.append(
            f"<tr><td>{mode}</td><td>{v['source_reported_hz']}</td><td>是</td>"
            f"<td>{_fmt(v['source_display_gain_interval_dB'])}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>3/3 与−45°相容；SSM、CRM的标注处幅值不含−3dB，ASM颜色重叠无法分离。"
        "没有可靠低频增益或完整交越定位，不声称原图精确−3dB带宽。"
        "源标注相对ASM、SSM分别提高109.80%、66.87%，不是本次实测。</p>",
        "<h5>Fig.9 单独报告的仿真正弦相位与Fig.8显示区间</h5>",
        "<table><thead><tr><th>模式</th><th>Hz</th><th>Fig.8 °</th>"
        "<th>Fig.9 °</th></tr></thead><tbody>",
    ]
    for v in r["fig8_fig9_phase_cross_checks"]:
        parts.append(
            f"<tr><td>{('ASM', 'SSM', 'CRM')[MODES.index(v['mode'])]}</td>"
            f"<td>{v['frequency_hz']}</td><td>{_fmt(v['fig8_display_phase_interval_deg'])}</td>"
            f"<td>{v['fig9_reported_phase_deg']:.2f}</td></tr>"
        )
    s = r["source_phase_recovery_cases"][1]
    parts += [
        "</tbody></table>",
        "<p>0/6 图8相位区间含图9报告值。不同工况、对齐与图形显示误差仍可能存在，"
        "不判断作者错误或两图必属同次运行。SSM在5kHz至8kHz有确定相位回升，"
        f"由{_fmt(s['phase_5kHz_deg'])}°至{_fmt(s['phase_8kHz_deg'])}°；"
        "ASM不确定、CRM未显示确定回升。20kHz名义采样不能确立10kHz以上离散响应。</p>",
        "<h5>OEAL独立Eq.3条件模型与反例</h5>",
        "<p>35次原生标量频率计算与独立复数参考一致。"
        "K=2Td的二阶近似中，−45°频率与−3dB频率不相等。"
        "正参数相位严格单调，不能解释SSM上述回升；由标签反推的Td不是实测时延。</p>",
        "<table><thead><tr><th>条件</th><th>Td µs</th><th>−45° Hz</th>"
        "<th>−3dB Hz</th></tr></thead><tbody>",
    ]
    for name, v in zip(
        ("ASM 2Ts", "SSM 1.5Ts", "反推ASM", "反推SSM", "反推CRM"),
        r["conditional_eq3_responses"],
        strict=True,
    ):
        parts.append(
            f"<tr><td>{name}</td><td>{v['Td_s'] * 1e6:.2f}</td><td>{v['phase45_hz']:.2f}</td>"
            f"<td>{v['magnitude3dB_hz']:.2f}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>0行作者原始测量。未获得原完整控制器和Simulink运行条件；"
        "未宣称完整论文或硬件验收。</p></section>",
    ]
    return "".join(parts)
