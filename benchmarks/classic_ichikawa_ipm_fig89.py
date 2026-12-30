"""Ichikawa IPM source Fig8/9 effective resistance non-identifiability."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.classic_ichikawa_spm_fig10 import plateau
from benchmarks.classic_paper_components import ichikawa_euler_features, load
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1109/TIE.2006.870875"
PDF_SHA = "3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998"
PDF_BYTES = 274133
CORE = {
    "benchmarks/classic_ichikawa_spm_fig10.py": (
        "b86ce9647f1c914d7314f3bf179eaa12502ee0a3d7ebb1f7d8a24e2f6191a8e7"
    ),
    "benchmarks/classic_paper_components.py": (
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa"
    ),
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
    "src/oeal/multiphysics.py": (
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
    ),
    "examples/paper/classic_ichikawa.json": (
        "258c37d38737b4e1698ef054e11e9c747310e2b2d748a9d2e2f79ea778a68ab5"
    ),
    "examples/paper/classic_ichikawa.md": (
        "d01c030a9a8e96d9bbc4923cae8e996cfb655d45ec89258c866a5b11b6751338"
    ),
}
H = 0.0002
OMEGA_M = math.tau * 500 / 60
OMEGA_E = 2 * OMEGA_M
PSI_FIXTURE = 0.05
PANELS = {
    "fig8_no_load": (
        6,
        1397.0,
        1255.0,
        {
            "Lq_mH": (1320, 1450, 1305, 1315),
            "Ld_mH": (1320, 1450, 1362, 1372),
            "R_ohm": (1320, 1450, 1378, 1390),
        },
    ),
    "fig9_rated_load": (
        7,
        401.0,
        258.0,
        {
            "Lq_mH": (550, 670, 326, 336),
            "Ld_mH": (550, 670, 369, 379),
            "R_ohm": (550, 670, 345, 355),
        },
    ),
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def source_plateaus(path):
    import fitz

    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Ichikawa PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA or not raw.startswith(b"%PDF-"):
        raise ValueError("Ichikawa source PDF identity differs")
    rows = {}
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 10:
            raise ValueError("source edition differs")
        for key, (page, z, t, regions) in PANELS.items():
            pix = doc[page].get_pixmap(matrix=fitz.Matrix(3, 3), colorspace=fitz.csGRAY)
            raster = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
            if raster.shape != (2376, 1782):
                raise ValueError("source raster geometry differs")
            rows[key] = {
                name: plateau(raster, roi, z, t, 3.0 if name == "R_ohm" else 30.0)
                for name, roi in regions.items()
            }
    return rows


def recovery(r, ld, lq):
    if not math.isfinite(r) or not 0 < r < 3 or not 0 < ld < lq < 0.03:
        raise ValueError("source IPM parameter fixture exceeds guard")
    model = load("ichikawa")
    checks = []
    # Identified Euler invariants under a declared coherent coordinate rotation.
    F = np.array([[-r / ld, OMEGA_E * lq / ld], [-OMEGA_E * ld / lq, -r / lq]])
    B = np.diag([H / ld, H / lq])
    A = np.eye(2) + H * F
    for theta in (0.0, 0.3, 1.1, math.pi / 2):
        Q = np.array([[math.cos(theta), -math.sin(theta)], [math.sin(theta), math.cos(theta)]])
        aa = Q @ A @ Q.T
        bb = Q @ B @ Q.T
        f = ichikawa_euler_features(aa[0, 0], aa[1, 1], bb[0, 0], bb[0, 1], bb[1, 0], bb[1, 1])
        y = model.step(f, {})["outputs"]
        err = max(abs(y["r_est"] - r), abs(y["l_min"] - ld), abs(y["l_max"] - lq))
        checks.append(dict(angle_rad=theta, error=err))
    return checks


def exact_affine(r, ld, lq):
    F = np.array([[-r / ld, OMEGA_E * lq / ld], [-OMEGA_E * ld / lq, -r / lq]])
    B = np.diag([1 / ld, 1 / lq])
    c = np.array([0.0, -OMEGA_E * PSI_FIXTURE / lq])
    vals, vecs = np.linalg.eig(F)
    phi = (vecs @ np.diag(np.exp(vals * H)) @ np.linalg.inv(vecs)).real
    gain = np.linalg.solve(F, phi - np.eye(2))
    return phi, gain @ B, gain @ c


def native_equivalence(r_phys, r_eff, ld, lq):
    if not 0 < r_phys < r_eff < 3 or not 0 < ld < lq < 0.03:
        raise ValueError("invalid effective resistance comparison")
    delta = r_eff - r_phys
    pm = {
        k: MotorParameters(r, ld, lq, PSI_FIXTURE, 2, 1.0)
        for k, r in (
            ("effective", r_eff),
            ("instantaneous_drop", r_phys),
            ("sample_held_drop", r_phys),
            ("unmodeled_drop_omitted", r_phys),
        )
    }
    states = {k: np.array([-1.0, 3.0]) for k in pm}
    exact = states["effective"].copy()
    phi, gain, c = exact_affine(r_eff, ld, lq)
    base = np.array(
        [r_eff * (-1) - OMEGA_E * lq * 3, r_eff * 3 + OMEGA_E * (ld * (-1) + PSI_FIXTURE)]
    )
    max_exact = 0.0
    gaps = {k: 0.0 for k in states if k != "effective"}
    max_cmd = max_terminal = 0.0
    current_peaks = dict.fromkeys(states, float(np.linalg.norm(states["effective"])))
    first_guard_tick = {}
    ticks_by_branch = dict.fromkeys(states, 0)
    for n in range(600):
        t = n * H
        # Explicit synthetic dq command; same held reference port for all branches.
        command = base + np.array(
            [0.3 * math.sin(math.tau * 17 * t), 0.2 * math.cos(math.tau * 23 * t)]
        )
        max_cmd = max(max_cmd, float(np.linalg.norm(command)))
        exact = phi @ exact + gain @ command + c
        for key, p in pm.items():
            if key in first_guard_tick:
                continue
            old = states[key].copy()

            def rhs(_, i, key=key, p=p, old=old, command=command):
                if key == "instantaneous_drop":
                    terminal = command - delta * i
                elif key == "sample_held_drop":
                    terminal = command - delta * old
                else:
                    terminal = command
                value = state_derivative(PMSMState(*i, OMEGA_M), PMSMInput(*terminal), p)
                return np.array([value.id_a, value.iq_a])

            # 4 internal RK4 substeps under held reference; continuous voltage
            # correction is a deliberately unobserved hypothetical port.
            for j in range(4):
                states[key] = rk4(rhs, t + j * H / 4, states[key], H / 4)
            if key in ("instantaneous_drop", "sample_held_drop"):
                term = command - delta * (states[key] if key == "instantaneous_drop" else old)
            else:
                term = command
            max_terminal = max(max_terminal, float(np.linalg.norm(term)))
            current_peaks[key] = max(current_peaks[key], float(np.linalg.norm(states[key])))
            ticks_by_branch[key] = n + 1
            if current_peaks[key] >= 5:
                first_guard_tick[key] = n + 1
        max_exact = max(max_exact, float(np.linalg.norm(states["effective"] - exact)))
        for key in gaps:
            if ticks_by_branch[key] != n + 1:
                continue
            gaps[key] = max(gaps[key], float(np.linalg.norm(states[key] - states["effective"])))
    if (
        max_cmd >= 130 / math.sqrt(3)
        or max_terminal >= 130 / math.sqrt(3)
        or any(
            k in first_guard_tick for k in ("effective", "instantaneous_drop", "sample_held_drop")
        )
    ):
        raise ValueError("conditional fixture violates conservative source rating guard")
    return dict(
        ticks_per_complete_branch=600,
        ticks_by_branch=ticks_by_branch,
        first_current_guard_tick=first_guard_tick,
        period_s=H,
        substeps_per_tick=4,
        delta_ohm=delta,
        fixture_speed_rpm=500,
        fixture_psi_Wb=PSI_FIXTURE,
        source_bus_rating_V=130,
        max_reference_voltage_V=max_cmd,
        max_terminal_sample_voltage_V=max_terminal,
        max_current_norm_A=current_peaks,
        independent_affine_error_A=max_exact,
        max_trajectory_difference_A=gaps,
    )


def build(path):
    for name, digest in CORE.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError("reviewed model code differs")
    rows = source_plateaus(path)
    low, high = rows["fig8_no_load"], rows["fig9_rated_load"]
    ratios = {}
    for name in low:
        a, b = low[name]["centerline_interval_pad4"], high[name]["centerline_interval_pad4"]
        ratios[name] = dict(
            no_load=a,
            rated=b,
            rated_minus_no_load=[b[0] - a[1], b[1] - a[0]],
            overlap=max(a[0], b[0]) <= min(a[1], b[1]),
        )
    recover = {}
    for key, row in rows.items():
        recover[key] = recovery(
            row["R_ohm"]["median"], row["Ld_mH"]["median"] * 0.001, row["Lq_mH"]["median"] * 0.001
        )
    native = native_equivalence(
        low["R_ohm"]["median"],
        high["R_ohm"]["median"],
        high["Ld_mH"]["median"] * 0.001,
        high["Lq_mH"]["median"] * 0.001,
    )
    return dict(
        schema="oeal.classic-ichikawa-ipm-fig89/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        component_hashes=CORE,
        source_display=rows,
        wide_parameter_comparisons=ratios,
        generated_euler_recovery=recover,
        conditional_native=native,
        scope=(
            "IPMSM source display effective parameter fits, hypothetical voltage drop "
            "non-identifiability; no original RLS/observer/terminal voltage hardware"
        ),
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    text = json.dumps(build(a.source_pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    with a.out.open("x", encoding="utf8") as f:
        f.write(text)


if __name__ == "__main__":
    main()
