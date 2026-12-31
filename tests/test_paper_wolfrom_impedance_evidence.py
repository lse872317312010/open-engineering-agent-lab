"""No replay: exact Wolfrom impedance summary admission and rendering."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench import paper_wolfrom_impedance_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def row():
    return catalog(doi=panel.DOI)["entries"][0]


class WolfromImpedancePanelTests(unittest.TestCase):
    def test_default_and_bad_identity(self):
        doc = catalog(doi=panel.DOI)
        self.assertNotIn("wolfrom-impedance-derived", render_catalog(doc))
        with self.assertRaises(ValueError):
            render_catalog(doc, wolfrom_impedance_evidence=("missing", "missing"))
        r = row()
        r["doi"] = "10.3389/frobt.2026.1793979"
        with self.assertRaises(ValueError):
            panel.load_wolfrom_impedance_projection("missing", panel.RESULT_SHA, "missing", r)
        with self.assertRaises(ValueError):
            panel.load_wolfrom_impedance_projection("missing", "0" * 64, "missing", row())

    def test_direct_full_row_mutations_before_local_access(self):
        original = row()
        for mutated in (
            dict(original, remaining_gate="fabricated"),
            dict(original, extra="fabricated"),
            dict(original, queue_match="not_in_queue"),
        ):
            with self.assertRaisesRegex(ValueError, "canonical Wolfrom impedance row differs"):
                panel.load_wolfrom_impedance_projection(
                    "missing", panel.RESULT_SHA, "missing", mutated
                )

    @unittest.skipUnless(
        os.getenv("OEAL_WOLFROM_IMPEDANCE_RESULT") and os.getenv("OEAL_WOLFROM_PDF"),
        "reviewed local inputs absent",
    )
    def test_exact_source_scope_render_and_negatives(self):
        result = Path(os.environ["OEAL_WOLFROM_IMPEDANCE_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_WOLFROM_PDF"]).absolute()
        r = panel.load_wolfrom_impedance_projection(result, panel.RESULT_SHA, pdf, row())
        s = panel.render_local_wolfrom_impedance(r)
        self.assertEqual(s, panel.render_local_wolfrom_impedance(r))
        for phrase in (
            "54",
            "3.91834191",
            "2.93875643",
            "4.00",
            "81.658",
            "1.2692",
            "52306.63",
            "不足两次",
            "实际 Cd 未知",
            "未获得验收",
            panel.RESULT_SHA,
        ):
            self.assertIn(phrase, s)
        for phrase in (str(result), str(pdf), "<script", "<iframe", "file://", "data:image"):
            self.assertNotIn(phrase, s)
        doc = catalog(doi=panel.DOI)
        html = render_catalog(doc, wolfrom_impedance_evidence=(result, panel.RESULT_SHA, pdf))
        self.assertEqual(html.count('data-local-evidence="wolfrom-impedance-derived"'), 1)
        # Display-only queue join authenticated at common render entry point.
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata=dict(
                doi=panel.DOI, title="Metadata only", year=2026, evidence_level="metadata_only"
            ),
        )
        with self.assertRaisesRegex(ValueError, "canonical Wolfrom impedance row differs"):
            panel.load_wolfrom_impedance_projection(
                result, panel.RESULT_SHA, pdf, joined["entries"][0]
            )
        joined_page = render_catalog(
            joined, wolfrom_impedance_evidence=(result, panel.RESULT_SHA, pdf)
        )
        self.assertIn(s, joined_page)
        self.assertIn("Metadata only", joined_page)
        self.assertEqual(joined["entries"][0]["queue_match"], "matched")
        forged = copy.deepcopy(joined)
        forged["entries"][0]["remaining_gate"] = "fabricated"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(forged, wolfrom_impedance_evidence=(result, panel.RESULT_SHA, pdf))

        for key in ("scientific_full_acceptance", "independent_hardware"):
            altered = copy.deepcopy(r)
            altered[key] = True
            with self.assertRaises(ValueError):
                panel._validate(altered)
        altered = copy.deepcopy(r)
        altered["free_release"]["ideal_continuous"][0]["first_two_rising_crossing_times_s"] = [
            t + 0.002
            for t in altered["free_release"]["ideal_continuous"][0][
                "first_two_rising_crossing_times_s"
            ]
        ]
        with self.assertRaisesRegex(ValueError, "epoch"):
            panel._validate(altered)
        altered = copy.deepcopy(r)
        altered["forced_ideal"]["rows"][0]["angle_speed_excursions_not_hardware_feasibility"] = (
            False
        )
        with self.assertRaises(ValueError):
            panel._validate(altered)

    @unittest.skipUnless(
        os.getenv("OEAL_WOLFROM_IMPEDANCE_RESULT") and os.getenv("OEAL_WOLFROM_PDF"),
        "reviewed local inputs absent",
    )
    def test_exact_bytes_missing_and_symlink(self):
        result = Path(os.environ["OEAL_WOLFROM_IMPEDANCE_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_WOLFROM_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            changed = root / "result.json"
            changed.write_bytes(result.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                panel.load_wolfrom_impedance_projection(changed, panel.RESULT_SHA, pdf, row())
            with self.assertRaises(ValueError):
                panel.load_wolfrom_impedance_projection(
                    result, panel.RESULT_SHA, root / "missing", row()
                )
            source = root / "bad.pdf"
            source.write_bytes(pdf.read_bytes()[:-1] + b"x")
            with self.assertRaises(ValueError):
                panel.load_wolfrom_impedance_projection(result, panel.RESULT_SHA, source, row())
            link = root / "linked.pdf"
            link.symlink_to(pdf)
            with self.assertRaises(ValueError):
                panel.load_wolfrom_impedance_projection(result, panel.RESULT_SHA, link, row())
