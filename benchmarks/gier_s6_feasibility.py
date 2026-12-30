"""Actual companion S6 MTPC/FW table feasibility under the existing Gier S5 model."""

import argparse
import hashlib
import io
import json
import math
import os
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from benchmarks import gier_fem_reference as fem
from oeal.algorithm_model import compile_model
from oeal.multiphysics import rk4
from oeal.paper_source import ingest_source

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/en17236096"
COMPANION = "10.3390/en17194796"
PDF_SHA = "4b31229e5f03aeffc8551ce7b7360a96d178d5d27f0b487a94e32a8aed7e2763"
FEM_SHA = "d1d1df8c2da700e2536567fbd2ea1d05bb8bba72e7dead7308c66ad37589b35a"
S5_SHA = "cced6502d091bf78ba86174d52239891008760cd7d9ebd1632a96f3a7c0ac588"
S6_SHA = "789838fff35b5c2c9881d8146702db466fa6339535930f7381636396ab54cfa8"
FEM_CODE = "90058b8fe25cc26e5e93e2c22432a3c78ab9ba9654346810a324c4d6e54b1270"
SOURCE_CODE = "b9bb3a39f50321f62a8d5396e3674604af86a162f8d2f4b3eb55e51372dd4575"
COMPILER = "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
CORE = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PAPER_SOURCE_SHA = "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
PINS = {
    "benchmarks/gier_fem_reference.py": FEM_CODE,
    "examples/paper/gier_fem_reference.md": SOURCE_CODE,
    "src/oeal/algorithm_model.py": COMPILER,
    "src/oeal/multiphysics.py": CORE,
    "src/oeal/paper_source.py": PAPER_SOURCE_SHA,
}
POLES, R, IMAX, UDC = 4, 0.0436, 250.0, 600.0
UMAX = UDC / math.sqrt(3)


def digest(path):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file():
        raise ValueError("exact unlinked source required")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def exact(path, size, sha):
    p = Path(path).absolute()
    if digest(p) != sha or p.stat().st_size != size:
        raise ValueError("exact source bytes differ")
    return p


def source_rows(archive):
    import openpyxl

    with zipfile.ZipFile(archive) as z:
        data = z.read("File S6.xlsx")
    if hashlib.sha256(data).hexdigest() != S6_SHA:
        raise ValueError("exact S6 workbook differs")
    with io.BytesIO(data) as content:
        w = openpyxl.load_workbook(content, read_only=True, data_only=True)
        try:
            if w.sheetnames != ["TrqMax", "Id", "Iq"]:
                raise ValueError("unexpected S6 sheet identity")
            a, b, c = (list(w[k].values) for k in ("Id", "Iq", "TrqMax"))
        finally:
            w.close()
    torques = [float(x) for x in a[3][3:91]]
    if torques != [float(x) for x in range(0, 174, 2)] + [173.4]:
        raise ValueError("S6 torque headers differ")
    if [float(x) for x in b[3][3:91]] != torques:
        raise ValueError("S6 dq torque axes differ")
    if (a[1][1], b[1][1], c[2][1], c[2][2]) != (
        "d-axis current [A]",
        "q-axis current [A]",
        "n [rpm]",
        "Tmax [Nm]",
    ):
        raise ValueError("S6 units differ")
    rows = []
    maxcurve = []
    for i, (d, q, m) in enumerate(zip(a[4:], b[4:], c[3:], strict=True)):
        speed = 100 * i
        if d[2] != speed or q[2] != speed or m[1] != speed:
            raise ValueError("S6 speed axes differ")
        mx = float(m[2])
        maxcurve.append((speed, mx))
        for j, ref in enumerate(torques, 3):
            id_, iq = float(d[j]), float(q[j])
            rows.append((speed, ref, mx, id_, iq))
    if len(rows) != 15048 or len(maxcurve) != 171:
        raise ValueError("S6 row count differs")
    return rows, maxcurve


