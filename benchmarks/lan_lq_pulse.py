"""Scoped Lan Eq. (3) estimator verification; existing OEAL tools only."""

import csv
import hashlib
import io
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

from oeal.agent_tools import record_ledger_object
from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.paper_pipeline import run_generated
from oeal.paper_source import read_json, verify_source


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def locked_endpoint(motor, voltage, duration):
    """The native dq electrical derivative, projected onto a fixed shaft.

    Classical RK4 with fixed 256 substeps per pulse. A second, independent
    closed-form RL endpoint checks the integrator error. Mechanical states
    are held externally rather than integrating a freely rotating shaft.
    """
    command = PMSMInput(0.0, voltage)
    dt = duration / 256
    x = np.zeros(2)

    def rhs(current):
        d = state_derivative(PMSMState(*current, 0.0, 0.0), command, motor)
        return np.array([d.id_a, d.iq_a])

    for _ in range(256):
        k1 = rhs(x)
        k2 = rhs(x + dt * k1 / 2)
        k3 = rhs(x + dt * k2 / 2)
        k4 = rhs(x + dt * k3)
        x += dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    current = float(x[1])
    r, inductance = motor.stator_resistance_ohm, motor.q_inductance_h
    exact = voltage / r * (-math.expm1(-r * duration / inductance))
    require(abs(current - exact) < 1e-9, "native endpoint disagrees with independent RL")
    return current


def native_cases():
    """Numerically integrate original dq derivative with shaft externally locked."""
    cases = []
    motors = [
        (0.063, 0.00013, 5.6, 7.8, 5, 0.000164, 0.000129),
        (0.232, 0.00031, 8.0, 9.6, 4, 0.000362, 0.000324),
    ]
    for index, (r, inductance, u1, u2, p, inertia, reported) in enumerate(motors, 1):
        # Flux irrelevant to locked-rotor current derivatives; arbitrary positive placeholder.
        motor = MotorParameters(r, inductance, inductance, 0.05, p, inertia)
        for h in (1e-5, 1e-4, 2e-4):
            for offset in (0.0, -0.4):
                sample = dict(
                    u1=u1, u2=u2, h=h,
                    i1=locked_endpoint(motor, u1 + offset, h),
                    i2=locked_endpoint(motor, u2 + offset, h),
                )
                z = r * h / inductance
                cases.append(dict(
                    sample=sample, motor=index, R_ohm=r, L_H=inductance,
                    common_voltage_error_V=offset, reported_Lq_H=reported,
                    expected_H=inductance * z / (-math.expm1(-z)),
                ))
    return cases


def verify(spec, source):
    compiled = compile_model(spec, source)
    expected = (Fraction(4) - Fraction(1)) * Fraction(1, 10) / (Fraction(7) - Fraction(2))
    actual = compiled.step(dict(u1=1.0, u2=4.0, i1=2.0, i2=7.0, h=0.1))["outputs"]["Lq_est"]
    require(abs(actual - float(expected)) < 1e-15, "rational witness mismatch")
    singular = dict(u1=1.0, u2=4.0, i1=2.0, i2=2.0, h=0.1)
    try:
        compiled.step(singular)
    except ValueError:
        pass
    else:
        raise ValueError("zero denominator was not rejected")
    # Reversing the measurement pairing gives a finite negative answer; the current
    # generic compiler does not reject it. Preserve this missing domain guard.
    neg = compiled.step(dict(u1=1.0, u2=4.0, i1=7.0, i2=2.0, h=0.1))["outputs"]["Lq_est"]
    require(neg < 0, "negative-pair witness changed; review physical guard status")
    return neg


