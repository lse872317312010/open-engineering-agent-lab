"""Franzese operator-local pose aggregate binding; static geometry only."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_franzese_pose_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class FranzesePosePanelTests(unittest.TestCase):
    def test_canonical(self):
        c, m = rows()
        for a, b in (
            (dict(c, remaining_gate="fabricated"), m),
            (dict(c, queue_match="not_in_queue"), m),
            (c, dict(m, remaining_gate="fabricated")),
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_franzese_pose_projection("missing", panel.RESULT_SHA, "missing", a, b)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_franzese_pose_projection("missing", "0" * 64, "missing", c, m)
        self.assertNotIn("franzese-pose-geometry", render_catalog(catalog(doi=panel.DOI)))

    @unittest.skipUnless(
        os.getenv("OEAL_FRANZESE_POSE_RESULT") and os.getenv("OEAL_FRANZESE_SOURCE"),
        "private exact source and pose aggregate absent",
    )
    def test_actual_binding_and_prior(self):
        result = Path(os.environ["OEAL_FRANZESE_POSE_RESULT"]).absolute()
        source = Path(os.environ["OEAL_FRANZESE_SOURCE"]).absolute()
        p = panel.load_franzese_pose_projection(result, panel.RESULT_SHA, source, *rows())
        self.assertEqual(len(p["alternatives"]), 16)
        s = panel.render_local_franzese_pose(p)
        for phrase in (
            "199关节记录",
            "204 pose-like",
            "181条匹配",
            "18关节/23 pose",
            "双方各14",
            "同序号169",
            "严格阈值82",
            "其他90个",
            "4,378次",
            "0.000019318",
            "0.009594895",
            "wxyz",
            "xyzw",
            "不是机器人动力学步数",
        ):
            self.assertIn(phrase, s)
        for phrase in (
            str(result),
            str(source),
            "hole_0_pose.csv",
            "panda.urdf",
            "<img",
            "<svg",
            "<script",
            "representative_metrics",
        ):
            self.assertNotIn(phrase, s)
        doc = catalog(doi=panel.DOI)
        opts = dict(franzese_pose_evidence=(result, panel.RESULT_SHA, source))
        self.assertIn(s, render_catalog(doc, **opts))
        index = render_catalog(doc, frontier_evidence_index=True, **opts)
        i = index.index('data-frontier-index-doi="' + panel.DOI + '"')
        row = index[i : index.index("</tr>", i)]
        self.assertIn("4378原生静态变换乘积", row)
        self.assertIn("18关节/23 pose未匹配", row)
        for dimension in ("native", "publication", "hardware"):
            self.assertIn(
                f'data-frontier-dimension="{dimension}"><span data-frontier-unknown="1">', row
            )
        orig = copy.deepcopy(doc)
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata=dict(
                doi=panel.DOI, title="Metadata only", year=2026, evidence_level="metadata_only"
            ),
        )
        self.assertIn("Metadata only", render_catalog(joined, **opts))
        self.assertEqual(joined["entries"][0]["queue_match"], "matched")
        joined["entries"][0]["remaining_gate"] = "fabricated"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, **opts)
        self.assertEqual(doc, orig)
        old = os.getenv("OEAL_FRANZESE_PRIOR_RESULT")
        if old:
            oldopts = dict(
                franzese_evidence=(
                    Path(old),
                    "64fa544a2816524916b451b671933c33d040d10e4e7cbe59e8df8edc2b690f29",
                    source,
                )
            )
            both = render_catalog(doc, **opts, **oldopts)
            self.assertEqual(both.count("franzese-pose-geometry"), 1)
            self.assertEqual(both.replace(s, ""), render_catalog(doc, **oldopts))
        for key in (
            "original_scientific_acceptance",
            "hardware_acceptance",
            "source_pose_producer_frame_documented",
        ):
            altered = json.loads(result.read_bytes())
            altered[key] = True
            with self.assertRaises(ValueError):
                panel._aggregate(altered)
        altered = json.loads(result.read_bytes())
        altered["summary"]["primary_unmatched_pose"] = 0
        with self.assertRaises(ValueError):
            panel._aggregate(altered)

    @unittest.skipUnless(
        os.getenv("OEAL_FRANZESE_POSE_RESULT") and os.getenv("OEAL_FRANZESE_SOURCE"),
        "private exact source and pose aggregate absent",
    )
    def test_tamper(self):
        result = Path(os.environ["OEAL_FRANZESE_POSE_RESULT"]).absolute()
        source = Path(os.environ["OEAL_FRANZESE_SOURCE"]).absolute()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            altered = root / "altered.json"
            altered.write_bytes(result.read_bytes() + b" ")
            link = root / "link"
            link.symlink_to(source, target_is_directory=True)
            bad = root / "bad-source"
            bad.mkdir()
            for path in panel.ASSETS:
                f = bad / path
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes((source / path).read_bytes())
            first = bad / next(iter(panel.POSE_PINS))
            first.parent.mkdir(parents=True, exist_ok=True)
            first.write_bytes(b"changed pose")
            for r, p in (
                (altered, source),
                (result, link),
                (result, bad),
                (result, root / "missing"),
            ):
                with self.assertRaises(ValueError):
                    panel.load_franzese_pose_projection(r, panel.RESULT_SHA, p, *rows())
