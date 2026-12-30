"""Private Fig8 source aggregate and impedance-phase ambiguity projection."""

import cmath
import json
import math
from pathlib import Path

from benchmarks.classic_paper_components import jansen_hfi_features
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/28.370269"
ROW_SHA = "f115b6da4a0db0a7899544dc6d1d581120c1ca29314df4e26aac62889b5bbcb1"
RESULT_SHA = "e605251e06974e0935687f9453f443278795c312902658d8a11f58ffe81fe46b"
PDF_SHA = "a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34"
ENTRY_SHA = "f8596f56dd23d5065864f52193b708fa3d06e6b775be981d611d72bc1777ae2e"
CORE = {
    "benchmarks/classic_paper_components.py": (
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa"
    ),
    "examples/paper/classic_jansen.json": (
        "31bf6d56117250ce69c6e6bfba6bc7693b28adc761ec0c3b26d96ea8b165938f"
    ),
    "examples/paper/classic_jansen.md": (
        "d6550154093a13cfbeba3f9eef653448b1795189937ecd6907f9d21ad4b92a95"
    ),
}


def _band(a):
    require(
        isinstance(a, list)
        and len(a) == 2
        and all(type(x) in (int, float) and math.isfinite(x) for x in a)
        and 0 <= a[0] <= a[1],
        "Jansen finite positive interval differs",
    )
    return a


def _near(a, b):
    return type(a) in (float, int) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10)


def _verify_complex(witness, mags, phases):
    z = [
        complex(r, x)
        for r, x in zip(witness["resistance_ohm"], witness["reactance_ohm"], strict=True)
    ]
    require(
        len(z) == 2
        and all(
            zz.real > 0
            and zz.imag > 0
            and _near(abs(zz), mag)
            and _near(math.degrees(cmath.phase(zz)), phi)
            and _near(m, mag)
            for zz, mag, phi, m in zip(
                z, mags, phases, witness["impedance_magnitudes_ohm"], strict=True
            )
        ),
        "Jansen passive phase witness differs",
    )
    ratio = (z[1] - z[0]) / (z[1] + z[0])
    require(
        _near(witness["ratio_magnitude"], abs(ratio))
        and _near(witness["ratio_phase_deg"], math.degrees(cmath.phase(ratio))),
        "Jansen complex circular ratio differs",
    )


def load_jansen_fig8_loading_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "5.5"
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and document_hash(historical_row) == ROW_SHA,
        "Jansen canonical classic5.5 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Jansen Fig8 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Jansen Fig8 aggregate identity differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.classic-jansen-fig8-loading/1"
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["benchmark_sha256"] == ENTRY_SHA
        and r["component_hashes"] == CORE
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Jansen scope or aggregate identity differs",
    )
    for name, digest in {**CORE, "benchmarks/classic_jansen_fig8_loading.py": ENTRY_SHA}.items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Jansen reviewed code differs")
    p = Path(pdf_path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == 806131,
        "exact unlinked Jansen PDF required",
    )
    source = p.read_bytes()
    require(
        source.startswith(b"%PDF-") and _digest(source) == PDF_SHA, "Jansen PDF identity differs"
    )
    keys = ("mod1_light", "mod1_heavy", "mod2_light", "mod2_heavy")
    require(set(r["cases"]) == set(keys), "Jansen source case identity differs")
    for k in keys:
        row = r["cases"][k]
        require(
            row["source_frequency_hz"] == row["actual_source_frequency_hz"] == 60
            and row["normalized_carrier_hz"] == 500
            and row["current_rms_a"] == (1 if k.endswith("light") else 14)
            and row["low_angles_electrical_deg"] == [60, 240]
            and row["high_angles_electrical_deg"] == [140, 320],
            "Jansen source angle, loading or normalization identity differs",
        )
        lo, hi = _band(row["low_angle_pair_ohm"]), _band(row["high_angle_pair_ohm"])
        require(lo[0] > 0 and hi[0] > 0, "Jansen nonpositive impedance")
        expected = [
            max(0.0, (hi[0] - lo[1]) / (hi[0] + lo[1])),
            max(0.0, (hi[1] - lo[0]) / (hi[1] + lo[0])),
        ]
        require(
            all(
                _near(a, b)
                for a, b in zip(_band(row["angular_modulation_index"]), expected, strict=True)
            ),
            "Jansen modulation normalization differs",
        )
        mags = [sum(lo) / 2, sum(hi) / 2]
        scalar = (mags[1] - mags[0]) / (mags[1] + mags[0])
        require(
            _near(row["scalar_center_ratio"], scalar)
            and _near(row["ideal_normalization_ratio"], scalar)
            and _near(row["same_phase_witness"]["ratio_magnitude"], scalar),
            "Jansen scalar ratio differs",
        )
        _verify_complex(row["same_phase_witness"], mags, [45, 45])
        _verify_complex(row["different_phase_witness"], mags, [30, 60])
        require(
            row["different_phase_witness"]["ratio_magnitude"] > scalar,
            "Jansen complex phase ambiguity lost",
        )
    for m in ("mod1", "mod2"):
        c = r["contrasts"][m]
        light = r["cases"][f"{m}_light"]["angular_modulation_index"]
        heavy = r["cases"][f"{m}_heavy"]["angular_modulation_index"]
        require(
            c["light"] == light
            and c["heavy"] == heavy
            and light[0] > 0
            and c["heavy_over_light_interval"] == [heavy[0] / light[1], heavy[1] / light[0]]
            and c["intervals_overlap"] is (max(light[0], heavy[0]) <= min(light[1], heavy[1])),
            "Jansen loading contrast differs",
        )
    require(
        not r["contrasts"]["mod1"]["intervals_overlap"]
        and r["contrasts"]["mod2"]["intervals_overlap"],
        "Jansen source contrast differs",
    )
    # Exercise existing guard only, no solver or fresh experiment invoked.
    try:
        jansen_hfi_features(1.0, 0.001, 0.002, 60.0, 0.0, 0.0, 0.0, 0.0, 0)
    except ValueError:
        pass
    else:
        raise ValueError("Jansen 60Hz source incorrectly admitted to 500Hz fixture")
    return dict(result_sha=result_sha, cases=r["cases"], contrasts=r["contrasts"])


