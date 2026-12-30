"""HTML projection regression: canonical catalog gates and offline boundaries."""

import copy
import json
import tempfile
import unittest
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

from oeal.paper_experiments import catalog
from oeal.paper_queue import build_queue, load_batches
from tools.workbench.paper_experiments import main, render_catalog

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = [
    ROOT / "examples" / "paper" / (name + "-discovery.json")
    for name in ("hu", "motor-control", "drive-control", "drive-observers", "frontier-dec30")
] + [
    ROOT / "research" / "paper-intake" / (name + "-discovery.json")
    for name in ("frontier-dec30-wave2", "frontier-dec30-wave3")
]


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.articles = []
        self.ids = set()
        self.hrefs = []
        self.tags = []
        self.text = []
        self.bad_attrs = []
        self.duplicate_ids = []
        self.current_article = None
        self.article_text = {}
        self.supplements = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append(tag)
        if tag == "article":
            self.articles.append(attrs)
            self.current_article = attrs["id"]
            self.article_text[self.current_article] = []
        if attrs.get("data-supplement") == "catalog-pointer":
            self.supplements += 1
        for name, value in attrs.items():
            if name == "id":
                if value in self.ids:
                    self.duplicate_ids.append(value)
                self.ids.add(value)
            if name in ("href", "src"):
                self.hrefs.append(value)
            if name.startswith("on") or name in ("src", "action", "srcdoc"):
                self.bad_attrs.append((tag, name, value))

    def handle_data(self, data):
        self.text.append(data)
        if self.current_article is not None:
            self.article_text[self.current_article].append(data)

    def handle_endtag(self, tag):
        if tag == "article":
            self.current_article = None


def parsed(html):
    parser = PageParser()
    parser.feed(html)
    parser.close()
    return parser


