import math
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import gier_fig16_sequence as s


class GierFig16Tests(unittest.TestCase):
    def test_source_ten_turn_clock(self):
        w = 233.688720703125
        ends, n, t = s.sequence(w)
        self.assertEqual(n, 10755)
        self.assertEqual(ends, [10000, 20755, 50755, 61510, 91510, 102265])
        self.assertLess(abs(n * s.DT * w / (s.P * math.tau) - 10), 0.0005)
        self.assertLess(abs(n * s.DT - t), s.DT / 2)
        with self.assertRaises(ValueError):
            s.sequence(0.0)
        _, n, t = s.sequence(4 * 550 * math.tau / 60)
        self.assertEqual(n, 10909)
        self.assertAlmostEqual(t, 1.090909090909)

    def test_source_guard(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "x"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "PDF identity"):
                s.bound_sources(p, p, p)
            p.write_bytes(b"x" * s.PDF_BYTES)
            with self.assertRaisesRegex(ValueError, "PDF identity"):
                s.bound_sources(p, p, p)
            q = Path(temp) / "symlink"
            q.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "regular"):
                s.bound_sources(q, p, p)

    def test_compiled_native_map_and_domain(self):
        # Independent elementary unit test only; never attributed to source FEM map.
        shape = (57, 57)
        a = np.asarray(s.fem.AXIS, float)
        d, q = np.meshgrid(a, a, indexing="ij")
        m = {
            "FluxD": 0.08 + 0.001 * d,
            "FluxQ": 0.002 * q,
            "Ldd": np.full(shape, 0.001),
            "Lqq": np.full(shape, 0.002),
            "Ldq,Lqd": np.zeros(shape),
            "Trq": np.zeros(shape),
        }
        model = s.BoundModel(m)
        i = np.array([-80.0, 100.0])
        self.assertLess(model.audit(i, -40 + 20j, 230.0, 0.073), 1e-8)
        z = model.identify(np.array([-50.0, 10.0]), i, 230.0, 0.073)
        self.assertAlmostEqual(z["dflux_wb"], (10 - 0.073 * 100) / 230)
        with self.assertRaisesRegex(ValueError, "outside"):
            model.lookup((240, 240))
        with self.assertRaisesRegex(ValueError, "indefinite"):
            bad = dict(m)
            bad["Ldq,Lqd"] = np.full(shape, 0.003)
            s.BoundModel(bad).rate(i, 0j, 230.0, 0.073)

    @unittest.skipUnless(
        all(
            os.environ.get(k)
            for k in ("OEAL_GIER_FIG16_PDF", "OEAL_GIER_FIG16_EXPERIMENT", "OEAL_GIER_FIG16_FEM")
        ),
        "exact source supplements absent",
    )
    def test_actual_source_row_map(self):
        names = ("OEAL_GIER_FIG16_PDF", "OEAL_GIER_FIG16_EXPERIMENT", "OEAL_GIER_FIG16_FEM")
        maps, obs = s.bound_sources(*(Path(os.environ[k]) for k in names))
        self.assertEqual(obs["omega"], 233.688720703125)
        self.assertAlmostEqual(obs["r1"], 0.0763166189193725)
        self.assertAlmostEqual(obs["torque"], 94.21306737611924)
        model = s.BoundModel(maps)
        self.assertLess(model.audit(np.array(s.TARGET), -45 + 12j, obs["omega"], 0.076), 1e-8)
        self.assertAlmostEqual(model.lookup(s.TARGET)[0], 0.020100140546449)


if __name__ == "__main__":
    unittest.main()
