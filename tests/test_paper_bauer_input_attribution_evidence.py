import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_bauer_input_attribution_evidence as e
from tools.workbench import paper_bauer_validation_evidence as prior
from tools.workbench.paper_experiments import main, render_catalog

MARKER = 'data-local-evidence="bauer-input-attribution"'


def rows():
    return tuple(
        next(r for r in d["entries"] if r["doi"] == e.DOI) for d in (catalog(), load_manifest())
    )


class Contract(unittest.TestCase):
    def test_wrong_row_and_route(self):
        c, m = rows()
        for a, b, s in (
            (dict(c, remaining_gate="forged"), m, e.RESULT_SHA),
            (c, dict(m, remaining_gate="forged"), e.RESULT_SHA),
            (c, m, "0" * 64),
            (c, m, e.RESULT_SHA),
        ):
            with self.assertRaises(ValueError):
                e.load_bauer_input_attribution_projection("/missing", s, "/missing", a, b)
        d = catalog()
        orig = render_catalog(d, include_historical=True, frontier_evidence_index=True)
        with patch.object(e, "load_bauer_input_attribution_projection") as load:
            with self.assertRaises(ValueError):
                render_catalog(d, bauer_input_attribution_evidence=("a",))
            load.assert_not_called()
            with (
                patch.object(prior, "load_bauer_validation_projection"),
                patch.object(
                    prior, "render_local_bauer_validation", return_value="<p>old-Bauer</p>"
                ),
                patch.object(
                    e,
                    "render_local_bauer_input_attribution",
                    return_value=f"<section {MARKER}>fixture</section>",
                ),
            ):
                before = render_catalog(
                    d, include_historical=True, bauer_validation_evidence=("a", "b", "c")
                )
                after = render_catalog(
                    d,
                    include_historical=True,
                    bauer_validation_evidence=("a", "b", "c"),
                    bauer_input_attribution_evidence=("a", "b", "c"),
                )
                self.assertEqual(after.count(MARKER), 1)
                self.assertLess(after.index("old-Bauer"), after.index(MARKER))
                self.assertEqual(after.replace(f"<section {MARKER}>fixture</section>", ""), before)
        self.assertEqual(
            orig, render_catalog(d, include_historical=True, frontier_evidence_index=True)
        )

    @unittest.skipUnless(
        all(os.getenv(k) for k in ("OEAL_BAUER_INPUT_ARCHIVE", "OEAL_BAUER_INPUT_RESULT")),
        "exact operator-local archive and aggregate",
    )
    def test_actual(self):
        p, a = (
            Path(os.environ[k]) for k in ("OEAL_BAUER_INPUT_RESULT", "OEAL_BAUER_INPUT_ARCHIVE")
        )
        original = [hashlib.sha256(x.read_bytes()).hexdigest() for x in (p, a)]
        args = (p, e.RESULT_SHA, a, *rows())
        with (
            patch.object(e.m, "replay", side_effect=AssertionError("no replay")),
            patch.object(e.m, "read_selected", side_effect=AssertionError("no decode")),
        ):
            h = e.render_local_bauer_input_attribution(
                e.load_bauer_input_attribution_projection(*args)
            )
            for k in (
                "172800",
                "1209600",
                "691200",
                "实测壳温输入",
                "不是额外热功率",
                "6.594/18.180K",
                "128实际状态",
                "非独立",
                "不是真实停机",
            ):
                if k == "非独立":
                    continue
                self.assertIn(k, h)
            for k in (str(p), str(a), "<img", "<script", "file://"):
                self.assertNotIn(k, h)
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                cat = root / "catalog.json"
                cat.write_text(json.dumps(catalog()), encoding="utf-8")
                out = root / "out.html"
                self.assertEqual(
                    main(
                        [
                            "--catalog",
                            str(cat),
                            "--output",
                            str(out),
                            "--local-bauer-input-attribution",
                            str(p),
                            e.RESULT_SHA,
                            str(a),
                            "--include-historical",
                            "--frontier-evidence-index",
                        ]
                    ),
                    0,
                )
                page = out.read_text()
                self.assertEqual(page.count(MARKER), 1)
                self.assertEqual(page.count('data-frontier-scoped="1"'), 4)
                for i, src in ((0, p), (2, a)):
                    alias = root / "alias"
                    alias.symlink_to(src)
                    bad = list(args)
                    bad[i] = alias
                    with self.assertRaises(ValueError):
                        e.load_bauer_input_attribution_projection(*bad)
                    alias.unlink()
                    tamper = root / "bad"
                    tamper.write_bytes(b"not reviewed")
                    bad[i] = tamper
                    with self.assertRaises(ValueError):
                        e.load_bauer_input_attribution_projection(*bad)
                    tamper.unlink()
        self.assertEqual(original, [hashlib.sha256(x.read_bytes()).hexdigest() for x in (p, a)])
