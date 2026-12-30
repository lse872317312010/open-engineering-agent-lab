import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench.paper_liu_source_test4_evidence import (
    DOI,
    RESULTS,
    load_liu_source_test4_projection,
    render_local_liu_source_test4,
)

PDF = os.getenv("OEAL_LIU_TEST4_PDF")
DIRECTORY = os.getenv("OEAL_LIU_TEST4_DIR")


def row():
    return next(r for r in load_manifest()["entries"] if r["doi"] == DOI)


def args():
    return (
        {law: Path(DIRECTORY) / f"wave119-liu-test4-{law}.json" for law in RESULTS},
        {law: v[0] for law, v in RESULTS.items()},
        PDF,
        row(),
    )


class TestPanel(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_liu_source_test4_projection({}, {}, None, {})

    @unittest.skipUnless(PDF and DIRECTORY, "exact private result set required")
    def test_actual(self):
        p = load_liu_source_test4_projection(*args())
        self.assertEqual(len(p["rows"]), 3)
        s = render_local_liu_source_test4(p)
        for x in (
            "11,400,000",
            "0.468555",
            "2.067885",
            "7245",
            "a4&gt;",
            "13–15s",
            "13–19s",
            "0.470995",
            "±0.35",
            "±0.60",
            "35.700",
        ):
            self.assertIn(x, s)
        for x in (PDF, DIRECTORY, "<img", "<script", "file://"):
            self.assertNotIn(x, s)

    @unittest.skipUnless(PDF and DIRECTORY, "exact private result set required")
    def test_tamper_private_copy(self):
        files, shas, pdf, r = args()
        with tempfile.TemporaryDirectory() as d:
            q = Path(d) / "bad.json"
            raw = files["modified"].read_bytes()
            q.write_bytes(raw.replace(b'"full_acceptance": false', b'"full_acceptance": true '))
            f = dict(files, modified=q)
            with self.assertRaises(ValueError):
                load_liu_source_test4_projection(f, shas, pdf, r)
            self.assertEqual(files["modified"].read_bytes(), raw)
        r["entrypoint"] = {}
        with self.assertRaises(ValueError):
            load_liu_source_test4_projection(files, shas, pdf, r)
