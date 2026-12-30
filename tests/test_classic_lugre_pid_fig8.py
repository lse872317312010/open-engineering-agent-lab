import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import classic_lugre_pid_fig8 as m


class LuGrePidFig8Test(unittest.TestCase):
    def test_native_short(self):
        m.core_guard()
        a, coarse = m.native(np.array([0.01, 0.02]), 0.002, 0.7)
        b, fine = m.native(np.array([0.01, 0.02]), 0.001, 0.35)
        self.assertGreater(fine, coarse)
        self.assertLess(abs(a[-1, 0] - b[-1, 0]), 1e-5)

    def test_wrong_source_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "source.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(FileExistsError):
                m.publish(p, p)
            fresh = Path(td) / "result.json"
            with self.assertRaises(ValueError):
                m.publish(p, fresh)
            self.assertFalse(fresh.exists())

    @unittest.skipUnless(
        importlib.util.find_spec("scipy") and importlib.util.find_spec("threadpoolctl"),
        "optional Radau dependencies required",
    )
    def test_reference_scoped_blas(self):
        from scipy.integrate import solve_ivp  # noqa: F401 -- load SciPy BLAS
        from threadpoolctl import threadpool_info, threadpool_limits

        times = np.array([0.01, 0.02, 0.1])
        with threadpool_limits(limits=1, user_api="blas"):
            a, n1, runtime1 = m.independent(times)
        with threadpool_limits(limits=2, user_api="blas"):
            before = threadpool_info()
            b, n2, runtime2 = m.independent(times)
            self.assertEqual(threadpool_info(), before)
        np.testing.assert_array_equal(a, b)
        self.assertEqual(n1, n2)
        self.assertEqual(runtime1, runtime2)
        self.assertEqual(runtime1["blas_threads"], 1)

    @unittest.skipUnless(
        os.getenv("OEAL_LUGRE_PDF")
        and importlib.util.find_spec("PIL")
        and importlib.util.find_spec("scipy")
        and importlib.util.find_spec("threadpoolctl"),
        "exact local source and optional raster/Radau dependencies required",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_LUGRE_PDF"]))
        self.assertEqual(len(r["source_fig8"]), 10)
        self.assertEqual(r["reference_runtime"]["blas_threads"], 1)
        self.assertEqual(
            [a["branch"] for a in r["branches"]],
            ["nominal_coarse", "nominal_fine", "integral_disabled"],
        )
        self.assertEqual([a["anchor_matches"] for a in r["branches"]], [10, 10, 0])
        self.assertLess(r["branches"][1]["max_position_error_m"], 1e-6)
        self.assertLess(
            r["branches"][1]["max_position_error_m"], r["branches"][0]["max_position_error_m"] / 10
        )
        self.assertEqual(sum(a["native_steps"] for a in r["branches"]), 1768319)
        self.assertFalse(r["hardware_acceptance"])
        self.assertIsNone(r["source_sampling_clock_s"])
