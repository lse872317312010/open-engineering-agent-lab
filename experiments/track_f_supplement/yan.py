"""Synthetic magnetic constitutive check at prescribed current rates. No integrator."""

import csv
import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from oeal.models import pmsm

PIN = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"
FIXTURE = "examples/foc_step.json"
MODEL = "src/oeal/models/pmsm.py"
HASHES = {
    FIXTURE: "c4a47188b78d9e755e0859efc74fbc2d1c76496ef1e65bc16f988877db1371f3",
    MODEL: "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
# Synthetic (id, iq, mechanical speed) on and inside the 10 A disk.
POINTS = ((0, 0, 0), (-10, 0, 0), (0, 10, 50), (-6, 8, 50),
          (-8, 6, -50), (6, -8, -50), (-4, -3, 50), (4, 3, 0))
UNITS = {
    "alpha": "1", "id_a": "A", "iq_a": "A", "omega_rad_s": "rad/s",
    "did_a_s": "A/s", "diq_a_s": "A/s", "vd_v": "V", "vq_v": "V",
    "flux_d_wb": "Wb", "flux_q_wb": "Wb", "torque_nm": "N*m",
    "jdd_h": "H", "jdq_h": "H", "jqd_h": "H", "jqq_h": "H", "min_eigen_h": "H",
    "gradient_error_wb": "Wb", "jacobian_error_h": "H", "power_residual_w": "W",
    "native_did_a_s": "A/s", "native_diq_a_s": "A/s", "rate_gap_a_s": "A/s",
    "native_torque_gap_nm": "N*m", "frozen_power_residual_w": "W",
}


def probe(m, limit, alpha, d, q, speed):
    inductance = m.d_inductance_h
    k = alpha * inductance / limit**2
    i = np.array([d, q], dtype=float)
    rate = np.array([-0.5, 1.0]) * (limit * m.stator_resistance_ohm / inductance)
    weights = np.array([1., 0.5])
    u = weights * i
    secant = inductance - k * (u @ i) * weights
    flux = secant * i + [m.flux_linkage_wb, 0]
    jac = np.diag(secant) - 2 * k * np.outer(u, u)
    voltage = (m.stator_resistance_ohm * i + jac @ rate
               + m.pole_pairs * speed * np.array([-flux[1], flux[0]]))
    torque = 1.5 * m.pole_pairs * (q * flux[0] - d * flux[1])
    # OEAL treats the same instantaneous flux coefficients as constant.
    local = replace(m, d_inductance_h=secant[0], q_inductance_h=secant[1])
    state = pmsm.PMSMState(d, q, speed)
    native = pmsm.state_derivative(state, pmsm.PMSMInput(*voltage, torque), local)
    frozen = np.array([native.id_a, native.iq_a])
    h = 1e-20

    def energy(z, stored):
        x, y = z
        quartic = k * (x*x + y*y/2)**2 / 4
        quadratic = inductance * (x*x + y*y) / 2
        return quadratic - 3*quartic if stored else m.flux_linkage_wb*x + quadratic - quartic

    def linkage(z):
        x, y = z
        return np.array([m.flux_linkage_wb + inductance*x - k*(x**3 + x*y*y/2),
                         inductance*y - k*(x*x*y/2 + y**3/4)])

    probes = i + 1j*h*np.eye(2)
    gradient = np.array([energy(z, False).imag/h for z in probes])
    reference = np.column_stack([linkage(z).imag/h for z in probes])

    def power_error(di):
        storage_rate = energy(i + 1j*h*di, True).imag / h
        return 1.5*(voltage @ i - m.stator_resistance_ohm*(i @ i) - storage_rate) - torque*speed

    row = [alpha, d, q, speed, *rate, *voltage, *flux, torque, *jac.ravel(),
           np.linalg.eigvalsh(jac)[0], max(abs(gradient-flux)), np.max(abs(reference-jac)),
           power_error(rate), *frozen, np.linalg.norm(rate-frozen),
           pmsm.electromagnetic_torque(state, local)-torque, power_error(frozen)]
    return dict(zip(UNITS, map(float, row), strict=True))


def run(out):
    if Path(pmsm.__file__).resolve() != Path(MODEL).resolve() or any(
        hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in HASHES.items()
    ):
        raise ValueError("OEAL source or fixture mismatch")
    fixture = json.loads(Path(FIXTURE).read_text())
    m = pmsm.MotorParameters(**fixture["model"])
    limit = fixture["control"]["current_limit_a"]
    rows = [probe(m, limit, a, *z) for a in (0., .25) for z in POINTS]
    bound = m.d_inductance_h * (1 - 3*.25)
    # Stronger saturation at (-I,0) leaves positive secants but violates the Hessian bound.
    over = probe(m, limit, .5, -limit, 0, 0)["min_eigen_h"]

    def peak(key, alpha=None):
        return max(abs(z[key]) for z in rows if alpha is None or z["alpha"] == alpha)

    metrics = dict(
        samples=len(rows), domain_floor_h=bound, min_eigen_h=min(z["min_eigen_h"] for z in rows),
        reciprocity_error_h=max(abs(z["jdq_h"]-z["jqd_h"]) for z in rows),
        gradient_error_wb=peak("gradient_error_wb"), jacobian_error_h=peak("jacobian_error_h"),
        power_error_w=peak("power_residual_w"), torque_error_nm=peak("native_torque_gap_nm"),
        constant_rate_error_a_s=peak("rate_gap_a_s", 0),
        frozen_rate_gap_a_s=peak("rate_gap_a_s", .25),
        frozen_power_error_w=peak("frozen_power_residual_w", .25),
        # Deleting Jdq alone leaves |Jqd - 0| as the reciprocity defect.
        one_way_reciprocity_error_h=peak("jqd_h"), over_saturated_min_eigen_h=over,
    )
    checks = dict(
        domain=all(d*d + q*q <= limit**2 for d, q, _ in POINTS),
        voltage=all(np.hypot(z["vd_v"], z["vq_v"]) <= fixture["control"]["vdc_v"]/np.sqrt(3)
                    for z in rows),
        positive=metrics["min_eigen_h"] >= bound-1e-16 > 0,
        reciprocal=metrics["reciprocity_error_h"] < 1e-16,
        derivative=metrics["gradient_error_wb"] < 1e-14 and metrics["jacobian_error_h"] < 1e-15,
        power=metrics["power_error_w"] < 1e-10,
        native_torque=metrics["torque_error_nm"] < 1e-12,
        constant_reduction=metrics["constant_rate_error_a_s"] < 1e-9,
        frozen_detected=(metrics["frozen_rate_gap_a_s"] > 100
                         and metrics["frozen_power_error_w"] > 1),
        one_way_detected=metrics["one_way_reciprocity_error_h"] > 1e-5,
        excessive_saturation_detected=over < 0,
    )
    report = dict(scope="Synthetic local constitutive gate only. No Yan calibration or trajectory.",
                  time_semantics="Independent instantaneous rates. No elapsed time or steps.",
                  doi="10.3390/electronics13040699", paper_reproduced=False,
                  scientific_acceptance="not_evaluated", closed_loop_admission="blocked",
                  native_reference_commit=PIN, sha256=HASHES, units=UNITS,
                  metrics=metrics, checks=checks)
    out.mkdir(parents=True, exist_ok=False)
    with (out/"trace.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=UNITS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return report
