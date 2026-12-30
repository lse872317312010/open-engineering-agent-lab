"""Fast offline source-admission and static polynomial checks."""

import hashlib
import math
import unittest
from unittest.mock import patch

import numpy as np

from benchmarks import bauer_transmission_subset as bauer


class BauerTransmissionSubset(unittest.TestCase):
    def test_pinned_manifest_and_source(self):
        bauer.verify_native()
        self.assertEqual(len(bauer.MANIFEST), 15)
        self.assertEqual(sum(r[1] == "identification" for r in bauer.MANIFEST), 12)
        self.assertEqual(sum(r[1] == "validation" for r in bauer.MANIFEST), 3)
        self.assertEqual(sum(r[4] for r in bauer.MANIFEST), 61001326)
        self.assertEqual(sum(r[-1] for r in bauer.MANIFEST), 1559099)
        self.assertEqual(len({r[0] for r in bauer.MANIFEST}), 15)
        self.assertEqual(len(set(bauer.FREQ)), 20)
        self.assertEqual(bauer.sha(bauer.SOURCE_TEXT.encode()), bauer.SOURCE_SHA256)

    def test_byte_and_shape_guard(self):
        raw = b"theta,theta_TE\r\n0,0\r\n6.283185307179586,0.0001\r\n"
        record = (
            1,
            "identification",
            "fixture.csv",
            (0, 0.13, 42),
            len(raw),
            hashlib.md5(raw, usedforsecurity=False).hexdigest(),
            bauer.sha(raw),
            2,
        )
        bauer.verify_bytes(raw, record)
        self.assertEqual(bauer.parse_csv(raw, 2).shape, (2, 2))
        for bad in (raw[:-1], raw.replace(b"0.0001", b"0.0002"), raw + b"\n"):
            with self.assertRaises(ValueError):
                bauer.verify_bytes(bad, record)
        for bad in (
            raw.replace(b"theta_TE", b"other"),
            raw.replace(b"0.0001", b"nan"),
            raw.replace(b"6.283185307179586", b"1.0"),
        ):
            with self.assertRaises(ValueError):
                bauer.parse_csv(bad, 2)
        with self.assertRaises(ValueError):
            bauer.parse_csv(raw, 3)

    def test_no_parse_before_all_identities_verified(self):
        # Simulate first exact file then second same-length tampered file.
        raw = b"theta,theta_TE\r\n0,0\r\n6.283185307179586,0\r\n"
        pin = (
            1,
            "identification",
            "a.csv",
            (0, 0.13, 42),
            len(raw),
            hashlib.md5(raw, usedforsecurity=False).hexdigest(),
            bauer.sha(raw),
            2,
        )
        pins = (pin, (2, "validation", "b.csv", *pin[3:]))

        class LocalFile:
            def __init__(self, name):
                self.name = str(name)

            def __truediv__(self, part):
                return LocalFile(self.name + "/" + part)

            def is_symlink(self):
                return False

            def is_dir(self):
                return True

            def is_file(self):
                return True

            def open(self, mode):
                import io

                return io.BytesIO(
                    raw if self.name.endswith("a.csv") else raw.replace(b"0,0", b"0,1")
                )

        with (
            patch.object(bauer, "MANIFEST", pins),
            patch.object(bauer, "Path", LocalFile),
            patch.object(bauer, "parse_csv", side_effect=AssertionError("must not parse")),
        ):
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                bauer.load_source("fixture")

    def test_fft_and_literal_phase_counterexample(self):
        theta = np.linspace(0, 2 * math.pi, 4097)
        y = 0.0008 + 0.00009 * np.sin(46 * theta + 0.5) + 0.00004 * np.sin(3 * theta - 0.7)
        result = bauer.summarize(np.c_[theta, y])
        self.assertLess(result["fft_reference_error_rad"], 1e-12)
        self.assertLess(result["single_ls_rmse_rad"], 1e-14)
        self.assertGreater(
            result["single_fft_literal_rmse_rad"], 2 * result["single_fft_position_rmse_rad"]
        )

    def fixture(self):
        conditions = np.array([r[3] for r in bauer.MANIFEST], dtype=float)
        train = np.array([r[1] == "identification" for r in bauer.MANIFEST])
        mean, std = conditions[train].mean(axis=0), conditions[train].std(axis=0)
        scaled = (conditions - mean) / std
        beta = np.zeros((10, 41))
        beta[-1, :20] = 1e-6
        beta[-1, 20:40] = 0.2
        beta[-1, -1] = 0.01  # DC deliberately huge; must not contaminate TE.
        design = bauer.polynomial(scaled)
        stats = []
        for row in design @ beta:
            amp, phase, offset = row[:20], row[20:40], row[-1]
            stats.append(
                {
                    "amp_fft": amp.copy(),
                    "phase_position": phase.copy(),
                    "phase_literal": phase.copy(),
                    "ls_amp": amp.copy(),
                    "ls_phase": phase.copy(),
                    "offset": offset,
                    "ls_coeff": np.r_[amp * np.sin(phase), amp * np.cos(phase), offset],
                }
            )
        return conditions, train, scaled, mean, std, design, beta, stats

    def test_train_only_fit_and_hull(self):
        conditions, train, z, mean, std, design, beta, stats = self.fixture()
        models, _, _, _ = bauer.fit_models(stats, train, design)
        for i in np.flatnonzero(~train):
            stats[i]["amp_fft"][:] = 100
            stats[i]["phase_position"][:] = -2
            stats[i]["offset"] = 10
            stats[i]["ls_coeff"][:] = 100
        altered, _, _, _ = bauer.fit_models(stats, train, design)
        for key in models:
            np.testing.assert_array_equal(models[key], altered[key])
        np.testing.assert_allclose(models["source_like_fft_ap"], beta, atol=1e-14)
        hull = bauer.hull_tetrahedra(z[train])
        self.assertTrue(all(bauer.in_hull(v, z[train], hull) for v in z))
        self.assertFalse(bauer.in_hull(np.array([20.0, 0, 0]), z[train], hull))
        self.assertFalse(bauer.in_hull(np.array([float("nan"), 0, 0]), z[train], hull))

    def test_periodic_compilation_sign_units_and_rejections(self):
        conditions, train, z, mean, std, _, beta, _ = self.fixture()
        m = bauer.PeriodicModel(beta, z[train], mean, std)
        self.assertEqual(len(m.components), 20)
        self.assertEqual(
            m.offset.description["scientific_validation"], "not_independently_validated"
        )
        theta = 0.7
        measured = m.evaluate(*conditions[-1], theta * bauer.RATIO)
        oracle = float(np.sin(bauer.FREQ * theta + 0.2).sum() * 1e-6)
        slope = float(np.cos(bauer.FREQ * theta + 0.2) @ bauer.FREQ * 1e-6 / bauer.RATIO)
        self.assertAlmostEqual(measured["periodic_te_rad"], oracle, places=15)
        self.assertAlmostEqual(measured["d_periodic_te_d_motor_rad"], slope, places=15)
        self.assertAlmostEqual(measured["kinematic_derivative"], 1 / bauer.RATIO + slope, places=15)
        self.assertFalse(measured["offset_applied"])
        self.assertAlmostEqual(measured["offset_diagnostic_only_rad"], 0.01)
        other = m.evaluate(*conditions[-1], (theta + 2 * math.pi) * bauer.RATIO)
        self.assertAlmostEqual(measured["periodic_te_rad"], other["periodic_te_rad"], places=15)
        for inputs in (
            (0, -0.13, 42, 0),
            (0, 0, 42, 0),
            (0, 0.3, 42, 0),
            (2000, 0.13, 42, 0),
            (0, 0.13, 80, 0),
            (float("nan"), 0.13, 42, 0),
            ("0", 0.13, 42, 0),
            (False, 0.13, 42, 0),
            (10**1000, 0.13, 42, 0),
        ):
            with self.assertRaises(ValueError):
                m.evaluate(*inputs)
        negative = beta.copy()
        negative[-1, 0] = -1e-6
        with self.assertRaisesRegex(ValueError, "negative amplitude"):
            bauer.PeriodicModel(negative, z[train], mean, std).evaluate(*conditions[-1], 0)

    def test_cli_delegates_local_paths_only(self):
        with patch.object(bauer, "run") as run:
            self.assertEqual(bauer.main(["--source-root", "author", "--output-dir", "report"]), 0)
            args = run.call_args.args
            self.assertEqual(str(args[0]), "author")
            self.assertEqual(str(args[1]), "report")
            self.assertFalse(args[2])


if __name__ == "__main__":
    unittest.main()