def independent_lookup(a, d, q):
    if not (-280 <= d <= 280 and -280 <= q <= 280):
        raise ValueError("outside S5 domain")
    i = min(math.floor((d + 280) / 10), 55)
    j = min(math.floor((q + 280) / 10), 55)
    x = (d - fem.AXIS[i]) / 10
    y = (q - fem.AXIS[j]) / 10
    return math.fsum(
        float(a[i + r, j + s]) * (x if r else 1 - x) * (y if s else 1 - y)
        for r in (0, 1)
        for s in (0, 1)
    )


def evaluate(maps, model, row):
    speed, ref, mx, d, q = row
    om = speed * math.tau / 60 * POLES
    pd, pq = (independent_lookup(maps[k], d, q) for k in ("FluxD", "FluxQ"))
    ud, uq = R * d - om * pq, R * q + om * pd
    native = fem.sample(maps, d, q, om, R, ud, uq)
    y = model.step(native, model.initial_state)["outputs"]
    torque = 6 * (pd * q - pq * d)
    if abs(y["Te"] - torque) > 1e-9:
        raise ValueError("compiled torque differs from independent identity")
    drift = float(max(abs(y["dd"]), abs(y["dq"])))
    v = math.hypot(ud, uq)
    trqmap = independent_lookup(maps["Trq"], d, q)
    # Same operating point, intentionally incorrect speed units and peak/RMS convention.
    wrong_p = math.hypot(R * d - om / POLES * pq, R * q + om / POLES * pd)
    other_r = math.hypot(0.073 * d - om * pq, 0.073 * q + om * pd)
    return dict(
        speed_rpm=speed,
        target_label_Nm=ref,
        Tmax_source_Nm=mx,
        current_A=[d, q],
        current_norm_peak_A=math.hypot(d, q),
        voltage_peak_V=v,
        torque_Nm=torque,
        source_S5_torque_Nm=trqmap,
        clamped_label_error_Nm=torque - min(ref, mx),
        raw_label_error_Nm=torque - ref,
        compiled_torque_error_Nm=abs(y["Te"] - torque),
        compiled_derivative_A_s=drift,
        mechanical_speed_voltage_V=wrong_p,
        target_equivalent_R_voltage_V=other_r,
        _voltage=[ud, uq],
    )


def summary(rows):
    def stat(k):
        v = [abs(x[k]) for x in rows]
        return dict(max=max(v), rms=math.sqrt(math.fsum(x * x for x in v) / len(v)))

    return dict(
        rows=len(rows),
        saturated_request_count=sum(x["target_label_Nm"] > x["Tmax_source_Nm"] for x in rows),
        clamped_label_error_Nm=stat("clamped_label_error_Nm"),
        raw_label_error_Nm=stat("raw_label_error_Nm"),
        compiled_error_Nm=stat("compiled_torque_error_Nm"),
        compiled_equilibrium_residual_A_s=stat("compiled_derivative_A_s"),
        S5_torque_identity_max_error_Nm=max(
            abs(x["torque_Nm"] - x["source_S5_torque_Nm"]) for x in rows
        ),
        current_norm_peak_max_A=max(x["current_norm_peak_A"] for x in rows),
        voltage_peak_max_V=max(x["voltage_peak_V"] for x in rows),
        current_strict_over_limit_count=sum(x["current_norm_peak_A"] > IMAX + 1e-8 for x in rows),
        voltage_strict_over_limit_count=sum(x["voltage_peak_V"] > UMAX + 1e-8 for x in rows),
        voltage_over_limit_0p1V_count=sum(x["voltage_peak_V"] > UMAX + 0.1 for x in rows),
        voltage_over_limit_1V_count=sum(x["voltage_peak_V"] > UMAX + 1 for x in rows),
        false_voltage_feasible_mechanical_speed_count=sum(
            x["voltage_peak_V"] > UMAX + 1e-8 and x["mechanical_speed_voltage_V"] <= UMAX
            for x in rows
        ),
        target_equivalent_R_over_limit_count=sum(
            x["target_equivalent_R_voltage_V"] > UMAX + 1e-8 for x in rows
        ),
        wrong_peak_as_rms_over_current_count=sum(
            x["current_norm_peak_A"] * math.sqrt(2) > IMAX + 1e-8 for x in rows
        ),
    )


