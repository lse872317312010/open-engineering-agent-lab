"""Run the pinned IEMDC 2023 induction-drive Fig. 13 case and compare published curve geometry."""

import argparse
import csv
import hashlib
import json
import math
import os
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np

LABELS = {
    "speed": "转子电角速度",
    "torque": "电磁转矩",
    "id": "定向 d 轴电流",
    "iq": "定向 q 轴电流",
    "voltage": "定子电压矢量幅值",
    "flux": "定子磁链幅值",
}
SAMPLED = {"id", "iq", "voltage"}
DOI = "10.1109/IEMDC55163.2023.10238938"
CASE_ID = "motulator-iemdc2023-fig13"


def source_digest(root, example):
    files = sorted([*root.glob("motulator/**/*.py"), root / "LICENSE", root / example])
    h = hashlib.sha256()
    for path in files:
        h.update(
            path.relative_to(root).as_posix().encode()
            + b"\0"
            + hashlib.sha256(path.read_bytes()).digest()
        )
    return h.hexdigest()


def signal_at(stamps, values, target, *, hold=False):
    """Interpolate ordered path vertices using the right limit at a vertical segment."""
    x, y, t = (np.asarray(v, dtype=float) for v in (stamps, values, target))
    if (
        x.ndim != 1
        or x.shape != y.shape
        or x.size < 2
        or not np.isfinite(x).all()
        or not np.isfinite(y).all()
        or np.any(np.diff(x) < 0)
        or not np.isfinite(t).all()
        or np.any(t < x[0])
        or np.any(t > x[-1])
    ):
        raise ValueError("nonfinite, unsorted or unsupported comparison coordinates")
    idx = np.searchsorted(x, t, side="right") - 1
    if hold:
        return y[idx]
    following = np.minimum(idx + 1, x.size - 1)
    span = x[following] - x[idx]
    weight = np.divide(t - x[idx], span, out=np.zeros_like(t), where=span > 0)
    return y[idx] + weight * (y[following] - y[idx])


def simulate(mt, recipe):
    base = mt.BaseValues(**recipe["nominal"])
    motor = mt.InductionMotor(**recipe["motor"])
    mech = mt.Mechanics(J=recipe["J_kgm2"])
    mdl = mt.InductionMotorDrive(motor, mech, mt.Inverter(u_dc=recipe["dc_v"]))
    pars = recipe["controller"].copy()
    for prefix in ("alpha_c", "alpha_o", "alpha_s"):
        pars[prefix] = 2 * np.pi * pars.pop(prefix + "_hz")
    pars["i_s_max"] = pars.pop("i_s_max_pu") * base.i
    pars["tau_M_max"] = pars.pop("tau_M_max_nm")
    ctrl = mt.InductionMotorVectorCtrl(mt.InductionMotorVectorCtrlPars(**pars))
    schedule, solver = recipe["schedule"], recipe["solver"]
    ctrl.w_m_ref = lambda t: (t > schedule["speed_step_s"]) * (schedule["speed_step_pu"] * base.w)
    mdl.mech.tau_L_t = lambda t: (t > schedule["load_step_s"]) * schedule["load_step_nm"]
    run = mt.Simulation(mdl, ctrl, pwm=solver["model_pwm"], delay=solver["delay_samples"])
    run.simulate(t_stop=solver["stop_s"])
    c, p = ctrl.data, mdl.data
    if len(c.t) != round(solver["stop_s"] / pars["T_s"]) or abs(p.t[-1] - solver["stop_s"]) > 1e-10:
        raise ValueError("drive simulation did not complete the expected sampling interval")
    # Continuous histories contain both sides of a control boundary.
    plant_t, ctrl_t = np.round(p.t, 12), np.round(c.t, 12)
    channels = {
        "speed": (plant_t, p.w_m / base.w),
        "torque": (plant_t, p.tau_M / base.tau),
        "id": (ctrl_t, c.i_s.real / base.i),
        "iq": (ctrl_t, c.i_s.imag / base.i),
        "voltage": (ctrl_t, np.abs(c.u_s) / base.u),
        "flux": (plant_t, np.abs(p.psi_ss) / base.psi),
    }
    return base, channels


def write_native_csvs(output, raw):
    for group, keys in (
        ("plant", ["speed", "torque", "flux"]),
        ("control", ["id", "iq", "voltage"]),
    ):
        with (output / (group + ".csv")).open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["time_s", *[k + "_pu" for k in keys]])
            writer.writerows(zip(raw[keys[0]][0], *(raw[k][1] for k in keys), strict=True))


