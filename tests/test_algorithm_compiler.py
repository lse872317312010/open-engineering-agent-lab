"""Independent checks of the bounded equation compiler (not a physical benchmark)."""

import copy
import hashlib
import tempfile
import unittest
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source


class AlgorithmModelTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "source.txt"
        path.write_text("Fixture only: A step controller.", encoding="utf-8")
        self.source = ingest_source(path, citation="Synthetic unit fixture",
                                    source_kind="transcription")
        excerpt = self.source["pages"][0]["text"][:12]
        anchor = {"page": 1, "start": 0, "end": len(excerpt),
                  "sha256": hashlib.sha256(excerpt.encode()).hexdigest()}
        self.spec = {
            "schema": "oeal.algorithm-spec/1", "id": "pi-fixture",
            "source_sha256": self.source["source_sha256"], "period_s": 0.001,
            "assumptions": ["No limiting, synthetic fixture"],
            "inputs": {"error": "A"},
            "parameters": {"kp": {"value": 2, "unit": "V/A"},
                           "ki": {"value": 3, "unit": "V/(A*s)"},
                           "period_s": {"value": .001, "unit": "s"}},
            "states": {"integral": {"unit": "V", "initial": 0}},
            "equations": [
                {"name": "command", "unit": "V",
                 "expr": "kp * error + next_integral", "anchor": anchor},
                {"name": "next_integral", "unit": "V",
                 "expr": "integral + ki * period_s * error", "anchor": anchor},
            ],
            "outputs": {"voltage": "command"},
            "updates": {"integral": "next_integral"},
        }

    def rejected(self, change):
        spec = copy.deepcopy(self.spec)
        change(spec)
        with self.assertRaises(ValueError):
            compile_model(spec, self.source)

    def test_step_and_order(self):
        model = compile_model(self.spec, self.source)
        self.assertEqual([eq["name"] for eq in model.description["equations"]],
                         ["next_integral", "command"])
        a = model.step({"error": 1})
        b = model.step({"error": -2}, a["state"])
        self.assertAlmostEqual(a["outputs"]["voltage"], 2.003)
        self.assertAlmostEqual(b["outputs"]["voltage"], -4.003)
        self.assertAlmostEqual(a["state"]["integral"], .003)
        self.assertEqual(model.initial_state["integral"], 0)
        self.assertEqual(model.description, compile_model(self.spec, self.source).description)
        model.description["equations"].clear()
        self.assertEqual(len(model.description["equations"]), 2)

    def test_simultaneous_updates(self):
        spec = copy.deepcopy(self.spec)
        spec["states"] = {"a": {"unit": "A", "initial": 1},
                          "b": {"unit": "A", "initial": 2}}
        anchor = spec["equations"][0]["anchor"]
        spec["equations"] = [
            {"name": "new_a", "unit": "A", "expr": "b", "anchor": anchor},
            {"name": "new_b", "unit": "A", "expr": "a", "anchor": anchor},
        ]
        spec["updates"] = {"a": "new_a", "b": "new_b"}
        spec["outputs"] = {"new_a": "new_a"}
        model = compile_model(spec, self.source)
        old = {"a": 3, "b": 4}
        self.assertEqual(model.step({"error": 0}, old)["state"], {"a": 4, "b": 3})
        self.assertEqual(old, {"a": 3, "b": 4})

    def test_reject_unsafe_syntax(self):
        for expr in ("__import__('os')", "error.real", "error[0]", "error > 2",
                     "lambda: 1", "error**999", "error**kp", "error**0.5",
                     "error + 1e999", "True", "error + 1j"):
            with self.subTest(expr=expr):
                self.rejected(lambda s, expr=expr: s["equations"][0].update(expr=expr))

    def test_reject_dimensions_cycles_unknown_and_bad_source(self):
        for expr in ("error + kp", "error * ki", "command", "missing"):
            with self.subTest(expr=expr):
                self.rejected(lambda s, expr=expr: s["equations"][0].update(expr=expr))
        self.rejected(lambda s: s["parameters"].update(error={"value": 1, "unit": "A"}))
        self.rejected(lambda s: s["equations"][0].update(name="error"))
        self.rejected(lambda s: s["updates"].clear())
        self.rejected(lambda s: s["outputs"].update(voltage="error"))
        self.rejected(lambda s: s.update(source_sha256="0" * 64))
        self.rejected(lambda s: s["equations"][0]["anchor"].update(sha256="0" * 64))
        self.rejected(lambda s: s["parameters"]["period_s"].update(value=2))

    def test_reject_nonfinite_or_incomplete_step(self):
        model = compile_model(self.spec, self.source)
        for values in ({}, {"error": 1, "extra": 2}, {"error": float("nan")},
                       {"error": True}, {"error": 1e308}, {"error": 10**1000}):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    model.step(values)
        with self.assertRaises(ValueError):
            model.step({"error": 1}, {})
        self.spec["equations"][0]["expr"] = "kp * error / (period_s / period_s - 1)"
        model = compile_model(self.spec, self.source)
        with self.assertRaises(ValueError):
            model.step({"error": 1})


if __name__ == "__main__":
    unittest.main()
