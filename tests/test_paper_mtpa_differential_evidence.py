"""Exact private fixed24 differential panel, including copied-source negative guards."""
import copy
import hashlib
import os
import re
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_mtpa_differential_evidence as m
from tools.workbench.paper_experiments import render_catalog

RESULT = os.getenv("OEAL_MTPA_DIFFERENTIAL_RESULT")
PDF = os.getenv("OEAL_MTPA_DIFFERENTIAL_PDF")


def rows():
    return (next(r for r in load_manifest()["entries"] if r["doi"] == m.DOI),
            catalog(doi=m.DOI)["entries"][0])


class DifferentialPanel(unittest.TestCase):
    def test_negative(self):
        for i in range(2):
            a = list(rows())
            a[i] = dict(a[i], forged=True)
            with self.assertRaisesRegex(ValueError, "canonical"):
                m.load_mtpa_differential_projection("missing", m.RESULT_SHA, "missing", *a)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            m.load_mtpa_differential_projection("missing", "0"*64, "missing", *rows())
        with self.assertRaises(ValueError):
            render_catalog(catalog(), mtpa_differential_evidence=("missing",))

    @unittest.skipUnless(RESULT and PDF, "exact private aggregate and PDF required")
    def test_actual(self):
        doc = catalog()
        original = copy.deepcopy(doc)
        baseline = render_catalog(doc, include_historical=True, frontier_evidence_index=True)
        option = dict(mtpa_differential_evidence=(RESULT, m.RESULT_SHA, PDF))
        fragment = m.render_local_mtpa_differential(
            m.load_mtpa_differential_projection(RESULT, m.RESULT_SHA, PDF, *rows()))
        after = render_catalog(doc, include_historical=True, frontier_evidence_index=True, **option)
        self.assertEqual(doc, original)
        self.assertEqual(after.count(fragment), 1)
        article = r"<article\b[^>]*>.*?</article>"
        self.assertEqual(re.findall(article, after.replace(fragment, ""), re.S),
                         re.findall(article, baseline, re.S))
        self.assertEqual(after.count('data-frontier-scoped="1"'), 0)
        self.assertEqual(after.count('data-frontier-unknown="1"'), 546)
        self.assertEqual(after.count('data-historical-gate="'), 240)
        for token in ("割线磁链关系", "非测得能量损失/产生", "35.608000/17.525000",
                      "+0.009326250", "+0.008438625", "14原生冻结PMSM",
                      "14被拒非互易字面数值对照", "四门槛不变"):
            self.assertIn(token, fragment)
        for token in (str(RESULT), str(PDF), "<img", "<script", "<svg"):
            self.assertNotIn(token, fragment)
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a"*64
        for row in joined["entries"]:
            row["queue_match"] = "not_in_queue"
        match = next(r for r in joined["entries"] if r["doi"] == m.DOI)
        match.update(queue_match="matched",queue_metadata=dict(
            doi=m.DOI,title="Metadata only",year=2024,evidence_level="metadata_only"))
        self.assertIn(fragment, render_catalog(joined, **option))
        match["remaining_gate"] = "forged"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, **option)
        with tempfile.TemporaryDirectory() as td:
            for i, source in enumerate((RESULT, PDF)):
                p = Path(td).resolve()/f"altered-{i}"
                original_hash = hashlib.sha256(Path(source).read_bytes()).hexdigest()
                b = bytearray(Path(source).read_bytes())
                b[len(b)//2] ^= 1
                p.write_bytes(b)
                link = p.with_name(f"alias-{i}")
                link.symlink_to(Path(source).absolute())
                for value in (p, link):
                    args = [RESULT, m.RESULT_SHA, PDF]
                    args[(0, 2)[i]] = value
                    with self.assertRaises(ValueError):
                        m.load_mtpa_differential_projection(*args, *rows())
                self.assertEqual(hashlib.sha256(Path(source).read_bytes()).hexdigest(),
                                 original_hash)
