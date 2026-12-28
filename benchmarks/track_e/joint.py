"""One-to-one, lossless mechanical projection of OEAL's native joint."""

import math

from oeal.models import MotorParameters
from oeal.multiphysics import JointParameters
from oeal.studies import MOTOR


def ideal_joint(jm, jl, ks):
    """SI inputs. Only motor inertia and viscous drag enter joint_rhs.

    Reuse studies.MOTOR for the unused electrical dataclass fields. The ideal
    torque port bypasses every electrical, inverter and thermal equation.
    """
    if any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in (jm, jl, ks)):
        raise ValueError("mechanical projection requires positive finite inertias and stiffness")
    motor = MotorParameters(**(MOTOR | dict(inertia_kg_m2=jm, viscous_friction_nms=0.0)))
    joint = JointParameters(
        ratio=1.0, load_inertia_kg_m2=jl, stiffness_nm_per_rad=ks,
        damping_nms=0.0, motor_coulomb_nm=0.0, load_coulomb_nm=0.0,
        load_viscous_nms=0.0, transmission_error_rad=0.0,
    )
    return motor, joint
