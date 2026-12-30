"""Private projection of Wensing passive-impact reviewed native aggregates."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1109/tro.2016.2640183"  # canonical catalog DOI is lowercase
REPORT_DOI = "10.1109/TRO.2016.2640183"
ENTRY = "benchmarks/classic_wensing_unilateral.py"
MODULE = "benchmarks.classic_wensing_unilateral"
ROOT = Path(__file__).resolve().parents[2]
SOURCE_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
SOURCE_BYTES = 4871537
REVIEWED_CODE_SHA = "515a0cd0ebf72a907bda3f2aee70bad6aa40593b59a81067203919f51bb5d3bc"
REVIEWED_RESULT_SHA = "354fa7d0558bcc10b858abca85146901eaba6540658a27de6cd186e932e47940"


def _json(raw):
    def unique(items):
        data = {}
        for k, v in items:
            require(k not in data, "duplicate Wensing JSON key")
            data[k] = v
        return data

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Wensing aggregate JSON",
    )
    return r


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _close(a, b):
    return _number(a) and math.isclose(a, b, rel_tol=1e-11, abs_tol=1e-12)


def load_wensing_unilateral_projection(result_path, result_sha, pdf_path, catalog_row):
    """Verify exact reviewed result, author proof, catalog and code; no native run."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Wensing result identity required")
    entry = catalog_row.get("entrypoint")
    ref = catalog_row.get("cohort_ref")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(ref, dict)
        and ref.get("group") == "classic"
        and ref.get("id") == "8.2"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == MODULE,
        "catalog does not bind reviewed Wensing entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(
        code_sha == REVIEWED_CODE_SHA == entry.get("sha256"),
        "reviewed Wensing entrypoint bytes differ",
    )
    result_path = Path(result_path).absolute()
    raw = _file(result_path.parent, result_path.name).read_bytes()
    require(_digest(raw) == result_sha, "Wensing aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == REPORT_DOI
        and r["pdf_sha256"] == SOURCE_SHA
        and r["source"] == "Fig2, Fig3, Fig4, Eq1-4, Eq8, Eq13"
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Wensing source/scope identity differs",
    )
    # Exact author proof exceeds general small-artifact bound. Verify size first.
    pdf = Path(pdf_path).absolute()
    require(pdf.resolve() == pdf, "linked Wensing author proof")
    require(
        pdf.is_file()
        and pdf.stat().st_size == SOURCE_BYTES
        and _digest(pdf.read_bytes()) == SOURCE_SHA,
        "wrong original Wensing author proof PDF",
    )
    require(
        r["source_parameters"]
        == dict(body_kg=32.0, radius_m=0.1, contact_n_m=1e6, impact_speed_m_s=1.0)
        and r["assumed_gravity_m_s2"] == 9.81
        and r["scope"]
        == (
            "original ideal bilateral initial compression plus "
            "new conditional unilateral elastic contact"
        ),
        "Wensing source physical parameters differ",
    )
    cases = r["cases"]
    expected = [
        (ml, i, u, 0.00002)
        for ml in (0.3, 3.0, 10.0)
        for i in (0.001, 0.01, 0.1)
        for u in (False, True)
    ] + [(3.0, 0.01, u, 0.00001) for u in (False, True)]
    require(
        len(cases) == 20 and sum(c["native_steps"] for c in cases) == 275000,
        "Wensing aggregate run count differs",
    )
    nonnegative = (
        "compiled_frequency_error_rad_s",
        "effective_mass_kg",
        "first_native_peak_n",
        "matrix_mass_error_kg",
        "max_compression_error_m",
        "max_force_error_n",
        "max_normal_speed_error_m_s",
        "max_total_energy_error_j",
        "normal_impulse_balance_error_ns",
        "peak_sample_abs_error_n",
        "negative_reaction_impulse_ns",
    )
    for c, (ml, i, u, dt) in zip(cases, expected, strict=True):
        m = ml + 32 * i / (32 * 0.1**2 + i)
        w = math.sqrt(1e6 / m)
        release = (math.pi + 2 * math.atan(9.81 / w)) / w
        peak = m * 9.81 + math.sqrt((m * 9.81) ** 2 + 1e6 * m)
        require(
            c["leg_kg"] == ml
            and c["inertia_kg_m2"] == i
            and c["unilateral"] is u
            and c["dt_s"] == dt
            and c["native_steps"] == round(0.25 / dt)
            and all(_number(c[k]) and c[k] >= 0 for k in nonnegative)
            and all(
                _number(c[k])
                for k in (
                    "min_reaction_n",
                    "max_reaction_n",
                    "signed_reaction_impulse_ns",
                    "first_release_s",
                    "first_recontact_s",
                )
            )
            and _close(c["effective_mass_kg"], m)
            and _close(c["source_peak_n"], peak)
            and _close(c["source_first_zero_crossing_s"], release)
            and _close(c["conditional_ballistic_recontact_s"], release + 2 / 9.81)
            and c["matrix_mass_error_kg"] < 1e-12
            and c["compiled_frequency_error_rad_s"] < 1e-9
            and c["max_force_error_n"] < 1.1
            and c["peak_sample_abs_error_n"] < 0.03
            and c["max_total_energy_error_j"] < 3e-5
            and c["normal_impulse_balance_error_ns"] < 1e-4,
            "Wensing physical case or numerical aggregate differs",
        )
        if u:
            require(
                c["min_reaction_n"] == 0
                and c["negative_reaction_impulse_ns"] == 0
                and c["native_recontact_count"] == 1
                and abs(c["first_recontact_s"] - c["conditional_ballistic_recontact_s"]) < 3e-6,
                "Wensing unilateral contact witness differs",
            )
        else:
            require(
                c["min_reaction_n"] < 0
                and c["negative_reaction_impulse_ns"] > 0
                and c["native_recontact_count"] > 1,
                "Wensing attached spring negative witness differs",
            )
    for a, b in zip(cases[::2], cases[1::2], strict=True):
        require(
            _close(a["first_native_peak_n"], b["first_native_peak_n"]),
            "Wensing first compression pair differs",
        )
    require(
        cases[-1]["max_force_error_n"] < cases[9]["max_force_error_n"]
        and cases[-1]["max_total_energy_error_j"] < cases[9]["max_total_energy_error_j"],
        "Wensing center refinement witness differs",
    )
    return dict(report=r, result_sha=result_sha, code_sha=code_sha, pdf_sha=SOURCE_SHA)


