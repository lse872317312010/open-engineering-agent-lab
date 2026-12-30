"""Exact operator-local aggregate and additive common render tests."""

import copy
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog
from tools.workbench.paper_yepes_continuous_evidence import (
    DOI,
    RESULT_SHA,
    load_yepes_continuous_projection,
    render_local_yepes_continuous,
)

OLD_SHA = "7f0a41cc0602e37a8083c4a43ca41e14bf69a715b7b925bd94fdb7d81f04866d"


class Unit(unittest.TestCase):
    def test_direct_row_mutations_before_local_access(self):
        row = catalog(doi=DOI)["entries"][0]
        for mutated in (
            dict(row, remaining_gate="fabricated"),
            dict(row, extra="fabricated"),
            dict(row, queue_match="not_in_queue"),
        ):
            with self.assertRaisesRegex(ValueError, "canonical Yepes continuous row differs"):
                load_yepes_continuous_projection("missing", RESULT_SHA, "missing", mutated)

    def test_source_free_join_route(self):
        document = catalog(doi=DOI)
        original = copy.deepcopy(document["entries"][0])
        document["queue_sha256"] = "a" * 64
        document["entries"][0].update(
            queue_match="matched",
            queue_metadata=dict(
                doi=DOI, title="Metadata only", year=2026, evidence_level="metadata_only"
            ),
        )
        module = "tools.workbench.paper_yepes_continuous_evidence"
        with (
            patch(module + ".load_yepes_continuous_projection") as load,
            patch(module + ".render_local_yepes_continuous", return_value="<p>bound</p>"),
        ):
            html = render_catalog(
                document, yepes_continuous_evidence=("missing", RESULT_SHA, "missing")
            )
            load.assert_called_once_with("missing", RESULT_SHA, "missing", original)
            self.assertIn("<p>bound</p>", html)
            self.assertEqual(document["entries"][0]["queue_match"], "matched")
            document["entries"][0]["remaining_gate"] = "fabricated"
            load.reset_mock()
            with self.assertRaisesRegex(ValueError, "entry differs"):
                render_catalog(
                    document, yepes_continuous_evidence=("missing", RESULT_SHA, "missing")
                )
            load.assert_not_called()

    def test_missing_row(self):
        d = catalog(doi="10.3390/en19153621")
        with self.assertRaisesRegex(ValueError, "requires canonical paper"):
            render_catalog(d, yepes_continuous_evidence=("missing", RESULT_SHA, "missing"))


@unittest.skipUnless(
    all(
        os.getenv(k)
        for k in (
            "OEAL_YEPES_CONTINUOUS_SOURCE",
            "OEAL_YEPES_CONTINUOUS_PRIOR",
            "OEAL_YEPES_CONTINUOUS_RESULT",
        )
    ),
    "exact source/result needed",
)
class Actual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.source = self.root / "source"
        shutil.copytree(os.environ["OEAL_YEPES_CONTINUOUS_SOURCE"], self.source)
        self.result = self.root / "result.json"
        shutil.copyfile(os.environ["OEAL_YEPES_CONTINUOUS_RESULT"], self.result)
        self.prior = Path(os.environ["OEAL_YEPES_CONTINUOUS_PRIOR"])
        self.document = catalog(doi=DOI)
        self.row = self.document["entries"][0]

    def test_actual_append_and_default(self):
        p = load_yepes_continuous_projection(self.result, RESULT_SHA, self.source, self.row)
        self.assertEqual(p["counts"]["4.34"], dict(above=160, at_or_below=97, undecided=0))
        h = render_local_yepes_continuous(p)
        self.assertIn("4.530864697", h)
        self.assertIn("4.341", h)
        self.assertNotIn(str(self.source), h)
        self.assertNotIn("<script", h)
        baseline = render_catalog(self.document)
        previous = (self.prior, OLD_SHA, self.source)
        new = (self.result, RESULT_SHA, self.source)
        self.assertNotIn("连续全角度电流包络", baseline)
        page = render_catalog(self.document, yepes_evidence=previous, yepes_continuous_evidence=new)
        self.assertIn("Yepes 六相 H9 查表约束", page)
        self.assertIn("Yepes 连续全角度电流包络", page)
        self.assertEqual(
            page,
            render_catalog(self.document, yepes_evidence=previous, yepes_continuous_evidence=new),
        )

    def test_wrong_and_linked(self):
        with self.assertRaises(ValueError):
            load_yepes_continuous_projection(self.result, "0" * 64, self.source, self.row)
        row = copy.deepcopy(self.row)
        row["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            load_yepes_continuous_projection(self.result, RESULT_SHA, self.source, row)
        linked = self.root / "linked.json"
        linked.symlink_to(self.result)
        with self.assertRaises(ValueError):
            load_yepes_continuous_projection(linked, RESULT_SHA, self.source, self.row)
        linked_source = self.root / "linked-source"
        linked_source.symlink_to(self.source, target_is_directory=True)
        with self.assertRaises(ValueError):
            load_yepes_continuous_projection(self.result, RESULT_SHA, linked_source, self.row)
        wrong = self.source / "Readme.txt"
        wrong.write_bytes(wrong.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            load_yepes_continuous_projection(self.result, RESULT_SHA, self.source, self.row)
        self.result.write_bytes(self.result.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            load_yepes_continuous_projection(self.result, RESULT_SHA, self.source, self.row)
