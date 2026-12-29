"""Small supplement contracts. No invocation of the four-paper native replay."""

import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from experiments.track_f.audit import numeric_csv, sha
from experiments.track_f_supplement import recheck, replay
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json


class StaticContract(unittest.TestCase):
    def test_only_fixed_dois(self):
        entries, archive = replay.catalogue()
        self.assertEqual({i["doi"] for i in entries.values()}, set(archive["by_doi"]))
        self.assertEqual(len(archive["csv"]), 5)
        self.assertEqual(sum(c["rows"] for c in archive["csv"].values()), 820)
        with self.assertRaisesRegex(ValueError, "outside"):
            replay.catalogue("10.1109/tia.2015.2495288")
        with patch.object(replay, "ARCHIVE_HASH", "0"*64):
            with self.assertRaisesRegex(ValueError, "reference"):
                replay.catalogue()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/"probes"

    def test_static_only_and_relabel(self):
        doi = "10.3390/electronics13040699"
        index = replay.replay(self.root, doi)
        self.assertEqual(list(index["by_doi"]), [doi])
        self.assertEqual(len(list(self.root.rglob("*.csv"))), 1)
        self.assertIsNone(read_json(self.root/"provenance.json")["scipy"])
        self.assertEqual(replay.replay(self.root, doi, verify=True), index)
        with self.assertRaises(FileExistsError):
            replay.replay(self.root, doi)
        with self.assertRaisesRegex(ValueError, "wrong Library"):
            replay.compare(self.root, self.root/"index.json")
        # Rewriting both result and file inventory cannot authorize acceptance.
        file = self.root/"yan/result.json"
        changed = read_json(file) | {"scientific_acceptance": "accepted"}
        file.write_text(json.dumps(changed))
        manifest = self.root/"manifest.json"
        manifest.write_text(json.dumps(replay._files(self.root)))
        with self.assertRaisesRegex(ValueError, "source-bound"):
            replay.replay(self.root, doi, verify=True)

    def test_reciprocity_and_source_guards(self):
        doi = "10.3390/electronics13040699"
        replay.replay(self.root, doi)
        folder = self.root/"data/yan"
        cols, data = numeric_csv(folder/"trace.csv")
        data[1, cols.index("jqd_h")] += 1e-6
        with self.assertRaisesRegex(ValueError, "reciprocity"):
            recheck.magnetic({"trace.csv": (cols, data)}, read_json(folder/"report.json"))
        (folder/"extra").symlink_to(folder/"trace.csv")
        with self.assertRaisesRegex(ValueError, "link"):
            replay.replay(self.root, doi, verify=True)

    def test_producer_not_from_an_editable_summary(self):
        doi = "10.3390/electronics13040699"
        replay.replay(self.root, doi)
        path = self.root/"provenance.json"
        data = read_json(path)
        data["checkout"]["actual_head"] = "0"*40
        path.write_text(json.dumps(data))
        (self.root/"manifest.json").write_text(json.dumps(replay._files(self.root)))
        with self.assertRaisesRegex(ValueError, "producer"):
            replay.replay(self.root, doi, verify=True)


@unittest.skipUnless(find_spec("scipy"), "optional research dependency")
class DynamicContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)/"probes"
        cls.rows = replay.replay(cls.root)["by_doi"]

    def test_four_ledgers_five_csv_and_views(self):
        self.assertEqual(len(self.rows), 4)
        self.assertEqual(len(list((self.root/"ledger").glob("*.json"))), 4)
        self.assertEqual(len(list(self.root.rglob("*.csv"))), 5)
        self.assertEqual(len({r["native_csv"] for r in self.rows.values()}), 3)
        for doi, out in self.rows.items():
            record = read_json(self.root/out["ledger"])
            digest = record_ledger_object(self.root/"ledger", record, verify_existing=True)
            self.assertEqual(record["doi"], doi)
            self.assertEqual(digest, out["ledger_object_sha256"])
            self.assertEqual(document_hash(record["streams"]), out["raw_sha256"])
            self.assertEqual(out["scientific_acceptance"], "not_evaluated")
            self.assertEqual(out["closed_loop_admission"], "blocked")
            self.assertFalse(out["author_data_used"] or out["trained_weights_used"])
            graph = read_json(self.root/out["view"])
            self.assertEqual(graph["ledger_object_sha256"], digest)
            for signal in graph["signals"]:
                raw = record["streams"][signal["stream"]]
                self.assertNotIn("samples", raw)
                self.assertEqual(raw["sha256"], sha(self.root/signal["origin"]))
                i = raw["columns"].index(signal["column"])
                self.assertEqual(signal["unit"], raw["units"][i])
                if out["key"] == "sheng":
                    self.assertFalse(signal["column"].startswith("tnn_"))
                if out["key"] == "thermal":
                    self.assertFalse(signal["column"].startswith("oltem_"))

    def tables(self, study):
        folder = self.root/"data"/study
        return ({f.name: numeric_csv(f) for f in folder.glob("*.csv")},
                read_json(folder/"report.json"))

    def test_holdout_and_calibration(self):
        for name, col in (("calibration.csv", "power_sink_w"),
                          ("holdout.csv", "next_time_s"),
                          ("holdout.csv", "tnn_shifted_winding_c"),
                          ("holdout.csv", "oltem_target_free_board_c")):
            with self.subTest(column=col):
                tables, report = self.tables("thermal")
                cols, values = tables[name]
                values[0, cols.index(col)] += 1
                with self.assertRaises((AssertionError, ValueError)):
                    recheck.thermal(tables, report)

    def test_delayed_control_and_all_rejected_pairs(self):
        for name, col in (("steps.csv", "observer_pu"), ("infeasible.csv", "pred3_shaft_pu")):
            with self.subTest(column=col):
                tables, report = self.tables("wrobel")
                cols, values = tables[name]
                values[0, cols.index(col)] += 1
                with self.assertRaises(ValueError):
                    recheck.observer(tables, report)
