import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_xiang_vector_source_evidence as panel

FIXTURE=os.environ.get("OEAL_XIANG_VECTOR_EVIDENCE_ROOT")


@unittest.skipUnless(FIXTURE,"operator-local reviewed receipt absent")
class XiangVectorEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for name in ("receipt.json","result.json"):
            shutil.copyfile(Path(FIXTURE)/name,self.root/name)

    def test_actual_derived_summary_only(self):
        with patch.object(panel.source,"checked_source",side_effect=AssertionError("no source")), \
                patch.object(panel.source,"spectrum",side_effect=AssertionError("no paths")), \
                patch.object(panel.source,"compiled_terms",side_effect=AssertionError("no model")):
            view=panel.load_xiang_vector_source_projection(self.root)
            html=panel.render_local_xiang_vector_source(view)
        for word in ("9.2817","3.5905","0.3005","0.3626","0.03","35.54","47.57","61.33",
                     "71.47","0.1452","0.1480","0.05599","0.04800","0.041","不推断作者错误"):
            self.assertIn(word,html)
        self.assertEqual(html.count("<td>未决</td>"),1)
        self.assertNotIn(str(self.root),html)
        self.assertNotIn("source.pdf",html)
        self.assertNotIn("<img",html)
        self.assertNotIn("vertex_count",html)

    def test_reject_mutated_linked_untrusted(self):
        for name in ("result.json","receipt.json"):
            p=self.root/name
            raw=p.read_bytes()
            p.write_bytes(raw[:-1]+b"x")
            with self.assertRaisesRegex(ValueError,"identity"):
                panel.load_xiang_vector_source_projection(self.root)
            p.write_bytes(raw)
        p=self.root/"receipt.json"
        p.unlink()
        p.symlink_to(Path(FIXTURE).resolve()/"receipt.json")
        with self.assertRaisesRegex(ValueError,"linked"):
            panel.load_xiang_vector_source_projection(self.root)
        with self.assertRaisesRegex(ValueError,"untrusted"):
            panel.load_xiang_vector_source_projection(self.root,"0"*64)


if __name__=="__main__":
    unittest.main()
