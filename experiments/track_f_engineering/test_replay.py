"""Source identity, case, clock and ledger negatives for the engineering-only entry."""

import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from experiments.track_f.audit import sha
from experiments.track_f_engineering import replay
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json

YAN = "10.3390/electronics13040699"


class Integration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/"evidence"

    def test_missing_research_dependency(self):
        with patch.object(replay, "find_spec", return_value=None):
            with self.assertRaisesRegex(ValueError, "SciPy"):
                replay.replay(self.root, YAN)
        self.assertFalse(self.root.exists())

    @unittest.skipUnless(find_spec("scipy"), "optional research dependency")
    def test_native_evidence_and_view(self):
        index = replay.replay(self.root)
        papers = index["by_doi"]
        self.assertEqual(len(papers), 4)
        self.assertEqual(len(list(self.root.rglob("*.csv"))), 3)
        self.assertEqual(len({p["native_trace_sha256"] for p in papers.values()}), 3)
        self.assertEqual(len({p["ledger"] for p in papers.values()}), 4)
        for doi, row in papers.items():
            ledger = read_json(self.root/row["ledger"])
            view = read_json(self.root/row["view"])
            raw = ledger["streams"][row["study"]]
            digest = record_ledger_object(self.root/"ledger", ledger, verify_existing=True)
            self.assertEqual(digest, view["ledger_object_sha256"])
            self.assertEqual(document_hash(ledger["streams"]), row["raw_sha256"])
            self.assertEqual(sha(self.root/view["native_csv"]), raw["sha256"])
            self.assertEqual(ledger["doi"], doi)
            self.assertEqual(row["scientific_acceptance"], "not_evaluated")
            self.assertEqual(row["closed_loop_admission"], "blocked")
            self.assertFalse(any(row[k] for k in ("hardware_verified", "paper_reproduced",
                                                  "trained_weights_used", "author_data_used")))
            nodes = {n["id"]: n for n in view["nodes"]}
            signals = {s["id"]: s for s in view["signals"]}
            self.assertEqual(len(nodes), len(view["nodes"]))
            self.assertEqual(len(signals), len(view["signals"]))
            units = dict(zip(raw["columns"], raw["units"], strict=True))
            for key, s in signals.items():
                self.assertIn(key, nodes[s["node_id"]]["signals"])
                self.assertEqual((s["unit"], s["column"], s["status"]),
                                 (units[key], key, "recorded"))
            for e in view["edges"]:
                self.assertIn(e["target"], nodes)
                s = signals[e["signal"]]
                self.assertEqual((e["source"], e["unit"]), (s["node_id"], s["unit"]))
            ids = sorted(i for c in view["cases"] for i in c["rows"])
            self.assertEqual(ids, list(range(row["sample_count"])))
            if row["study"] == "heat":
                self.assertNotIn(("tnn" if row["key"] == "sheng" else "oltem")+
                                 "_blind_junction_c", signals)
                self.assertEqual(signals["start_case_c"]["epoch"], "k")
                self.assertEqual(signals["next_case_c"]["epoch"], "k+1")
            if row["study"] == "drive":
                self.assertEqual(len(view["cases"]), 12)
                self.assertEqual(signals["mpc_applied_pu"]["epoch"], "[k,k+1)")
                self.assertEqual(signals["mpc_shaft_pu"]["epoch"], "k+1")

    @unittest.skipUnless(find_spec("scipy"), "optional research dependency")
    def test_rewritten_digest_and_fake_head(self):
        index = replay.replay(self.root, YAN)
        self.assertEqual(list(index["by_doi"]), [YAN])
        self.assertEqual(replay.replay(self.root, YAN, verify=True), index)
        with self.assertRaises(FileExistsError):
            replay.replay(self.root, YAN)
        path = self.root/"yan/view.json"
        view = read_json(path)
        view["signals"][0]["epoch"] = "k+1"
        path.write_text(json.dumps(view))
        manifest = self.root/"manifest.json"
        manifest.write_text(json.dumps(replay.base._files(self.root)))
        with self.assertRaisesRegex(ValueError, "source-bound"):
            replay.replay(self.root, YAN, verify=True)
        path = self.root/"provenance.json"
        config = read_json(path)
        config["checkout"]["actual_head"] = "0"*40
        path.write_text(json.dumps(config))
        manifest.write_text(json.dumps(replay.base._files(self.root)))
        with self.assertRaisesRegex(ValueError, "producer"):
            replay.replay(self.root, YAN, verify=True)
        (self.root/"extra").symlink_to(path)
        with self.assertRaisesRegex(ValueError, "link"):
            replay.replay(self.root, YAN, verify=True)
