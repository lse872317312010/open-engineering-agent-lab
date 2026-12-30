"""Operator-local, data-only OpenBLDCData quality panel; never a paper entry."""

import argparse
import hashlib
import json
import math
from html import escape
from pathlib import Path

from benchmarks.openbldc_pg_quantization import COMMIT, PINS, notebook_record, source_identity

ROOT = Path(__file__).resolve().parents[2]
CODE = "benchmarks/openbldc_pg_quantization.py"
CODE_SHA = "4f86da31520b7f10ced33a0cb6f9898f859ee3784ee7b779685ffb585834f882"
RESULT_SHA = "76a52d72104a9c6f69f3f6f0a212c77013b429f26ed10e2944d063cb7d9c496a"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def regular(path, size_limit):
    p = Path(path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size <= size_limit,
        "linked, missing or oversized input",
    )
    return p.read_bytes()


def load_openbldc_pg_projection(result_path, result_sha, source_root):
    """Verify exact result and source bytes, never run benchmark or read a raw recording."""
    require(result_sha == RESULT_SHA, "exact reviewed OpenBLDC diagnostic required")
    require(digest(regular(ROOT / CODE, 100000)) == CODE_SHA, "reviewed diagnostic code differs")
    raw = regular(result_path, 100000)
    require(digest(raw) == RESULT_SHA, "reviewed diagnostic result differs")
    r = json.loads(raw)
    require(
        r["schema"] == "oeal.openbldc-pg-monitoring-diagnostic/1"
        and r["paper_count_increment"] == 0
        and r["hardware_acceptance"] is False
        and r["scientific_acceptance"] == "not_evaluated",
        "OpenBLDC result identity or acceptance scope differs",
    )
    source = r["source"]
    require(
        source["revision"] == COMMIT
        and source["rights"] == "CC BY 4.0"
        and source["notebook_byte_identity_checked"] is True
        and source["notebook_static_only"] is True
        and source["raw_csv_acquired"] is False
        and source["raw_csv_replayed"] is False
        and source["raw_access"] == "GitHub contents API and exact raw HTTPS both HTTP 404"
        and source["notebook_sha256"] == PINS["RPM_calculation.ipynb"][1]
        and source["readme_sha256"] == PINS["README.md"][1]
        and source["license_sha256"] == PINS["LICENSE"][1],
        "OpenBLDC source scope differs",
    )
    # Read exact source metadata/notebook saved labels only; no notebook execution.
    saved = notebook_record(source_identity(source_root))
    require(saved == r["notebook_saved_record"], "stored notebook labels differ")
    s = r["synthetic_only"]
    require(
        s["true_constant_rpm"] == 1004.1
        and s["detected_rises"] == 53348
        and s["ppr"] == 6
        and s["ticks_per_second"] == 1000
        and s["no_true_speed_ripple_in_fixture"] is True
        and s["source_min_below_ideal_grid"] is True
        and s["source_max_above_ideal_grid"] is True,
        "OpenBLDC synthetic scope differs",
    )
    rows = s["phases"]
    require(
        [a["phase_ticks"] for a in rows] == ["0", "1/4", "1/2", "3/4"],
        "OpenBLDC synthetic phase inventory differs",
    )
    for a in rows:
        e, v = a["observed_edge_tick_counts"], a["observed_revolution_tick_counts"]
        require(
            set(e) == {"9", "10"}
            and sum(e.values()) == 53347
            and set(v) == {"59", "60"}
            and sum(v.values()) == 53342
            and a["min_rpm"] == 1000
            and a["max_rpm"] == 60000 / 59
            and all(
                math.isfinite(a[k])
                for k in (
                    "mean_rpm",
                    "population_std_rpm",
                    "direct_edge_interval_population_std_rpm",
                )
            )
            and a["conditional_constant_speed_per_rev_bracket_rpm"] == [1000, 60000 / 59]
            and a["conditional_end_to_end_bracket_rpm"][0]
            < 1004.1
            < a["conditional_end_to_end_bracket_rpm"][1],
            "OpenBLDC synthetic count, interval or phase data differs",
        )
    return dict(report=r, result_sha=RESULT_SHA, code_sha=CODE_SHA)