def load_upstream(upstream, source):
    if source_digest(upstream, source["example"]) != source["source_sha256"]:
        raise ValueError("pinned motulator source digest mismatch")
    sys.path.insert(0, str(upstream.resolve()))
    os.environ.setdefault("MPLBACKEND", "Agg")
    import motulator as mt

    if Path(mt.__file__).resolve().parent != (upstream / "motulator").resolve():
        raise ValueError("a different motulator module is already loaded")
    return mt


def execute(recipe_path, upstream, output, reference_path=None):
    cfg = json.loads(recipe_path.read_bytes())
    if (
        cfg["schema"] != "oeal.paper-case.v1"
        or cfg["case_id"] != CASE_ID
        or cfg["paper"]["doi"] != DOI
    ):
        raise ValueError("unsupported paper or figure")
    source = cfg["upstream"]
    mt = load_upstream(upstream, source)
    path = reference_path or recipe_path.parent / cfg["reference"]["path"]
    ref_bytes = path.read_bytes()
    if hashlib.sha256(ref_bytes).hexdigest() != cfg["reference"]["sha256"]:
        raise ValueError("published-figure reference digest mismatch")
    ref = json.loads(ref_bytes)
    if (
        ref["pdf_sha256"] != cfg["paper"]["pdf_sha256"]
        or ref["doi"].lower() != DOI.lower()
        or ref["figure"] != 13
        or ref["pdf_page"] != 8
        or [c["key"] for c in ref["channels"]] != list(LABELS)
    ):
        raise ValueError("unexpected figure provenance or channel identity")
    base, raw = simulate(mt, cfg)
    scored = []
    step = cfg["solver"]["score_grid_s"]
    for r in ref["channels"]:
        key = r["key"]
        stamps, values = raw[key]
        lo = max(stamps[0], r["time_s"][0])
        hi = min(stamps[-1], r["time_s"][-1])
        tq = np.arange(math.ceil(lo / step), math.floor(hi / step) + 1) * step
        model = signal_at(stamps, values, tq, hold=key in SAMPLED)
        figure = signal_at(r["time_s"], r["values_pu"], tq)
        residual = model - figure
        scored.append(
            dict(
                key=key,
                label=LABELS[key],
                unit="p.u.",
                time_s=tq.tolist(),
                simulated=model.tolist(),
                paper_time_s=r["time_s"],
                paper_values=r["values_pu"],
                reference_pu=figure.tolist(),
                residual_pu=residual.tolist(),
                rmse=float(np.sqrt(np.mean(residual**2))),
                max_abs=float(np.max(np.abs(residual))),
                half_stroke_pu=r["half_stroke_pu"],
                half_stroke_time_s=r["half_stroke_time_s"],
            )
        )
    result = dict(
        schema="oeal.paper-figure-replay.v1",
        case_id=cfg["case_id"],
        channels=scored,
        setup={
            k: cfg[k]
            for k in ("nominal", "motor", "J_kgm2", "dc_v", "controller", "schedule", "solver")
        },
        sources=dict(
            paper=cfg["paper"], upstream=source, reference_sha256=cfg["reference"]["sha256"]
        ),
        base=dict(
            omega_e_rad_s=base.w,
            torque_nm=base.tau,
            current_peak_a=base.i,
            voltage_peak_v=base.u,
            flux_wb=base.psi,
        ),
        runtime={k: version(k) for k in ("numpy", "scipy", "matplotlib")},
        limitations=[
            "论文图线来自模拟。作者没有给出实机采样或复现容差。",
            "论文未注明生成图的源码提交。本算例固定使用同时期 v0.1.4。",
            "电机采用算法 3 的 Γ 参数。控制器采用源码中略有舍入的逆 Γ 参数。",
            "数字化保留了绘图时简化的折线，1 ms 等距评分网格可能跨过细小采样变化。",
        ],
    )
    output.mkdir(parents=True, exist_ok=True)
    file = output / "pilot.json"
    temp = output / ".pilot.json.tmp"
    temp.write_text(
        json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"
    )
    temp.replace(file)
    write_native_csvs(output, raw)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe", type=Path, required=True)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    execute(args.recipe, args.upstream, args.output, args.reference)
