"""Queue enrichment is not permission to replace a canonical evidence identity."""
import copy
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import FIXTURES
from oeal.paper_experiments import catalog
from oeal.paper_queue import build_queue, load_batches
from tools.workbench import paper_experiments as workbench
from tools.workbench.paper_jansen_fig13_kinematics_evidence import DOI

ROOT = Path(__file__).resolve().parents[1]
WITNESS = "<section>jansen-fig13-regression-witness</section>"


class JansenQueueBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        queue = build_queue(load_batches([*FIXTURES, *workbench.frontier_fixture_paths(ROOT)]))
        cls.doc = catalog(queue=queue)

    def test_real_catalog_queue_enrichment_binds_exact_canonical_row(self):
        canonical = catalog(doi=DOI)["entries"][0]
        enriched = next(r for r in self.doc["entries"] if r["doi"] == DOI)
        self.assertEqual(enriched["queue_match"], "not_in_queue")
        self.assertEqual(dict(enriched, queue_match="not_requested"), canonical)
        with (
            patch(
                "tools.workbench.paper_jansen_fig13_kinematics_evidence."
                "load_jansen_fig13_kinematics_projection"
            ) as load,
            patch(
                "tools.workbench.paper_jansen_fig13_kinematics_evidence."
                "render_local_jansen_fig13_kinematics",
                return_value=WITNESS,
            ),
        ):
            html = workbench.render_catalog(
                self.doc, include_historical=True,
                jansen_fig13_evidence=("result", "sha", "pdf"),
            )
        load.assert_called_once_with("result", "sha", "pdf", canonical)
        self.assertEqual(html.count(WITNESS), 1)

    def test_semantic_change_cannot_be_normalized_away(self):
        entries = copy.deepcopy(workbench._match_manifest(self.doc))
        target = next(r for r in entries if r["doi"] == DOI)
        target["label"] = "tampered synthetic label"
        with (
            patch.object(workbench, "_match_manifest", return_value=entries),
            patch(
                "tools.workbench.paper_jansen_fig13_kinematics_evidence."
                "load_jansen_fig13_kinematics_projection"
            ) as load,
            self.assertRaisesRegex(ValueError, "enriched catalog identity differs"),
        ):
            workbench.render_catalog(
                self.doc, include_historical=True,
                jansen_fig13_evidence=("result", "sha", "pdf"),
            )
        load.assert_not_called()
