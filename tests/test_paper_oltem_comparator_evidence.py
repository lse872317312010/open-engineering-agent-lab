"""OLTEM comparator private panel, strict reviewed assets even without Pillow."""
import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_oltem_comparator_evidence as p

KEYS = ("OEAL_OLTEM_COMPARATOR_RESULT", "OEAL_OLTEM_PDF", "OEAL_OLTEM_DATA", "OEAL_OLTEM_PRIOR")
LOCAL = all(os.getenv(k) for k in KEYS)


def rows():
    return (
        next(v for v in inventory()[0] if v["doi"] == p.DOI),
        next(v for v in load_manifest()["entries"] if v["doi"] == p.DOI),
    )


def assets():
    return tuple(Path(os.environ[k]).absolute() for k in KEYS)


class OLTEMComparatorPanelTests(unittest.TestCase):
    def test_raw_bind(self):
        h, c = rows()
        p._bind(h, c)
        with self.assertRaises(ValueError):
            p._bind(h, next(v for v in catalog()["entries"] if v["doi"] == p.DOI))
        with self.assertRaises(ValueError):
            p.load_oltem_comparator_projection("", "0"*64, "", "", "", h, c)
        h["group"] = "A"
        with self.assertRaises(ValueError):
            p._bind(h, c)

    @unittest.skipUnless(LOCAL, "reviewed private local source and result absent")
    def test_display_and_scope(self):
        rc, pdf, csv, previous = assets()
        h, c = rows()
        v = p.load_oltem_comparator_projection(rc, p.RESULT_SHA, pdf, csv, previous, h, c)
        html = p.render_local_oltem_comparator(v)
        self.assertEqual(html, p.render_local_oltem_comparator(v))
        for needle in (
            "69组", "1,330,816", "243组", "60/62/74", "24/24", "6.3°C²", "Table3单位°C",
            "4.041", "5.728", "不宣称完整论文或硬件验收", p.RESULT_SHA,
        ):
            self.assertIn(needle, html)
        for needle in (*map(str, assets()), "<script", "<img", "file://", "data:image"):
            self.assertNotIn(needle, html)
        for key in (
            "author_training_split_known", "author_weights_available",
            "exact_source_samples_or_metric_aperture_verified",
            "full_paper_acceptance", "hardware_acceptance",
        ):
            r = copy.deepcopy(v)
            r[key] = True
            with self.assertRaises(ValueError):
                p._validate(r)
        r = copy.deepcopy(v)
        r["source_comparator_results"][2]["max_abs_pm_printed_unit"] = "C"
        with self.assertRaises(ValueError):
            p._validate(r)

    @unittest.skipUnless(LOCAL, "reviewed private local source and result absent")
    def test_tamper_and_links(self):
        rc, pdf, csv, previous = assets()
        h, c = rows()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            # Result mutation same length, strict reviewed digest.
            tampered = root/"result.json"
            raw = rc.read_bytes()
            tampered.write_bytes(raw[:-1]+b"x")
            with self.assertRaises(ValueError):
                p.load_oltem_comparator_projection(
                    tampered, p.RESULT_SHA, pdf, csv, previous, h, c,
                )
            for target, size, digest in (
                (pdf, p.source.prior.PDF_BYTES, p.source.prior.PDF_SHA),
                (csv, 300061411, p.source.data_reader.DATA_SHA256),
                (previous, 248128, p.source.PRIOR_RESULT),
            ):
                lnk = root/"link"
                lnk.symlink_to(target)
                with self.assertRaises(ValueError):
                    p._file_digest(lnk, size, digest)
                lnk.unlink()
            with self.assertRaises(ValueError):
                p._file_digest(previous, 248128, "0"*64)
