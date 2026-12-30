"""Static, source-bound SCARA components. No joint plant, integrator or fitted parameters."""

import math
from numbers import Real
from pathlib import Path
from types import MappingProxyType

from benchmarks.paper_replay_evidence import equation, reviewed
from oeal.algorithm_model import compile_model

HERE = Path(__file__).absolute().parent
PAPER = HERE / "source.md"
DOI = "10.1007/s10846-025-02303-7"
CITATION = f"Boschetti and Sinico (2025), {DOI}, pp. 3, 6, 8–16, 24–26. Reviewed transcription."
LOCK = "d44319fce54e72d60a7fb896307cfe850bd0bb274767c6893b0b3f40babb56d5"
VARIANTS = ("printed", "reciprocal")


def source():
    return reviewed(PAPER, CITATION, LOCK)


def _parameters():
    rows = {}
    for line in source()["pages"][0]["text"].splitlines():
        key, _, values = line.partition(" = ")
        if key and " " not in key and values:
            rows[key] = tuple(map(float, values.split()))
    return MappingProxyType(rows)


P = _parameters()
H = P["Geometry"][2] / math.tau  # m per reduced axial radian
TORQUE = "V*A*s"  # angle is dimensionless


def _number(x):
    if isinstance(x, Real) and not isinstance(x, bool):
        try:
            if math.isfinite(x):
                return float(x)
        except OverflowError:
            pass
    raise ValueError("finite real scalar required")


def _speed(axis, v):
    if type(axis) is not int or not 1 <= axis <= 4:
        raise ValueError("axis must be an integer from 1 to 4")
    return _number(v)


def _core(coeff, v):
    a, b, shift, e, f, g, s, w, k = coeff
    if shift != 0:
        raise ValueError("reviewed zero-shift rows only")
    x = abs(v)
    if x == 0:
        return 0.0, 0.0, 0.0
    try:
        coulomb = 0.5 * a * math.tanh(0.5 * b * v)
        polynomial = v * (e + x * (f + x * g))
        stribeck = (s - 0.5 * a) * math.copysign(math.exp(-((x / w) ** k)), v)
    except OverflowError as exc:
        raise ValueError("outside finite diagnostic range") from exc
    return tuple(map(_number, (coulomb, polynomial, stribeck)))


def friction(axis, speed_rad_s, *, temperature_c=None):
    """Table 3 Eq. 45. Required angular effort [Nm], applied drag has opposite sign."""
    if temperature_c is not None:
        raise ValueError("no reference temperature or temperature law")
    v = _speed(axis, speed_rad_s)
    *core, offset, slope, limit = P[f"T3.{axis}"]
    if abs(v) <= limit:
        effort = math.fsum(_core(core, v))
    else:
        effort = math.copysign(offset + slope * (abs(v) - limit), v)
    if effort * v < 0:
        raise ValueError("non-dissipative Table 3 branch")
    _number(effort * v)
    return _number(effort)


def optimized_probe(axis, speed_rad_s):
    """Table 7 Eq. 44 only. Negative power is retained. No Eq. 45 extrapolation."""
    v = _speed(axis, speed_rad_s)
    effort = math.fsum(_core(P[f"T7.{axis}"], v))
    _number(effort * v)
    return _number(effort)


def holding(payload_kg):
    """Eqs. 48–49 on the three published masses, in motor Nm. Never add to dual map."""
    mass = _number(payload_kg)
    if mass not in P["Payload"]:
        raise ValueError("unreported payload case")
    t0, _, g0, _ = P["Gravity"]
    eta, k4 = P["Offsets"]
    return t0 - mass * g0 * H / (P["N"][2] * eta), -k4 * mass


