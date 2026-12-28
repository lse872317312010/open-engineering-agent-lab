"""Independent transfer, PIN timing, error witnesses and scope checks."""

import cmath
import copy
import math
import unittest

import numpy as np

from benchmarks import yuan_rotating as y
from oeal.algorithm_model import compile_model
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm


class YuanRotating(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = y.source()

    def test_transfer_and_common_rotation(self):
        for w in y.SPEEDS:
            ki, kn = y.residues(w)
            gamma = 1-y.T*(y.R/y.L+1j*w)
            for z in (1.1, 1j, -1., 2.+3j):
                direct = y.K*((z+y.SIGMA)*(z-gamma)+y.XI)/((z-1)*(z+y.BETA))
                pin = y.K+ki/(z-1)+kn/(z+y.BETA)
                self.assertLess(abs(direct-pin), 1e-12)
            delta = y.T/y.L*cmath.exp(-2j*w*y.T)
            self.assertLess(abs(delta*y.F*cmath.exp(2j*w*y.T)-y.XI), 1e-14)
            if w:
                self.assertGreater(abs(delta*y.F-y.XI), .06)

    def test_all_signals_and_arbitrary_memory(self):
        rng = np.random.default_rng(130)
        for w in y.SPEEDS:
            model = compile_model(y.specification(self.src, w), self.src)
            # Componentwise expansion of (16) using R,L,F, not the implementation's Gamma.
            ki = y.BETA/(1+y.BETA)*((y.R+1j*w*y.L)*(1+y.SIGMA)+y.F)
            kn = y.BETA/(1+y.BETA)*(
                (y.R+1j*w*y.L)*(y.BETA-y.SIGMA)+(y.SIGMA-y.BETA)*(1+y.BETA)*y.L/y.T-y.F
            )
            for _ in range(24):
                old = {name: complex(*rng.normal(size=2))
                       for name in ("i1", "n1", "int", "inertia", "u1")}
                ref, i, du = (complex(*rng.normal(size=2)) for _ in range(3))
                state = {f"old_{name}{axis}": value for name, z in old.items()
                         for axis, value in (("d", z.real), ("q", z.imag))}
                result = model.step(y.sample(ref, i, du), state)
                err = ref-i
                integral = old["i1"]+old["int"]
                inertia = old["n1"]-y.BETA*old["inertia"]
                prior = old["u1"]+du
                cmd = y.K*err+integral+inertia-y.F*i-y.SIGMA*prior
                u = (cmd+1j*w*y.PSI)*cmath.exp(2j*w*y.T)
                signals = dict(err=err, p=y.K*err, i1=ki*err, n1=kn*err, int=integral,
                               inertia=inertia, prior=prior, u1=cmd, u=u)
                self.assertEqual(len(result["signals"]), 2*len(signals))
                for name, z in signals.items():
                    for axis, value in (("d", z.real), ("q", z.imag)):
                        self.assertAlmostEqual(result["signals"][name+axis], value, places=11)
                        if name in old:
                            self.assertAlmostEqual(result["state"][f"old_{name}{axis}"],
                                                   value, places=11)
                        if name in ("u", "u1"):
                            self.assertAlmostEqual(result["outputs"][f"{name}_{axis}"],
                                                   value, places=11)

    def test_baseline_and_memory_counterexample(self):
        model = compile_model(y.specification(self.src, 500.), self.src)
        for bus in (y.NOMINAL_BUS, y.STRESS_BUS):
            pre, post = (y.simulate(model, 500., bus, choice, 50) for choice in ("pre", "post"))
            for _, _, _, report in (pre, post):
                self.assertLess(report["max_loop_error_a"], y.TOL_A)
                self.assertLess(report["max_loop_error_v"], y.TOL_V)
                self.assertLess(report["max_hold_angle_error_v"], 1e-10)
            if bus == y.NOMINAL_BUS:
                self.assertEqual(pre[1], post[1])
                self.assertEqual(pre[3]["limiter_ticks"], 0)
            else:
                first = next(k for k, row in enumerate(pre[1]) if row[16])
                self.assertEqual(pre[1][first][:19], post[1][first][:19])
                self.assertNotEqual(pre[1][first][19:21], post[1][first][19:21])
                self.assertNotEqual(pre[1][first+1][12:14], post[1][first+1][12:14])
                self.assertEqual(pre[1][first+1][4:6], post[1][first+1][4:6])
        self.assertTrue(math.isfinite(y.radius(500.)))

    def test_literal_units_tampering_and_admission(self):
        spec = y.specification(self.src, 500.)
        bad = copy.deepcopy(spec)
        term = next(e for e in bad["equations"] if e["name"] == "n1d")
        term["expr"] = "(knr+sigma*(beta+1)/period_s)*errd-kni*errq"
        with self.assertRaisesRegex(ValueError, "dimensions differ"):
            compile_model(bad, self.src)
        with self.assertRaises(ValueError):
            y.specification(self.src, 500.1)
        with self.assertRaises(ValueError):
            confirm_generated(generate_algorithm(spec, self.src), self.src, "yuan-pin-w500")
