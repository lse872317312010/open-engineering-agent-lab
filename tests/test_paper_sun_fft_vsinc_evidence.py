"""Separate Sun source FFT and native aggregate pane request guards."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_sun_fft_vsinc_evidence as p
from tools.workbench.paper_experiments import render_catalog


class TestSunFftVsincPanel(unittest.TestCase):
    def setUp(self):
        self.doc = catalog()
        self.row = next(x for x in self.doc["entries"] if x["doi"] == p.DOI)
        self.manifest = next(x for x in load_manifest()["entries"] if x["doi"] == p.DOI)
        hist, _ = inventory()
        self.historical = next(x for x in hist if x["doi"] == p.DOI and x["in_fixed_24"])

    def fixture(self):
        pdf = os.environ.get("OEAL_SUN_PDF")
        f = os.environ.get("OEAL_SUN_FFT_RESULT")
        v = os.environ.get("OEAL_SUN_VSINC_RESULT")
        if not pdf or not f or not v:
            self.skipTest("exact operator-local source and both results required")
        return (f, p.FFT_SHA, pdf), (v, p.NATIVE_SHA, pdf)

    def test_reject_forgery_partial_and_default(self):
        wrong = copy.deepcopy(self.historical)
        wrong["group"] = "X"
        with self.assertRaises(ValueError):
            p.load_sun_fft_display_projection(
                "bad", p.FFT_SHA, "bad", wrong, self.row, self.manifest
            )
        wrong = copy.deepcopy(self.manifest)
        wrong["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            p.load_sun_vsinc_native_projection(
                "bad", p.NATIVE_SHA, "bad", self.historical, self.row, wrong
            )
        wrong = copy.deepcopy(self.row)
        wrong["remaining_gate"] = "fake"
        with self.assertRaises(ValueError):
            p.load_sun_fft_display_projection(
                "bad", p.FFT_SHA, "bad", self.historical, wrong, self.manifest
            )
        a = render_catalog(self.doc, include_historical=True)
        self.assertNotIn('data-local-evidence="sun-fft-display"', a)
        self.assertNotIn('data-local-evidence="sun-vsinc-native"', a)
        with self.assertRaises(ValueError):
            render_catalog(self.doc, include_historical=True, sun_fft_display_evidence=("bad",))
        with self.assertRaises(ValueError):
            render_catalog(
                self.doc,
                include_historical=True,
                sun_vsinc_native_evidence=("bad", "0" * 64, "bad"),
            )
        with self.assertRaises(ValueError):
            render_catalog(self.doc, sun_fft_display_evidence=("bad", p.FFT_SHA, "bad"))

    def test_actual_separate_and_both(self):
        f, v = self.fixture()
        rf = p.load_sun_fft_display_projection(*f, self.historical, self.row, self.manifest)
        rv = p.load_sun_vsinc_native_projection(*v, self.historical, self.row, self.manifest)
        hf = p.render_local_sun_fft_display(rf)
        hv = p.render_local_sun_vsinc_native(rv)
        self.assertIn("937.5样本", hf)
        self.assertNotIn("40,500", hf)
        self.assertIn("THD₂:₂₀", hv)
        self.assertIn("严格wd首拍保护停止", hv)
        self.assertNotIn("打印Mag", hv)
        for h in (hf, hv):
            self.assertNotIn("<script", h)
            self.assertNotIn("<img", h)
            self.assertNotIn(f[2], h)
            self.assertNotIn(f[0], h)
            self.assertNotIn(v[0], h)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d).resolve() / "linked.pdf"
            path.symlink_to(Path(f[2]).resolve())
            with self.assertRaises(ValueError):
                p.load_sun_fft_display_projection(
                    f[0], f[1], path, self.historical, self.row, self.manifest
                )
        with self.assertRaises(ValueError):
            p.load_sun_fft_display_projection(
                v[0], f[1], f[2], self.historical, self.row, self.manifest
            )
        with self.assertRaises(ValueError):
            p.load_sun_vsinc_native_projection(
                f[0], v[1], v[2], self.historical, self.row, self.manifest
            )
        a = render_catalog(self.doc, include_historical=True, sun_fft_display_evidence=f)
        b = render_catalog(self.doc, include_historical=True, sun_vsinc_native_evidence=v)
        both = render_catalog(
            self.doc,
            include_historical=True,
            sun_fft_display_evidence=f,
            sun_vsinc_native_evidence=v,
        )
        self.assertIn(hf, a)
        self.assertNotIn(hv, a)
        self.assertIn(hv, b)
        self.assertNotIn(hf, b)
        self.assertIn(hf + hv, both)
        # Both evidence panes share one historical article, same local-paper count.
        self.assertEqual(both.replace(hv, "", 1), a)
        self.assertEqual(both.replace(hf, "", 1), b)
        indexed = render_catalog(
            self.doc,
            include_historical=True,
            sun_fft_display_evidence=f,
            sun_vsinc_native_evidence=v,
            frontier_evidence_index=True,
        )
        self.assertEqual(indexed.count('data-frontier-scoped="1"'), 0)
        self.assertEqual(indexed.count('data-frontier-unknown="1"'), 546)


if __name__ == "__main__":
    unittest.main()
