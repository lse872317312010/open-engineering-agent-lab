import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog
from tools.workbench import paper_zhu_observed_ports_evidence as e
from tools.workbench.paper_experiments import main, render_catalog

MARKER = 'data-local-evidence="zhu-observed-ports"'


def row():
    return next(r for r in inventory()[0] if r["doi"] == e.DOI)


class Contract(unittest.TestCase):
    def test_identity_and_route(self):
        h = row()
        for v, s in ((dict(h, scope="controller"), e.RESULT_SHA), (h, "0" * 64), (h, e.RESULT_SHA)):
            with self.assertRaises(ValueError):
                e.load_zhu_observed_ports_projection("/missing", s, v)
        d = catalog()
        self.assertFalse(any(x["doi"] == e.DOI for x in d["entries"]))
        orig = render_catalog(d, include_historical=True, frontier_evidence_index=True)
        with patch.object(e, "load_zhu_observed_ports_projection") as load:
            for kw in (
                dict(zhu_observed_ports_evidence=("a", "b")),
                dict(include_historical=True, zhu_observed_ports_evidence=("a",)),
            ):
                with self.assertRaises(ValueError):
                    render_catalog(d, **kw)
            load.assert_not_called()
            marker = f"<section {MARKER}>fixture</section>"
            with patch.object(e, "render_local_zhu_observed_ports", return_value=marker):
                h = render_catalog(
                    d,
                    include_historical=True,
                    frontier_evidence_index=True,
                    zhu_observed_ports_evidence=("a", "b"),
                )
                load.assert_called_once_with("a", "b", row())
                self.assertEqual(h.count(MARKER), 1)
                self.assertEqual(h.count('data-frontier-scoped="1"'), 0)
        self.assertEqual(
            orig, render_catalog(d, include_historical=True, frontier_evidence_index=True)
        )

    @unittest.skipUnless(os.getenv("OEAL_ZHU_PORTS_RESULT"), "exact private aggregate")
    def test_actual(self):
        p = Path(os.environ["OEAL_ZHU_PORTS_RESULT"])
        original = hashlib.sha256(p.read_bytes()).hexdigest()
        args = (p, e.RESULT_SHA, row())
        with patch.object(e.m, "replay", side_effect=AssertionError("no replay")):
            h = e.render_local_zhu_observed_ports(e.load_zhu_observed_ports_projection(*args))
            for token in (
                "仅R、Lq可辨",
                "0.30/0.15/0.15/0.15V",
                "独立实测电磁转矩",
                "Ld−Lq",
                "不是额外传感器",
                "5组显式",
            ):
                self.assertIn(token, h)
            for token in (str(p), "<img", "<script", "file://"):
                self.assertNotIn(token, h)
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                cat = root / "catalog.json"
                cat.write_text(json.dumps(catalog()), encoding="utf-8")
                out = root / "out.html"
                cli = [
                    "--catalog",
                    str(cat),
                    "--output",
                    str(out),
                    "--local-zhu-observed-ports",
                    str(p),
                    e.RESULT_SHA,
                ]
                with self.assertRaises(ValueError):
                    main(cli)
                self.assertFalse(out.exists())
                self.assertEqual(
                    main([*cli, "--include-historical", "--frontier-evidence-index"]), 0
                )
                self.assertEqual(out.read_text().count(MARKER), 1)
                alias = root / "alias"
                alias.symlink_to(p)
                with self.assertRaises(ValueError):
                    e.load_zhu_observed_ports_projection(alias, *args[1:])
                alias.unlink()
                q = root / "tamper"
                b = bytearray(p.read_bytes())
                b[10] ^= 1
                q.write_bytes(b)
                with self.assertRaises(ValueError):
                    e.load_zhu_observed_ports_projection(q, *args[1:])
        self.assertEqual(original, hashlib.sha256(p.read_bytes()).hexdigest())
