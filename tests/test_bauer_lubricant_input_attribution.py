import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import bauer_lubricant_input_attribution as m


class AttributionTest(unittest.TestCase):
    def test_guards_and_atomic(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.zip"
            p.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.read_selected(p)
            with patch.object(m, "replay", return_value={"test": 1}):
                q = Path(td) / "out.json"
                args = ["--archive", str(p), "--output", str(q)]
                m.main(args)
                b = q.read_bytes()
                m.main([*args, "--verify-only"])
                with self.assertRaises(ValueError):
                    m.main(args)
                self.assertEqual(q.read_bytes(), b)
                with self.assertRaises(ValueError):
                    m.main(["--archive", str(p), "--output", str(p), "--verify-only"])
            self.assertEqual(p.read_bytes(), b"bad")

    @unittest.skipUnless(os.getenv("OEAL_BAUER_INPUT_ARCHIVE"), "exact private source archive")
    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional modal acceleration")
    def test_actual_selected(self):
        p = Path(os.environ["OEAL_BAUER_INPUT_ARCHIVE"])
        before = m.sha(p.read_bytes())
        r = m.replay(p)
        self.assertEqual(before, m.sha(p.read_bytes()))
        self.assertEqual([x["file_id"] for x in r["records"]], list(m.IDS))
        self.assertFalse(r["full_eight_log_replayed"])
        for record in r["records"]:
            self.assertEqual(record["measured_intervals"], 86400)
            open_model, obs = record["modes"]
            for a in (open_model, obs):
                self.assertLess(a["max_exact_zoh_parity_K"], 1e-6)
                self.assertLess(a["max_direct_native_parity_K"], 1e-8)
                self.assertLess(a["exact_zoh_component_anchor_and_initial_endpoint_max_K"], 1e-6)
                self.assertGreater(
                    a["heat_omitted_same_other_inputs_metrics"]["mae_K"][0],
                    a["full_measured_input_metrics"]["mae_K"][0],
                )
            self.assertGreater(
                open_model["component_contributions"]["measured_heat"]["end_K"][0], 8.0
            )
            self.assertLess(obs["component_contributions"]["measured_heat"]["end_K"][0], 0.4)
            self.assertGreater(
                obs["component_contributions"]["housing_measurement_delta"]["end_K"][0], 6.0
            )
            self.assertLess(abs(obs["component_contributions"]["initial"]["end_K"][0]), 1e-12)
