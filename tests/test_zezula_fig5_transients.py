import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import zezula_fig5_transients as z


class ZezulaTransientDisplay(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaisesRegex(ValueError,"exact unlinked"):
            z.source(Path(__file__))

    def test_piecewise_integral_and_gap(self):
        # Triangular residual on [0,1], a missing measured span [1,2].
        measure=[(0.,1.,0.,0.),(2.,3.,0.,0.)]
        euler=[(0.,3.,0.,3.)]
        derived=[(0.,3.,0.,0.)]
        a,b=z.common_rows([measure,euler,derived],0.,3.)
        length,rms,ref,bias=z.quadratic_rms(a)
        self.assertEqual(length,2.)
        self.assertAlmostEqual(rms,math.sqrt(10/3))
        self.assertAlmostEqual(ref,rms)
        self.assertAlmostEqual(bias,-1.5)
        self.assertEqual(z.quadratic_rms(b),(2.,0.,0.,0.))
        with self.assertRaisesRegex(ValueError,"no common"):
            z.quadratic_rms([])
        with self.assertRaises(ValueError):
            z.quadratic_rms([(0.,0.,1.,1.)])
        self.assertEqual(z.bound(0,1.,10.,1.)[0],0.)
        self.assertGreater(z.bound(3.,1.,10.,2.)[1],z.bound(3.,1.,10.,1.)[1])

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            p=root/"out"
            p.symlink_to(root/"missing")
            with patch.object(z,"run",return_value={"n":1}) as run:
                with self.assertRaises(FileExistsError):
                    z.publish(root/"source",p)
                run.assert_not_called()
                p.unlink()
                real_link=os.link

                def race(a,b,**kw):
                    p.symlink_to(root/"missing")
                    return real_link(a,b,**kw)

                with patch.object(z.os,"link",side_effect=race):
                    with self.assertRaises(FileExistsError):
                        z.publish(root/"source",p)
                self.assertTrue(p.is_symlink())
                self.assertFalse(list(root.glob(".zezula-stage-*")))
                p.unlink()
                with patch.object(z.os,"fsync",side_effect=OSError("disk")):
                    with self.assertRaises(OSError):
                        z.publish(root/"source",p)
                self.assertFalse(list(root.iterdir()))
                z.publish(root/"source",p)
            self.assertEqual(p.read_text(),'{\n  "n": 1\n}\n')

    @unittest.skipUnless(os.getenv("OEAL_ZEZULA_FIG5_PDF"),"exact operator-local preprint required")
    def test_actual_pdf_identity(self):
        raw=z.source(os.environ["OEAL_ZEZULA_FIG5_PDF"])
        self.assertEqual(len(raw),z.SOURCE_BYTES)
        self.assertEqual(z.sha(raw),z.SOURCE_SHA)

    @unittest.skipUnless(importlib.util.find_spec("fitz"),"optional PyMuPDF decoder required")
    @unittest.skipUnless(os.getenv("OEAL_ZEZULA_FIG5_PDF"),"exact operator-local preprint required")
    def test_actual_figure(self):
        r=z.run(os.environ["OEAL_ZEZULA_FIG5_PDF"])
        self.assertEqual(len(r["rows"]),32)
        self.assertEqual(len(r["inventories"]),8)
        self.assertEqual(sum(x["paths"] for p in r["inventories"] for x in p["paths"]),25)
        self.assertEqual(sum(x["primary_derived_lower"] for x in r["rows"]),16)
        self.assertEqual(sum(x["wide_derived_lower"] for x in r["rows"]),14)
        self.assertGreater(min(x["common_coverage"] for x in r["rows"]),.989)
        self.assertLess(min(x["common_coverage"] for x in r["rows"]),.991)
        self.assertLess(max(q["independent_quadrature_difference"] for x in r["rows"]
                            for q in x["comparisons"]),1e-14)
        self.assertEqual(r["source_data_raw_rows"],0)
        self.assertFalse(r["source_data_pending"]["raw_bytes_acquired"])
        rows={(x["condition"],x["port"],x["window"]):x for x in r["rows"]}
        q=rows["velocity","iq","post"]
        self.assertAlmostEqual(q["comparisons"][0]["center_rms"],.539269,places=6)
        self.assertTrue(q["wide_derived_lower"])
        self.assertFalse(rows["velocity","if","post"]["primary_derived_lower"])
        self.assertFalse(rows["load","Te","post"]["primary_derived_lower"])
        self.assertTrue(rows["load","id","post"]["wide_derived_lower"])
        q=rows["load","if","pre"]
        self.assertEqual(q["comparisons"][0]["center_rms"],q["comparisons"][1]["center_rms"])


if __name__=="__main__":
    unittest.main()
