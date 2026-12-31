import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import zhu_observed_ports as m


class StructuralTest(unittest.TestCase):
    def test_ranks_and_observation_families(self):
        r = m.replay()
        self.assertEqual([x["motor_rank"] for x in r["rows"]], [4, 2, 3, 0, 2, 0])
        self.assertEqual([x["projection_rank"] for x in r["rows"]], [4, 2, 3, 0, 2, 0])
        self.assertFalse(r["native_replayed"])
        self.assertTrue(all(x["max_observation_difference"] < 1e-11 for x in r["witnesses"]))
        self.assertTrue(all(min(x["alternate_params"]) > 0 for x in r["witnesses"]))
        radial = r["witnesses"][1]
        self.assertAlmostEqual(radial["alternate_params"][0], 0.25)
        for actual, expected in zip(
            radial["alternate_radial_amplitudes_V"], [0.3, 0.15, 0.15, 0.15], strict=True
        ):
            self.assertAlmostEqual(actual, expected)
        self.assertLess(r["witnesses"][-1]["max_mechanical_balance_observation_Nm"], 1e-11)
        with self.assertRaises(ValueError):
            m.matrices("unknown")
        self.assertEqual(m.exact_rank([[0, 1], [0, 2]]), 1)

    def test_source_fail_closed_atomic_output(self):
        with patch.dict(m.PINS, {"docs/zhu-observed-ports.md": "0" * 64}):
            with self.assertRaises(ValueError):
                m.replay()
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "out.json"
            a = ["--output", str(p)]
            m.main(a)
            b = p.read_bytes()
            m.main([*a, "--verify-only"])
            with self.assertRaises(ValueError):
                m.main(a)
            self.assertEqual(p.read_bytes(), b)
            q = Path(td) / "fail.json"
            with patch.object(m, "replay", side_effect=ValueError("fail")):
                with self.assertRaises(ValueError):
                    m.main(["--output", str(q)])
            self.assertFalse(q.exists())