class PaperCatalogHTMLTests(unittest.TestCase):
    def test_actual_catalog_exact_rows_and_offline_navigation(self):
        queue = build_queue(load_batches(FIXTURES))
        document = catalog(queue=queue)
        page = render_catalog(document)
        self.assertEqual(page, render_catalog(document))
        parser = parsed(page)
        self.assertEqual(len(parser.articles), 29)
        self.assertEqual(
            Counter(row["data-cohort"] for row in parser.articles),
            {"frontier_dec30": 24, "classic36": 3, "fixed24": 2},
        )
        self.assertEqual(
            {row["data-doi"] for row in parser.articles},
            {row["doi"] for row in document["entries"]},
        )
        self.assertFalse(parser.duplicate_ids)
        self.assertFalse(parser.bad_attrs)
        self.assertTrue(all(h.startswith("#") and h[1:] in parser.ids for h in parser.hrefs))
        self.assertFalse(set(parser.tags) & {"script", "iframe", "object", "embed", "form"})
        self.assertIn("not_evaluated_by_catalog", page)
        self.assertEqual(page.count("not_evaluated_by_catalog"), 4 * 29)
        self.assertEqual(page.count("not_loaded_or_verified"), 29)
        self.assertIn("--confirm-authorized-private-use", page)
        self.assertIn("--noncommercial-research", page)
        self.assertIn("view.json", page)
        self.assertIn("evidence.json", page)
        self.assertNotIn("libfile_", page)

    def test_external_queue_title_is_escaped_not_executed(self):
        attack = '</article><script>alert("x")</script><img src=x onerror="alert(1)"> &'
        doi = "10.3390/en19215286"
        q = build_queue(
            [
                {
                    "source": "publisher",
                    "query": "source-title safety regression",
                    "status": "ok",
                    "url": "https://example.org/public-metadata",
                    "records": [{"doi": doi, "title": attack, "year": 2026}],
                }
            ]
        )
        document = catalog(queue=q, doi=doi)
        self.assertEqual(document["entries"][0]["queue_metadata"]["title"], attack)
        page = render_catalog(document)
        parser = parsed(page)
        self.assertEqual(len(parser.articles), 1)
        self.assertEqual(parser.articles[0]["data-doi"], doi)
        self.assertIn(attack, "".join(parser.text))
        self.assertNotIn("<script>", page)
        self.assertNotIn("<img ", page)
        self.assertFalse(parser.bad_attrs)
        self.assertIn("&lt;script&gt;", page)

    def test_gates_scope_and_entrypoint_mutation_rejected(self):
        for key, value in (
            ("gates", {"algorithm": "pass"}),
            ("receipt_state", "verified"),
            ("scientific_acceptance", "accepted"),
            ("availability", "run_success"),
            ("source_url", "javascript:alert(1)"),
            ("expected_artifacts", ["/private/source.csv"]),
            ("scope", "invented closed loop"),
        ):
            with self.subTest(key=key):
                d = copy.deepcopy(catalog())
                d["entries"][0][key] = value
                with self.assertRaises(ValueError):
                    render_catalog(d)

    def test_queue_binding_mismatch_rejected(self):
        queue = build_queue(load_batches(FIXTURES))
        doc = catalog(queue=queue)
        match = next(row for row in doc["entries"] if row["queue_metadata"] is not None)
        for key, value in (("doi", "10.0000/not-the-paper"), ("evidence_level", "hardware")):
            d = copy.deepcopy(doc)
            next(row for row in d["entries"] if row["doi"] == match["doi"])["queue_metadata"][
                key
            ] = value
            with self.assertRaises(ValueError):
                render_catalog(d)
        d = copy.deepcopy(doc)
        d["queue_sha256"] = None
        with self.assertRaises(ValueError):
            render_catalog(d)

    def test_duplicate_partial_and_wrong_manifest_rejected(self):
        for variant in ("duplicate", "partial", "manifest", "unknown"):
            with self.subTest(variant=variant):
                d = copy.deepcopy(catalog())
                if variant == "duplicate":
                    d["entries"][1] = d["entries"][0]
                elif variant == "partial":
                    d["entries"] = d["entries"][:3]
                elif variant == "manifest":
                    d["manifest_sha256"] = "0" * 64
                else:
                    d["entries"][0]["private_data"] = "not a public field"
                with self.assertRaises(ValueError):
                    render_catalog(d)

    def test_portfolio_actual_historical_gates_and_no_duplicate_supplements(self):
        from benchmarks.paper_inventory import classic_inventory, inventory

        queue = build_queue(load_batches(FIXTURES))
        document = catalog(queue=queue)
        page = render_catalog(document, include_historical=True)
        self.assertEqual(page, render_catalog(document, include_historical=True))
        parser = parsed(page)
        self.assertEqual(len(parser.articles), 84)
        self.assertEqual(parser.supplements, 5)
        self.assertEqual(
            Counter(row["data-cohort"] for row in parser.articles),
            {"frontier_dec30": 24, "classic36": 36, "fixed24": 24},
        )
        self.assertFalse(parser.duplicate_ids)
        self.assertFalse(parser.bad_attrs)
        self.assertTrue(all(h.startswith("#") and h[1:] in parser.ids for h in parser.hrefs))
        self.assertEqual(page.count("data-historical-gate="), 60 * 4)
        self.assertEqual(page.count("not_evaluated_by_catalog"), 29 * 4)
        self.assertEqual(page.count("not_loaded_or_verified"), 29)
        self.assertIn("<strong>67</strong><br>检索 DOI（仅元数据，独立计数）", page)
        self.assertIn("<strong>84</strong><br>本页论文总数（不重复计补充）", page)
        by_key = {
            (r["data-cohort"], r["data-paper-id"]): " ".join(parser.article_text[r["id"]])
            for r in parser.articles
            if "data-paper-id" in r
        }
        fixed, _ = inventory()
        fixed = [r for r in fixed if r["in_fixed_24"]]
        classic, _ = classic_inventory()
        self.assertEqual(len(by_key), 60)
        for row in fixed:
            card = by_key["fixed24", row["doi"]]
            for field in ("algorithm", "integration", "publication", "hardware"):
                self.assertIn(row[field], card)
            if row["latest_scoped_receipt_sha256"]:
                self.assertNotIn(row["latest_scoped_receipt_sha256"], page)
        for row in classic:
            card = by_key["classic36", row["id"]]
            for field in (
                "algorithm_gate",
                "native_gate",
                "publication_gate",
                "hardware_gate",
                "source_status",
                "source_edition",
            ):
                self.assertIn(row[field], card)
            if row["source_artifact_sha256"]:
                self.assertNotIn(row["source_artifact_sha256"], page)
            if row["scoped_evidence_fingerprint"]:
                self.assertNotIn(row["scoped_evidence_fingerprint"], page)
        self.assertIn("exact_source_pending", by_key["classic36", "1.3"])
        self.assertIn("indexed_exact_text_transcription", by_key["classic36", "1.3"])
        self.assertIn("exact_source_pending", by_key["classic36", "8.6"])
        self.assertIn("indexed_exact_text_verified", by_key["classic36", "8.6"])

    def test_portfolio_requires_full_catalog_and_keeps_unverified_queue_count_unknown(self):
        page = render_catalog(catalog(), include_historical=True)
        self.assertIn("<strong>未核对</strong><br>检索 DOI（仅元数据，独立计数）", page)
        with self.assertRaises(ValueError):
            render_catalog(catalog(doi="10.3390/en19215286"), include_historical=True)
        forged = catalog(queue=build_queue(load_batches(FIXTURES)))
        next(r for r in forged["entries"] if r["queue_metadata"])["queue_metadata"]["title"] = (
            "changed but claims pinned local queue digest"
        )
        with self.assertRaises(ValueError):
            render_catalog(forged, include_historical=True)

    def test_portfolio_cli_parses_flag_and_exclusive_output(self):
        queue = build_queue(load_batches(FIXTURES))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "catalog.json"
            output = root / "portfolio.html"
            source.write_text(json.dumps(catalog(queue=queue)), encoding="utf-8")
            args = ["--catalog", str(source), "--output", str(output), "--include-historical"]
            self.assertEqual(main(args), 0)
            self.assertEqual(len(parsed(output.read_text(encoding="utf-8")).articles), 84)
            with self.assertRaises(FileExistsError):
                main(args)


if __name__ == "__main__":
    unittest.main()