def render_local_wensing_unilateral(p):
    """Display actual 20 aggregates and source analytics, no unobserved time traces."""
    r = p["report"]
    rows = r["cases"]
    bilateral = [c for c in rows if not c["unilateral"]]
    unilateral = [c for c in rows if c["unilateral"]]
    coarse_b, coarse_u, fine_b, fine_u = rows[8], rows[9], rows[-2], rows[-1]
    min_neg = min(c["min_reaction_n"] for c in bilateral)
    max_neg = max(c["min_reaction_n"] for c in bilateral)
    min_imp = min(c["negative_reaction_impulse_ns"] for c in bilateral)
    max_imp = max(c["negative_reaction_impulse_ns"] for c in bilateral)
    max_recontact = max(
        abs(c["first_recontact_s"] - c["conditional_ballistic_recontact_s"]) for c in unilateral
    )
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Wensing 被动冲击/单边地面接触 · 经典8.2</h4>",
        "<p>核对作者校样 Fig.2–4 与 Eq.1–4/8/13，以及实际执行产生的汇总。"
        "原文是理想双边弹簧参数研究；单边地面接触是新增明确假设，非作者原机器人实验。"
        "不画未归档的力/位移时间轨迹，不将附着弹簧的负向拉力称为作者错误。</p><dl>",
        f"<dt>原始作者校样 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>可信结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<h4>结构与参数 · 被动两自由度法向投影</h4>",
        "<p>m_b=32 kg，r=0.1 m，k_i=10⁶ N/m，向地表初速 1 m/s，"
        "初始相对关节速度/位移为零，零执行器力矩；g=9.81 m/s² 为显式假设。"
        "Fig.4 中心 m_l=3 kg、I=0.01 kg·m² 均为近似参数，"
        "本次独立网格选取 m_l=0.3/3/10 kg、I=0.001/0.01/0.1 kg·m²。</p>",
        "<p>压缩为正坐标 x=Jq，Hq̈=g_vec−Jᵀf。"
        "原文双边 f=k_i x；新增单边 f=k_i max(x,0)，零阻尼、无主动控制。"
        "原文 Eq.13 首次压缩峰值与等效质量解析关系保留；"
        "单边释放后采用独立解析自由飞行与再次接触事件。"
        "下表双边正向零交叉不等于真实再接触，单边才称再接触。</p>",
        "<h4>真实聚合结果 · 20 组 / 275000 原生积分步</h4>",
        "<p>同一组首次峰值按原文公式计算并与 RK4 采样峰值比较。"
        "负向冲量是 250 ms 内负反力绝对值积分；双边正向零交叉只是附着弹簧振动。"
        "积分时间网格为 20 µs，中心两组细化至 10 µs。</p>",
        "<table><thead><tr><th>m_l kg</th><th>I kg·m²</th><th>接触</th><th>步 µs</th>"
        "<th>原式峰 N</th><th>原生首峰 N</th><th>最低反力 N</th>"
        "<th>负向冲量 N·s</th><th>首释放/零交叉 ms</th>"
        "<th>首正向零交叉/再接触 ms</th></tr></thead><tbody>",
    ]
    for c in rows:
        mode = "单边" if c["unilateral"] else "双边"
        parts.append(
            f"<tr><td>{c['leg_kg']:g}</td><td>{c['inertia_kg_m2']:g}</td>"
            f"<th>{mode}</th><td>{c['dt_s'] * 1e6:.0f}</td>"
            f"<td>{c['source_peak_n']:.3f}</td><td>{c['first_native_peak_n']:.3f}</td>"
            f"<td>{c['min_reaction_n']:.3f}</td><td>{c['negative_reaction_impulse_ns']:.3f}</td>"
            f"<td>{c['first_release_s'] * 1e3:.6f}</td>"
            f"<td>{c['first_recontact_s'] * 1e3:.6f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>中心工况 · 初始压缩吻合不等于脱离后模型可用</h4>",
            f"<p>等效质量 {coarse_b['effective_mass_kg']:.6f} kg，原式首峰 "
            f"{coarse_b['source_peak_n']:.6f} N。原生 20/10 µs 首峰 "
            f"{coarse_b['first_native_peak_n']:.6f}/{fine_b['first_native_peak_n']:.6f} N。"
            "两种接触律在首次脱离前一致。</p>",
            f"<p>双边在 250 ms 内最低反力 {coarse_b['min_reaction_n']:.3f} N，"
            f"负向冲量 {coarse_b['negative_reaction_impulse_ns']:.3f} N·s；"
            f"全网格范围 {min_neg:.3f} 至 {max_neg:.3f} N、"
            f"{min_imp:.3f} 至 {max_imp:.3f} N·s。"
            "单边全部最低反力及负向冲量为 0；这只说明未粘接弹性地面的约束差异。</p>",
            f"<p>单边解析首释放 {coarse_u['source_first_zero_crossing_s'] * 1e3:.6f} ms，"
            f"再接触 {coarse_u['conditional_ballistic_recontact_s'] * 1e3:.6f} ms；"
            f"原生 20/10 µs 再接触 {coarse_u['first_recontact_s'] * 1e3:.6f}/"
            f"{fine_u['first_recontact_s'] * 1e3:.6f} ms。"
            "各单边工况在本窗口出现一次再接触，属于无阻尼假设，不是实机跳跃节拍。</p>",
            "<h4>原生/独立数值对照与细化</h4><dl>",
            f"<dt>广义质量与独立有效质量最大差</dt>"
            f"<dd>{max(c['matrix_mass_error_kg'] for c in rows):.3e} kg</dd>",
            f"<dt>已编译频率最大差</dt>"
            f"<dd>{max(c['compiled_frequency_error_rad_s'] for c in rows):.3e} rad/s</dd>",
            "<dt>首次采样峰值最大差</dt>"
            f"<dd>{max(c['peak_sample_abs_error_n'] for c in rows):.6f} N</dd>",
            f"<dt>独立解析力最大差（双边/所有）</dt>"
            f"<dd>{max(c['max_force_error_n'] for c in bilateral):.6f}/"
            f"{max(c['max_force_error_n'] for c in rows):.6f} N</dd>",
            f"<dt>中心单边细化，力最大差</dt><dd>{coarse_u['max_force_error_n']:.6f} → "
            f"{fine_u['max_force_error_n']:.6f} N</dd>",
            f"<dt>中心单边细化，广义总能量偏差</dt>"
            f"<dd>{coarse_u['max_total_energy_error_j']:.3e} → "
            f"{fine_u['max_total_energy_error_j']:.3e} J</dd>",
            "<dt>全组广义总能量最大偏差</dt>"
            f"<dd>{max(c['max_total_energy_error_j'] for c in rows):.3e} J</dd>",
            "<dt>法向冲量平衡最大差</dt>"
            f"<dd>{max(c['normal_impulse_balance_error_ns'] for c in rows):.3e} N·s</dd>",
            f"<dt>单边再接触最大时间差</dt><dd>{max_recontact * 1e6:.3f} µs</dd>",
            "</dl><p>原生固定网格未显式划分接触事件，独立标量解析模型处理事件。"
            "冲量平衡对照原生端点法向动量，不是力传感器测量。"
            "实际阻尼、接触几何、驱动器/完整腿模型及 Fig.13–15 步态记录尚未获得。"
            "<strong>完整原文数值复现及独立硬件门槛均未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
