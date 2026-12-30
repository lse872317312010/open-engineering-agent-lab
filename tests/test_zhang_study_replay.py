"""Generated archived Zhang fixed-speed replay profile and separate schedule metrics."""

import copy
import os
import unittest
from pathlib import Path

from benchmarks import zhang_study_replay as r
from oeal.scheduled_current import CurrentReference, scheduled_current_metrics
from oeal.studies import REGISTRY


class ScheduleTests(unittest.TestCase):
    def test_endpoint_not_new_control_and_short_tail(self):
        samples = [[0, 0, 0], [0.5, 0, 2], [1, 99, 99]]
        a = scheduled_current_metrics(
            samples,
            period_s=0.5,
            intervals=2,
            schedule=(CurrentReference(0, 0, 0), CurrentReference(1, 0, 2)),
        )
        self.assertEqual([x["vector_rmse_A"] for x in a], [0, 0])
        self.assertEqual(a[0]["tail_sample_count"], 1)

    def test_bad_clock_and_schedule(self):
        samples = [[0, 0, 0], [0.5, 0, 2], [1, 0, 1]]
        for bad in (
            (CurrentReference(1, 0, 0),),
            (CurrentReference(0, 0, 0), CurrentReference(0, 0, 0)),
            (CurrentReference(0, 0, float("nan")),),
        ):
            with self.assertRaises(ValueError):
                scheduled_current_metrics(samples, period_s=0.5, intervals=2, schedule=bad)
        for bad in (samples[:-1], [[0, 0, 0], [0.6, 0, 2], [1, 0, 1]]):
            with self.assertRaises(ValueError):
                scheduled_current_metrics(
                    bad, period_s=0.5, intervals=2, schedule=(CurrentReference(0, 0, 0),)
                )

    def test_malformed_scalar_and_nonfinite_output_rejected(self):
        for samples in (
            [[0, 0, 0], [0.5, True, 0], [1, 0, 0]],
            [[0, 0, 0], [0.5, 1e308, 1e308], [1, 0, 0]],
        ):
            with self.assertRaises(ValueError):
                scheduled_current_metrics(
                    samples, period_s=0.5, intervals=2,
                    schedule=(CurrentReference(0, 0, 0),),
                )

    def test_fixed_registry_separate_from_B1(self):
        self.assertIn("native_foc_v1", REGISTRY)
        self.assertNotIn(r.PROFILE, REGISTRY)
        with self.assertRaisesRegex(ValueError, "unregistered"):
            r.ScheduledReplayStudy("/missing", "/missing", "0" * 64, "arbitrary")


@unittest.skipUnless(os.getenv("OEAL_ZHANG_REPLAY_ROOT"), "actual Zhang fixture required")
class ActualReplayTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ["OEAL_ZHANG_REPLAY_ROOT"])
        self.pdf = Path(os.environ["OEAL_ZHANG_REPLAY_PDF"])
        self.sha = os.environ["OEAL_ZHANG_REPLAY_SHA256"]

    def study(self, case):
        return r.ScheduledReplayStudy(self.root, self.pdf, self.sha, case)

    def test_actual_all_three_protocols_and_protected_metrics(self):
        actual = [self.study(case).run_experiment() for case in r.REGISTRY]
        nominal, clipped, wrong = [a["replay"] for a in actual]
        self.assertEqual(nominal["current_samples"], 1001)
        self.assertEqual(nominal["reference_samples"], 1000)
        self.assertEqual(nominal["initial_loaded_epoch"], -1)
        self.assertEqual([a["issued_clip_count"] for a in [nominal, clipped]], [0, 4])
        self.assertFalse(wrong["source_delay_compatible"])
        self.assertEqual(wrong["initial_loaded_epoch"], 0)
        self.assertTrue(all(a["b1_acceptance"] == "not_evaluated" for a in actual))
        self.assertTrue(
            all(a["replay"]["independent_closed_replay_max_error_A"] < 1e-5 for a in actual)
        )
        study = self.study(next(iter(r.REGISTRY)))
        self.assertTrue(study.verify_change(actual[0])["replay_integrity_verified"])
        actual[0]["replay"]["issued_clip_count"] = 99
        with self.assertRaisesRegex(ValueError, "protected evidence"):
            study.verify_change(actual[0])

    def test_actual_bad_receipt_source_and_rows(self):
        case = next(iter(r.REGISTRY))
        with self.assertRaisesRegex(ValueError, "receipt identity"):
            r.ScheduledReplayStudy(self.root, self.pdf, "0" * 64, case).run_experiment()
        with self.assertRaisesRegex(ValueError, "Source hash mismatch"):
            r.ScheduledReplayStudy(
                self.root, self.root / "receipt.json", self.sha, case
            ).run_experiment()
        _, rows = r._rows(self.root, self.sha, case)
        for key, value, message in (
            ("loaded_epoch", "0", "clock/reference"),
            ("ref_q", "1", "clock/reference"),
            ("issued_d", "99", "controller mismatch"),
            ("id_next", "99", "native endpoint"),
            ("id_exact", "99", "independent endpoint"),
            ("clipped", "1", "clip mismatch"),
            ("applied_alpha", "99", "stationary word"),
        ):
            bad = copy.deepcopy(rows)
            bad[0][key] = value
            with self.assertRaisesRegex(ValueError, message):
                r.evaluate_case(case, bad)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            r.evaluate_case(case, rows[:-1])
