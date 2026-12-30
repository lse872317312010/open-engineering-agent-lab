"""Long original loss and identifiability source-matched regression checks."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.frontier_long_regen import (
    branch_sign,
    coefficient_map,
    compile_machine,
    machine_parts,
    replay,
    source_bytes,
)


class LongRegenTest(unittest.TestCase):
    def test_structural_family_and_bad_conductance_scaling(self):
        base = (0.020391, 0.0001, 0.011, 1 / 11.43, 0.276, 2.708)
        coeff = coefficient_map(*base)
        for lam in (0.5, 0.8, 1.1, 2):
            psi, lq, r, g, b, c = base
            same = coefficient_map(psi * lam, lq * lam**2, r * lam**2, g / lam**2, b * lam, c)
            for x, y in zip(coeff, same, strict=True):
                self.assertAlmostEqual(x, y, places=10)
        wrong = coefficient_map(psi * lam, lq * lam**2, r * lam**2, g * lam**2, b * lam, c)
        self.assertGreater(max(abs(x - y) for x, y in zip(coeff, wrong, strict=True)), 1)
        with self.assertRaises(ValueError):
            coefficient_map(0, 0.0001, 0.011, 0.1, 0.276, 2.0)

    def test_compile_signed_current_and_negative_guard(self):
        psi, lq, r, g, b = 0.020391, 0.0001, 0.011, 1 / 11.43, 0.276
        m = compile_machine(psi, lq, r, g, b)
        for q in (-3.0, 0.0, 30.0):
            we = 1000.0
            sign = branch_sign(we, q, psi, g)
            result = m.step(dict(we=we, iqm=q, sign=sign))["outputs"]
            self.assertAlmostEqual(
                sum(result.values()), sum(machine_parts(we, q, psi, lq, r, g, b))
            )
            self.assertGreaterEqual(result["psw"], 0)
        with self.assertRaises(ValueError):
            branch_sign(1000, 0, psi, -g)

    def test_wrong_source_before_optional_imports(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(ValueError, "wrong source"):
            source_bytes(Path(d))

    @unittest.skipUnless(
        os.environ.get("OEAL_LONG_REGEN_SOURCE")
        and importlib.util.find_spec("numpy")
        and importlib.util.find_spec("scipy"),
        "actual pinned source and optional numeric fitting dependencies",
    )
    def test_actual_measurements_and_native_surface(self):
        d = replay(Path(os.environ["OEAL_LONG_REGEN_SOURCE"]))
        self.assertAlmostEqual(d["emf"]["kt_Nm_per_A"], 0.48937250183763004)
        self.assertAlmostEqual(d["fitting"]["Rc_ohm"], 11.433168261556872, places=6)
        self.assertLess(d["fitting"]["quadratic_rmse_W"]["dc_current"], d["fitting"]["rmse_W"])
        self.assertEqual(d["coast"]["segments"], 9)
        self.assertAlmostEqual(
            d["independent_lifted_spin_down"]["ratio_rad_s"], 169.539624542, places=4
        )
        self.assertAlmostEqual(d["bench_constant_loss"]["mean_p0_W"], 73.41942555, places=5)
        self.assertEqual(d["structural"]["rank"], 4)
        self.assertLess(max(d["structural"]["family_max_abs"].values()), 1e-10)
        s = d["scoped_surface"]
        self.assertEqual(s["declared_points"], 2392)
        self.assertLess(s["expanded_polynomial_max_abs_W"], 1e-9)
        self.assertLess(s["native_magnetizing_torque_max_abs_Nm"], 1e-10)
        self.assertEqual(
            s["outside_domain_fixed_deceleration_sign_failures"], {"0.3": 28, "0.4": 12, "0.45": 5}
        )
        table = s["table"]
        self.assertEqual(
            [round(table[i]["loss_W"]) for i in range(0, 18, 2)],
            [137, 318, 977, 196, 368, 1023, 340, 479, 1114],
        )
        self.assertEqual(
            [
                round(table[i + 1]["source_motoring_with_drag_shift_W"] - table[i]["loss_W"])
                for i in range(0, 18, 2)
            ],
            [14, 46, 94, 14, 49, 101, 9, 51, 116],
        )
        self.assertFalse(d["original_closed_loop_acceptance"])
        self.assertFalse(d["independent_hardware_acceptance"])
