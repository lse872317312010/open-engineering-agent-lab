import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_frikha_modal_ports_evidence as e
from tools.workbench.paper_experiments import main, render_catalog

MARKER = 'data-local-evidence="frikha-modal-ports"'


def rows():
    return tuple(
        next(r for r in d["entries"] if r["doi"] == e.DOI) for d in (catalog(), load_manifest())
    )


class Contract(unittest.TestCase):
    def test_identity_and_route(self):
        c, m = rows()
        for a, b, s in (
            (dict(c, remaining_gate="forged"), m, e.RESULT_SHA),
            (c, dict(m, remaining_gate="forged"), e.RESULT_SHA),
            (c, m, "0" * 64),
            (c, m, e.RESULT_SHA),
        ):
            with self.assertRaises(ValueError):
                e.load_frikha_modal_ports_projection("/missing", s, a, b)
        d = catalog()
        original = render_catalog(d, include_historical=True)
        self.assertNotIn(MARKER, original)
        with patch.object(e, "load_frikha_modal_ports_projection") as load:
            with self.assertRaises(ValueError):
                render_catalog(d, frikha_modal_ports_evidence=("a",))
            load.assert_not_called()
            with patch.object(
                e,
                "render_local_frikha_modal_ports",
                return_value=f"<section {MARKER}>fixture</section>",
            ):
                h = render_catalog(
                    d, include_historical=True, frikha_modal_ports_evidence=("a", "b")
                )
                self.assertEqual(h.count(MARKER), 1)
                load.assert_called_once_with("a", "b", c, m)
        from tools.workbench import paper_frikha_dq_sampled_evidence as old
        with patch.object(old, "load_frikha_dq_sampled_projection"), patch.object(
            old, "render_local_frikha_dq_sampled", return_value="<section>old-frikha</section>"
        ), patch.object(e, "load_frikha_modal_ports_projection"), patch.object(
            e, "render_local_frikha_modal_ports", return_value=f"<section {MARKER}>new</section>"
        ):
            joined = render_catalog(
                d, frikha_dq_evidence=("a","b","c"), frikha_modal_ports_evidence=("a","b")
            )
            self.assertEqual(joined.count("old-frikha"), 1)
            self.assertEqual(joined.count(MARKER), 1)
            self.assertLess(joined.index("old-frikha"), joined.index(MARKER))
        self.assertEqual(original, render_catalog(d, include_historical=True))

    @unittest.skipUnless(os.getenv("OEAL_FRIKHA_MODAL_RESULT"), "exact private aggregate")
    def test_actual(self):
        p = Path(os.environ["OEAL_FRIKHA_MODAL_RESULT"])
        original = hashlib.sha256(p.read_bytes()).hexdigest()
        args = (p, e.RESULT_SHA, *rows())
        with patch("benchmarks.frikha_modal_ports.run", side_effect=AssertionError("no replay")):
            h = e.render_local_frikha_modal_ports(
                e.load_frikha_modal_ports_projection(*args)
            )
            for token in (
                "条件L",
                "非实测泄漏电感",
                "不覆盖原文",
                "两个独立组共模",
                "单位电压灵敏度",
                "未取得实际PDF",
                "不代表作者",
            ):
                self.assertIn(token, h)
            for token in (str(p), "file://", "<img", "<script"):
                self.assertNotIn(token, h)
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                cat = root / "catalog.json"
                cat.write_text(json.dumps(catalog()), encoding="utf-8")
                output = root / "out.html"
                cli = [
                    "--catalog",
                    str(cat),
                    "--output",
                    str(output),
                    "--include-historical",
                    "--frontier-evidence-index",
                    "--local-frikha-modal-ports",
                    str(p),
                    e.RESULT_SHA,
                ]
                self.assertEqual(main(cli), 0)
                h = output.read_text()
                self.assertEqual(h.count(MARKER), 1)
                self.assertEqual(h.count('data-frontier-scoped="1"'), 2)
                alias = root / "alias"
                alias.symlink_to(p)
                with self.assertRaises(ValueError):
                    e.load_frikha_modal_ports_projection(alias, *args[1:])
                alias.unlink()
                bad = root / "bad"
                b = bytearray(p.read_bytes())
                b[10] ^= 1
                bad.write_bytes(b)
                with self.assertRaises(ValueError):
                    e.load_frikha_modal_ports_projection(bad, *args[1:])
        self.assertEqual(original, hashlib.sha256(p.read_bytes()).hexdigest())