def finite_search(maps, speed, step):
    # Feasible sampled lower bound under SAME interpolated model, not optimizer certification.
    x = np.arange(-250, 251, step, dtype=float)
    d, q = np.meshgrid(x, x, indexing="ij")
    mask = d * d + q * q <= IMAX**2
    d, q = d[mask], q[mask]
    i = np.minimum(np.floor((d + 280) / 10).astype(int), 55)
    j = np.minimum(np.floor((q + 280) / 10).astype(int), 55)
    u = (d + 280) / 10 - i
    v = (q + 280) / 10 - j

    def lookup(a):
        return (
            (1 - u) * (1 - v) * a[i, j]
            + u * (1 - v) * a[i + 1, j]
            + (1 - u) * v * a[i, j + 1]
            + u * v * a[i + 1, j + 1]
        )

    pd, pq = lookup(maps["FluxD"]), lookup(maps["FluxQ"])
    omega = speed * math.tau / 60 * POLES
    volt = np.hypot(R * d - omega * pq, R * q + omega * pd)
    torque = 6 * (q * pd - d * pq)
    valid = volt <= UMAX
    if not np.any(valid):
        raise ValueError("no finite feasible point")
    idx = int(np.argmax(np.where(valid, torque, -np.inf)))
    return dict(
        step_A=step,
        feasible_grid_points=int(np.sum(valid)),
        max_sampled_torque_Nm=float(torque[idx]),
        current_A=[float(d[idx]), float(q[idx])],
        voltage_peak_V=float(volt[idx]),
    )


def local_clamp(maps, model, row):
    i0 = np.array(row["current_A"])
    om = row["speed_rpm"] * math.tau / 60 * POLES
    ud, uq = row["_voltage"]
    factor = min(1.0, UMAX / math.hypot(ud, uq))
    ud, uq = ud * factor, uq * factor

    def rhs(x, reference):
        a = fem.sample(maps, *x, om, R, ud, uq)
        if reference:
            return fem.independent_derivative(a)
        y = model.step(a, model.initial_state)["outputs"]
        return np.array([y["dd"], y["dq"]])

    a, b = i0.copy(), i0.copy()
    for k in range(2):
        a = rk4(lambda _t, x: rhs(x, False), k * 50e-6, a, 50e-6)
    for k in range(4):
        b = rk4(lambda _t, x: rhs(x, True), k * 25e-6, b, 25e-6)
    return dict(
        speed_rpm=row["speed_rpm"],
        target_label_Nm=row["target_label_Nm"],
        original_voltage_V=row["voltage_peak_V"],
        applied_voltage_V=math.hypot(ud, uq),
        current_change_A=(a - i0).tolist(),
        independent_difference_A=float(np.max(abs(a - b))),
        native_steps=2,
        independent_steps=4,
    )


