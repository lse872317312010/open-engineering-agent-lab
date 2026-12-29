"""Self-contained projection of selected full-rate signals, with links to every raw table."""

import base64
import json
from pathlib import Path

import numpy as np

from experiments.track_e_joint import study as parent
from experiments.track_e_joint.drive import require

GROUPS = {
    "zhang": [
        ("图 10–11 · 归一化", "fig11_ipf fig10_ip reversed_ipf reversed_ip", [2900, 4100]),
        *(
            (f"表 6 · Jm = {jm} × 10⁻⁶ kg·m²", f"{r}_ipf {r}_ip", None)
            for jm, r in [(130, "100"), (178, "073"), (232, "056")]
        ),
    ],
    "liu": [
        (
            "表 4 · 0 → 3 N·m",
            "t1_measured t1_request t1_cap_measured t1_cap_request t1_cap_accepted",
            None,
        ),
        ("表 5 · 0 → 3 N·m", "t2_measured t2_request", None),
        ("表 6 · 3 → 0.5 N·m", "t3_measured t3_request", None),
        ("表 7 · 3 → 0.5 N·m", "t4_measured t4_request", None),
    ],
    "wang": [
        ("运动中加载 · 750 / 1000 rpm", "rolling line_1000 phase_1000", None),
        ("静止加载 · 电流与阻尼", "capped damped balanced phase", None),
        ("静止加载 · 闭环与镜像", "printed opposite pi mirror", None),
    ],
    "kahsay": [
        (
            "4× T₂ · 反转与限矩",
            "reverse_4x limit request windup direct drawn bare positive brake aided",
            None,
        ),
        ("1–4× T₂ · 启动", "start_1x start_4x start_2x start_3x", None),
        ("1–4× T₂ · 反转", "reverse_1x reverse_4x reverse_2x reverse_3x", None),
    ],
}
CHANNELS = {
    "zhang": [
        ("负载角速度", "load_speed_rad_s", 1),
        ("电机角速度", "motor_speed_rad_s", 1),
        ("轴扭矩", "shaft_nm", 1),
        ("电机扭矩", "motor_nm", 1),
    ],
    "liu": [
        ("位置误差", "position_error_rad", 180 / np.pi),
        ("实测 q 电流", "iq_a", 1),
        ("请求 q 电流", "iq_ref_a", 1),
        ("限后 q 电流", "iq_limited_a", 1),
        ("估计加速度扰动", "rho_hat_rad_s2", 1),
    ],
    "wang": [
        ("输出轴扭矩", "shaft_nm", 1),
        ("电磁转矩 × 81", "electromagnetic_nm", 81),
        ("电机角速度", "motor_rad_s", 1),
        ("输出角速度", "output_rad_s", 1),
        ("扭转角 · 电机侧", "twist_rad", 1),
        ("实测 q 电流", "iq_a", 1),
    ],
    "kahsay": [
        ("负载速度", "load_speed_rad_s", 1),
        ("电机扭矩", "motor_torque_nm", 1),
        ("轴扭矩", "shaft_nm", 1),
        ("请求扭矩", "torque_request_nm", 1),
        ("轴扭矩反馈", "feedback_shaft_nm", 1),
        ("积分项", "integral_nm", 1),
    ],
}


def encode(x):
    return base64.b64encode(x.astype("<f8").tobytes()).decode("ascii")


def project(root, item):
    p = item["name"]
    groups = []
    for title, labels, window in GROUPS[p]:
        values = {}
        clock = None
        signals = {}
        for key in labels.split():
            meta = item["streams"][key]
            cols = meta["columns"]
            file = root / "traces" / p / meta["csv"]
            raw = parent.read_csv(file, cols)
            if clock is None:
                clock = raw[:, 0]
            require(np.array_equal(clock, raw[:, 0]), "unmatched time coordinates")
            series = {}
            for label, col, scale in CHANNELS[p]:
                if col not in cols:
                    continue
                j = cols.index(col)
                unit = (
                    "p.u."
                    if p == "kahsay"
                    else "°"
                    if col == "position_error_rad"
                    else meta["units"][j]
                )
                signals[col] = dict(label=label, unit=unit, scale=scale)
                series[col] = encode(raw[:, j])
            values[key] = series
        groups.append(
            dict(
                title=title,
                time=encode(clock),
                signals=signals,
                data=values,
                window=window or [0, len(clock) - 1],
            )
        )
    return groups


def render(root, ins, report, verify):
    series = {i["name"]: project(root, i) for i in report["by_doi"].values()}
    payload = json.dumps(
        dict(inputs=ins, report=report, series=series),
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).replace("<", "\\u003c")
    page = Path(__file__).with_name("view.html").read_text(encoding="utf-8")
    data = page.replace("__STUDY__", payload).encode("utf-8")
    out = root / "index.html"
    if verify:
        require(out.is_file() and out.read_bytes() == data, "HTML projection mismatch")
    else:
        with out.open("xb") as h:
            h.write(data)