def verify_run(root, cases):
    """Bind ordered source, model, sampled inputs, receipt and exact raw trace.

    Hashes alone are not proof: independently regenerate the trace from the
    reviewed compiled model and compare the actual sequence with native cases.
    """
    root = Path(root)
    expected_examples = Path(__file__).resolve().parents[1] / "examples" / "paper"
    paper = root / "lan_lq_pulse.md"
    spec = read_json(root / "lan_lq_pulse.json")
    require(
        paper.read_bytes() == (expected_examples / paper.name).read_bytes(),
        "source differs from reviewed source transcription",
    )
    require(
        document_hash(spec) == document_hash(read_json(expected_examples / "lan_lq_pulse.json")),
        "spec differs from reviewed specification",
    )
    source = verify_source(read_json(root / "manifest.json"), paper)
    negative = verify(spec, source)
    sequence = read_json(root / "sequence.json")
    require(
        type(sequence) is dict and set(sequence) == {"inputs"}
        and type(sequence["inputs"]) is list and len(sequence["inputs"]) == len(cases),
        "sequence length/schema mismatch",
    )
    for k, (actual, case) in enumerate(zip(sequence["inputs"], cases, strict=True)):
        expected = case["sample"]
        require(type(actual) is dict and set(actual) == set(expected),
                f"sequence fields mismatch row {k}")
        for key, val in expected.items():
            x = actual[key]
            require(type(x) in (int, float) and math.isfinite(x),
                    f"invalid sequence scalar row {k}: {key}")
            require(abs(x - val) <= 1e-9 if key in ("i1", "i2") else x == val,
                    f"sequence/native fixture mismatch row {k}: {key}")
    model = read_json(root / "model.json")
    require(document_hash(model.get("specification")) == document_hash(spec), "model/spec mismatch")
    columns, rows, expected_receipt = run_generated(model, source, sequence)
    trace = (root / "run" / "trace.csv").read_bytes()
    receipt = read_json(root / "run" / "receipt.json")
    require(sha256(trace) == receipt.get("trace_sha256"), "raw trace SHA mismatch")
    expected_csv = io.StringIO(newline="")
    writer = csv.writer(expected_csv)
    writer.writerow(columns)
    writer.writerows(rows)
    require(trace == expected_csv.getvalue().encode("utf-8"),
            "raw trace differs from deterministic replay")
    expected_receipt["trace_sha256"] = sha256(trace)
    require(document_hash(receipt) == document_hash(expected_receipt),
            "receipt differs from deterministic replay")
    require(
        receipt["generated_model_sha256"] == document_hash(model)
        and receipt["source_manifest_sha256"] == document_hash(source)
        and receipt["input_sequence_sha256"] == document_hash(sequence),
        "receipt model/source/sequence binding mismatch",
    )
    require(len(rows) == len(cases), "replay length mismatch")
    for case, row in zip(cases, rows, strict=True):
        val = float(row[columns.index("output.Lq_est")])
        require(math.isfinite(val) and abs(val - case["expected_H"]) < 1e-12,
                "native fixture estimator mismatch")
        case.update(Lq_est_H=val, physical_bias_pct=(val / case["L_H"] - 1) * 100)
    for a, b in zip(cases[::2], cases[1::2], strict=True):
        require(abs(a["Lq_est_H"] - b["Lq_est_H"]) < 1e-12, "common offset did not cancel")
    return negative, model, receipt


def main(root):
    root = Path(root)
    cases = native_cases()
    if not (root / "sequence.json").exists():
        require(not (root / "run").exists(), "missing sequence for existing run")
        with (root / "sequence.json").open("x", encoding="utf-8") as f:
            f.write(json.dumps({"inputs": [case["sample"] for case in cases]}, indent=2) + "\n")
        return
    negative, model, receipt = verify_run(root, cases)
    report = dict(
        evidence_level="model_simulated",
        model_confirmation="confirmed_scoped_equation_and_locked_rotor_fixture",
        scientific_acceptance="not_evaluated", full_paper_admission="blocked",
        source_kind="transcription", missing=[
            "independent authors raw current samples/filtering",
            "actual symmetric pulse train and shaft motion",
            "d-axis impedance estimator", "sweep/PI identification and closed-loop tuning",
        ],
        plant_solver="native dq derivative; shaft fixed; classical RK4, 256 substeps per pulse",
        negative_reversed_pair_output_H=negative, negative_reversed_pair_guard="missing",
        zero_denominator="rejected", model_sha256=document_hash(model), run=receipt, cases=cases,
    )
    ledger = root / "ledger"
    ledger.mkdir()
    digest = record_ledger_object(ledger, report)
    require(record_ledger_object(ledger, report, verify_existing=True) == digest,
            "ledger verification failed")
    report["ledger_sha256"] = digest
    with (root / "verification.json").open("x", encoding="utf-8") as f:
        f.write(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
