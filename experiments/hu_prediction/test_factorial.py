"""Physical pairing, causality, trajectories and negative controls."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from compare_prediction import MANIFEST, REVIEW
from design import ARMS, HERE, PAIRS, PRIOR, b, local_task, pin
from effects import differences, tally
from experiment import check, launch, path_for, previous
from policy import calibration
from question import launch as preceding
from review_factorial import assess, inherited, prior_sources, read
from run_factorial import owners, registered
from trajectory import check_map, intervals


class Inputs(unittest.TestCase):
    def test_unique(self):
        self.assertEqual(len(PAIRS), 160)
        self.assertEqual(set(PRIOR), {v for g in PAIRS.values() for v in g.values()})
        for key, side in PAIRS.items():
            fresh = PRIOR[key].age_ns == 0
            self.assertEqual(side["raw"] == side["predicted"], fresh)
            self.assertEqual(len(set(owners(PRIOR[key]).values())), 2 if fresh else 4)
        self.assertEqual(len(registered()), 168)

    def test_bad_ancestry(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            (folder / "extra.npz").touch()
            with patch("review_factorial.ARCHIVE", folder):
                with self.assertRaisesRegex(ValueError, "partial inventory"):
                    prior_sources()

    def test_recomputed_ancestor(self):
        src = b.sources()
        t = PRIOR["holdout-008"]
        scores, _ = inherited("holdout-008", src, calibration(src, t.hz)[0], False)
        self.assertTrue(scores["pred_off"]["joint"])
        self.assertFalse(scores["pred_on"]["joint"])
        self.assertIsNone(scores["raw_off"]["branch"])

    def test_contrasts(self):
        self.assertEqual(tally([2, -2, 0, 1]), dict(gained=2, lost=1, same=1, net=1))
        self.assertEqual(
            differences({k: dict(joint=(k == "pred_off")) for k in ARMS}),
            dict(prediction_on=0, prediction_off=1, off_raw=0, off_predicted=1, interaction=1),
        )

    def test_segments(self):
        self.assertEqual(intervals(np.array([1, 1, 0, 1, 0, 0, 1])), [(0, 2), (3, 4), (6, 7)])
        self.assertEqual(intervals(np.zeros(4)), [])

    def test_bound_reports(self):
        meta = json.loads(pin(HERE / "evidence/manifest.json", MANIFEST))
        review = json.loads(pin(HERE / "evidence/review.json", REVIEW))
        self.assertEqual(review["manifest"], MANIFEST)
        self.assertEqual(len(meta["records"]), 168)
        self.assertEqual((review["inputs"], review["traces"], review["ticks"]), (328, 1208, 378920))
        self.assertTrue(review["acceptance"]["no_loss"])
        self.assertFalse(review["acceptance"]["full_blind"])
        self.assertFalse(review["acceptance"]["cost_blind"])
        self.assertEqual(len(review["splits"]["boundary"]["lost"]), 8)
        self.assertEqual(
            review["results"]["boundary-011"]["scores"]["pred_off"]["branch"]["terminal"], 227
        )
        self.assertIsNone(review["results"]["boundary-011"]["scores"]["pred_off"]["settled_ticks"])


class Local(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dest = Path(temp.name) / "study"
        self.req = dict(hz=-1030.0, scale=0.55, target_a=-4.25, age_ns=21750, pulse_ticks=67)

    def read(self):
        task = local_task(**self.req)
        entry = json.loads((self.dest / "manifest.json").read_bytes())
        return task, read(self.dest, "user", task, entry["records"]["user"])

    def test_archive_rechecked(self):
        launch(self.dest, self.req)
        doc = check(self.dest)
        self.assertEqual(doc["traces"], 4)
        self.assertEqual(doc["acceptance"], None)
        self.assertEqual(doc["results"]["user"]["scores"]["pred_off"]["settled_ticks"], 18)
        with self.assertRaises(ValueError):
            launch(self.dest, self.req)
        p = self.dest / "user.npz"
        p.write_bytes(p.read_bytes() + b"extra")
        with self.assertRaisesRegex(ValueError, "wrong wave"):
            check(self.dest)

    def test_untrusted(self):
        launch(self.dest, self.req)
        dest = path_for(self.dest)
        obj = json.loads(dest.read_bytes())
        body = json.loads(obj["data"])
        body["waves"]["pred_off"]["raw_q"][22] += 0.1
        obj["data"] = json.dumps(body, sort_keys=True, separators=(",", ":"))
        obj["sha256"] = b.sha(obj["data"].encode())
        dest.write_text(json.dumps(obj))
        with self.assertRaisesRegex(ValueError, "replay differs"):
            check(self.dest)

    def test_wrong_sensor(self):
        launch(self.dest, self.req)
        t, group = self.read()
        tune = calibration(b.sources(), t.hz)[0][1]
        group["pred_on"] = group["raw_on"]
        with self.assertRaisesRegex(ValueError, "feedback"):
            assess(t, group, tune)

    def test_mismatch_in_branch(self):
        self.req = dict(hz=-125.0, scale=0.4, target_a=-8.0, age_ns=4216, pulse_ticks=80)
        launch(self.dest, self.req)
        t, group = self.read()
        from design import task_for

        task = task_for(t, "predicted")
        z = group["pred_off"]
        self.assertGreater(check_map(task, z)["steps"], 200)
        z["pending_q"][-5] += 0.1
        with self.assertRaisesRegex(ValueError, "pending"):
            check_map(task, z)
        z["pending_q"][-5] = z["pending_q"][-6]
        z["seen_d"][-5] += 0.1
        with self.assertRaisesRegex(ValueError, "conditional"):
            check_map(task, z)

    def test_signed_local_counterexample(self):
        ancestor = self.dest.with_name("previous")
        req = dict(hz=-640.0, scale=1.15, target_a=-4.8, age_ns=14400, pulse_ticks=51)
        preceding(ancestor, dict(**req, profile="raw"))
        self.assertEqual(previous(ancestor), req)
        launch(self.dest, previous(ancestor))
        scores = check(self.dest)["results"]["user"]["scores"]
        self.assertTrue(scores["pred_on"]["joint"])
        self.assertFalse(scores["pred_off"]["joint"])
        path_for(ancestor).write_text("{}")
        with self.assertRaises((ValueError, KeyError)):
            previous(ancestor)

    def test_no_double_count(self):
        self.req.update(age_ns=0, hz=0.0, pulse_ticks=100)
        launch(self.dest, self.req)
        report = check(self.dest)
        self.assertEqual(report["traces"], 2)
        self.assertIsNone(report["splits"]["local"]["effects"])
        t, data = self.read()
        self.assertIs(data["pred_on"], data["raw_on"])
        data["pred_off"] = data["raw_off"].copy()
        with self.assertRaisesRegex(ValueError, "duplicated"):
            assess(t, data, calibration(b.sources(), t.hz)[0][1])

    def test_out_of_range(self):
        for name, v in [
            ("age_ns", True),
            ("hz", float("nan")),
            ("scale", 1.4),
            ("target_a", 0),
            ("pulse_ticks", 5.5),
        ]:
            with self.assertRaises(ValueError):
                launch(self.dest, {**self.req, name: v})
        self.assertFalse(self.dest.exists())
