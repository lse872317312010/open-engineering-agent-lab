"""Fast source-algebra regressions, not publication or hardware acceptance."""

import contextlib
import io
import json
import math
import unittest

import numpy as np

from benchmarks import frontier_frikha_table10 as frikha


class FrikhaStaticTable10(unittest.TestCase):
    def point(self, d, q, **kwargs):
        args = {"speed_rpm": 500.0, "reference_temp_c": 32.3}
        args.update(kwargs)
        return frikha.static_point(d, q, **args)

    def test_literal_source_and_separate_reciprocal_candidate(self):
        literal = self.point(-60, 80)
        projected = self.point(-60, 80, variant="reciprocal_candidate")
        self.assertEqual(literal["source_kind"], "transcription")
        self.assertEqual(literal["source_sha256"], frikha.SOURCE_SHA256)
        self.assertEqual(
            literal["spec_sha256"],
            "c4bc3e6ebd73bee51c11c60ed51de1725db9103812a45a79baeb8c69495e70a9",
        )
        self.assertEqual(
            projected["spec_sha256"],
            "d9765781d0fedc7479affd9d5b51d626cdc02ba08c86e53fa334b5fd3b2d4d7f",
        )
        self.assertNotEqual(literal["spec_sha256"], projected["spec_sha256"])
        original = frikha._coefficients("literal")
        exact = frikha._coefficients("reciprocal_candidate")
        self.assertAlmostEqual(original[0, 5] - 2 * original[1, 3], 2e-13, delta=1e-22)
        self.assertAlmostEqual(2 * original[0, 4] - original[1, 5], -4e-13, delta=1e-22)
        self.assertEqual(exact[0, 2], exact[1, 1])
        self.assertEqual(exact[0, 5], 2 * exact[1, 3])
        self.assertEqual(2 * exact[0, 4], exact[1, 5])
        self.assertGreater(
            abs(literal["outputs_si"]["Ldq_H"] - literal["outputs_si"]["Lqd_H"]), 1e-12
        )
        self.assertLess(
            abs(projected["outputs_si"]["Ldq_H"] - projected["outputs_si"]["Lqd_H"]), 1e-19
        )
        for result in (literal, projected):
            self.assertEqual(result["scientific_validation"], "not_independently_validated")
            for flag in (
                "native_closed_loop",
                "hardware_acceptance",
                "original_paper_numerical_reproduction",
            ):
                self.assertEqual(result[flag], "not_evaluated")

    def test_independent_flux_jacobian_voltage_torque(self):
        # Independent vector polynomial + complex-step differentiation.
        for variant in frikha.VARIANTS:
            coef = frikha._coefficients(variant)

            def flux(d, q, coef=coef):
                return coef @ np.array([1, d, q, d * d, q * q, d * q])

            for d, q in ((0, 0), (-100, 0), (0, 100), (-60, 80), (-40, 90), (-70.7, 70.7)):
                with self.subTest(variant=variant, d=d, q=q):
                    out = self.point(d, q, variant=variant)["outputs_si"]
                    f = flux(d, q)
                    jac = np.column_stack(
                        [
                            flux(d + 1e-20j, q).imag / 1e-20,
                            flux(d, q + 1e-20j).imag / 1e-20,
                        ]
                    )
                    v = 0.004997 * np.array([d, q])
                    v += (5 * 500 * 2 * math.pi / 60) * np.array([-f[1], f[0]])
                    np.testing.assert_allclose(
                        [out["psi_d_Wb"], out["psi_q_Wb"]], f, atol=1e-16, rtol=0
                    )
                    np.testing.assert_allclose(
                        [[out["Ldd_H"], out["Ldq_H"]], [out["Lqd_H"], out["Lqq_H"]]],
                        jac,
                        atol=1e-18,
                        rtol=0,
                    )
                    self.assertGreater(np.linalg.eigvalsh((jac + jac.T) / 2)[0], 0)
                    np.testing.assert_allclose([out["vd_V"], out["vq_V"]], v, atol=1e-14)
                    self.assertAlmostEqual(
                        out["conditional_torque_Nm"], 15 * (f[0] * q - f[1] * d), places=12
                    )

    def test_guard_rejects_unsupported_domain(self):
        for d, q, kwargs in (
            (1, 0, {}),
            (0, -1, {}),
            (-100, 1, {}),
            (-20, 30, {"speed_rpm": 700}),
            (-20, 30, {"speed_rpm": -500}),
            (-20, 30, {"reference_temp_c": 35.6}),
            (-20, 30, {"did_a_s": 1}),
            (-20, 30, {"diq_a_s": -1}),
            (math.nan, 1, {}),
            (0, math.inf, {}),
            (True, 1, {}),
            (0, "1", {}),
            (10**1000, 0, {}),
            (-20, 30, {"variant": "combined"}),
            (0, math.nextafter(100.0, math.inf), {}),
        ):
            with self.subTest(d=d, q=q, kwargs=kwargs), self.assertRaises(ValueError):
                self.point(d, q, **kwargs)
        # Explicit reference temperature and speed are required.
        with self.assertRaises(TypeError):
            frikha.static_point(-20, 30)

    def test_source_transform_convention_not_admitted(self):
        def t(angle):
            phase_angles = angle + np.array([0, -2 * math.pi / 3, 2 * math.pi / 3])
            return (2 / 3) * np.stack([np.cos(phase_angles), -np.sin(phase_angles)])

        def p(angle):
            beta = angle - math.pi / 6
            return np.block(
                [
                    [t(angle), t(beta)],
                    [t(angle + math.pi / 2), t(beta - math.pi / 2)],
                ]
            )

        mat = p(0.4)
        np.testing.assert_allclose(mat @ mat.T, 4 / 3 * np.eye(4), atol=1e-14)
        # Literal P/2 makes power factor 3 for balanced inverse.
        np.testing.assert_allclose(mat @ mat.T / 4, np.eye(4) / 3, atol=1e-14)
        rot = p(0.4 + 1e-20j).imag / 1e-20 @ mat.T * 3 / 4
        expected = np.array([[0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 0, 1], [0, 0, -1, 0]])
        np.testing.assert_allclose(rot, expected, atol=1e-14)
        self.assertIn("unconfirmed", self.point(-60, 80)["convention_caveat"])
        self.assertIn("No three-phase", self.point(-60, 80)["convention_caveat"])

    def test_cli_requires_domain_and_emits_provenance(self):
        args = ["--id-a=-60", "--iq-a=80", "--speed-rpm=500", "--reference-temp-c=32.3"]
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertEqual(frikha.main(args), 0)
        self.assertEqual(json.loads(stream.getvalue()), self.point(-60, 80))
        for invalid in (args[:-1], args + ["--variant=unknown"], args + ["--iq-a=-80"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                frikha.main(invalid)
            self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
