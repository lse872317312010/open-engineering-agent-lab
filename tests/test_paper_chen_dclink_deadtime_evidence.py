import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_chen_dclink_deadtime_evidence as panel

FIXTURE=os.environ.get("OEAL_CHEN_DCLINK_EVIDENCE_ROOT")


@unittest.skipUnless(FIXTURE,"operator-local reviewed receipt absent")
class ChenDclinkEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for name in ("receipt.json","result.json"):
            shutil.copyfile(Path(FIXTURE)/name,self.root/name)

    def test_actual_derived_summary_only(self):
        with patch.object(panel.source,"checked_pdf",side_effect=AssertionError("no source")), \
                patch.object(panel.source,"native_aperture",
                             side_effect=AssertionError("no replay")), \
                patch.object(panel.source,"compiled_equations",
                             side_effect=AssertionError("no model")):
            view=panel.load_chen_dclink_deadtime_projection(self.root)
            html=panel.render_local_chen_dclink_deadtime(view)
        for word in ("1.224745","36项中26项","972","7776","846","126","216","2.729e-08",
                     "1.475893","0.000197","1.479508","0.019052","0.018074","未执行",
                     "不是已知DC母线","不推断作者错误","2.04"):
            self.assertIn(word,html)
        self.assertEqual(len(view["rows"]),33)
        self.assertEqual(len(view["t2"]),6)
        self.assertEqual(len(view["t4"]),6)
        self.assertNotIn(str(self.root),html)
        self.assertNotIn("source.pdf",html)
        self.assertNotIn("<img",html)
        self.assertNotIn("actual_idc_a",html)

    def test_reject_mutated_linked_untrusted(self):
        for name in ("result.json","receipt.json"):
            p=self.root/name
            raw=p.read_bytes()
            p.write_bytes(raw[:-1]+b"x")
            with self.assertRaisesRegex(ValueError,"identity"):
                panel.load_chen_dclink_deadtime_projection(self.root)
            p.write_bytes(raw)
        p=self.root/"receipt.json"
        p.unlink()
        p.symlink_to(Path(FIXTURE).resolve()/"receipt.json")
        with self.assertRaisesRegex(ValueError,"linked"):
            panel.load_chen_dclink_deadtime_projection(self.root)
        with self.assertRaisesRegex(ValueError,"untrusted"):
            panel.load_chen_dclink_deadtime_projection(self.root,"0"*64)


if __name__=="__main__":
    unittest.main()
