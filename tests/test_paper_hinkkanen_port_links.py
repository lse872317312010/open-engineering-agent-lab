"""Opt-in case navigation; existing archive only, no physical re-integration."""

import copy
import importlib.util
import json
import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_hinkkanen_evidence as h
from tools.workbench import paper_hinkkanen_port_links as p


class PortContract(unittest.TestCase):
    def setUp(self):
        # Shape-only symbols; not a model or measurement.
        self.desc = dict(
            inputs={k: "A" for k in ("r_d", "r_q", "i_d", "i_q")},
            states={
                k: {"unit": "A" if k[0] == "x" else "V"} for k in ("x_d", "x_q", "held_d", "held_q")
            },
            equations=[
                {"name": k, "unit": "A" if k.startswith("next") else "V"}
                for k in ("cmd_d", "cmd_q", "next_d", "next_q")
            ],
        )
        self.units = {col: unit for _, col, unit, _ in p.PORTS}

    def test_ports_duplicate_dangling_units_epoch(self):
        p._validate_ports(p.PORTS, self.desc, self.units)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            p._validate_ports(p.PORTS + (p.PORTS[0],), self.desc, self.units)
        with self.assertRaisesRegex(ValueError, "dangling"):
            p._validate_ports(p.PORTS[:-1], self.desc, self.units)
        with self.assertRaisesRegex(ValueError, "unit"):
            p._validate_ports(p.PORTS, self.desc, dict(self.units, id_a="V"))
        bad = list(p.PORTS)
        bad[-1] = (*bad[-1][:-1], "same tick")
        with self.assertRaisesRegex(ValueError, "epoch"):
            p._validate_ports(bad, self.desc, self.units)

    def test_invalid_case_before_model(self):
        for case in ("old_angle", "no_delay", "target", "missing"):
            with self.assertRaisesRegex(ValueError, "link case"):
                p.build_port_links({"design": "design4"}, case, {}, {})
        with self.assertRaisesRegex(ValueError, "link case"):
            p.build_port_links({"design": "design2"}, "half", {}, {})

    @unittest.skipIf(importlib.util.find_spec("scipy"), "minimal interpreter only")
    def test_real_loader_dependency_fail_closed(self):
        row = catalog(doi=h.DOI)["entries"][0]
        with self.assertRaisesRegex(ValueError, "review dependencies required"):
            h.load_hinkkanen_projection("/missing", "0" * 64, "design4", row, port_case="nominal")


@unittest.skipUnless(
    os.getenv("OEAL_HINKKANEN_PANEL_D4_ROOT") and os.getenv("OEAL_HINKKANEN_PANEL_D4_SHA256"),
    "existing authorized archive required",
)
@unittest.skipUnless(importlib.util.find_spec("scipy"), "existing Hinkkanen review requires SciPy")
class ActualPortLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from benchmarks import reproduce_hinkkanen as bench

        cls.root = Path(os.environ["OEAL_HINKKANEN_PANEL_D4_ROOT"])
        cls.sha = os.environ["OEAL_HINKKANEN_PANEL_D4_SHA256"]
        row = catalog(doi=h.DOI)["entries"][0]
        with (
            patch.object(bench, "run", side_effect=AssertionError("no new run")),
            patch.object(bench, "simulate", side_effect=AssertionError("no native integration")),
        ):
            cls.nom = h.load_hinkkanen_projection(
                cls.root, cls.sha, "design4", row, port_case="nominal"
            )
            cls.printed = h.load_hinkkanen_projection(
                cls.root, cls.sha, "design4", row, port_case="printed"
            )
        # Metadata only; the loader has already read the authorized existing stream.
        cls.model = json.loads((cls.root / "d4/nominal/model.json").read_text())
        cls.stream = json.loads((cls.root / "d4/evidence.json").read_text())["streams"]["nominal"]

    def test_actual_case_links_and_default(self):
        for case, obj in (("nominal", self.nom), ("printed", self.printed)):
            full = h.render_local_hinkkanen(obj)
            fragment = p.render_port_links(obj["port_links"], h._chart)
            base = h.render_local_hinkkanen({k: v for k, v in obj.items() if k != "port_links"})
            self.assertEqual(full.replace(fragment, "", 1), base)
            self.assertEqual(full.count(fragment), 1)
            ids = re.findall(r'\bid="([^"]+)"', fragment)
            href = re.findall(r'\bhref="#([^"]+)"', fragment)
            self.assertEqual(len(ids), len(set(ids)))
            self.assertTrue(set(href) <= set(ids))
            self.assertTrue(all(x.startswith(f"hinkkanen-design4-{case}-ports-") for x in ids))
            self.assertEqual(fragment.count("<svg"), 2)
            self.assertIn("端点无后续物理区间", fragment)
            self.assertIn("k+1", fragment)
            self.assertIn("曲线反查", fragment)
            self.assertIn(obj["port_links"]["run"]["generated_model_sha256"], fragment)
            for bad in ("<script", "<iframe", "<img", "file:", "http:", "https:", str(self.root)):
                self.assertNotIn(bad, fragment)
        self.assertNotEqual(
            self.nom["port_links"]["run"]["generated_model_sha256"],
            self.printed["port_links"]["run"]["generated_model_sha256"],
        )

    def test_bad_receipts_mapping_and_case(self):
        for mutation in ("ledger", "model", "epoch", "unit", "stream", "clock", "case"):
            obj = copy.deepcopy(self.nom)
            model = copy.deepcopy(self.model)
            stream = copy.deepcopy(self.stream)
            case = "nominal"
            if mutation == "ledger":
                obj["ledger_sha"] = "0" * 64
            elif mutation == "model":
                model["description"]["period_s"] *= 2
            elif mutation == "epoch":
                stream["sample_semantics"] = "same epoch"
            elif mutation == "unit":
                stream["units"][stream["columns"].index("id_a")] = "V"
            elif mutation == "stream":
                stream["csv_sha256"] = "0" * 64
            elif mutation == "clock":
                obj["traces"]["nominal"][1]["time_s"] *= 2
            else:
                case = "printed"
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                p.build_port_links(obj, case, model, stream)
