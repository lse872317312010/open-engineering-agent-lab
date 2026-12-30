"""TNN private protocol panel exact reviewed asset checks."""
import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_tnn_source_protocol_evidence as p

KEYS = ("OEAL_TNN_PROTOCOL_RESULT", "OEAL_TNN_TORCH", "OEAL_TNN_TF", "OEAL_TNN_CSV")
LOCAL = all(os.getenv(k) for k in KEYS)


def rows():
    return (
        next(v for v in inventory()[0] if v["doi"] == p.DOI),
        next(v for v in load_manifest()["entries"] if v["doi"] == p.DOI),
    )


def assets():
    return tuple(Path(os.environ[k]).absolute() for k in KEYS)


class TNNSourceProtocolPanelTests(unittest.TestCase):
    def test_raw_bind(self):
        h, c = rows()
        p._bind(h, c)
        with self.assertRaises(ValueError):
            p._bind(h, next(v for v in catalog()["entries"] if v["doi"] == p.DOI))
        with self.assertRaises(ValueError):
            p.load_tnn_source_protocol_projection("", "0"*64, "", "", "", h, c)
        h["group"] = "A"
        with self.assertRaises(ValueError):
            p._bind(h, c)

    @unittest.skipUnless(LOCAL, "exact reviewed private assets absent")
    def test_display_and_scope(self):
        res, tor, tf, csv = assets()
        h, c = rows()
        r = p.load_tnn_source_protocol_projection(res, p.RESULT_SHA, tor, tf, csv, h, c)
        html = p.render_local_tnn_source_protocol(r)
        self.assertEqual(html, p.render_local_tnn_source_protocol(r))
        for s in (
            "精确PDF哈希门槛仍待完成", "60/62/74", "0/6", "不能推断性能偏差",
            "6000.01513671875", "5999.966796875", "1227", "1233488", p.RESULT_SHA,
            "零基epoch75", "无作者模型权重",
        ):
            self.assertIn(s, html)
        for s in (*map(str, assets()), "<script", "<img", "file://", "data:image"):
            self.assertNotIn(s, html)
        for k in ("article_local_pdf_bytes_verified", "author_weights_available",
                  "author_notebooks_executed", "author_article_training_reproduced",
                  "full_paper_acceptance", "hardware_acceptance"):
            v = copy.deepcopy(r)
            v[k] = True
            with self.assertRaises(ValueError):
                p._validate(v)
        v = copy.deepcopy(r)
        v["actual_measured_protocol"]["demo_effective_test_scale_changes"] = 1
        with self.assertRaises(ValueError):
            p._validate(v)

    @unittest.skipUnless(LOCAL, "exact reviewed private assets absent")
    def test_tamper_and_links(self):
        res, tor, tf, csv = assets()
        h, c = rows()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            q = root/"result"
            q.write_bytes(res.read_bytes()[:-1]+b"x")
            with self.assertRaises(ValueError):
                p.load_tnn_source_protocol_projection(q, p.RESULT_SHA, tor, tf, csv, h, c)
            for n, src in (("pytorch", tor), ("tensorflow", tf)):
                q = root/"notebook"
                q.symlink_to(src)
                with self.assertRaises(ValueError):
                    p.source.exact(q, *p.source.NOTEBOOKS[n])
                q.unlink()
            q = root/"csv"
            q.symlink_to(csv)
            with self.assertRaises(ValueError):
                p._data_digest(q)
