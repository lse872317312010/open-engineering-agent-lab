"""Full-history Liu Test1 source-bound averaged native FOC replay."""

import argparse
import hashlib
import json
import math
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

from benchmarks.track_e import liu

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/en17122974"
URL = "https://www.mdpi.com/1996-1073/17/12/2974"
PDF_URL = "https://mdpi-res.com/d_attachment/energies/energies-17-02974/article_deploy/energies-17-02974.pdf"
PDF_SHA = "f012e54bd0bfa442a9ab14e9d763180f1430d5ed633da275f14b12cc99b67064"
PDF_BYTES = 3120671
JOBS = {
    "cta": (1, "cta", False, False, True),
    "standard": (1, "standard", False, False, True),
    "modified": (1, "modified", False, False, True),
    "modified_fig2": (1, "modified", True, False, True),
}
CORE = (
    "benchmarks/track_e/liu.py",
    "src/oeal/foc.py",
    "src/oeal/models/pmsm.py",
    "src/oeal/current_control.py",
    "examples/paper/track_e_liu.md",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def verify_source(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != PDF_BYTES:
        raise ValueError("source PDF identity/size mismatch")
    if sha(path.read_bytes()) != PDF_SHA:
        raise ValueError("source PDF hash mismatch")
    # Visually reviewed original Table2, Table3 and Test1/Table4; no inferred true
    # voltage limiter/current protection implementation.
    if (liu.HZ, liu.VDC, liu.BW, liu.L, liu.B, liu.MULTIPLIERS[0], liu.TABLES[0]) != (
        200000,
        300.0,
        math.tau * 500.0,
        400.0,
        (25.0, 15.0, 2.3, 1.1),
        (1.5, 0.9, 2.0),
        ((12.13, 1.66), (11.39, 1.08), (9.81, 0.78)),
    ):
        raise ValueError("source controller schedule/Table4 identity changed")
    if (
        liu.NOM.stator_resistance_ohm,
        liu.NOM.d_inductance_h,
        liu.NOM.q_inductance_h,
        liu.NOM.flux_linkage_wb,
        liu.NOM.pole_pairs,
        liu.NOM.inertia_kg_m2,
        liu.NOM.viscous_friction_nms,
    ) != (1.5, 0.05, 0.05, 0.314, 2, 0.003, 0.0009):
        raise ValueError("source Table2 identity changed")


def audit_saved(run):
    """Independent equation/flux/momentum audit on retained contiguous sample pairs.

    The native replay computes the full-grid extrema and digest. Sparse rows
    cannot prove omitted samples; verify-only does not claim full replay.
    """
    raw = run["trace"]
    a = np.asarray(raw["samples"], dtype=float)
    x = dict(zip(raw["columns"], a.T, strict=True))
    t = x["time_s"]
    dt = 5e-6
    if not np.isfinite(a).all() or not np.all(np.diff(t) > 0):
        raise ValueError("invalid retained trace")
    if run["ticks"] != 2_000_000 or t[0] != 0 or abs(t[-1] - 9.999995) > 1e-12:
        raise ValueError("not complete Test1 zero-state history")
    peak_i = int(np.argmax(np.where(t >= 8, abs(x["position_error_rad"]), -1.0)))
    if abs(math.degrees(abs(x["position_error_rad"][peak_i])) - run["post_event_peak_deg"]) > 1e-9:
        raise ValueError("peak witness missing")
    if t[peak_i] != run["peak_time_s"]:
        raise ValueError("peak time witness missing")
    exit_i = np.flatnonzero((t >= 8) & (abs(x["position_error_rad"]) > math.radians(0.1)))
    if len(exit_i):
        n = exit_i[-1] + 1
        settle = None
        if n < len(t):
            if abs(t[n] - t[n - 1] - dt) > 1e-12:
                raise ValueError("missing consecutive settlement witness")
            settle = round((t[n] - 8) / dt) * dt
    else:
        settle = 0.0
    if settle is None:
        if run["settling_s"] is not None:
            raise ValueError("settling witness mismatch")
    elif run["settling_s"] is None or abs(settle - run["settling_s"]) > 1e-12:
        raise ValueError("settling witness mismatch")
    k = np.flatnonzero(np.isclose(np.diff(t), dt, rtol=0.0, atol=1e-14))
    if len(k) < 239:
        raise ValueError("contiguous source load-event window missing")
    event = np.flatnonzero(t == 8.0)
    if len(event) != 1 or x["load_nm"][event[0] - 1] != 0 or x["load_nm"][event[0]] != 3:
        raise ValueError("wrong source load epoch")
    if any(
        x[n][0] != 0
        for n in (
            "id_a",
            "iq_a",
            "angle_rad",
            "speed_rad_s",
            "z_rad_s2",
            "integral_d_v",
            "integral_q_v",
            "rho_hat_rad_s2",
            "speed_hat_rad_s",
        )
    ):
        raise ValueError("not zero initial state")

    def rate(z):
        return (z[k + 1] - z[k]) / dt

    def mean(z):
        return (z[k + 1] + z[k]) / 2

    q = x["iq_a"]
    w = x["speed_rad_s"]
    theta = x["angle_rad"]
    rotor = np.exp(2j * theta)
    dq = x["id_a"] + 1j * q
    current = rotor * dq
    voltage = x["alpha_v"] + 1j * x["beta_v"]
    flux = 0.05 * current + 0.2826 * rotor
    residuals = {
        "stationary_flux_v": rate(flux) + 1.5 * mean(current) - voltage[k],
        "momentum_nm": 0.0045 * rate(w) + 0.0018 * mean(w) + x["load_nm"][k] - 0.8478 * mean(q),
        "angle_rate": rate(theta) - mean(w),
    }
    error = 1j * x["iq_ref_a"] - dq
    old = x["integral_d_v"] + 1j * x["integral_q_v"]
    trial = old + 1500 * math.pi * dt * error
    raw_v = trial + 50 * math.pi * error + 2j * w * (0.05 * dq + 0.314)
    limited = raw_v / np.maximum(1.0, abs(raw_v) * math.sqrt(3) / 300)
    restored = trial + (1 - math.exp(-30 * dt)) * (limited - raw_v)
    residuals.update(
        pi_voltage_v=limited - x["vd_v"] - 1j * x["vq_v"],
        pi_state_v=restored[k] - old[k + 1],
        hold_v=rotor * limited - voltage,
    )
    e = x["ref_rad"] - theta
    v = x["ref_rad_s"] - w
    z = x["z_rad_s2"]
    rho = x["rho_hat_rad_s2"]
    residuals["cta_cmd_rad_s2"] = (
        314 * x["iq_ref_a"]
        + rho
        - x["ref_rad_s2"]
        - 0.3 * w
        - z
        - 25 * np.cbrt(160000 * e)
        - 300 * np.sign(v) * np.sqrt(abs(v))
    )
    residuals["integral_rad_s3"] = rate(z) - 920 * np.sign(e[k]) - 440 * np.sign(v[k])
    if run["controller"] != "cta":
        obs_q = x["iq_ref_a"] if run["observer_iq"] == "Fig 2 command" else q
        d = (w - x["speed_hat_rad_s"])[k]
        linear = run["controller"] == "modified"
        residuals["observer_speed_rad_s2"] = (
            rate(x["speed_hat_rad_s"])
            - 314 * obs_q[k]
            + 0.3 * w[k]
            - rho[k]
            - 100 * np.sign(d) * np.sqrt(abs(d))
            - 30 * linear * d
        )
        residuals["observer_rho_rad_s3"] = rate(rho) - 300 * np.sign(d) - 50 * linear * d
    maxima = {n: float(np.max(abs(z))) for n, z in residuals.items()}
    if any(v > 1e-5 for v in maxima.values()):
        raise ValueError(f"independent sampled balance failed: {maxima}")
    return {
        "retained_rows": len(t),
        "contiguous_pairs": len(k),
        "residual_maxima": maxima,
        "full_grid_digest_from_native": run["full_samples_f64le_sha256"],
        "not_independent_replay_of_omitted_samples": True,
    }


def execute(name):
    run = liu._run(JOBS[name])
    return {"branch": name, "native": run, "independent_retained_trace": audit_saved(run)}


def run_all(source, out, workers=3, only=None):
    verify_source(source)
    if out.exists():
        raise ValueError("fresh output required")
    out.mkdir()
    selected = (only,) if only else tuple(JOBS)
    with ProcessPoolExecutor(max_workers=min(workers, len(selected))) as pool:
        pending = {pool.submit(execute, name): name for name in selected}
        for f in as_completed(pending):
            name = pending[f]
            result = f.result()
            raw = encoded(result)
            stage = out / (name + ".tmp")
            stage.write_bytes(raw)
            stage.rename(out / (name + ".json"))
            print(
                name,
                result["native"]["post_event_peak_deg"],
                result["native"]["settling_s"],
                sha(raw),
                flush=True,
            )
    seal(out, selected)


def seal(out, selected):
    cases = {}
    for name in selected:
        raw = (out / (name + ".json")).read_bytes()
        r = json.loads(raw)
        n = r["native"]
        if r["branch"] != name or r["independent_retained_trace"] != audit_saved(n):
            raise ValueError("branch receipt mismatch")
        cases[name] = {
            "record_sha256": sha(raw),
            "ticks": n["ticks"],
            "peak_deg": n["post_event_peak_deg"],
            "settling_s": n["settling_s"],
            "published_peak_deg": n["published_peak_deg"],
            "published_settling_s": n["published_settling_s"],
            "peak_error_deg": n["peak_diff_deg"],
            "settling_error_s": n["settling_diff_s"],
            "peak_current_a": n["peak_current_a"],
            "peak_abs_q_ref_a": n["peak_abs_q_ref_a"],
            "above_nominal_current_ticks": n["above_nominal_current_ticks"],
            "voltage_limited_ticks": n["voltage_limited_ticks"],
            "full_grid_digest": n["full_samples_f64le_sha256"],
        }
    record = {
        "schema": "oeal.liu-test1-source-native/1",
        "doi": DOI,
        "source_url": URL,
        "source_pdf_url": PDF_URL,
        "source_pdf_sha256": PDF_SHA,
        "source_pdf_bytes": PDF_BYTES,
        "source_license": "CC BY 4.0",
        "source_test": "Test1, Fig3/Table4",
        "native_scope": "10 sec zero-state averaged FOC; 5us sampling, 300V, 500Hz PI",
        "source_switching_hz": 10000,
        "averaged_not_switching": True,
        "source_limitations": [
            "Author exact PI compensation/anti-windup/rating limiter and "
            "speed estimator not provided; existing native assumptions retained.",
            "Eq8 measured iq vs Fig2 reference iq is an explicit branch.",
            "4A nominal is diagnostic, not a source-enforced current limit.",
            "Sufficient observer theorem condition not met by Table3: "
            "a4=50 < 2*a2^2=1800; load jump has unbounded derivative.",
            "Original Simulink and switching waveform, not reproduced.",
        ],
        "core_sha256": {p: sha((ROOT / p).read_bytes()) for p in CORE},
        "cases": cases,
        "native_ticks": sum(c["ticks"] for c in cases.values()),
        "original_numerical_reproduction": False,
        "independent_hardware_validation": False,
    }
    receipt = encoded(record)
    (out / "receipt.json").write_bytes(receipt)
    return receipt


def verify_only(source, out):
    verify_source(source)
    expected = (out / "receipt.json").read_bytes()
    names = tuple(json.loads(expected)["cases"])
    if not names or any(n not in JOBS for n in names):
        raise ValueError("invalid receipt branch")
    # Build expected receipt in temporary staging; do not overwrite existing.
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for name in names:
            raw = (out / (name + ".json")).read_bytes()
            (stage / (name + ".json")).write_bytes(raw)
        if seal(stage, names) != expected:
            raise ValueError("receipt/trace mismatch")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, default=3, choices=(1, 2, 3, 4))
    p.add_argument("--only", choices=tuple(JOBS))
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    if a.verify_only:
        verify_only(a.source_pdf, a.out)
    else:
        run_all(a.source_pdf, a.out, a.workers, a.only)


if __name__ == "__main__":
    main()
