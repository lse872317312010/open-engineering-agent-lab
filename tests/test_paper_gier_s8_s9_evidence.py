import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_gier_s6_evidence as prior
from tools.workbench import paper_gier_s8_s9_evidence as e
from tools.workbench.paper_experiments import main, render_catalog

MARKER = 'data-local-evidence="gier-s8-s9-static-power"'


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
                e.load_gier_s8_s9_projection(
                    "/missing", bad[2], "/missing", "/missing", bad[0], bad[1]
                )

    def test_route_scope(self):
        d = catalog()
        with patch.object(e, "load_gier_s8_s9_projection") as load:
            baseline = render_catalog(d, include_historical=True)
            self.assertNotIn(MARKER, baseline)
            for kw in (
                dict(gier_s8_s9_evidence=("a",)),
                dict(include_historical=True, gier_s8_s9_evidence=("a", "b", "c")),
            ):
                with self.assertRaises(ValueError):
                    render_catalog(d, **kw)
            load.assert_not_called()
            with (
                patch.object(prior, "load_gier_s6_projection"),
                patch.object(prior, "render_local_gier_s6", return_value="<p>prior-S6</p>"),
                patch.object(
                    e,
                    "render_local_gier_s8_s9",
                    return_value=f"<section {MARKER}>fixture</section>",
                ),
            ):
                h = render_catalog(
                    d,
                    include_historical=True,
                    gier_s6_evidence=("a", "b", "c", "d"),
                    gier_s8_s9_evidence=("a", "b", "c", "d"),
                )
                load.assert_called_once_with("a", "b", "c", "d", *rows())
                self.assertEqual(h.count(MARKER), 1)
                self.assertLess(h.index("prior-S6"), h.index(MARKER))
            self.assertEqual(baseline, render_catalog(d, include_historical=True))

    @unittest.skipUnless(
        all(
            os.getenv(k)
            for k in ("OEAL_GIER_S8_PDF", "OEAL_GIER_S8_COMPANION", "OEAL_GIER_S8_RESULT")
        ),
        "exact private reviewed source/result",
    )
    def test_actual(self):
        paths = [
            Path(os.environ[k])
            for k in ("OEAL_GIER_S8_RESULT", "OEAL_GIER_S8_PDF", "OEAL_GIER_S8_COMPANION")
        ]
        result, pdf, companion = paths
        original = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
        args = (result, e.RESULT_SHA, pdf, companion, *rows())
        with (
            patch.object(e.m, "replay", side_effect=AssertionError("no replay")),
            patch.object(e.m, "load_sources", side_effect=AssertionError("no decode")),
            patch.object(e.m, "compiled", side_effect=AssertionError("no compiler")),
        ):
            h = e.render_local_gier_s8_s9(e.load_gier_s8_s9_projection(*args))
            self.assertEqual(h, e.render_local_gier_s8_s9(e.load_gier_s8_s9_projection(*args)))
            for x in ("572938", "8170", "380", "0.353246", "22个", "不生成时间波形"):
                self.assertIn(x, h)
            for x in (*map(str, paths), "<script", "<img", "<svg", "file://"):
                self.assertNotIn(x, h)
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                cat = root / "catalog.json"
                cat.write_text(json.dumps(catalog()), encoding="utf-8")
                page = root / "page.html"
                option = [str(result), e.RESULT_SHA, str(pdf), str(companion)]
                with self.assertRaises(ValueError):
                    main(
                        [
                            "--catalog",
                            str(cat),
                            "--output",
                            str(page),
                            "--local-gier-s8-s9",
                            *option,
                        ]
                    )
                self.assertFalse(page.exists())
                self.assertEqual(
                    main(
                        [
                            "--catalog",
                            str(cat),
                            "--output",
                            str(page),
                            "--include-historical",
                            "--local-gier-s8-s9",
                            *option,
                        ]
                    ),
                    0,
                )
                self.assertEqual(page.read_text().count(MARKER), 1)
                for i, src in ((0, result), (2, pdf), (3, companion)):
                    alias = root / "alias"
                    alias.symlink_to(src)
                    bad = list(args)
                    bad[i] = alias
                    with self.assertRaises(ValueError):
                        e.load_gier_s8_s9_projection(*bad)
                    alias.unlink()
                    bad[i] = root / "missing"
                    with self.assertRaises(ValueError):
                        e.load_gier_s8_s9_projection(*bad)
                    mutated = root / "mutated"
                    raw = bytearray(src.read_bytes())
                    raw[len(raw) // 2] ^= 1
                    mutated.write_bytes(raw)
                    bad[i] = mutated
                    with self.assertRaises(ValueError):
                        e.load_gier_s8_s9_projection(*bad)
                    mutated.unlink()
        self.assertEqual(original, [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths])
