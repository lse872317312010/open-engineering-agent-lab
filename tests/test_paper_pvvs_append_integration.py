"""Verify PVVS supplements cannot hide the existing canonical panel."""
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import FIXTURES
from oeal.paper_experiments import catalog
from oeal.paper_queue import build_queue, load_batches
from tools.workbench.paper_experiments import frontier_fixture_paths, render_catalog

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = "<section>previous-pvvs-panel-witness</section>"
STEP = "<section>new-pvvs-step-panel-witness</section>"


class PVVSAppendIntegration(unittest.TestCase):
    def test_both_evidence_options_preserve_prior_panel(self):
        queue = build_queue(load_batches([*FIXTURES, *frontier_fixture_paths(ROOT)]))
        doc = catalog(queue=queue)
        with (
            patch(
                "tools.workbench.paper_lisinski_pvvs_evidence.load_lisinski_pvvs_projection"
            ),
            patch(
                "tools.workbench.paper_lisinski_pvvs_evidence.render_local_lisinski_pvvs",
                return_value=PREVIOUS,
            ),
            patch(
                "tools.workbench.paper_lisinski_pvvs_source_step_evidence."
                "load_lisinski_pvvs_source_step_projection"
            ),
            patch(
                "tools.workbench.paper_lisinski_pvvs_source_step_evidence."
                "render_local_lisinski_pvvs_source_step",
                return_value=STEP,
            ),
        ):
            base = render_catalog(
                doc, include_historical=True, lisinski_pvvs_evidence=("result", "sha", "pdf")
            )
            both = render_catalog(
                doc,
                include_historical=True,
                lisinski_pvvs_evidence=("result", "sha", "pdf"),
                lisinski_pvvs_step_evidence=Path("fixture"),
            )
        self.assertEqual(base.count(PREVIOUS), 1)
        self.assertEqual(both.count(PREVIOUS + STEP), 1)
        self.assertEqual(both.replace(PREVIOUS + STEP, PREVIOUS), base)
