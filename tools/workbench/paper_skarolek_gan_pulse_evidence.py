"""Private source-agnostic numerical GaN evidence projection."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/electronics11091503"
SOURCE_SHA = "4225e6c0749dc93a62222ec62888761906e0b438d13cbc913db7d48c60eba59b"
RESULT_SHA = "27155a1eb586766b8bf39bb42b5faf157a4fbb481e53c4698c076180592d574b"
RECEIPT_SHA = "02c6905453cbc9fbf4c0d286e21f4212dc15ac06594169f74b5fab582ff43119"
ENTRY_SHA = "de29a7784208a07166d8ac167ce841596fca5b1e4c6ee76c4e7be7def74a2d61"
PAGE_SHA = {
    "4": "a9ae67e757b89dbcaee263fd3f7d352c99a1ff5ca6b13a50bb58c674dbe33211",
    "5": "b407497a8fdf986986de463886a88b1540567f9fe45ae0eebd2d14c583164734",
    "6": "c4e179b178f42be235cba77bf5bb53ea30368d78bfa477562ff9d30967af87bd",
    "9": "0cc6b6f4db3f0f07b78b6fe12a6091477a8c42be40893a3953f2b18deb30043c",
    "12": "ec8795a5c4a9656bd7ec629e4112cba25fbee89697bedd1d326d5968a3a37184",
}
PPM_SHA = "033d0ca44889de69a2527e29db41b451f2630630049f95f2830a318a34d5cef8"
ROOT = Path(__file__).resolve().parents[2]
CORE = {
    "benchmarks/skarolek_gan_pulse.py": ENTRY_SHA,
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
}
SCOPE = (
    "Conditional fixed-speed differential average-voltage port; no source current loop, "
    "switching/conduction/iron loss, hardware or actual THD replication."
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked_bytes(root, name, digest, size=None):
    path = root / name
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "linked, escaped or missing GaN evidence",
    )
    require(path.stat().st_size <= 1_000_000, "oversized GaN evidence")
    raw = path.read_bytes()
    require(
        (size is None or len(raw) == size) and hashlib.sha256(raw).hexdigest() == digest,
        "GaN evidence identity mismatch",
    )
    return raw


def checked_json(root, name, digest, size):
    raw = checked_bytes(root, name, digest, size)
    obj = json.loads(raw)
    # The sealed runner serializes page indices as integer keys, sorted numerically.
    # Restore that specific representation for the byte roundtrip only.
    canonical = dict(obj) if type(obj) is dict else {}
    if name == "result.json" and type(canonical.get("page_sha256")) is dict:
        canonical["page_sha256"] = {int(k): v for k, v in canonical["page_sha256"].items()}
    require(
        type(obj) is dict
        and (
            json.dumps(canonical, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode()
        == raw,
        "noncanonical GaN evidence",
    )
    return obj


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def load_skarolek_gan_pulse_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted GaN receipt")
    root = Path(os.path.abspath(root))
    r = checked_json(root, "result.json", RESULT_SHA, 32537)
    receipt = checked_json(root, "receipt.json", RECEIPT_SHA, 283)
    for path, digest in CORE.items():
        checked_bytes(ROOT, path, digest)
    require(
        receipt
        == dict(doi=DOI, entry_sha256=ENTRY_SHA, pdf_sha256=SOURCE_SHA, result_sha256=RESULT_SHA),
        "GaN receipt scope mismatch",
    )
    require(
        r["doi"] == DOI
        and r["pdf_sha256"] == SOURCE_SHA
        and r["pdf_bytes"] == 7036479
        and r["page_sha256"] == PAGE_SHA
        and r["ppm_sha256"] == PPM_SHA
        and r["scope"] == SCOPE
        and r["scientific_acceptance"] is False,
        "GaN source scope mismatch",
    )
    require(
        r["intake"]
        == dict(
            status="rejected",
            reason="empty or invalid page text; no OCR or guess fallback",
            raw_bytes=61484,
            raw_sha256="a37407ebdf332916642fb88c0f421ecd3c2a029536654d542fede8b6df2afbe1",
            control_glyphs=[[7, 1765, 1]],
        ),
        "GaN strict source refusal lost",
    )
    s = r["source"]
    require(
        close(s["pwm_hz"], 100000)
        and close(s["current_sample_control_hz"], 25000)
        and close(s["lut_hz"], 10)
        and s["pwm_per_control"] == 4
        and s["control_per_lut"] == 2500
        and s["pwm_per_lut"] == 10000
        and s["source_thd_numeric_available"] is False,
        "GaN cadence or THD mismatch",
    )
    require(
        s["thermal_display"]
        == dict(
            unlimited_max_c=61,
            limited_max_c=57,
            same_marker_before=[61, 61, 50],
            same_marker_after=[57, 55, 47],
            prose_hottest_drop_c=6,
        ),
        "GaN temperature display mismatch",
    )
    lut = s["lut"]
    require(
        [x["power_pu"] for x in lut] == [k / 10 for k in range(11)]
        and sum(x["within_3px"] for x in lut) == 6
        and all(
            close(
                x["fit_percent"],
                28.79 * x["power_pu"] - 24.74 * x["power_pu"] ** 2 + 8.102 * x["power_pu"] ** 3,
            )
            and abs(x["marked_percent"] - x["fit_percent"]) <= 6 * 14 / 247
            and x["lower_percent"] <= x["marked_percent"] <= x["upper_percent"]
            for x in lut
        ),
        "GaN LUT residual mismatch",
    )
    rows = s["table"]
    require(
        [(x["rpm"], x["load_ohm"]) for x in rows]
        == [(1500, r) for r in (200, 100, 50, 33)] + [(2000, r) for r in (200, 100, 50, 33, 25)]
        and sum(x["baseline_in_guard"] for x in rows) == 7
        and sum(x["limited_in_guard"] for x in rows) == 9,
        "GaN power inventory mismatch",
    )
    for x in rows:
        a, b = x["unlimited_a"], x["limited_a"]
        require(
            a > b > 0
            and close(x["dc_input_watts_saved"], 100 * (a - b))
            and close(x["conventional_input_reduction_percent"], 100 * (a - b) / a)
            and close(x["limited_denominator_percent"], 100 * (a - b) / b),
            "GaN source denominator mismatch",
        )
    m = r["modulation"]
    require(
        m["unshifted_negative_cases"] == 720
        and m["centered_plus_half_native_max"] < 1e-12
        and m["independent_voltage_max_v"] < 1e-10
        and len(m["rows"]) == 5
        and m["rows"][1]["literal_first_upper_short_slots"] == 618,
        "GaN pulse negative lost",
    )
    for x, threshold in zip(m["rows"], (0, 0.05, 0.1, 0.2, 0.12152), strict=True):
        require(
            close(x["threshold_fraction"], threshold)
            and close(x["min_duration_us"], 10 * threshold)
            and 0 <= x["voltage_vector_nonfundamental_ratio"]
            and x["rms_voltage_error_v"] <= x["max_voltage_error_v"],
            "GaN voltage evidence mismatch",
        )
    c = r["conditional"]
    inventory = [
        (0.0, 4, "dual"),
        (0.05, 4, "dual"),
        (0.1, 4, "dual"),
        (0.2, 4, "dual"),
        (0.12152, 4, "dual"),
        (0.05, 4, "literal_first"),
        (0.05, 1, "dual"),
    ]
    require(
        len(c) == 7 and sum(x["native_hold_intervals"] for x in c) == 31500,
        "GaN conditional inventory mismatch",
    )
    for x, (d, ratio, mode) in zip(c, inventory, strict=True):
        require(
            close(x["threshold_fraction"], d)
            and x["mode"] == mode
            and x["control_ratio"] == ratio
            and x["native_hold_intervals"] == 4500
            and x["independent_max_a"] < 1e-10
            and x["flux_cancel_negative_check_max_a"] < 1e-10
            and len(x["trace"]) == 46
            and [p[0] for p in x["trace"]] == [*range(1, 4500, 100), 4500]
            and all(len(p) == 4 and all(math.isfinite(v) for v in p) for p in x["trace"])
            and 0
            <= x["final_period_rms_delta_current_a"]
            <= x["final_period_peak_delta_current_a"],
            "GaN native evidence mismatch",
        )
    return dict(source=s, modulation=m, conditional=c)


def table(headers, rows):
    return (
        "<table><thead><tr>"
        + "".join("<th>" + escape(str(v)) + "</th>" for v in headers)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join("<td>" + escape(str(v)) + "</td>" for v in row) + "</tr>"
            for row in rows
        )
        + "</tbody></table>"
    )


def render_local_skarolek_gan_pulse(view):
    s, m, c = (view[k] for k in ("source", "modulation", "conditional"))
    power_rows = [
        [
            x["rpm"],
            x["load_ohm"],
            f"{x['unlimited_a']:.4f}",
            f"{x['limited_a']:.4f}",
            f"{x['dc_input_watts_saved']:.2f}",
            f"{x['source_percent']:.2f}",
            f"{x['conventional_input_reduction_percent']:.3f}",
            f"{x['limited_denominator_percent']:.3f}",
            "重叠" if x["baseline_in_guard"] else "不重叠",
        ]
        for x in s["table"]
    ]
    lut_rows = [
        [
            f"{x['power_pu']:.1f}",
            f"{x['marked_percent']:.3f}",
            f"{x['lower_percent']:.3f}–{x['upper_percent']:.3f}",
            f"{x['fit_percent']:.4f}",
            f"{x['fit_percent'] / 10:.4f}",
            "重叠" if x["within_3px"] else "不重叠",
        ]
        for x in s["lut"]
    ]
    mod_rows = [
        [
            f"{100 * x['threshold_fraction']:.3f}",
            f"{x['min_duration_us']:.4f}",
            x["switched_phase_slots"],
            x["literal_first_upper_short_slots"],
            f"{x['rms_voltage_error_v']:.4f}",
            f"{x['max_voltage_error_v']:.4f}",
            f"{100 * x['voltage_vector_nonfundamental_ratio']:.4f}",
        ]
        for x in m["rows"]
    ]
    native_rows = [
        [
            f"{100 * x['threshold_fraction']:.3f}",
            x["control_ratio"],
            x["mode"],
            x["native_hold_intervals"],
            f"{x['final_period_rms_delta_current_a']:.6f}",
            f"{x['final_period_peak_delta_current_a']:.6f}",
            f"{x['final_period_rms_voltage_error_v']:.6f}",
        ]
        for x in c
    ]
    parity = max(x["independent_max_a"] for x in c)
    cancel = max(x["flux_cancel_negative_check_max_a"] for x in c)
    return (
        '<section class="skarolek-gan-pulse-evidence" aria-label="GaN短脉冲证据">'
        "<h2>Skarolek 2022：GaN PMSM 100 kHz载波、25 kHz控制与短脉冲约束</h2>"
        f"<p>DOI {DOI}，CC BY，15页，7,036,479 B。原始PDF严格导入拒绝，"
        "页7一个控制字符，无OCR或清洗替代。</p>"
        "<h3>三种时钟必须分开</h3>"
        "<p>源台架：<strong>100 kHz PWM（10 µs）</strong>、"
        "<strong>25 kHz电流采样及控制计算（40 µs）</strong>、"
        "<strong>10 Hz LUT更新（100 ms）</strong>。"
        "4个载波/控制计算，2,500次控制计算、10,000载波/LUT更新；"
        "没有证明100 kHz电流环，ADC孔径和PWM装载时刻未确定。</p>"
        "<h3>源实测输入功率，不是独立器件损耗</h3>"
        "<p>100 V DC链路；表2为9组实测输入电流。"
        "以限制后电流分母计算源“Loss Decreased”列9/9舍入区间兼容，"
        "传统限制前分母7/9兼容。2000rpm/200Ω：0.573→0.557 A，"
        "1.60 W输入减少，印刷2.87%，以限制前分母2.792%。"
        "不等于GaN独立导通损耗测量或效率提升。"
        "图14可见最高显示61→57°C（4°C）；一个对应标记61→55°C（6°C），"
        "正文称最热点6°C，测点解释待定。作者没有数值THD表，只有定性电流波形描述。</p>"
        + table(
            (
                "rpm",
                "负载 Ω",
                "原电流 A",
                "限制后 A",
                "输入减少 W",
                "源 %",
                "前分母 %",
                "后分母 %",
                "前分母与源",
            ),
            power_rows,
        )
        + "<h3>实测LUT标记与三次拟合：百分数而非占空比分数</h3>"
        "<p>图13的11个标记与拟合6/11在3px纵向范围相交，6px全部可相交。"
        "Eq10输出百分数：P=1为12.152%=0.12152，100kHz时1.2152µs；"
        "不将12.152直接当占空比，不外推P∈[0,1]外。"
        "时间是全载波占空比换算，非实测门极脉宽/ADC孔径。</p>"
        + table(("P p.u.", "标记%", "3px区间%", "拟合%", "换算µs", "区间"), lut_rows)
        + "<h3>条件调制证据</h3>"
        "<p>Eq4–6中心化表达式直接用产生负占空比720/720；"
        f"加0.5后与原生平均SVPWM最大差{m['centered_plus_half_native_max']:.3e}。"
        "Eq7首条件与上端削脉冲重叠，字面优先5%留下618个上端短脉冲相位槽；"
        "图4显示双端削脉冲。工程双端阈值分支及字面优先分支均保留。"
        "下表电压矢量非基波比不是THD，更不是作者实测电流THD。</p>"
        + table(
            (
                "限制%",
                "换算µs",
                "改变相位槽",
                "字面残留上端短槽",
                "电压RMS差 V",
                "电压峰差 V",
                "电压矢量非基波比%",
            ),
            mod_rows,
        )
        + "<h3>条件原生差分电压端口验证：非作者反馈控制</h3>"
        "<p>源R=1.63Ω，Ld=10.3mH，Lq=10.9mH，2极对，固定2000rpm，"
        "100Vdc，条件电压矢量100/√3及15°负载角。比较10µs理想中点矢量与"
        "40µs预定指令保持；未知磁链和惯量在差分模型抵消。"
        f"7条件、31,500平均载波保持区间，独立最大局部电流差{parity:.3e} A，"
        f"改变虚拟磁链惯量抵消检查{cancel:.3e} A。"
        "ratio=1每载波更新是故意错误时钟对照，非作者实验；"
        "电流值仅为理想请求的差分响应，不是绝对电流或真实反馈闭环。"
        "无作者实际THD、开关/导通/铁耗、硬件复现或科学验收。</p>"
        + table(
            (
                "限制%",
                "载波/更新比",
                "规则",
                "原生区间",
                "末周期差分电流RMS A",
                "末周期峰 A",
                "末周期电压RMS差 V",
            ),
            native_rows,
        )
        + f"<details><summary>内容身份</summary><p>PDF {SOURCE_SHA}<br>结果 {RESULT_SHA}<br>"
        f"回执 {RECEIPT_SHA}<br>入口 {ENTRY_SHA}<br>七项核心依赖校验通过</p></details></section>"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    out = render_local_skarolek_gan_pulse(load_skarolek_gan_pulse_projection(a.root))
    with a.out.open("x", encoding="utf-8") as f:
        f.write(
            '<!doctype html><html lang="zh"><meta charset="utf-8"><title>GaN短脉冲证据</title>'
            "<style>body{font-family:system-ui;margin:2rem;max-width:1200px}"
            "table{border-collapse:collapse;font-size:.9rem}"
            "td,th{padding:6px;border:1px solid #aaa}</style>" + out + "</html>\n"
        )


if __name__ == "__main__":
    main()
