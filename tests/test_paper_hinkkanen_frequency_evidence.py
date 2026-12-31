"""Private aggregate loading and append-only typed route without numerical imports."""

import copy
import os
import re
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_hinkkanen_frequency_evidence as m
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (next(r for r in load_manifest()["entries"] if r["doi"] == m.DOI),
            catalog(doi=m.DOI)["entries"][0])


class HinkkanenFrequencyPanel(unittest.TestCase):
    def test_negative(self):
        for i in range(2):
            a = list(rows())
            a[i] = dict(a[i], forged=True)
            with self.assertRaisesRegex(ValueError, "canonical"):
                m.load_hinkkanen_frequency_projection("missing", m.RESULT_SHA, *a)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            m.load_hinkkanen_frequency_projection("missing", "0"*64, *rows())
        with self.assertRaises(ValueError):
            render_catalog(catalog(), hinkkanen_frequency_evidence=("missing",))

    @unittest.skipUnless(os.getenv("OEAL_HINKKANEN_FREQ_JSON"), "private aggregate absent")
    def test_actual(self):
        path = Path(os.environ["OEAL_HINKKANEN_FREQ_JSON"]).absolute()
        doc = catalog()
        original = copy.deepcopy(doc)
        baseline = render_catalog(doc, include_historical=True)
        option = dict(hinkkanen_frequency_evidence=(path, m.RESULT_SHA))
        fragment = m.render_local_hinkkanen_frequency(
            m.load_hinkkanen_frequency_projection(path, m.RESULT_SHA, *rows()))
        after = render_catalog(doc, include_historical=True, **option)
        indexed = render_catalog(doc, include_historical=True, frontier_evidence_index=True,
                                 **option)
        self.assertEqual(doc, original)
        self.assertEqual(after.count(fragment), 1)
        article = r"<article\b[^>]*>.*?</article>"
        self.assertEqual(re.findall(article, after.replace(fragment, ""), re.S),
                         re.findall(article, baseline, re.S))
        index = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
        self.assertEqual(re.sub(index, "", indexed, flags=re.S), after)
        self.assertEqual(indexed.count('data-frontier-index-doi="'), 91)
        self.assertEqual(indexed.count('data-historical-gate="'), 240)
        self.assertEqual(indexed.count('data-frontier-scoped="1"'), 4)
        self.assertEqual(indexed.count('data-frontier-unknown="1"'), 542)
        row = re.search(rf'<tr data-frontier-index-doi="{re.escape(m.DOI)}">(.*?)</tr>', indexed)
        self.assertIsNotNone(row)
        cells = dict(re.findall(r'<td data-frontier-dimension="([^"]+)">(.*?)</td>',
                                row.group(1)))
        for d in ("source", "algorithm", "native", "diagnostic"):
            self.assertIn('data-frontier-scoped="1"', cells[d])
        for d in ("publication", "hardware"):
            self.assertIn('data-frontier-unknown="1"', cells[d])
        for token in ("未获取新 PDF", "解析周期稳态初始化", "240次",
                      "输出d／输入q", "附录失败继续保留", "一般稳定性", "四门槛不变"):
            self.assertIn(token, fragment)
        self.assertNotIn(str(path), fragment)
        self.assertNotIn("<script", fragment)
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a"*64
        for r in joined["entries"]:
            r["queue_match"] = "not_in_queue"
        match = next(r for r in joined["entries"] if r["doi"] == m.DOI)
        match.update(queue_match="matched", queue_metadata=dict(
            doi=m.DOI, title="Metadata only", year=2026, evidence_level="metadata_only"))
        self.assertIn(fragment, render_catalog(joined, **option))
        match["remaining_gate"] = "forged"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, **option)
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td).resolve()/"altered.json"
            bad.write_bytes(path.read_bytes()+b" ")
            link = bad.with_name("alias.json")
            link.symlink_to(path)
            for value in (bad, link):
                with self.assertRaises(ValueError):
                    m.load_hinkkanen_frequency_projection(value, m.RESULT_SHA, *rows())
