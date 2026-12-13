import json
import tempfile
import unittest
from pathlib import Path

from basis import HERE, b, require, short_task
from certify import numerical, proof
from compare_release import MANIFEST, REPORT
from evidence import audit, full_compare
from local import run
from trial import check, inherit, launch, path_for


class Kit(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.q = dict(hz=-710, scale=0.72, target_a=5, age_ns=16555, pulse_ticks=42)
        self.folder = self.root / "trial"

    def test_transfer(self):
        old = self.root / "previous"
        b.dump(path_for(old), run(old, self.q))
        query = inherit(old, "predicted")
        self.assertEqual(query, dict(self.q, profile="predicted"))
        self.assertEqual(inherit(old, "now")["age_ns"], 0)
        report = launch(self.folder, query)
        full_compare(check(self.folder), report)
        self.assertTrue(report["results"]["user"]["edge"]["joint"])
        self.assertEqual(report["results"]["user"]["edge"]["trigger"], 2)
        with self.assertRaisesRegex(ValueError, "new output"):
            launch(self.folder, query)
        with self.assertRaisesRegex(ValueError, "scope"):
            audit(self.folder)
        dest = path_for(self.folder)
        item = json.loads(dest.read_bytes())
        data = json.loads(item["data"])
        data["waves"]["edge"]["horizon"][77] = 40
        item["data"] = json.dumps(data)
        dest.write_text(json.dumps(item))
        with self.assertRaisesRegex(ValueError, "checksum"):
            check(self.folder)
        item["sha256"] = b.sha(item["data"].encode())
        dest.write_text(json.dumps(item))
        with self.assertRaisesRegex(ValueError, "export differs"):
            check(self.folder)

    def test_archive_relabel(self):
        req = dict(self.q, profile="raw")
        launch(self.folder, req)
        meta = self.folder / "manifest.json"
        data = json.loads(meta.read_bytes())
        data["records"]["user"]["task"]["scale"] = 1
        meta.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "task coordinates"):
            audit(self.folder, {"user": short_task(**req)})

    def test_prerecorded_ledger(self):
        meta = json.loads(b.checked(HERE / "evidence/manifest.json", MANIFEST))
        results = json.loads(b.checked(HERE / "evidence/review.json", REPORT))
        self.assertEqual(results["manifest"], MANIFEST)
        self.assertEqual(len(meta["records"]), 244)
        self.assertEqual(results["ticks"], 305744)
        self.assertEqual(results["splits"]["parent_large"]["policies"]["edge"]["joint"], 23)
        self.assertEqual(results["splits"]["fresh"]["policies"]["edge"]["joint"], 22)
        for k in ["fresh-007", "fresh-010"]:
            self.assertFalse(results["results"][k]["edge"]["recovered"])

    def test_closed_form_and_bracket(self):
        self.assertEqual(len(proof()), 13)
        record = numerical()
        full_compare(record, json.loads((HERE / "coefficients.json").read_bytes()))
        a, c = record["boundary"]
        require(c["k"] - a["k"] == 1, "wide bracket")
        self.assertLess(a["factor"][1], -(10**12))
        self.assertGreater(c["factor"][0], -(10**12))
        self.assertEqual([v["inside"] for v in record["rows"]], [False] + [True] * 6)
