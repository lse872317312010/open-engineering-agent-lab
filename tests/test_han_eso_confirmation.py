import copy
import os
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from benchmarks.confirm_han_linear_eso import publish, reviewed
from oeal.han_eso_confirmation import _schur, confirm


class HanLinearESOTest(unittest.TestCase):
    def test_exact_fixed_model_and_stability(self):
        model, source = reviewed()
        report, cases, columns, rows = confirm(model, source)
        c = report["checks"]
        self.assertEqual(len(cases), 48)
        self.assertEqual(len(rows), 4000)
        self.assertEqual(columns[0:2], ["tick", "time_s"])
        self.assertEqual(c["covered_equations"], 5)
        self.assertLess(c["sequential_normalized_max_error"], 1e-10)
        self.assertEqual(
            c["exact_source_ideal_schur"]["characteristic"], ["1", "-2", "4/3", "-29/96"]
        )
        self.assertTrue(c["exact_source_ideal_schur"]["strictly_inside_unit_circle"])
        self.assertTrue(c["exact_stored_gain_schur"]["strictly_inside_unit_circle"])
        self.assertFalse(c["wrong_h_multiplied_gains_schur"]["strictly_inside_unit_circle"])
        self.assertGreater(c["wrong_new_state_disturbance_max_per_s2"], 1000)
        self.assertGreater(c["wrong_h_multiplied_position_update_max"], 1)
        self.assertEqual(report["closed_loop_admission"], "blocked_experimental_binding_only")
        self.assertFalse(report["scope"]["nonlinear_adrc_confirmed"])

    def test_schur_known_boundary_and_wrong_gain(self):
        self.assertFalse(
            _schur(Fraction(0), Fraction(0), Fraction(0))["strictly_inside_unit_circle"]
        )
        h = Fraction(1, 500)
        self.assertFalse(_schur(h, h / 3, h / 32)["strictly_inside_unit_circle"])

    def test_changed_model_source_rejected(self):
        model, source = reviewed()
        for k, v in (
            ("period_s", 0.004),
            ("outputs", {"disturbance": "z3_next"}),
            ("updates", {"z1": "z2_next", "z2": "z1_next", "z3": "z3_next"}),
        ):
            changed = copy.deepcopy(model)
            changed["specification"][k] = v
            with self.assertRaises(ValueError):
                confirm(changed, source)
        changed = copy.deepcopy(source)
        changed["citation"] = "another source"
        with self.assertRaises(ValueError):
            confirm(model, changed)

    def test_source_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "wrong.pdf").write_bytes(b"%PDF-wrong")
            with self.assertRaises(ValueError):
                publish(p / "wrong.pdf", p / "output")
            self.assertFalse((p / "output").exists())

    @unittest.skipUnless(os.environ.get("OEAL_HAN_PDF"), "operator reviewed PDF not supplied")
    def test_actual_source_and_repeat(self):
        source = Path(os.environ["OEAL_HAN_PDF"])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            a, b = publish(source, p / "a"), publish(source, p / "b")
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(
                (p / "a" / "trace.csv").read_bytes(), (p / "b" / "trace.csv").read_bytes()
            )
            wrong = bytearray(source.read_bytes())
            wrong[len(wrong) // 2] ^= 1
            (p / "wrong.pdf").write_bytes(wrong)
            with self.assertRaises(ValueError):
                publish(p / "wrong.pdf", p / "bad")
            self.assertFalse((p / "bad").exists())
            with self.assertRaises(ValueError):
                publish(source, p / "a")
