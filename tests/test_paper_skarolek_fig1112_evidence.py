"""Reviewed aggregate source-lock and opt-in workbench compatibility."""
import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_skarolek_fig1112_evidence as p
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (catalog(doi=p.DOI)["entries"][0],
            next(r for r in load_manifest()["entries"] if r["doi"] == p.DOI))


ACTUAL = os.getenv("OEAL_SKAROLEK_RESULT") and os.getenv("OEAL_SKAROLEK_PDF")


class SkarolekFig1112PanelTests(unittest.TestCase):
    def test_canonical_default_and_rejections(self):
        row, raw = rows()
        c = catalog(doi=p.DOI)
        self.assertNotIn("skarolek-fig1112-input", render_catalog(c))
        for bad_row, bad_raw in ((dict(row, queue_match="not_in_queue"), raw),
                                 (dict(row, remaining_gate="fabricated"), raw),
                                 (row, dict(raw, remaining_gate="fabricated"))):
            with self.assertRaisesRegex(ValueError, "canonical Skarolek"):
                p.load_skarolek_fig1112_projection("missing", p.RESULT_SHA, "missing",
                                                  bad_row, bad_raw)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            p.load_skarolek_fig1112_projection("missing", "0"*64, "missing", row, raw)
        with self.assertRaisesRegex(ValueError, "requires result"):
            render_catalog(c, skarolek_fig1112_evidence=("missing", p.RESULT_SHA))
        with self.assertRaisesRegex(ValueError, "canonical frontier"):
            render_catalog(catalog(doi="10.1109/tte.2025.3619989"),
                           skarolek_fig1112_evidence=("missing", p.RESULT_SHA, "missing"))

    @unittest.skipUnless(ACTUAL, "reviewed local exact aggregate/PDF absent")
    def test_actual_source_hash_only_and_join(self):
        result = Path(os.environ["OEAL_SKAROLEK_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_SKAROLEK_PDF"]).absolute()
        args = (result, p.RESULT_SHA, pdf)
        r = p.load_skarolek_fig1112_projection(*args, *rows())
        s = p.render_local_skarolek_fig1112(r)
        for phrase in ("315", "284/300", "284/284", "224/284", "[1,1]",
                       "[0.91445, 0.91620]", "4/8px", "3/6px", "6个电压圆拒绝",
                       "-9730.48", "-9648.70", "100 kHz", "25 kHz", "10 Hz",
                       "不推断作者错误", "无真实逆变器损耗最优值", p.RESULT_SHA):
            self.assertIn(phrase, s)
        for phrase in (str(result), str(pdf), "<img", "<svg", "<script", "file://", "data:image"):
            self.assertNotIn(phrase, s)

        c = catalog(doi=p.DOI)
        # Rendering must not decode or numerically run the benchmark.
        with patch("benchmarks.skarolek_fig1112_input.run", side_effect=AssertionError("run")), \
             patch("benchmarks.skarolek_fig1112_input.source",
                   side_effect=AssertionError("decode")):
            page = render_catalog(c, skarolek_fig1112_evidence=args)
            self.assertIn(s, page)
            self.assertEqual(page.count('data-local-evidence="skarolek-fig1112-input"'), 1)
        joined = copy.deepcopy(c)
        joined["queue_sha256"] = "a"*64
        joined["entries"][0].update(
            queue_match="matched", queue_metadata=dict(
                doi=p.DOI, title="Metadata only", year=2022, evidence_level="metadata_only"))
        self.assertIn(s, render_catalog(joined, skarolek_fig1112_evidence=args))
        joined["entries"][0]["remaining_gate"] = "fabricated"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, skarolek_fig1112_evidence=args)
        changed = copy.deepcopy(r)
        changed["source_display"][-1]["guard_4_3"][
            "normalized_min_candidates_including_unresolved"].append(0)
        with self.assertRaisesRegex(ValueError, "FW display"):
            p.validate(changed)

    @unittest.skipUnless(ACTUAL, "reviewed local exact aggregate/PDF absent")
    def test_actual_tamper_and_links(self):
        result = Path(os.environ["OEAL_SKAROLEK_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_SKAROLEK_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            td = Path(d).resolve()
            wrong = td/"wrong.json"
            wrong.write_bytes(result.read_bytes()+b" ")
            linked = td/"link.json"
            linked.symlink_to(result)
            for bad in (wrong, linked, td/"missing"):
                with self.assertRaises(ValueError):
                    p.load_skarolek_fig1112_projection(bad, p.RESULT_SHA, pdf, *rows())
            wrong_pdf = td/"bad.pdf"
            wrong_pdf.write_bytes(pdf.read_bytes()[:-1]+b"x")
            linked_pdf = td/"linked.pdf"
            linked_pdf.symlink_to(pdf)
            for bad in (wrong_pdf, linked_pdf, td/"missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_skarolek_fig1112_projection(result, p.RESULT_SHA, bad, *rows())

    @unittest.skipUnless(ACTUAL and os.getenv("OEAL_SKAROLEK_OLD"),
                         "reviewed old GaN pane fixture absent")
    def test_old_pane_coexists(self):
        result = Path(os.environ["OEAL_SKAROLEK_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_SKAROLEK_PDF"]).absolute()
        old = Path(os.environ["OEAL_SKAROLEK_OLD"]).absolute()
        opts = dict(skarolek_gan_evidence=old)
        c = catalog(doi=p.DOI)
        old_only = render_catalog(c, **opts)
        new = render_catalog(c, **opts, skarolek_fig1112_evidence=(result, p.RESULT_SHA, pdf))
        self.assertEqual(new.count("skarolek-gan-pulse-evidence"), 1)
        self.assertEqual(new.count('data-local-evidence="skarolek-fig1112-input"'), 1)
        # Old pane exact substring; no re-rendering or overwrite of historical evidence.
        start = old_only.index('<section class="skarolek-gan-pulse-evidence"')
        end = old_only.index("</section>", start)+len("</section>")
        self.assertIn(old_only[start:end], new)