def specification(variant):
    """Use angular power ports so the compiler never mistakes metres for radians."""
    if variant not in VARIANTS:
        raise ValueError("explicit printed or reciprocal convention required")
    src = source()
    b3, b4 = P["N"][2:]
    kin = "Printed p."
    if variant == "reciprocal":
        b3, b4, kin = 1 / b3, 1 / b4, "Reciprocal engineering"
    params = dict(b3=("1", b3), b4=("1", b4), kt3=("V*s", P["K"][2]), kt4=("V*s", P["K"][3]))
    work = "Virtual work derivation"
    rows = [
        (kin, "nut3", "b3*motor3", "1/s"),
        (kin, "nut4", "b4*motor4", "1/s"),
        (kin, "axial", "nut3+nut4", "1/s"),
        (work, "t3", "b3*lead", TORQUE),
        (work, "t4", "b4*(lead+spin)", TORQUE),
        ("Drive p.", "i3", "t3/kt3", "A"),
        ("Drive p.", "i4", "t4/kt4", "A"),
        (work, "loadPower", "lead*axial+spin*nut4", "V*A"),
        (work, "motorPower", "motor3*t3+motor4*t4", "V*A"),
    ]
    return dict(
        schema="oeal.algorithm-spec/1",
        id="scara-ideal-" + variant,
        source_sha256=LOCK,
        period_s=0.001,
        assumptions=[
            "Algebraic probes on a 1 ms index grid. No state, physical trajectory or bandwidth.",
            "lead = h F, axial = v_down/h. h = 0.020/(2 pi) m/rad. twist rate = nut4.",
            "Ideal power transformer. No empirical losses, gravity compensation or limits.",
            "Convention is conditional. Axis 4 ratio direction is not fixed by Eq. 42.",
        ],
        inputs=dict(motor3="1/s", motor4="1/s", lead=TORQUE, spin=TORQUE),
        parameters={n: dict(unit=u, value=x) for n, (u, x) in params.items()},
        states={},
        equations=[equation(src, *row) for row in rows],
        outputs={n: n for _, n, _, _ in rows},
        updates={},
    )


def sample(motor3_rad_s, motor4_rad_s, downward_n, spin_nm):
    """Convert a physical SI load input into OEAL's reduced, power-conjugate coordinates."""
    return dict(
        motor3=_number(motor3_rad_s),
        motor4=_number(motor4_rad_s),
        lead=H * _number(downward_n),
        spin=_number(spin_nm),
    )


class Transmission:
    """Independent, stateless port for an explicitly chosen reduction convention."""

    def __init__(self, variant):
        self.compiled = compile_model(specification(variant), source())

    def evaluate(self, motor3_rad_s, motor4_rad_s, downward_n, spin_nm):
        """Motor speeds and opposing-load requirements in SI, positive effort drives load."""
        x = sample(motor3_rad_s, motor4_rad_s, downward_n, spin_nm)
        y = self.compiled.step(x)["outputs"]
        return dict(
            down_m_s=H * y["axial"],
            spin_rad_s=y["nut4"],
            motor3_nm=y["t3"],
            motor4_nm=y["t4"],
            i3_a=y["i3"],
            i4_a=y["i4"],
            motor_w=y["motorPower"],
            load_w=y["loadPower"],
        )


def coupled_friction(motor3_rad_s, motor4_rad_s, *, coordinate):
    """Two reciprocal hypotheses. Returns required motor Nm, not measured losses."""
    if coordinate not in ("axial", "nut"):
        raise ValueError("choose axial or nut explicitly")
    w3, w4 = _number(motor3_rad_s), _number(motor4_rad_s)
    # Use the compiled power ports twice. First map motor rates, then
    # reflect the nonlinear efforts. In the nut case a=u-r, hence
    # f3*a + f4*r = f3*u + (f4-f3)*r in the compiler's reduced basis.
    port = Transmission("reciprocal").compiled
    x = sample(w3, w4, 0.0, 0.0)
    speeds = port.step(x)["outputs"]
    v = speeds["axial" if coordinate == "axial" else "nut3"]
    r = speeds["nut4"]
    f3, f4 = friction(3, v), friction(4, r)
    out = port.step(dict(x, lead=f3, spin=f4 if coordinate == "axial" else f4 - f3))["outputs"]
    return dict(
        v3_rad_s=v,
        v4_rad_s=r,
        motor3_nm=out["t3"],
        motor4_nm=out["t4"],
        resisting_w=_number(f3 * v + f4 * r),
        motor_w=out["motorPower"],
    )
