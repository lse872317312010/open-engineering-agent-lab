"""Li et al., Energies 18 (2025) 2894. Source-bound scalar state updates, offline."""

import math
from dataclasses import dataclass

import numpy as np

from benchmarks.paper_replay_evidence import PAPER, equation, reviewed
from oeal.models import MotorParameters
from oeal.models.lc_spmsm import LCPlant

DOI = "10.3390/en18112894"
PAPER_FILE = PAPER / "li_lc_adrc.md"
SHA = "1596354befef348f480d4d7544f566d553b0ad307210bdce6ff6e19a9f9849dc"
T = 1e-4
PLANT = LCPlant(MotorParameters(1.0, 0.0065, 0.0065, 0.086, 4, 0.005), 0.0022, 0.5, 11e-6)
V_MAX = 311 / math.sqrt(3)
TABLE2 = dict(zp=(500, 1500, 1000), ep=(300, 600, 600), zc=(300, 600, 600), ec=(150, 600, 300))


def source():
    return reviewed(PAPER_FILE, DOI, SHA)


def coefficients(plant, physical=False):
    """SI (a0, a1, a2, b0). Only the separately labeled branch restores Rf*Rs."""
    lf, rf, cf = plant.lf_h, plant.rf_ohm, plant.cf_f
    ls, rs = plant.motor.d_inductance_h, plant.motor.stator_resistance_ohm
    d = cf * lf * ls
    return (
        (rf + rs) / d,
        (lf + ls + (cf * rf * rs if physical else 0)) / d,
        rf / lf + rs / ls,
        1 / d,
    )


def _base(name, assumptions):
    return dict(
        schema="oeal.algorithm-spec/1",
        id="li-lc-" + name,
        source_sha256=SHA,
        period_s=T,
        inputs={},
        parameters={},
        states={},
        updates={},
        outputs={},
        equations=[],
        assumptions=assumptions,
    )


def physical_spec(src):
    s = _base(
        "ports",
        [
            "Eqs1-3. Instantaneous rate samples only. Independent segments reset.",
            "Both coefficients exported. Use the coupled circuit for the actual flow.",
        ],
    )
    p = PLANT
    m = p.motor
    for name, x, unit in (
        ("Lf", p.lf_h, "V*s/A"),
        ("Cf", p.cf_f, "A*s/V"),
        ("Rf", p.rf_ohm, "V/A"),
        ("Rs", m.stator_resistance_ohm, "V/A"),
        ("Ls", m.d_inductance_h, "V*s/A"),
        ("psi", m.flux_linkage_wb, "V*s"),
    ):
        s["parameters"][name] = dict(value=x, unit=unit)
    s["inputs"] = dict(iid="A", iiq="A", ufd="V", ufq="V", id="A", iq="A", ud="V", uq="V", w="1/s")
    for tag, name, expr, unit in (
        ("Filter", "diid", "(ud-ufd-Rf*iid)/Lf+w*iiq", "A/s"),
        ("Filter", "diiq", "(uq-ufq-Rf*iiq)/Lf-w*iid", "A/s"),
        ("Capacitor", "dufd", "(iid-id)/Cf+w*ufq", "V/s"),
        ("Capacitor", "dufq", "(iiq-iq)/Cf-w*ufd", "V/s"),
        ("Motor", "did", "(ufd-Rs*id)/Ls+w*iq", "A/s"),
        ("Motor", "diq", "(ufq-Rs*iq-w*psi)/Ls-w*id", "A/s"),
        ("Polynomial", "printed", "(Lf+Ls)/(Cf*Lf*Ls)", "1/s**2"),
        ("Physical", "full", "printed+Rf*Rs/(Lf*Ls)", "1/s**2"),
    ):
        s["equations"].append(equation(src, tag, name, expr, unit))
        s["outputs"][name] = name
    return s


def discretize(a, b, zoh):
    """Already time-scaled matrices. The ESO generator is singular."""
    if not zoh:
        return np.eye(len(a)) + a, b
    from scipy.linalg import expm

    d = len(a)
    block = np.zeros((d + 1, d + 1))
    block[:d, :d], block[:d, -1] = a, b
    e = expm(block)
    return e[:d, :d], e[:d, -1]


@dataclass(frozen=True)
class Design:
    phi: np.ndarray
    gamma: np.ndarray
    gain: np.ndarray
    td: np.ndarray
    feed: np.ndarray
    kx: np.ndarray
    beta: float
    pole: float
    method: str
    physical: bool

    @property
    def predictive(self):
        return self.method.endswith("p")


