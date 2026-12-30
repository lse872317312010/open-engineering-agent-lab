"""Bassani source-pinned AVC model and actual processed workbook evidence."""

import math
import os
import unittest
from pathlib import Path

from benchmarks import frontier_bassani_avc as b


class BassaniUnitTests(unittest.TestCase):
    def test_wrong_source_identity(self):
        with self.assertRaisesRegex(ValueError, "wrong source identity"):
            b.run(Path("nonexistent-bassani-source").absolute())

    def test_source_compiler_and_wrong_angle(self):
        m = b.compile_injection()
        theta = 0.034
        k = 0.07
        phi = 0.79
        p = dict(
            k=k,
            s=math.sin(72 * theta),
            c=math.cos(72 * theta),
            sp=math.sin(phi),
            cp=math.cos(phi),
            q=0.1,
        )
        r = m.step(p, m.initial_state)["outputs"]
        self.assertAlmostEqual(r["vo"], k * math.sin(72 * theta + phi))
        self.assertAlmostEqual(r["qp"], 0.1 + r["vo"])
        wrong = m.step(dict(p, s=math.sin(288 * theta), c=math.cos(288 * theta)), m.initial_state)[
            "outputs"
        ]
        self.assertGreater(abs(r["vo"] - wrong["vo"]), 0.02)

    def test_measured_table_holdout_and_native_branches(self):
        t = b.table_metrics()
        self.assertEqual([x["reported_best_db"] for x in t.values()], [-13.5, -29.0])
        self.assertEqual([x["unconstrained_holdout_negative_power"] for x in t.values()], [5, 1])
        self.assertGreater(t["650"]["heldout_rmse_db"], 5.7)
        self.assertGreater(t["800"]["heldout_rmse_db"], 2.7)
        n = b.native_probe()
        self.assertEqual(sum(x["ticks"] for x in n["rows"]), 7200)
        self.assertLess(n["compiler_max_modulation"], 2e-14)
        for rows in (n["rows"][:3], n["rows"][3:]):
            q, d, wrong = rows
            self.assertLess(max(x["native_exact_max_A"] for x in rows), 2e-9)
            self.assertLess(max(x["steady_q_difference_A_per_V"] for x in rows), 1e-4)
            self.assertGreater(
                q["q_current_at_target_A_per_V"], 17 * d["q_current_at_target_A_per_V"]
            )
            self.assertLess(wrong["q_current_at_target_A_per_V"], 2e-5)


@unittest.skipUnless(os.getenv("OEAL_BASSANI_SOURCE"), "exact source files required")
class BassaniActualTests(unittest.TestCase):
    def test_exact_processed_source(self):
        r = b.run(Path(os.environ["OEAL_BASSANI_SOURCE"]).resolve())
        w = r["workbook"]
        self.assertEqual(w["measured_cells"], 75)
        self.assertEqual(w["publisher_center_table_matches"], 25)
        self.assertEqual(w["workbook_band_labels_Hz"], [771, 782, 793])
        self.assertEqual(w["workbook_axis_label"], "Vd")
        self.assertEqual(w["optimal_recording_id"], 38)
        self.assertEqual(w["optimum_db_by_band"], [-1, -13.5, -0.5])
        self.assertEqual(w["positive_db_cells_by_band"], [5, 4, 9])
        self.assertFalse(w["raw_waveform_replayed"])
        self.assertFalse(r["original_closed_loop_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