def _fmt(a):
    return f"[{a[0]:.5f}, {a[1]:.5f}]"


def render_local_jansen_fig8_loading(p):
    out = [
        '<section class="paper-local-evidence">'
        '<h4>Jansen/Lorenz Fig.8 锁转负载与阻抗相位（本地）</h4>',
        "<p>原图 60 Hz、1/14 Arms、定子 d 轴、两种转子槽改造。每条曲线选 4 个角度标记邻域，"
        "60/240° 与 140/320° 电角度组的幅值均值；不是完整曲线傅里叶系数或极值。"
        "±5 像素显示区间不是测量置信区间。</p>",
        "<table><thead><tr><th>改造 / A rms</th><th>低角组 Ω</th><th>高角组 Ω</th>"
        "<th>幅值调制指标</th><th>同相假设比值</th><th>异相假设比值/相位°</th></tr></thead><tbody>",
    ]
    for m in ("mod1", "mod2"):
        for s in ("light", "heavy"):
            row = p["cases"][f"{m}_{s}"]
            diff = row["different_phase_witness"]
            out.append(
                f"<tr><td>{m[-1]} / {row['current_rms_a']}</td>"
                f"<td>{_fmt(row['low_angle_pair_ohm'])}</td><td>{_fmt(row['high_angle_pair_ohm'])}</td>"
                f"<td>{_fmt(row['angular_modulation_index'])}</td><td>{row['scalar_center_ratio']:.5f}</td>"
                f"<td>{diff['ratio_magnitude']:.5f} / {diff['ratio_phase_deg']:.2f}°</td></tr>"
            )
    a, b = (p["contrasts"][m] for m in ("mod1", "mod2"))
    out.extend(
        [
            "</tbody></table>",
            f"<p>改造1 重/轻载调制比 {_fmt(a['heavy_over_light_interval'])}，区间不重合；"
            f"改造2 重/轻载调制比 {_fmt(b['heavy_over_light_interval'])}，区间重合，"
            "但不能证明完全不变或重载调制为零。</p>",
            "<p>同一阻抗幅值可由两组不同被动 R/L 相位产生；共同 45° 与 30°/60° 的复圆分量比不同。"
            "这是相位不可辨识反例，不是作者实测估计误差。原图 60 Hz 输入被现有 HFI 适配器拒绝；"
            "仅 500 Hz/1 V 归一化算术匹配理想无损模型，不是物理频率外推。</p>",
            "<p>与 Fig.10 频率/调制尺度比较及 Fig.12/13 时钟实验分开。"
            "未获得原始复阻抗相位、动态观测器、完整科学或硬件验收。</p>",
            f"<details><summary>聚合证据身份</summary><p>报告：{_h(p['result_sha'])}</p></details></section>",
        ]
    )
    return "".join(out)
