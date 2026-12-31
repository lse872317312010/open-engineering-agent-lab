"""Focused voltage enclosure and source identity checks."""

import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import yepes_continuous_voltage as v


class TestYepesVoltage(unittest.TestCase):
    def test_analytic_bound_and_seam(self):
        a = np.linspace(0, math.tau, 126)
        e = np.zeros(126)
        k = v.knots(a, e)
        self.assertEqual(len(k) - 1, 750)
        theta = v.grid_for(k, 3)
        c = np.zeros(10)
        c[0] = 2.0
        q = v.peaks(v.voltage(v.basis(theta, a, e), c, 0.0))
        np.testing.assert_allclose(q, 2 * v.base.RS * 2.0, atol=1e-12)
        np.testing.assert_allclose(v.curvature(c, 0.0), q, atol=1e-12)
        self.assertEqual(v.classify(289.0, 290.0, 290.0), "at_or_below")
        self.assertEqual(v.classify(290.001, 290.1, 290.0), "above")
        self.assertEqual(v.classify(289.0, 291.0, 290.0), "undecided")
        e[-1] = 0.01
        with self.assertRaisesRegex(ValueError, "periodic"):
            v.knots(a, e)
        with self.assertRaisesRegex(ValueError, "speed"):
            v.voltage_coeff(c, -10.0)
        with self.assertRaises(ValueError):
            v.grid_for(k, 0)

    def test_independent_reference(self):
        a = np.linspace(0, math.tau, 126)
        e = np.sin(a)
        e[-1] = e[0]  # synthetic exercise only
        c = np.array([0.31, -0.4, 0.7, 0.2, -0.1, 0.3, 0.1, -0.12, 0.2, 0.1])
        t = np.arange(137) * math.tau / 137
        x = v.voltage(v.basis(t, a, e), c, 123.0)
        y = v.independent(t, a, e, c, 123.0)
        np.testing.assert_allclose(x, y, atol=1e-12)
        # Incorrect mechanical normalization and missing knot splitting not interchangeable.
        wrong = x + (123.0 - 123.0 / v.base.P) * v.basis(t, a, e)[2]
        self.assertGreater(float(np.max(abs(wrong - y))), 50.0)
        self.assertGreater(len(v.knots(a, e)), len(a))

    def test_publication_guards(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            source = root / "source"
            source.mkdir()
            prior = root / "prior.json"
            prior.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "prior"):
                v.run(source, prior)
            out = root / "result.json"
            with self.assertRaises(ValueError):
                v.publish(source, prior, source / "inside.json")
            with self.assertRaises(ValueError):
                v.publish(source, prior, prior)
            out.symlink_to(root / "missing")
            with self.assertRaises(FileExistsError):
                v.publish(source, prior, out)
            out.unlink()
            with patch.object(v, "run", return_value={"derived": 1}):
                with patch.object(v.os, "fsync", side_effect=OSError("injected")):
                    with self.assertRaises(OSError):
                        v.publish(source, prior, out)
                self.assertFalse(out.exists())
                self.assertFalse(list(root.glob(".yepes-voltage-*")))
                v.publish(source, prior, out)
                v.publish(source, prior, out, verify_only=True)
                out.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    v.publish(source, prior, out, verify_only=True)

    def test_actual_source_and_aggregate(self):
        source = os.environ.get("OEAL_YEPES_VOLTAGE_SOURCE")
        prior = os.environ.get("OEAL_YEPES_VOLTAGE_PRIOR")
        result = os.environ.get("OEAL_YEPES_VOLTAGE_RESULT")
        if not source or not prior or not result:
            self.skipTest("exact source/prior/result not supplied")
        self.assertEqual(v.sha(Path(prior).read_bytes()), v.PRIOR_SHA)
        v.base.source_bytes(Path(source))
        r = json.loads(Path(result).read_bytes())
        self.assertEqual(r["code_sha256"], v.sha(Path(v.__file__).read_bytes()))
        self.assertEqual(r["dependency_sha256"], v.PINS)
        self.assertFalse(r["closed_loop_admission"])
        self.assertEqual(r["selected_nodes"], 183)
        self.assertEqual(r["source_valid_nodes"], 217313)
        self.assertEqual(r["seam_emf_values"], [0.0, 0.0])
        self.assertEqual(r["counts"]["opposite_positive"]["50_below_continuous_above_290"], 46)
        self.assertEqual(r["counts"]["all_line_absolute"]["50_below_continuous_above_290"], 2)
        for name in r["counts"]:
            self.assertEqual(
                r["counts"][name]["290.0"], {"above": 94, "at_or_below": 89, "undecided": 0}
            )
        self.assertLess(max(x["independent_voltage_max_error_V"] for x in r["rows"]), 1e-10)
        self.assertEqual(
            sum(
                x["metrics"]["all_line_absolute"]["lower_V"]
                > x["metrics"]["opposite_absolute"]["upper_V"]
                for x in r["rows"]
            ),
            75,
        )
        try:
            import scipy  # noqa: F401
        except ImportError:
            self.skipTest("optional MAT decoder unavailable; exact file/aggregate checked")
        d = v.base.source_data(Path(source))
        self.assertEqual(v.knots(d["a"], d["e"]).size, 751)
        i, j, selected, tags, nb, pool = v.select(d, json.loads(Path(prior).read_bytes()))
        self.assertEqual((nb, pool, len(selected)), (1166, 256, 183))
        for z, index in zip(r["rows"], selected, strict=True):
            self.assertEqual(z["torque_Nm"], d["t"][i[index]])
            self.assertEqual(z["frequency_Hz"], d["f"][j[index]])
            self.assertEqual(z["selection"], tags[int(index)])


if __name__ == "__main__":
    unittest.main()
