"""Pinned author checkpoint context and conditional replay verification."""

import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.frontier_jakobeit_mrl import (
    coeff,
    compile_ode,
    obs,
    replay,
    source_bytes,
    tensor_archive,
)


class JakobeitMRLTest(unittest.TestCase):
    def test_normalized_current_damping_axis(self):
        motor = (0.001, 0.002, 0.2, 4, 0.05, 48.0, 5.0, 100.0)
        p = coeff(motor)
        m = compile_ode(motor)
        x = m.step(dict(id=0.2, iq=0.6, ud=0.1, uq=0.2, omega=0.4))["outputs"]
        self.assertAlmostEqual(x["dq"], p[3] * 0.2 + p[4] * 0.4 * 0.2 + p[5] * 0.4 + p[6] * 0.6)
        self.assertGreater(
            abs(x["dq"] - (p[3] * 0.2 + p[4] * 0.4 * 0.2 + p[5] * 0.4 + p[6] * 0.2)), 30
        )
        for bad in (
            (0.001, 0.002, 0.2, 3.5, 0.05, 48.0, 5.0, 100.0),
            (0.001, 0.002, -0.1, 4, 0.05, 48.0, 5.0, 100.0),
        ):
            with self.assertRaises(ValueError):
                coeff(bad)

    def test_observation_order_distinct(self):
        repo = obs(0.2, 0.3, 0.4, -0.5, 0.6, math.pi / 3, "repo")
        paper = obs(0.2, 0.3, 0.4, -0.5, 0.6, math.pi / 3, "paper_order")
        self.assertEqual(repo[:5], [0.4, 0.2, 0.3, 0.6, -0.5])
        self.assertEqual(paper[:3], [0.2, 0.3, 0.4])
        self.assertAlmostEqual(repo[-1], 0.13)
        self.assertNotEqual(repo, paper)

    def test_wrong_source_and_unsupported_checkpoint_before_optional_import(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(ValueError, "wrong source"):
            source_bytes(Path(d))
        with self.assertRaisesRegex(ValueError, "unsupported reviewed tensor"):
            tensor_archive(b"not a pickle", (1, 1, 1, 1))

    @unittest.skipUnless(
        os.environ.get("OEAL_JAKOBEIT_SOURCE")
        and importlib.util.find_spec("numpy")
        and importlib.util.find_spec("openpyxl"),
        "optional exact author checkpoint/source and array/spreadsheet dependencies",
    )
    def test_actual_published_checkpoints(self):
        r = replay(Path(os.environ["OEAL_JAKOBEIT_SOURCE"]))
        c = r["context"]
        self.assertEqual(c["actual_saved_values"], 400)
        self.assertEqual(c["transitions"], 50000)
        self.assertEqual(c["native_transition_probes"], 1250)
        self.assertLess(c["repository_initial_angle"]["max_abs"], 3e-6)
        self.assertGreater(c["paper_physical_angle_negative"]["max_abs"], 0.5)
        self.assertLess(c["native_max_abs"], 1e-12)
        self.assertLess(c["compiler_normalized_step_max_abs"], 1e-12)
        self.assertLess(r["ode_rows"]["max_abs_train"], 2e-11)
        self.assertLess(r["ode_rows"]["max_abs_test"], 4e-12)
        self.assertEqual(
            r["checkpoint_tensor_counts"], dict(MRL_actor=12002, RL_AM_actor=11202, context=818)
        )
        a = r["actor"]["summary"]
        self.assertEqual(
            [a[k]["violations"] for k in ("mrl", "rl_am", "mrl_zero_context", "mrl_paper_order")],
            [9, 32, 94, 191],
        )
        self.assertEqual(sum(a[k]["ticks"] for k in a), 26971)
        self.assertGreater(
            a["mrl"]["mean_reward_fixed_horizon"], a["rl_am"]["mean_reward_fixed_horizon"]
        )
        self.assertFalse(r["original_full_training_test_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
