"""Fixed-selection and aggregate contract, separate from original stochastic evaluation."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import jakobeit_stratified as bench


class StratifiedTest(unittest.TestCase):
    def test_selection_and_negative(self):
        import numpy as np

        x = np.zeros((20000, 5))
        for k in range(20000):
            sign, speed, cur, ref = [(k >> i) & 1 for i in range(4)]
            x[k] = (.8 * cur, 0, (.25 + .5 * speed) * (2 * sign - 1), -.8 * ref, 0)
        cells = bench.select_strata(x)
        self.assertEqual(len(cells), 16)
        self.assertEqual(sum(n for _, n, _ in cells), 19996)
        self.assertTrue(all(i >= 4 for _, _, i in cells))
        self.assertEqual(cells, bench.select_strata(x))
        bad = x.copy()
        bad[-1, 0] = 2
        with self.assertRaises(ValueError):
            bench.select_strata(bad)
        with self.assertRaises(ValueError):
            bench.select_strata(np.zeros_like(x))

    @unittest.skipUnless(os.getenv("OEAL_JAKOBEIT_STRATIFIED_RESULT"), "actual aggregate required")
    def test_actual_aggregate(self):
        r = json.loads(Path(os.environ["OEAL_JAKOBEIT_STRATIFIED_RESULT"]).read_text())
        self.assertEqual(r["asset_sha256"], {k: v[1] for k, v in bench.source.PINS.items()})
        self.assertEqual(r["all_motor_count"], 50)
        self.assertEqual(r["runner_sha256"], bench.check_code())
        self.assertEqual(r["dependency_sha256"], bench.PINS)
        self.assertEqual(r["paired_mrl"], bench.paired_counts(r["records"]))
        self.assertEqual(r["paired_mrl"]["rl_am"]["reward_worse"], 117)
        self.assertEqual(r["paired_mrl"]["rl_am"]["mrl_stop_other_complete"], 62)
        self.assertEqual(len(r["records"]), 3200)
        ids = {(v["motor"], v["source_index"], v["mode"]) for v in r["records"]}
        self.assertEqual(len(ids), 3200)
        self.assertEqual(sum(v["population"] for v in r["strata"]), 19996)
        self.assertTrue(all(v["source_index"] >= 4 for v in r["records"]))
        for mode in bench.MODES:
            rows = [v for v in r["records"] if v["mode"] == mode]
            s = r["summary"][mode]
            self.assertEqual(len(rows), 800)
            self.assertEqual(sum(v["ticks"] for v in rows), s["ticks"])
            self.assertEqual(sum(v["stop"] is None for v in rows), s["completed"])
            self.assertEqual(sum(s["stops"].values()), 800 - s["completed"])
            self.assertAlmostEqual(sum(v["reward_fixed50"] for v in rows) / 800,
                                   s["reward_fixed50"])
        self.assertLess(r["independent_normalized_one_step_max_abs"], 1e-10)
        self.assertLess(r["scalar_actor_first_tick_max_abs"], 1e-5)
        self.assertFalse(r["original_table6_reproduced"])
        self.assertFalse(r["independent_hardware"])
        self.assertFalse(r["retrained"])

    def test_exclusive_path_and_verify_only(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            source = root / "source"
            source.mkdir()
            output = root / "out.json"
            alias = root / "alias"
            alias.symlink_to(source, target_is_directory=True)
            for bad in (source / "mutate.json", alias / "x.json", root / "../x.json"):
                with self.assertRaises(ValueError):
                    bench.checked_output(bad, source, False)
            with patch.object(bench, "replay", return_value={"test": 1}):
                args = [str(source), "--out", str(output)]
                bench.main(args)
                exact = output.read_bytes()
                with self.assertRaises(ValueError):
                    bench.main(args)
                self.assertEqual(output.read_bytes(), exact)
                bench.main(args + ["--verify-only"])
                output.write_bytes(b"altered")
                with self.assertRaises(ValueError):
                    bench.main(args + ["--verify-only"])
                self.assertEqual(output.read_bytes(), b"altered")
                link = root / "result-link"
                link.symlink_to(output)
                with self.assertRaises(ValueError):
                    bench.main([str(source), "--out", str(link), "--verify-only"])

    def test_atomic_write_failure_and_parent_substitution(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            source = root / "source"
            parent = root / "output"
            moved = root / "moved"
            source.mkdir()
            parent.mkdir()
            output = parent / "result.json"
            args = [str(source), "--out", str(output)]

            def fail(fd, raw):
                with os.fdopen(fd, "wb") as stream:
                    stream.write(raw[:3])
                    raise OSError("injected write failure")

            with (
                patch.object(bench, "replay", return_value={"test": 1}),
                patch.object(bench, "write_stage", side_effect=fail),
                self.assertRaises(OSError),
            ):
                bench.main(args)
            self.assertEqual(list(parent.iterdir()), [])

            def substitute(_):
                parent.rename(moved)
                parent.symlink_to(source, target_is_directory=True)
                return {"test": 1}

            with (
                patch.object(bench, "replay", side_effect=substitute),
                self.assertRaises(ValueError),
            ):
                bench.main(args)
            self.assertEqual(list(moved.iterdir()), [])
            self.assertEqual(list(source.iterdir()), [])

    def test_missing_source(self):
        with self.assertRaises(ValueError):
            bench.replay(Path("/missing"))
