import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import wohlleben_stair_family as m


class StairFamily(unittest.TestCase):
    def test_publish_no_clobber_and_verify(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "derived.json"
            m.publish(p, b"exact", False)
            m.publish(p, b"exact", True)
            with self.assertRaises(FileExistsError):
                m.publish(p, b"changed", False)
            with self.assertRaises(ValueError):
                m.publish(p, b"changed", True)
            self.assertEqual(p.read_bytes(), b"exact")
            linked = Path(d) / "linked"
            linked.symlink_to(p)
            with self.assertRaises(ValueError):
                m.publish(linked, b"exact", True)

    def test_admission_and_freeze(self):
        self.assertEqual(len(m.NEW_PINS), 7)
        self.assertTrue(all("Stair_1" in n for n in m.NEW_PINS))
        self.assertFalse(set(m.NEW_PINS) & set(m.prior.PINS))
        self.assertEqual(m.HORIZONS, (1, 10, 100))

    @unittest.skipUnless(
        os.environ.get("OEAL_WOHLLEBEN_ROOT"), "operator local source required"
    )
    def test_actual_family(self):
        root = Path(os.environ["OEAL_WOHLLEBEN_ROOT"])
        previous = Path(os.environ["OEAL_WOHLLEBEN_PRIOR"])
        x = m.run(root, previous)
        self.assertEqual(len(x["train_names"]), 8)
        self.assertEqual(len(x["test_names"]), 6)
        self.assertTrue(
            all("Stair_1" not in n and "_02" not in n for n in x["train_names"])
        )
        self.assertTrue(all("Stair_1" in n for n in x["test_names"]))
        self.assertEqual(len(x["results"]), 162)
        self.assertFalse(x["new_family_fit_or_selection"])
        self.assertFalse(x["independent_hardware_acceptance"])
        self.assertTrue(
            all(
                r["windows"] == r["accepted"] + r["out_of_domain"] for r in x["results"]
            )
        )
        self.assertTrue(all(p["max_accel_abs"] < 1e-11 for p in x["compiler_probes"]))
        self.assertEqual(sum(r["out_of_domain"] for r in x["results"]), 0)
        self.assertEqual(sum(r["windows"] for r in x["results"]), 36990)
        self.assertEqual(x["source_rows"], 92994)
        self.assertEqual(sum(p["probes"] for p in x["compiler_probes"]), 7428)
        rows = {
            (r["file"], r["port"], r["train"], r["branch"], r["horizon"]): r
            for r in x["results"]
        }
        for name in x["test_names"]:
            if "honey" in name:
                self.assertGreater(
                    rows[name, "raw", "Sine_0", "continuous", 100]["rmse"][0],
                    rows[name, "raw", None, "base", 100]["rmse"][0],
                )
        for r in x["results"]:
            if r["rmse"] is not None:
                self.assertTrue(np.all(np.isfinite(r["rmse"])))
