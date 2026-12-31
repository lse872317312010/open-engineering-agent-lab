"""Jakobeit exact private stratified evidence; no tensor loading or episode display."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_jakobeit_stratified_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class JakobeitStratifiedPanelTests(unittest.TestCase):
    def test_direct_row_identity(self):
        c, m = rows()
        for a, b in (
            (dict(c, remaining_gate="fabricated"), m),
            (dict(c, queue_match="not_in_queue"), m),
            (c, dict(m, remaining_gate="fabricated")),
        ):
            with self.assertRaisesRegex(ValueError, "canonical Jakobeit"):
                panel.load_jakobeit_stratified_projection(
                    "missing", panel.RESULT_SHA, "missing", a, b
                )
        self.assertNotIn("jakobeit-stratified", render_catalog(catalog(doi=panel.DOI)))

    @unittest.skipUnless(
        os.getenv("OEAL_JAKOBEIT_STRATIFIED_RESULT") and os.getenv("OEAL_JAKOBEIT_SOURCE_ROOT"),
        "reviewed local inputs absent",
    )
    def test_real_summary_join_no_actor(self):
        result = Path(os.environ["OEAL_JAKOBEIT_STRATIFIED_RESULT"]).absolute()
        source = Path(os.environ["OEAL_JAKOBEIT_SOURCE_ROOT"]).absolute()

        def forbidden(*args, **kwargs):
            raise AssertionError("no actor or native replay at display")

        with (
            patch.object(panel.j, "tensor_archive", side_effect=forbidden),
            patch.object(panel.j, "network", side_effect=forbidden),
            patch.object(panel.j, "native_next", side_effect=forbidden),
        ):
            p = panel.load_jakobeit_stratified_projection(result, panel.RESULT_SHA, source, *rows())
            self.assertNotIn("records", p)
            self.assertNotIn("source_index", str(p))
            self.assertEqual(p["paired"]["rl_am"]["completion"], [579, 88, 62, 71])
            self.assertEqual(p["paired"]["rl_am"]["ticks"], [121, 591, 88])
            self.assertEqual(p["paired"]["rl_am"]["reward"], [683, 0, 117])
            self.assertEqual(len(p["cells"]), 16)
            s = panel.render_local_jakobeit_stratified(p)
            for phrase in (
                "19,996",
                "50 电机",
                "579 / 88 / 62 / 71",
                "683 / 0 / 117",
                "121 / 591 / 88",
                "IEEE VOR PDF 未取得",
                "0.08072647",
                panel.RESULT_SHA,
            ):
                self.assertIn(phrase, s)
            for phrase in (str(result), str(source), "source_index", "actor.pt", "<script", "<img"):
                self.assertNotIn(phrase, s)
            doc = catalog(doi=panel.DOI)
            opts = {"jakobeit_stratified_evidence": (result, panel.RESULT_SHA, source)}
            self.assertIn(s, render_catalog(doc, **opts))
            joined = copy.deepcopy(doc)
            joined["queue_sha256"] = "a" * 64
            joined["entries"][0].update(
                queue_match="matched",
                queue_metadata=dict(
                    doi=panel.DOI, title="Metadata only", year=2023, evidence_level="metadata_only"
                ),
            )
            page = render_catalog(joined, **opts)
            self.assertIn(s, page)
            self.assertIn("Metadata only", page)
            self.assertEqual(joined["entries"][0]["queue_match"], "matched")
            joined["entries"][0]["remaining_gate"] = "fabricated"
            with self.assertRaisesRegex(ValueError, "differs"):
                render_catalog(joined, **opts)

    @unittest.skipUnless(
        os.getenv("OEAL_JAKOBEIT_STRATIFIED_RESULT") and os.getenv("OEAL_JAKOBEIT_SOURCE_ROOT"),
        "reviewed local inputs absent",
    )
    def test_real_identity_tamper_and_link(self):
        result = Path(os.environ["OEAL_JAKOBEIT_STRATIFIED_RESULT"]).absolute()
        source = Path(os.environ["OEAL_JAKOBEIT_SOURCE_ROOT"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            changed = root / "changed.json"
            changed.write_bytes(result.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                panel.load_jakobeit_stratified_projection(
                    changed, panel.RESULT_SHA, source, *rows()
                )
            with self.assertRaises(ValueError):
                panel.load_jakobeit_stratified_projection(result, panel.RESULT_SHA, root, *rows())
            link = root / "source"
            link.symlink_to(source, target_is_directory=True)
            with self.assertRaises(ValueError):
                panel.load_jakobeit_stratified_projection(result, panel.RESULT_SHA, link, *rows())