def render_local_openbldc_pg_projection(p):
    r = p["report"]
    n = r["notebook_saved_record"]
    s = r["synthetic_only"]
    rows = s["phases"]
    v = rows[0]
    esc = escape
    parts = [
        '<section class="panel" data-data-quality="openbldc-pg">',
        "<h2>数据质量补充 · OpenBLDCData PG 转速观测</h2>",
        "<p><strong>独立数据质量分析，不新增论文，不代表原始数据复现。</strong>"
        "精确 Notebook、README 与 CC BY 4.0 许可的字节已核验；"
        "同一 commit 下 Notebook 引用的原始 CSV 通过 contents API 和 raw HTTPS 均返回 HTTP 404。"
        "未获得原始 CSV，未检查硬件时钟、原始采样序号、真实 PG 边沿或电流时序。"
        "只静态读取 Notebook 已保存的数字，不执行作者代码。</p><dl>",
        f"<dt>来源提交</dt><dd><code>{esc(COMMIT)}</code></dd>",
        f"<dt>Notebook SHA-256</dt><dd><code>{esc(PINS['RPM_calculation.ipynb'][1])}</code></dd>",
        f"<dt>独立诊断代码 SHA-256</dt><dd><code>{esc(p['code_sha'])}</code></dd>",
        f"<dt>私有汇总 SHA-256</dt><dd><code>{esc(p['result_sha'])}</code></dd></dl>",
        "<h3>原记录 vs 理想恒速计数</h3>",
        f"<p>Notebook 已保存 {n['source_recorded_rows']} 行、{n['source_duration_label_s']:.2f}s、"
        f"{n['rising_edges']} 个上升沿以及 {n['overlapping_six_edge_estimates']} 个相互重叠的"
        "六沿窗口。下表第二列为已保存数字而非本次数据回放，第三列是独立合成真值恒定"
        "1004.1rpm、六沿/转、理想1ms格点向上取整的反例。</p>",
        "<table><thead><tr><th>指标</th><th>Notebook 已保存</th><th>本次合成相位0</th>"
        "</tr></thead><tbody>",
    ]
    for label, left, right in (
        ("均值 rpm", n["saved_mean_rpm"], v["mean_rpm"]),
        ("总体标准差 rpm", n["saved_population_std_rpm"], v["population_std_rpm"]),
        ("最小 rpm", n["saved_min_rpm"], v["min_rpm"]),
        ("最大 rpm", n["saved_max_rpm"], v["max_rpm"]),
    ):
        parts.append(f"<tr><td>{label}</td><td>{left:.1f}</td><td>{right:.6f}</td></tr>")
    parts.extend(
        [
            "</tbody></table>",
            "<p>合成案例真实转速没有波动，但估计仍有约7.29rpm标准差。"
            "原 Notebook 最小值999.4、最大值1017.6 超出理想格点范围，"
            "因此不能据此证明原实验全部波动都由量化造成。</p>",
            "<h3>时间窗与条件性观测不确定性</h3>",
            f"<p>合成真实相邻沿 {s['true_edge_period_ms']:.6f}ms，每转 "
            f"{s['true_revolution_period_ms']:.6f}ms。理想首次高电平观测时刻为右端格点，"
            "真实边沿位于此前一个格点之后、当前格点以内。两观测端点误差相减，"
            "一转间隔的最坏绝对时间误差小于等于1ms（理想同一钟）。"
            f"约 {s['nominal_rpm_update_hz']:.2f}Hz 更新并不等同于1kHz即时转速，"
            "每窗反映先前一转的平均，中点约早于结束标记 "
            f"{s['conditional_end_epoch_mean_age_ms']:.3f}ms。"
            "连续窗口共用六个间隔中的五个，不能当作独立逐转测量。</p>",
            "<table><thead><tr><th>初相位/格点</th><th>9/10ms沿次数</th>"
            "<th>59/60ms转次数</th><th>六沿SD rpm</th><th>长跨度恒速条件区间 rpm</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a in rows:
        e = a["observed_edge_tick_counts"]
        q = a["observed_revolution_tick_counts"]
        lo, hi = a["conditional_end_to_end_bracket_rpm"]
        parts.append(
            f"<tr><td>{esc(a['phase_ticks'])}</td><td>{e['9']}/{e['10']}</td>"
            f"<td>{q['59']}/{q['60']}</td><td>{a['population_std_rpm']:.6f}</td>"
            f"<td>{lo:.6f}–{hi:.6f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>无丢沿、精确恒速且时钟标定正确时，单转条件性区间"
            f"{v['conditional_constant_speed_per_rev_bracket_rpm'][0]:.3f}–"
            f"{v['conditional_constant_speed_per_rev_bracket_rpm'][1]:.3f}rpm。"
            "长跨度区间只在这些强假设下适用，不是实际记录不确定度。"
            f"相位0单沿间隔直接换算标准差 {v['direct_edge_interval_population_std_rpm']:.4f}rpm，"
            "不能将六沿平均的较低波动误解为独立传感器精度。</p>",
            "<p>两独立等宽均匀端点量化差的标准差为1ms/√6，而 Notebook 使用1ms/√2近似；"
            f"在1004.1rpm线性化分别为 {s['independent_uniform_endpoint_diff_sigma_rpm']:.3f}、"
            f"{s['notebook_style_one_tick_over_sqrt2_sigma_rpm']:.3f}rpm。"
            "同一确定性采样格点的误差具有相关性，不能无条件套用任一统计模型。</p>",
            "<h3>工程边界</h3>",
            "<p>README 标识 healthy10 为 v1：时间戳对应1kHz定时器触发，"
            "并不证明 PG 采样或加速度计读取处于该同一时刻。未验证原始时钟校准、漏沿、抖动或顺序。"
            "单路 PG 上升沿计数不提供实际旋转方向或绝对角度。INA226 位于驱动器之前，"
            "是直流输入侧电流，不是相电流；本次没有读取任何原始电流或独立轴端转矩。"
            "<strong>科学及硬件验收尚未评价，论文数量增加0。</strong></p>",
            "<p>来源：Robertas Ūselis, Open BLDC Motor Test-Bench Dataset for Vibration "
            "and Current "
            'Analysis (2026), <a href="https://github.com/Atikas/OpenBLDCData">OpenBLDCData</a>, '
            "CC BY 4.0。本文为独立改编分析，未附原始文件。</p></section>",
        ]
    )
    return "".join(parts)


def render_standalone(projection):
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>OpenBLDCData PG 数据质量</title><style>"
        "body{font:16px/1.6 system-ui,sans-serif;background:#f2f6fa;color:#162636;margin:0}"
        ".panel{max-width:980px;margin:24px auto;padding:24px;background:white;border-radius:12px}"
        "table{border-collapse:collapse;width:100%;font-size:14px}"
        "td,th{border:1px solid #bbcbd7;padding:8px;text-align:left}"
        "th{background:#dce8f2}code{overflow-wrap:anywhere;font-size:12px}"
        "@media(max-width:700px){.panel{margin:8px;padding:12px}td,th{padding:3px;font-size:11px}}"
        "</style></head><body>" + render_local_openbldc_pg_projection(projection) + "</body></html>"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--result-sha", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    projection = load_openbldc_pg_projection(args.result, args.result_sha, args.source_root)
    with args.out.open("x", encoding="utf-8") as f:
        f.write(render_standalone(projection))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
