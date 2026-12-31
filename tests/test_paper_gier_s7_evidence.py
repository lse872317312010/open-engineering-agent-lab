import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_gier_s7_evidence as e
from tools.workbench import paper_gier_s8_s9_evidence as prior
from tools.workbench.paper_experiments import main, render_catalog

MARKER = 'data-local-evidence="gier-s7-refactoring"'


def rows():
    return (
        next(r for r in inventory()[0] if r["doi"] == e.DOI),
        next(r for r in load_manifest()["entries"] if r["doi"] == e.DOI),
    )


class Contract(unittest.TestCase):
    def test_wrong_row_missing(self):
        h, m = rows()
        for bad in (
            (dict(h, scientific_acceptance="verified"), m, e.RESULT_SHA),
            (h, dict(m, remaining_gate="forged"), e.RESULT_SHA),
            (h, m, "0" * 64),
            (h, m, e.RESULT_SHA),
        ):
            with self.assertRaises(ValueError):
                e.load_gier_s7_projection("/missing", bad[2], "/missing", bad[0], bad[1])

    def test_route_scope(self):
        d = catalog()
        default = render_catalog(d, include_historical=True, frontier_evidence_index=True)
        self.assertNotIn(MARKER, default)
        with patch.object(e, "load_gier_s7_projection") as load:
            for kw in (
                dict(gier_s7_evidence=("a", "b", "c")),
                dict(include_historical=True, gier_s7_evidence=("a",)),
            ):
                with self.assertRaises(ValueError):
                    render_catalog(d, **kw)
            load.assert_not_called()
            with (
                patch.object(prior, "load_gier_s8_s9_projection"),
                patch.object(prior, "render_local_gier_s8_s9", return_value="<p>prior-S8-S9</p>"),
                patch.object(
                    e, "render_local_gier_s7", return_value=f"<section {MARKER}>x</section>"
                ),
            ):
                h = render_catalog(
                    d,
                    include_historical=True,
                    frontier_evidence_index=True,
                    gier_s8_s9_evidence=("a", "b", "c", "d"),
                )
                h2 = render_catalog(
                    d,
                    include_historical=True,
                    frontier_evidence_index=True,
                    gier_s8_s9_evidence=("a", "b", "c", "d"),
                    gier_s7_evidence=("a", "b", "c"),
                )
                load.assert_called_once_with("a", "b", "c", *rows())
                self.assertEqual(h2.count(MARKER), 1)
                self.assertLess(h2.index("prior-S8-S9"), h2.index(MARKER))
                self.assertEqual(h2.replace(f"<section {MARKER}>x</section>", ""), h)
        self.assertEqual(
            default, render_catalog(d, include_historical=True, frontier_evidence_index=True)
        )

    @unittest.skipUnless(
        all(os.getenv(k) for k in ("OEAL_GIER_S7_COMPANION", "OEAL_GIER_S7_RESULT")),
        "exact private reviewed source/result",
    )
    def test_actual(self):
        result, companion = (
            Path(os.environ[k]) for k in ("OEAL_GIER_S7_RESULT", "OEAL_GIER_S7_COMPANION")
        )
        paths = [result, companion]
        original = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
        args = (result, e.RESULT_SHA, companion, *rows())
        with (
            patch.object(e.m, "replay", side_effect=AssertionError("no replay")),
            patch.object(e.m, "load", side_effect=AssertionError("no decode")),
        ):
            h = e.render_local_gier_s7(e.load_gier_s7_projection(*args))
            for token in (
                "8064",
                "6813",
                "8014",
                "50多段",
                "160原始零平段",
                "42.130886",
                "403.622759",
                "47.058884",
                "170/130/31",
                "不宣称作者错误",
                "data-evidence-scope",
            ):
                self.assertIn(token, h)
            for x in (*map(str, paths), "<script", "<img", "<svg", "file://"):
                self.assertNotIn(x, h)
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                cat = root / "catalog.json"
                cat.write_text(json.dumps(catalog()), encoding="utf-8")
                page = root / "page.html"
                op = [str(result), e.RESULT_SHA, str(companion)]
                cli = ["--catalog", str(cat), "--output", str(page), "--local-gier-s7", *op]
                with self.assertRaises(ValueError):
                    main(cli)
                self.assertFalse(page.exists())
                self.assertEqual(
                    main([*cli, "--include-historical", "--frontier-evidence-index"]), 0
                )
                self.assertEqual(page.read_text().count(MARKER), 1)
                for i, source in ((0, result), (2, companion)):
                    alias = root / "alias"
                    alias.symlink_to(source)
                    bad = list(args)
                    bad[i] = alias
                    with self.assertRaises(ValueError):
                        e.load_gier_s7_projection(*bad)
                    alias.unlink()
                    mutated = root / "mutated"
                    raw = bytearray(source.read_bytes())
                    raw[len(raw) // 2] ^= 1
                    mutated.write_bytes(raw)
                    bad[i] = mutated
                    with self.assertRaises(ValueError):
                        e.load_gier_s7_projection(*bad)
                    mutated.unlink()
        self.assertEqual(original, [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths])
