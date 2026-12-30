import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog
from tools.workbench import paper_haddadin_fig6_momentum_evidence as e
from tools.workbench.paper_experiments import main, render_catalog

MARKER = 'data-local-evidence="haddadin-fig6-momentum"'


def row():
    return next(x for x in classic_inventory()[0] if x["id"] == "8.1")


class Contract(unittest.TestCase):
    def test_wrong_row_and_missing(self):
        for r, d in (
            (dict(row(), hardware_gate="verified"), e.RESULT_SHA),
            (row(), "0" * 64),
            (row(), e.RESULT_SHA),
        ):
            with self.assertRaises(ValueError):
                e.load_haddadin_fig6_momentum_projection("/missing", d, "/missing", r)

    def test_default_and_missing_historical(self):
        d = catalog()
        with patch.object(e, "load_haddadin_fig6_momentum_projection") as load:
            before = render_catalog(d, include_historical=True)
            load.assert_not_called()
            self.assertNotIn(MARKER, before)
            with self.assertRaises(ValueError):
                render_catalog(d, haddadin_fig6_momentum_evidence=("x", "y", "z"))
            load.assert_not_called()
            with self.assertRaises(ValueError):
                render_catalog(d, include_historical=True, haddadin_fig6_momentum_evidence=("x",))
            load.assert_not_called()
            load.return_value = {}
            with patch.object(
                e,
                "render_local_haddadin_fig6_momentum",
                return_value=f"<section {MARKER}>fixture</section>",
            ):
                h = render_catalog(
                    d, include_historical=True, haddadin_fig6_momentum_evidence=("x", "y", "z")
                )
                load.assert_called_once_with("x", "y", "z", row())
                self.assertEqual(h.count(MARKER), 1)
                self.assertIn("1800原生记录", h)
            self.assertEqual(before, render_catalog(d, include_historical=True))

    @unittest.skipUnless(
        os.getenv("OEAL_HADDADIN_ARCHIVE") and os.getenv("OEAL_HADDADIN_RESULT"),
        "exact private source/result required",
    )
    def test_actual(self):
        result = Path(os.environ["OEAL_HADDADIN_RESULT"])
        archive = Path(os.environ["OEAL_HADDADIN_ARCHIVE"])
        original = (
            hashlib.sha256(result.read_bytes()).hexdigest(),
            hashlib.sha256(archive.read_bytes()).hexdigest(),
        )
        with patch.object(e.m, "replay", side_effect=AssertionError("no source science replay")):
            args = result, e.RESULT_SHA, archive, row()
            h = e.render_local_haddadin_fig6_momentum(
                e.load_haddadin_fig6_momentum_projection(*args)
            )
            self.assertEqual(
                h,
                e.render_local_haddadin_fig6_momentum(
                    e.load_haddadin_fig6_momentum_projection(*args)
                ),
            )
            for t in ("34/34", "4/34", "16/34", "2/34", "不是作者采集", "非顶部", "不晋升科学状态"):
                self.assertIn(t, h)
            for t in (str(result), str(archive), "<script", "<img", "<svg", "file://"):
                self.assertNotIn(t, h)
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp)
                cat = p / "catalog.json"
                cat.write_text(json.dumps(catalog()), encoding="utf-8")
                out = p / "page.html"
                option = str(result), e.RESULT_SHA, str(archive)
                with self.assertRaises(ValueError):
                    main(
                        [
                            "--catalog",
                            str(cat),
                            "--output",
                            str(out),
                            "--local-haddadin-fig6-momentum",
                            *option,
                        ]
                    )
                self.assertFalse(out.exists())
                self.assertEqual(
                    main(
                        [
                            "--catalog",
                            str(cat),
                            "--output",
                            str(out),
                            "--include-historical",
                            "--local-haddadin-fig6-momentum",
                            *option,
                        ]
                    ),
                    0,
                )
                self.assertEqual(out.read_text().count(MARKER), 1)
                for i, src in ((0, result), (2, archive)):
                    alias = p / "linked"
                    alias.symlink_to(src)
                    bad = list(args)
                    bad[i] = alias
                    with self.assertRaises(ValueError):
                        e.load_haddadin_fig6_momentum_projection(*bad)
                    alias.unlink()
                    bad[i] = p / "missing"
                    with self.assertRaises(ValueError):
                        e.load_haddadin_fig6_momentum_projection(*bad)
                    altered = p / "altered"
                    raw = bytearray(src.read_bytes())
                    raw[len(raw) // 2] ^= 1
                    altered.write_bytes(raw)
                    bad[i] = altered
                    with self.assertRaises(ValueError):
                        e.load_haddadin_fig6_momentum_projection(*bad)
                    altered.unlink()
        self.assertEqual(
            original,
            (
                hashlib.sha256(result.read_bytes()).hexdigest(),
                hashlib.sha256(archive.read_bytes()).hexdigest(),
            ),
        )
