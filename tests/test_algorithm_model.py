"""Tests for source-bound discrete controller generation, not physical acceptance."""
import copy
import math
import unittest
from pathlib import Path

from benchmarks import reproduce_hu_fscd as hu

from oeal.algorithm_model import compile_model
from oeal.current_control import (
    CurrentPIParameters,
    CurrentPIState,
    current_control_step,
)
from oeal.paper_source import ingest_source, read_json

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "examples" / "paper"


def fixture(name):
    source = ingest_source(
        CASES / (name + ".md"), citation="Repository recurrence transcription",
        source_kind="transcription",
    )
    spec = read_json(CASES / (name + ".json"))
    rows = read_json(CASES / (name + "-inputs.json"))["inputs"]
    return source, spec, rows


class TestAlgorithmModel(unittest.TestCase):
    def test_pi_against_existing_current_control(self):
        source, spec, rows = fixture("pi_unsaturated")
        model = compile_model(spec, source)
        pi = CurrentPIParameters(1.6, 600, 1.6, 600, 48 / math.sqrt(3), 10, 1000)
        ref = CurrentPIState()
        state = model.initial_state
        for x in rows:
            out = model.step(x, state)
            actual = current_control_step(
                pi, ref, reference_d_a=0, reference_q_a=x["reference"],
                measured_d_a=0, measured_q_a=x["measured"],
                period_s=spec["period_s"], feedforward_q_v=x["feedforward"],
            )
            self.assertFalse(actual.voltage_limited)
            self.assertFalse(actual.current_reference_limited)
            self.assertAlmostEqual(out["outputs"]["voltage"], actual.vq_v, places=13)
            self.assertAlmostEqual(
                out["state"]["integral"], actual.next_state.integral_q_v, places=13,
            )
            state, ref = out["state"], actual.next_state
        self.assertEqual(model.initial_state, {"integral": 0})
        self.assertEqual(model.description["period_s"], 50e-6)
        self.assertEqual(model.description["scientific_validation"], "not_independently_validated")

    def test_hu_against_existing_coefficients_complex_recurrence(self):
        source, spec, rows = fixture("hu_dual")
        model = compile_model(spec, source)
        case = hu.Case(.3, .0008, 125, 50e-6, 2, 1)
        ng, p1, p2, (a, b, c, d) = hu.paper_parts(case, True)
        _, h, emf = case.substep()
        eq = 1j * case.w * hu.TARGET_FLUX_WB * emf / h
        gain = hu.K * case.inductance / hu.paper_normalizer(p1, p2)
        previous = memory = 0j
        state = model.initial_state
        for x in rows:
            err = complex(x["reference_d"] - x["measured_d"],
                          x["reference_q"] - x["measured_q"])
            next_memory = memory + gain * (err - ng * previous)
            first = eq + a * next_memory + b * memory
            second = eq + c * next_memory + d * memory
            # Independent complex recurrence using existing benchmark coefficient functions,
            # not the scalar compiler's graph or its serialized parameter values.
            self.assertLess(max(abs(first), abs(second)), 48 / math.sqrt(3))
            out = model.step(x, state)
            for label, expected in [("u1", first), ("u2", second)]:
                command = complex(out["outputs"][label + "_d"], out["outputs"][label + "_q"])
                self.assertLess(abs(command - expected), 1e-12)
            self.assertLess(abs(complex(out["state"]["memory_d"], out["state"]["memory_q"])
                                - next_memory), 1e-9)
            self.assertEqual(complex(out["state"]["previous_d"], out["state"]["previous_q"]), err)
            previous, memory, state = err, next_memory, out["state"]

    def test_topological_order_and_old_state_immutable(self):
        source, spec, rows = fixture("hu_dual")
        model = compile_model(spec, source)
        shuffled = copy.deepcopy(spec)
        shuffled["equations"].reverse()
        other = compile_model(shuffled, source)
        state = model.initial_state
        state_before = state.copy()
        expected = model.step(rows[1], state)
        self.assertEqual(other.step(rows[1], state), expected)
        self.assertEqual(state, state_before)
        self.assertEqual(model.description["state_update"], "simultaneous_from_old_state")
        self.assertEqual(model.description["equations"], other.description["equations"])

    def test_source_anchor_and_schema_negatives(self):
        source, spec, _ = fixture("pi_unsaturated")
        bad_source = copy.deepcopy(source)
        bad_source["pages"][0]["text"] += " changed"
        with self.assertRaises(ValueError):
            compile_model(spec, bad_source)
        for change in ("digest", "anchor", "units", "cyclic", "call", "unknown", "clock"):
            with self.subTest(change=change):
                bad = copy.deepcopy(spec)
                if change == "digest":
                    bad["source_sha256"] = "0" * 64
                elif change == "anchor":
                    bad["equations"][0]["anchor"]["sha256"] = "0" * 64
                elif change == "units":
                    bad["equations"][0]["unit"] = "V"
                elif change == "cyclic":
                    bad["equations"][0]["expr"] = "error"
                elif change == "call":
                    bad["equations"][0]["expr"] = "abs(reference)"
                elif change == "unknown":
                    bad["equations"][0]["expr"] = "unbound"
                elif change == "clock":
                    bad["period_s"] = 25e-6
                with self.assertRaises(ValueError):
                    compile_model(bad, source)

    def test_invalid_sample_and_division(self):
        source, spec, rows = fixture("pi_unsaturated")
        model = compile_model(spec, source)
        for bad_input in ({}, {**rows[0], "measured": math.inf}, {**rows[0], "extra": 0}):
            with self.assertRaises(ValueError):
                model.step(bad_input)
        with self.assertRaises(ValueError):
            model.step(rows[0], {})
        spec["equations"][-1]["expr"] = "command_numerator / denominator"
        original = spec["equations"][-1]["anchor"]
        spec["parameters"]["command_numerator"] = {"unit": "V", "value": 1}
        spec["parameters"]["denominator"] = {"unit": "1", "value": 0}
        model = compile_model(spec, source)
        self.assertEqual(spec["equations"][-1]["anchor"], original)
        # An anchor binds text, not scientific correctness of a transcription.
        with self.assertRaises(ValueError):
            model.step(rows[0])