def design(method, hz, model=PLANT, *, physical=False):
    """Scaled Eqs 5–14 and 20–25,31. Dual pole placement including repeated roots."""
    if (
        method not in TABLE2
        or np.shape(hz) != (3,)
        or not all(math.isfinite(x) and 0 < x < 0.5 / T for x in hz)
    ):
        raise ValueError("invalid method or bandwidth")
    a0, a1, a2, b = coefficients(model, physical)
    beta = b * T**3
    wc, wo, wt = np.asarray(hz) * math.tau * T
    a = np.array([[0.0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1], [0, -a0 * T**3, -a1 * T**2, -a2 * T]])
    at = np.array([[0.0, 1, 0], [0, 0, 1], [-(wt**3), -3 * wt**2, -3 * wt]])
    zoh, predictive = method[0] == "z", method[1] == "p"
    phi, gamma = discretize(a, np.array([0.0, 0, beta, -a2 * T * beta]), zoh)
    td, feed = discretize(at, np.array([0.0, 0, wt**3]), zoh)
    c = np.eye(4)[0]
    row = c if predictive else c @ phi
    obs = np.stack([row @ np.linalg.matrix_power(phi, i) for i in range(4)])
    if not np.isfinite(obs).all() or np.linalg.cond(obs) > 1e9:
        raise ValueError("ill-conditioned scaled observer")
    pole = math.exp(-wo)
    gain = np.linalg.matrix_power(phi - pole * np.eye(4), 4) @ np.linalg.solve(obs, np.eye(4)[-1])
    kx = np.array([wc**3, 3 * wc**2, 3 * wc, 1]) / beta
    if not np.allclose(np.poly(phi - np.outer(gain, row)), np.poly([pole] * 4), rtol=0, atol=1e-9):
        raise ValueError("observer polynomial mismatch")
    return Design(phi, gamma, gain, td, feed, kx, beta, pole, method, physical)


def controller_spec(src, name, d, initial_v):
    """Both axes run in one bounded model. No plant truth is a controller input."""
    if d.method not in TABLE2 or np.shape(initial_v) != (2,) or not np.isfinite(initial_v).all():
        raise ValueError("wrong observer or initial bias")
    s = _base(
        name,
        [
            f"Table 3, T=100 us, method {d.method}. Scaled derivatives in A.",
            "Restored resistance product, independent." if d.physical else "Printed Eq4.",
            "Duplicate q law on d. Sensor and ESO test ports are host inputs. See case protocol.",
            "Current form stores the pre-correction prior. Predictive form stores xhat.",
        ],
    )

    def par(key, val, unit="1"):
        s["parameters"][key] = dict(value=float(val), unit=unit)

    def eq(label, key, expr, unit="A"):
        s["equations"].append(equation(src, label, key, expr, unit))
        return key

    for key, mat in (("P", d.phi), ("F", d.td)):
        for (i, j), val in np.ndenumerate(mat):
            par(f"{key}{i}{j}", val)
    for key, vec, unit in (
        ("G", d.gamma, "A/V"),
        ("L", d.gain, "1"),
        ("B", d.feed, "1"),
        ("K", d.kx, "V/A"),
    ):
        for i, val in enumerate(vec):
            par(f"{key}{i}", val, unit)
    tag = "Predictive Eq" if d.predictive else "Current Eq"
    for axis, volt in zip("dq", initial_v, strict=True):
        r, y, u = ("ref" + axis, "out" + axis, "up" + axis)
        s["inputs"].update({r: "A", y: "A", u: "V"})
        x = [f"x{axis}{i}" for i in range(4)]
        v = [f"v{axis}{i}" for i in range(3)]
        for key in x + v:
            s["states"][key] = dict(initial=-d.beta * float(volt) if key == x[3] else 0.0, unit="A")
        err = eq(tag, "err" + axis, f"{y}-{x[0]}")
        h = x if d.predictive else [eq(tag, "c" + k, f"{k}+L{i}*{err}") for i, k in enumerate(x)]
        for i, key in enumerate(x):
            expr = "+".join(f"P{i}{j}*{k}" for j, k in enumerate(h)) + f"+G{i}*{u}"
            if d.predictive:
                expr += f"+L{i}*{err}"
            s["updates"][key] = eq(tag, "n" + key, expr)
        for i, key in enumerate(v):
            expr = "+".join(f"F{i}{j}*{k}" for j, k in enumerate(v)) + f"+B{i}*{r}"
            s["updates"][key] = eq("Tracking", "n" + key, expr)
        track, hat = (["n" + k for k in v], ["n" + k for k in x]) if d.predictive else (v, h)
        expr = "+".join(f"K{i}*({k}-{hat[i]})" for i, k in enumerate(track)) + f"-K3*{hat[3]}"
        key = "uc" + axis
        s["outputs"][key] = eq("Lead" if d.predictive else "Current command", key, expr, "V")
    return s
