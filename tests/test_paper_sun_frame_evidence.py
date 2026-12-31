"""Source-bound Sun frame projection guards without native replay."""
import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_sun_fft_vsinc_evidence as p
from tools.workbench import paper_sun_frame_evidence as f
from tools.workbench.paper_experiments import render_catalog


class TestSunFrame(unittest.TestCase):
    def setUp(self):
        self.doc = catalog()
        self.row = next(x for x in self.doc["entries"] if x["doi"] == p.DOI)
        self.manifest = next(x for x in load_manifest()["entries"] if x["doi"] == p.DOI)
        self.hist = next(x for x in inventory()[0] if x["doi"] == p.DOI and x["in_fixed_24"])

    def test_negative_default(self):
        for i, obj in enumerate((self.hist, self.row, self.manifest)):
            args = [self.hist, self.row, self.manifest]
            args[i] = dict(copy.deepcopy(obj), spoof="fake")
            with self.assertRaises(ValueError):
                f.load_sun_frame_projection("bad", f.FRAME_SHA, "bad", "bad", *args)
        default = render_catalog(self.doc, include_historical=True)
        self.assertNotIn('data-local-evidence="sun-vsinc-frame"', default)
        with self.assertRaises(ValueError):
            render_catalog(self.doc, include_historical=True, sun_frame_evidence=("bad",))
        with self.assertRaises(ValueError):
            render_catalog(self.doc, sun_frame_evidence=("bad", f.FRAME_SHA, "bad", "bad"))

    def test_actual_separate_and_append(self):
        keys = ("OEAL_SUN_FRAME_RESULT", "OEAL_SUN_PDF", "OEAL_SUN_VSINC_RESULT",
                "OEAL_SUN_FFT_RESULT")
        paths = [os.environ.get(k) for k in keys]
        if not all(paths):
            self.skipTest("operator-local exact source and aggregates required")
        frame, pdf, prior, fft = paths
        option = (frame, f.FRAME_SHA, pdf, prior)
        result = f.load_sun_frame_projection(*option, self.hist, self.row, self.manifest)
        panel = f.render_local_sun_frame(result)
        self.assertIn("不是实际开关事件", panel)
        self.assertIn("THD₂:₂₀", panel)
        self.assertIn("31.69986", panel)
        self.assertIn("756", panel)
        self.assertNotIn("<script", panel)
        self.assertNotIn("<img", panel)
        for path in paths:
            self.assertNotIn(path, panel)
        with self.assertRaises(ValueError):
            f.load_sun_frame_projection(frame, "0"*64, pdf, prior,
                                        self.hist, self.row, self.manifest)
        with self.assertRaises(ValueError):
            f.load_sun_frame_projection(frame, f.FRAME_SHA, pdf, fft,
                                        self.hist, self.row, self.manifest)
        with tempfile.TemporaryDirectory() as d:
            linked = Path(d).resolve() / "source.pdf"
            linked.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                f.load_sun_frame_projection(frame, f.FRAME_SHA, linked, prior,
                                            self.hist, self.row, self.manifest)
        common = dict(include_historical=True, frontier_evidence_index=True)
        old = dict(sun_fft_display_evidence=(fft, p.FFT_SHA, pdf),
                   sun_vsinc_native_evidence=(prior, p.NATIVE_SHA, pdf))
        a = render_catalog(self.doc, **common, **old)
        b = render_catalog(self.doc, **common, **old, sun_frame_evidence=option)
        c = render_catalog(self.doc, **common, sun_frame_evidence=option)
        self.assertIn(panel, b)
        self.assertIn(panel, c)
        self.assertEqual(b.replace(panel, "", 1), a)
        self.assertEqual(b.count('data-frontier-scoped="1"'), 0)
        self.assertEqual(b.count('data-frontier-unknown="1"'), 546)
