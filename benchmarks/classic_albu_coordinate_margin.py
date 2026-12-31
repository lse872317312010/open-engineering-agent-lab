"""Independent coordinate-covariance diagnostic for Albu 8.6 indexed Eq54/55."""
import hashlib
import json
import math
from pathlib import Path

from benchmarks.classic_albu_stiffness import GAINS, B, D, J, K

DOI = "10.1177/0278364907073776"
ROOT = Path(__file__).resolve().parents[1]
LEGACY = "benchmarks/classic_albu_stiffness.py"
SOURCE_NOTE = "docs/classic-albu-stiffness.md"
# Pinned prior reviewed indexed source evidence, not PDF bytes.
PINS = {
    LEGACY: "297aa200b2c53725508e1d1705eed4d8ad1c917ac289dcc612856458dad026df",
    SOURCE_NOTE: "4392a54c0bccf92b5b4324290ca842a1421f160314ab72d4201dfac6acdc1a05",
}
LEVERS = (.01, .1, 1., 10., 100.)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def margins(kp, kd, kt, ks, lever):
    """Coordinate x=lever*theta, with work-conjugate force=T/lever."""
    if not math.isfinite(lever) or lever <= 0:
        raise ValueError("positive finite coordinate lever required")
    rho = 1 + kt
    dth = kd / rho
    ds = (ks*K + D) / rho
    c = D - ds
    factor = 1 / lever**2
    # Velocity coordinates are (theta_dot, theta_dot-q_dot).
    a, d, cross = dth*factor, D*factor, c*factor
    schur = d - cross**2/(4*a)
    literal = d - cross**2*a/4
    # Independent determinant lower certificate; physical matrix is PD iff
    # a>0 and determinant>0. Complete square with relative speed held at 1.
    determinant = a*d - (cross/2)**2
    relative_rotary = 1.
    motor_rotary = c/(2*dth)
    relative_linear = lever*relative_rotary
    motor_linear = lever*motor_rotary
    power = (a*motor_linear**2 + d*relative_linear**2
             - cross*motor_linear*relative_linear)
    # All coefficients of the reflected mechanical model are covariant.
    return dict(
        lever_m_per_rad=lever, reflected_motor_kg=B*factor, reflected_load_kg=J*factor,
        spring_N_per_m=K*factor, source_rotary_schur= D - c**2/(4*dth),
        schur=schur, literal=literal, determinant=determinant,
        determinant_over_a=determinant/a, physical_positive=determinant>0 and a>0,
        literal_positive=literal>0, fixed_rotary_velocity_dissipation_W=power,
    )


def run():
    for p, sha in PINS.items():
        if digest(ROOT / p) != sha:
            raise ValueError("reviewed indexed source evidence differs")
    cases = []
    for g in GAINS:
        rows = [margins(*g, lever) for lever in LEVERS]
        if not all(x["physical_positive"] for x in rows):
            raise ValueError("quadratic definite witness lost")
        for x in rows:
            if not math.isclose(x["schur"], x["determinant_over_a"], rel_tol=1e-12):
                raise ValueError("independent determinant differs")
            if not math.isclose(x["schur"]*x["lever_m_per_rad"]**2,
                                x["fixed_rotary_velocity_dissipation_W"], rel_tol=1e-12):
                raise ValueError("coordinate power invariance differs")
        cases.append(dict(gains=list(g), rows=rows))
    if [x["literal_positive"] for x in cases[0]["rows"]] != [
        False, False, False, False, True
    ]:
        raise ValueError("literal coordinate dependence lost")
    return dict(
        doi=DOI, source_status="indexed_exact_text_verified_PDF_bytes_absent",
        source_pdf_sha256=None, original_numerical_acceptance=False,
        hardware_acceptance=False, runner_sha256=digest(Path(__file__)), dependency_sha256=PINS,
        cases=cases,
        scope="Conditional reflected rotary gains from legacy witness; arbitrary generalized "
        "coordinate conversion, no physical lever estimated, no new native replay. Indexed "
        "Eq55 multiplier versus derived inverse is a transcription ambiguity, not author error. "
        "Original normalization and printed exponent cannot be verified from binary PDF.",
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True, allow_nan=False))
