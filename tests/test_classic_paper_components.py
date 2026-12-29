"""Quick source-bound regression, not a full author experiment."""

import unittest

from benchmarks.classic_paper_components import (
    boglietti_features,
    check_components,
    colgate_features,
    gao_features,
    haddadin_line_features,
    ichikawa_euler_features,
    jansen_hfi_features,
    kircanski_law_features,
    letien_features,
    liu_pair_features,
    load,
    lugre_features,
    thermal_features,
    wensing_features,
    zhu_cogging_features,
)


class TestClassicPaperComponents(unittest.TestCase):
    def test_independent_finite_checks(self):
        receipt = check_components()
        self.assertEqual(receipt["scientific_validation"], "not_evaluated")

    def test_invalid_nonlinear_inputs(self):
        for v in (float("nan"), 0.51):
            with self.assertRaises(ValueError):
                lugre_features(v)
        for speed, coolant in ((-0.01, 0.0), (1.01, 0.0), (0.5, 152.0)):
            with self.assertRaises(ValueError):
                thermal_features(speed, coolant)

    def test_invalid_mechanical_inputs(self):
        for values in ((101, 25, 0), (0, 13, 0), (0, 41, 0),
                       (0, 25, 481), (float("nan"), 25, 0)):
            with self.assertRaises(ValueError):
                gao_features(*values)
        for values in ((32, 3, 0, .1, 1e6, 70), (32, 3, .01, 0, 1e6, 70),
                       (32, 3, .01, .1, 1e6, float("nan"))):
            with self.assertRaises(ValueError):
                wensing_features(*values)

    def test_invalid_observer_inputs(self):
        for values in ((3, 0, 0, 0), (1, 2.1, 0, 0), (1, 0, 201, 0),
                       (1, 0, 0, float("nan")), (1, 0, 0, 0, 1e-4)):
            with self.assertRaises(ValueError):
                letien_features(*values)

    def test_invalid_wall_inputs(self):
        for values in ((2,1,0,.22), (0,0,0,.22), (0,1,2,.22),
                       (0,1,0,0), (float("nan"),1,0,.22)):
            with self.assertRaises(ValueError):
                colgate_features(*values)


    def test_new_components_reject_invalid_ports(self):
        for name, inputs, states in (
            ("deluca", {"p_scaled": float("nan"),"tau": 0.}, {"z": 0.}),
            ("deluca", {"p_scaled": 1.}, {"z": 0.}),
            ("han_eso", {"y": 1.,"acc": float("inf")}, {"z1": 0.,"z2": 0.,"z3": 0.}),
            ("han_eso", {"y": 1.,"acc": 0.}, {"z1": 0.,"z2": 0.}),
        ):
            with self.assertRaises(ValueError):
                load(name).step(inputs,states)


    def test_gao_bandwidth_missing_invalid_input(self):
        for inputs in ({"r":1.}, {"r":1.,"y":float("nan")}):
            with self.assertRaises(ValueError):
                load("gao_bandwidth").step(inputs,dict(z1=0.,z2=0.,z3=0.))


    def test_kircanski_restrained_rejects_unknown_stiction_and_scale(self):
        for args in ((.006,.1),(0.,0.),(float("nan"),.1),(0.,float("inf"))):
            with self.assertRaises(ValueError):
                kircanski_law_features(*args)


    def test_all_classic_assignments_and_clocks(self):
        from unittest.mock import patch

        from benchmarks import classic_paper_components as c

        expected_names = {
            p.stem.removeprefix("classic_") for p in c.EXAMPLES.glob("classic_*.json")
        }
        self.assertEqual(set(c._PERIODS), expected_names)
        for name in sorted(expected_names):
            source_name = next((x for x in ("katz", "zmood", "colgate", "kircanski")
                                if name.startswith(x)), name)
            c.load(name, source_name)
            spec = c.read_json(c.EXAMPLES / f"classic_{name}.json")
            spec["period_s"] *= 2
            with self.subTest(name=name), patch.object(c, "read_json", return_value=spec):
                with self.assertRaises(ValueError):
                    c.load(name, source_name)
        spec = c.read_json(c.EXAMPLES / "classic_briz.json")
        spec["equations"][0]["expr"] = "kp*ed - zd"
        with patch.object(c, "read_json", return_value=spec):
            with self.assertRaisesRegex(ValueError, "transcription"):
                c.load("briz")

    def test_fixed_lugre_period(self):
        for dt in (-0.0001, 0., float("nan"), float("inf"), 0.0002):
            with self.assertRaises(ValueError):
                lugre_features(0.4, dt)

    def test_reject_overflow_and_nonreal_inputs(self):
        import numpy as np

        for angle in (np.int8(-128), np.complex128(.3 + 1j), np.bool_(True), False, 2**2000):
            with self.assertRaises(ValueError):
                colgate_features(angle, 340., .05, .22)
            with self.assertRaises(ValueError):
                kircanski_law_features(angle, .25)
        for val in (np.int8(-128), np.complex128(.3 + 1j), np.bool_(True), False, 2**2000):
            with self.assertRaises(ValueError):
                gao_features(val, 25, 0)

    def test_real_array_scalars_pass_native_step(self):
        import numpy as np

        for real in (np.float64, np.float32):
            for name, f in (
                ("gao", gao_features(real(80), real(15), real(450))),
                ("letien", letien_features(1, real(.25), np.uint8(1), np.uint8(2))),
                ("lugre", lugre_features(real(.4))),
                ("wallscheid", thermal_features(real(.2), real(45))[0]),
                ("wensing", wensing_features(32., 3., real(.01), real(.1), 1e6, real(70))),
                ("kircanski_literal", kircanski_law_features(real(.001), real(.25))),
            ):
                with self.subTest(name=name, real=real):
                    load(name, "kircanski" if name.startswith("kircanski") else name).step(f)
                    if name == "letien":
                        self.assertEqual(f["net"], -1.)

    def test_optimization_disables_diagnostic_receipts(self):
        import subprocess
        import sys

        script = """
from benchmarks import classic_paper_components as c
for name in dir(c):
    if name.startswith('check_'):
        try:
            getattr(c, name)()
        except RuntimeError as exc:
            if 'assertions enabled' not in str(exc):
                raise
        else:
            raise SystemExit(name + ' emitted evidence under -O')
"""
        result = subprocess.run([sys.executable, "-O", "-B", "-c", script],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)


    def test_cogging_invalid_geometry_and_angles(self):
        for args in ((12,5,0.,0.),(True,4,0.,0.),(12,4,1.01,0.),
                     (12,4,0.,float("nan")),(12,4,0.,7.)):
            with self.assertRaises(ValueError):
                zhu_cogging_features(*args)


    def test_survey_negative_ports(self):
        for t_hot in (80.,0.,float("nan")):
            with self.assertRaises(ValueError):
                boglietti_features(.001,.02,2.5,t_hot,298.15,.85,.8,100.)
        for f,m in (((0.,0.,0.),(0.,0.,0.)),((1.,0.,0.),(1.,0.,0.))):
            with self.assertRaises(ValueError):
                haddadin_line_features(f,m)


    def test_identification_missing_excitation_or_bad_clock(self):
        for args in ((3.34,3.46,0,1,2,3,4,200,200),
                     (3.34,3.46,-2,1,2,3,4,200,201),
                     (3.34,3.337003299,-.1,1,2,3,4,200,200)):
            with self.assertRaises(ValueError):
                liu_pair_features(*args)
        for args in ((.9,.9,.02,0.,0.,0.),(.9,.9,.02,0.,0.,.02,.001),
                     (.9,.9,.02,.1,0.,.02)):
            with self.assertRaises(ValueError):
                ichikawa_euler_features(*args)


    def test_jansen_source_clock_and_axis_ambiguity(self):
        import math

        model = load("jansen")
        def out(ld,lq,theta,voltage=5.):
            return model.step(jansen_hfi_features(
                voltage,ld,lq,500.,theta,-.1,0.,0.,17),{})["outputs"]
        a = out(.002,.004,.31)
        b = out(.002,.004,.31+math.pi)
        for name in a:
            self.assertAlmostEqual(a[name],b[name],places=12)
        self.assertEqual(out(.003,.003,.31)["local_error_gain"],0.)
        self.assertEqual(out(.002,.004,.31,0.)["local_error_gain"],0.)
        self.assertAlmostEqual(a["i1"],-out(.004,.002,.31)["i1"],places=12)
        self.assertAlmostEqual(a["raw_error"],a["expanded_error"],places=12)
        base = [5.,.002,.004,500.,.31,-.1,0.,0.,17,1/16000]
        for index,bad in ((0,float("inf")),(1,0.),(2,-.004),(3,0.),
                          (4,float("nan")),(5,10.),(6,60.),(7,-60.),
                          (8,True),(8,-1),(8,1.5),(9,1/2000)):
            args = base.copy()
            args[index] = bad
            with self.subTest(index=index,bad=bad), self.assertRaises(ValueError):
                jansen_hfi_features(*args)
