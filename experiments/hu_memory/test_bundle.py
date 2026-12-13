"""A portable replay must retain old losses and refuse private data."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from compare_memory import MANIFEST, REVIEW
from frozen import HOME, PARENT_RAW, b, base, grid, pin
from policy import calibration
from question import check, inherit_finite, inherit_release, launch, path_for
from review_memory import evaluate, load_memory


class Exchange(unittest.TestCase):
    def setUp(self):
        z = TemporaryDirectory()
        self.addCleanup(z.cleanup)
        self.top = Path(z.name)
        self.case = self.top / "one"
        self.input = dict(hz=-640.0, scale=1.15, target_a=-4.8, age_ns=14400, pulse_ticks=51)

    def test_transfer_and_check(self):
        from local import run
        from trial import launch as older

        a = self.top / "a"
        c = self.top / "c"
        b.dump(path_for(a), run(a, self.input))
        query = inherit_finite(a, "raw")
        older(c, query)
        self.assertEqual(query, inherit_release(c))
        launch(self.case, query)
        self.assertEqual(check(self.case)["scope"], "local")
        dest = path_for(self.case)
        raw = json.loads(dest.read_bytes())
        body = json.loads(raw["data"])
        body["report"]["results"]["user"]["scores"]["edge"]["energy"]["total"]["copper_j"] = 0
        raw["data"] = json.dumps(body, sort_keys=True, separators=(",", ":"))
        raw["sha256"] = b.sha(raw["data"].encode())
        dest.write_text(json.dumps(raw))
        with self.assertRaises(ValueError):
            check(self.case)
        old = path_for(c)
        old.write_text("{}")
        with self.assertRaises((KeyError, ValueError)):
            inherit_release(c)

    def test_recorded_exceptions(self):
        manifest = json.loads(pin(HOME / "evidence/manifest.json", MANIFEST))
        report = json.loads(pin(HOME / "evidence/review.json", REVIEW))
        self.assertEqual(report["manifest"], MANIFEST)
        self.assertEqual(len(manifest["records"]), 268)
        self.assertEqual(
            sum(r["parent"] is not None for r in manifest["records"].values()), len(PARENT_RAW)
        )
        self.assertFalse(any(report["acceptance"].values()))
        affected = report["splits"]["affected"]
        self.assertEqual(affected["policies"]["off"], dict(delivery=14, recovered=11, joint=11))
        regress = [
            k
            for k, r in report["results"].items()
            if r["scores"]["edge"]["joint"] and not r["scores"]["off"]["joint"]
        ]
        self.assertEqual(regress, ["reserve-007", "reserve-022"])

    def test_portable_rebuild_without_parent_raw(self):
        from run_memory import produce

        task = grid()["holdout-007"]
        # This is an auxiliary local re-run, not substituted into the registered set.
        local = base.short_task(
            task.hz, task.scale, task.target_a, task.pulse_ticks, task.age_ns, "now"
        )
        produce(self.case, {"user": local})
        data = json.loads((self.case / "manifest.json").read_bytes())["records"]["user"]
        z = load_memory(self.case, "user", local, data, None, None)
        src = b.sources()
        measure, _ = evaluate("holdout-007", task, z, calibration(src, task.hz)[0][1])
        self.assertTrue(measure["scores"]["off"]["joint"])
        self.assertFalse(measure["scores"]["edge"]["joint"])
