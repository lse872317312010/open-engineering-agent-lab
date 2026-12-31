import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_brescia_voltage_bounds_evidence as e
from tools.workbench.paper_experiments import main, render_catalog

MARKER = 'data-local-evidence="brescia-voltage-bounds"'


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
                e.load_brescia_voltage_bounds_projection("/missing", s, a, b)
        d = catalog()
        original = render_catalog(d, include_historical=True)
        self.assertNotIn(MARKER, original)
        with patch.object(e, "load_brescia_voltage_bounds_projection") as load:
            with self.assertRaises(ValueError):
                render_catalog(d, brescia_voltage_bounds_evidence=("a",))
            load.assert_not_called()
            with patch.object(
                e,
                "render_local_brescia_voltage_bounds",
                return_value=f"<section {MARKER}>fixture</section>",
            ):
                h = render_catalog(
                    d, include_historical=True, brescia_voltage_bounds_evidence=("a", "b")
                )
                self.assertEqual(h.count(MARKER), 1)
                load.assert_called_once_with("a", "b", c, m)
        self.assertEqual(original, render_catalog(d, include_historical=True))

    @unittest.skipUnless(os.getenv("OEAL_BRESCIA_VOLTAGE_RESULT"), "exact private aggregate")
    def test_actual(self):
        p = Path(os.environ["OEAL_BRESCIA_VOLTAGE_RESULT"])
        original = hashlib.sha256(p.read_bytes()).hexdigest()
        args = (p, e.RESULT_SHA, *rows())
        with patch.object(e.m, "replay", side_effect=AssertionError("no replay")):
            h = e.render_local_brescia_voltage_bounds(
                e.load_brescia_voltage_bounds_projection(*args)
            )
            for token in (
                "42通过",
                "多接纳26",
                "42中36",
                "272独立",
                ".9、1.1拒绝",
                "未取得实际PDF",
                "非作者",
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
                    "--local-brescia-voltage-bounds",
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
                    e.load_brescia_voltage_bounds_projection(alias, *args[1:])
                alias.unlink()
                bad = root / "bad"
                b = bytearray(p.read_bytes())
                b[10] ^= 1
                bad.write_bytes(b)
                with self.assertRaises(ValueError):
                    e.load_brescia_voltage_bounds_projection(bad, *args[1:])
        self.assertEqual(original, hashlib.sha256(p.read_bytes()).hexdigest())