def run(pdf, archive):
    exact(pdf, 3863038, PDF_SHA)
    p = exact(archive, 9556860, FEM_SHA)
    for rel, sha in PINS.items():
        if digest(ROOT / rel) != sha:
            raise ValueError("reviewed code pin differs")
    maps, s5 = fem.load_maps(p)
    if s5 != S5_SHA:
        raise ValueError("exact S5 workbook differs")
    rows, maxcurve = source_rows(p)
    source = ingest_source(fem.SOURCE, citation=DOI, source_kind="transcription")
    model = compile_model(fem.specification(source), source)
    valid = []
    excluded = []
    for row in rows:
        speed, ref, mx, d, q = row
        if not (-280 <= d <= 280 and -280 <= q <= 280):
            excluded.append(
                dict(
                    speed_rpm=speed,
                    target_label_Nm=ref,
                    Tmax_source_Nm=mx,
                    reason="nonfinite source pair"
                    if not all(map(math.isfinite, (d, q)))
                    else "outside S5 domain",
                )
            )
            continue
        valid.append(evaluate(maps, model, row))
    groups = []
    for lo, hi in ((0, 3500), (3600, 7000), (7100, 12000), (12100, 17000)):
        group = [v for v in valid if lo <= v["speed_rpm"] <= hi]
        groups.append(dict(speed_range_rpm=[lo, hi], metrics=summary(group)))
    checks = []
    for speed in (0, 5000, 10000, 17000):
        mx = maxcurve[speed // 100][1]
        actual = [x for x in valid if x["speed_rpm"] == speed][-1]
        checks.append(
            dict(
                speed_rpm=speed,
                source_Tmax_Nm=mx,
                source_final_label_Nm=actual["target_label_Nm"],
                computed_at_last_source_pair_Nm=actual["torque_Nm"],
                source_pair_voltage_V=actual["voltage_peak_V"],
                finite_grid=[finite_search(maps, speed, step) for step in (2.0, 1.0)],
            )
        )
    # Characteristic current Eq6 via linear S5 q=0 interpolation, not optimizer.
    pd = maps["FluxD"][:, 28]
    idx = next(i for i in range(56) if pd[i] < 0 <= pd[i + 1])
    char = -(fem.AXIS[idx] - 10 * float(pd[idx]) / (float(pd[idx + 1]) - float(pd[idx])))
    worst = max(valid, key=lambda x: x["voltage_peak_V"])
    # Local 100us dq hold after ideal circle clipping; declared engineering probe only.
    probes = [
        local_clamp(maps, model, worst),
        local_clamp(maps, model, [x for x in valid if x["speed_rpm"] == 0][-1]),
    ]

    def public(row):
        return {k: v for k, v in row.items() if not k.startswith("_")}

    return dict(
        doi=DOI,
        companion_doi=COMPANION,
        source_pdf_sha256=PDF_SHA,
        companion_archive_sha256=FEM_SHA,
        S5_sha256=S5_SHA,
        S6_sha256=S6_SHA,
        benchmark_sha256=digest(__file__),
        code_pins=PINS,
        source_companion_version="official online article section 2.3/3.2/3.3 and original S5/S6",
        source_companion_pdf_binary_not_pinned=True,
        source_S6_not_measured=True,
        source_parameters=dict(
            pole_pairs=POLES, phase_R_ohm=R, current_peak_A=IMAX, dc_V=UDC, svpwm_phase_peak_V=UMAX
        ),
        source_rows=len(rows),
        excluded=excluded,
        total=summary(valid),
        speed_groups=groups,
        source_Tmax_max_Nm=max(t for _, t in maxcurve),
        source_max_power_kW=max(n * math.tau / 60 * t / 1000 for n, t in maxcurve),
        source_characteristic_current_A=97.35,
        computed_characteristic_current_A=char,
        source_peak_power_printed_kW=82.2,
        finite_sampled_search=checks,
        worst_voltage=public(worst),
        worst_clamped_label_error=public(
            max(valid, key=lambda x: abs(x["clamped_label_error_Nm"]))
        ),
        local_dq_voltage_clamp_probes=probes,
        source_optimizer_reproduced=False,
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def write_fresh(path, result):
    p = Path(path).absolute()
    if p.exists() or p.is_symlink() or p.parent.resolve() != p.parent:
        raise ValueError("fresh unlinked output required")
    f = None
    try:
        with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as h:
            f = Path(h.name)
            h.write((json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
            h.flush()
            os.fsync(h.fileno())
        os.link(f, p)
    finally:
        if f is not None:
            f.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True)
    p.add_argument("--companion", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    if Path(a.output).exists() or Path(a.output).is_symlink():
        raise ValueError("fresh output required")
    write_fresh(a.output, run(a.pdf, a.companion))


if __name__ == "__main__":
    main()
