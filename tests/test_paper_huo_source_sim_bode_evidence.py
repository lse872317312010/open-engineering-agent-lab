"""Exact reviewed Huo simulation Bode local projection without optional raster dependencies."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_huo_source_sim_bode_evidence as p


def rows():
    return (
        next(v for v in inventory()[0] if v["doi"] == p.DOI),
        next(v for v in load_manifest()["entries"] if v["doi"] == p.DOI),
    )


LOCAL = bool(os.getenv("OEAL_HUO_SIM_BODE_PDF") and os.getenv("OEAL_HUO_SIM_BODE_RESULT"))


class HuoBodePanelTests(unittest.TestCase):
    def test_raw_binding(self):
        h, c = rows()
        p._bind(h, c)
        with self.assertRaises(ValueError):
            p._bind(h, next(v for v in catalog()["entries"] if v["doi"] == p.DOI))
        with self.assertRaises(ValueError):
            p.load_huo_bode_projection("missing", "0" * 64, "missing", h, c)
        h["group"] = "A"
        with self.assertRaises(ValueError):
            p._bind(h, c)

    @unittest.skipUnless(LOCAL, "reviewed operator-local Huo source/result absent")
    def test_exact_display_and_negative(self):
        h, c = rows()
        src = Path(os.environ["OEAL_HUO_SIM_BODE_PDF"]).absolute()
        res = Path(os.environ["OEAL_HUO_SIM_BODE_RESULT"]).absolute()
        v = p.load_huo_bode_projection(res, p.RESULT_SHA, src, h, c)
        text = p.render_local_huo_bode(v)
        self.assertEqual(text, p.render_local_huo_bode(v))
        for s in (
            "Fig.11/12",
            "3/3",
            "−45°",
            "−3dB",
            "未分离",
            "0/6",
            "确定相位回升",
            "35次",
            "582.55",
            "776.73",
            "0行作者原始测量",
            p.RESULT_SHA,
        ):
            self.assertIn(s, text)
        for s in (
            str(src),
            str(res),
            "<script",
            "file://",
            "data:image",
            "source_Fig8_display_cases",
        ):
            self.assertNotIn(s, text)
        for k, val in (
            ("author_Simulink_replay", True),
            ("hardware_acceptance", True),
            ("full_paper_acceptance", True),
            ("source_raw_measurement_rows", 1),
            ("native_frequency_evaluations", 34),
        ):
            r = copy.deepcopy(v["report"])
            r[k] = val
            with self.subTest(key=k), self.assertRaises(ValueError):
                p._validate(r)
        for key, i, field, val in (
            ("source_bandwidth_labels", 1, "source_display_gain_contains_minus3", True),
            ("fig8_fig9_phase_cross_checks", 0, "fig8_interval_contains_fig9", True),
            ("source_phase_recovery_cases", 1, "definite_phase_recovery", False),
            ("conditional_eq3_responses", 0, "magnitude3dB_hz", 582.55),
        ):
            r = copy.deepcopy(v["report"])
            r[key][i][field] = val
            with self.subTest(key=key), self.assertRaises(ValueError):
                p._validate(r)

    @unittest.skipUnless(LOCAL, "reviewed operator-local Huo source/result absent")
    def test_tamper_links_and_missing(self):
        h, c = rows()
        src = Path(os.environ["OEAL_HUO_SIM_BODE_PDF"]).absolute()
        res = Path(os.environ["OEAL_HUO_SIM_BODE_RESULT"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            q = root / "result.json"
            q.write_bytes(res.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                p.load_huo_bode_projection(q, p.RESULT_SHA, src, h, c)
            q.write_bytes(res.read_bytes())
            bad = root / "bad.pdf"
            raw = src.read_bytes()
            bad.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            for wrong in (bad, root / "missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_huo_bode_projection(q, p.RESULT_SHA, wrong, h, c)
            for link, target in ((root / "linked.pdf", src), (root / "linked.json", q)):
                link.symlink_to(target)
            with self.assertRaises(ValueError):
                p.load_huo_bode_projection(q, p.RESULT_SHA, root / "linked.pdf", h, c)
            with self.assertRaises(ValueError):
                p.load_huo_bode_projection(root / "linked.json", p.RESULT_SHA, src, h, c)
