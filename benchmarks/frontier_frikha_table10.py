"""Source-scoped Frikha Table 10 static dq benchmark, not a six-phase plant.

This module does not reproduce measured waveforms or certify hardware/voltage
feasibility. The source is a numerical transcription of the publisher HTML.
The literal Table 10 and a reciprocal projection are separate candidates.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from numbers import Real

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

DOI = "10.3390/en19215286"
SOURCE_URL = "https://www.mdpi.com/1996-1073/19/21/5286"
# Exact transcription used by the independent bounded replay; not publisher bytes.
SOURCE_TEXT = (
    "Frikha, El Baghdadi, Hegazy. DOI 10.3390/en19215286. Publisher HTML ht"
    "tps://www.mdpi.com/1996-1073/19/21/5286\n"
    "Table 10, Eq 28: psi_d=a0+a1*id+a2*iq+a3*id^2+a4*iq^2+a5*id*iq; psi_q="
    "b0+b1*id+b2*iq+b3*id^2+b4*iq^2+b5*id*iq.\n"
    "Table 10: coefficients in mWb/A^n in basis order above:\n"
    "a=[21.322,53.149e-3,-1.0464e-3,-9.3018e-6,-5.9507e-6,-16.048e-6]\n"
    "b=[0,-1.0464e-3,51.773e-3,-8.0241e-6,-4.5154e-6,-11.901e-6]\n"
    "Eq29: a2=b1, a5=2*b3, 2*a4=b5. Literal rounding preserved; optional re"
    "ciprocal projection is separate.\n"
    "Eq42: Ldd=partial(psi_d,id); Ldq=partial(psi_d,iq); Lqd=partial(psi_q,"
    "id); Lqq=partial(psi_q,iq).\n"
    "Eq35: vd=Rs*id+Ldd*d_id+Ldq*d_iq-omega*psi_q; vq=Rs*iq+Lqd*d_id+Lqq*d_"
    "iq+omega*psi_d.\n"
    "Eq9: T=3*p*(psi_d*iq-psi_q*id). Eq3 literal two T matrices per row and"
    " T factor 2/3 disagree with factor three unless halved; no six phase c"
    "onversion admitted.\n"
    "Table 5: p=5. Map identification 500 rpm, id nonpositive, iq nonnegati"
    "ve, current norm <=100A. R0=4.997 mOhm at 32.3 C. Not a measured wavef"
    "orm.\n"
)
SOURCE_SHA256 = "91a1305a29a633744c8efe3886dc1f8b423ad2bd6fc5594782578556963c8a57"
VARIANTS = ("literal", "reciprocal_candidate")
COEFF_MWB = (
    (21.322, 53.149e-3, -1.0464e-3, -9.3018e-6, -5.9507e-6, -16.048e-6),
    (0.0, -1.0464e-3, 51.773e-3, -8.0241e-6, -4.5154e-6, -11.901e-6),
)
R_REF_OHM = 0.004997
REF_TEMP_C = 32.3
SPEED_RPM = 500.0
POLE_PAIRS = 5
OMEGA_RAD_S = POLE_PAIRS * SPEED_RPM * 2 * math.pi / 60
SCOPE = (
    "static dq constitutive map at 500 rpm, reference R at 32.3 C only; "
    "not a temperature-dependent map or exact source waveform"
)
CONVENTION_CAVEAT = (
    "Eq3 literal P P^T=4/3 I and same dq/xy rotation signs; P/2 normalization "
    "is compatible with Eq9 torque factor and Table13 RMS, but actual abc/xy "
    "implementation is unconfirmed. No three-phase or full six-phase plant binding."
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _coefficients(variant):
    if variant not in VARIANTS:
        raise ValueError("select the literal or separately named reciprocal_candidate")
    a = np.array(COEFF_MWB) * 1e-3  # All orders converted from mWb to Wb.
    if variant == "reciprocal_candidate":
        # Orthogonal projection onto Eq29 in coefficient space only. Not a refit.
        literal = a.copy()
        a[0, 2] = a[1, 1] = (literal[0, 2] + literal[1, 1]) / 2
        a[1, 3] = (2 * literal[0, 5] + literal[1, 3]) / 5
        a[0, 5] = 2 * a[1, 3]
        a[0, 4] = (literal[0, 4] + 2 * literal[1, 5]) / 5
        a[1, 5] = 2 * a[0, 4]
    return a


def _anchor(prefix):
    start = SOURCE_TEXT.index(prefix)
    end = SOURCE_TEXT.index("\n", start)
    return {
        "page": 1,
        "start": start,
        "end": end,
        "sha256": _sha(SOURCE_TEXT[start:end].encode()),
    }


def _model(variant):
    """Return an algebra-only compiler instance; public usage is static_point."""
    coeff = _coefficients(variant)
    if _sha(SOURCE_TEXT.encode()) != SOURCE_SHA256:
        raise ValueError("source transcription digest mismatch")
    citation = (
        "Frikha, El Baghdadi, Hegazy. DOI 10.3390/en19215286. Publisher HTML "
        "Table10 Eq28/29, Eq42, Eq35, Eq9. Typed numerical transcription, "
        "not original file bytes."
    )
    source = verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": citation,
            "source_kind": "transcription",
            "source_sha256": SOURCE_SHA256,
            "extractor": "utf8",
            "pages": [{"page": 1, "text": SOURCE_TEXT, "sha256": SOURCE_SHA256}],
        }
    )
    units = ("V*s", "V*s/A", "V*s/A", "V*s/A**2", "V*s/A**2", "V*s/A**2")
    parameters = {
        f"{prefix}{index}": {"unit": unit, "value": float(value)}
        for prefix, values in zip("ab", coeff, strict=True)
        for index, (unit, value) in enumerate(zip(units, values, strict=True))
    }
    parameters.update(
        rs={"unit": "V/A", "value": R_REF_OHM}, p={"unit": "1", "value": float(POLE_PAIRS)}
    )
    equations = [
        ("psi_d", "V*s", "a0+a1*id+a2*iq+a3*id**2+a4*iq**2+a5*id*iq", "Table 10, Eq 28"),
        ("psi_q", "V*s", "b0+b1*id+b2*iq+b3*id**2+b4*iq**2+b5*id*iq", "Table 10, Eq 28"),
        ("ldd", "V*s/A", "a1+2*a3*id+a5*iq", "Eq42:"),
        ("ldq", "V*s/A", "a2+2*a4*iq+a5*id", "Eq42:"),
        ("lqd", "V*s/A", "b1+2*b3*id+b5*iq", "Eq42:"),
        ("lqq", "V*s/A", "b2+2*b4*iq+b5*id", "Eq42:"),
        ("vd", "V", "rs*id+ldd*did+ldq*diq-omega*psi_q", "Eq35:"),
        ("vq", "V", "rs*iq+lqd*did+lqq*diq+omega*psi_d", "Eq35:"),
        ("torque", "V*s*A", "3*p*(psi_d*iq-psi_q*id)", "Eq9:"),
    ]
    name = {
        "literal": "frikha-2026-table10-literal-rounded-dq",
        "reciprocal_candidate": "frikha-2026-table10-reciprocal-candidate-dq",
    }[variant]
    spec = {
        "schema": "oeal.algorithm-spec/1",
        "id": name,
        "source_sha256": SOURCE_SHA256,
        "period_s": 1.0,
        "assumptions": [
            "stateless source algebra; 1s invocation period not physical sampling",
            "SI Wb, A, rad/s; V*s*A dimension corresponds to Nm numerically",
            "fixed 500rpm map, 32.3C reference R; no speed/temperature generalization",
            "current norm <=100A, id<=0, iq>=0; no abc/xy or six-phase dynamic integration",
            "voltage derivative inputs are only tested as algebraic sensitivity, admitted "
            "adapter permits steady point only",
            "Eq9 torque factor assumes consistent half-normalized source P; no source "
            "implementation confirmation",
            "no DC-bus voltage feasibility, actual winding temperature or motor measurements "
            "claimed",
            "reciprocity projection only in separately named candidate; literal rounded "
            "Table10 retained",
        ],
        "inputs": {"id": "A", "iq": "A", "did": "A/s", "diq": "A/s", "omega": "1/s"},
        "parameters": parameters,
        "states": {},
        "equations": [
            {"name": n, "unit": u, "expr": e, "anchor": _anchor(s)} for n, u, e, s in equations
        ],
        "outputs": {n: n for n, *_ in equations},
        "updates": {},
    }
    return compile_model(spec, source)


def _finite_real(value):
    if not isinstance(value, Real) or isinstance(value, (bool, np.bool_)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _guard(id_a, iq_a, speed_rpm, reference_temp_c, did_a_s, diq_a_s):
    if not all(
        _finite_real(v) for v in (id_a, iq_a, speed_rpm, reference_temp_c, did_a_s, diq_a_s)
    ):
        raise ValueError("finite real input required")
    if (
        id_a > 0
        or iq_a < 0
        or math.hypot(id_a, iq_a) > 100.0
        or speed_rpm != SPEED_RPM
        or reference_temp_c != REF_TEMP_C
        or did_a_s != 0
        or diq_a_s != 0
    ):
        raise ValueError("outside static dq identification domain")


def static_point(
    id_a, iq_a, *, speed_rpm, reference_temp_c, variant="literal", did_a_s=0, diq_a_s=0
):
    """Guarded Table 10 static point. No negative q, speed/temp extrapolation or dynamics."""
    _guard(id_a, iq_a, speed_rpm, reference_temp_c, did_a_s, diq_a_s)
    model = _model(variant)
    outputs = model.step(
        {
            "id": float(id_a),
            "iq": float(iq_a),
            "did": 0.0,
            "diq": 0.0,
            "omega": OMEGA_RAD_S,
        }
    )["outputs"]
    return {
        "doi": DOI,
        "source_url": SOURCE_URL,
        "source_kind": "transcription",
        "source_sha256": SOURCE_SHA256,
        "spec_sha256": model.description["spec_sha256"],
        "variant": variant,
        "scope": SCOPE,
        "convention_caveat": CONVENTION_CAVEAT,
        "input": {
            "id_A": float(id_a),
            "iq_A": float(iq_a),
            "speed_rpm": float(speed_rpm),
            "reference_resistance_temperature_C": float(reference_temp_c),
        },
        "outputs_si": {
            "psi_d_Wb": outputs["psi_d"],
            "psi_q_Wb": outputs["psi_q"],
            "Ldd_H": outputs["ldd"],
            "Ldq_H": outputs["ldq"],
            "Lqd_H": outputs["lqd"],
            "Lqq_H": outputs["lqq"],
            "vd_V": outputs["vd"],
            "vq_V": outputs["vq"],
            "conditional_torque_Nm": outputs["torque"],
        },
        "scientific_validation": model.description["scientific_validation"],
        "native_closed_loop": "not_evaluated",
        "original_paper_numerical_reproduction": "not_evaluated",
        "hardware_acceptance": "not_evaluated",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id-a", type=float, required=True)
    parser.add_argument("--iq-a", type=float, required=True)
    parser.add_argument("--speed-rpm", type=float, required=True)
    parser.add_argument("--reference-temp-c", type=float, required=True)
    parser.add_argument("--variant", choices=VARIANTS, default="literal")
    args = parser.parse_args(argv)
    try:
        result = static_point(
            args.id_a,
            args.iq_a,
            speed_rpm=args.speed_rpm,
            reference_temp_c=args.reference_temp_c,
            variant=args.variant,
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
