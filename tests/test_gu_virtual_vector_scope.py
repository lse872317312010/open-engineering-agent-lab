"""Geometric literal-vs-reference and native hold negative tests."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from benchmarks import gu_virtual_vector_scope as m


class GuVirtualVectorTests(unittest.TestCase):
    def test_geometry_and_ties(self):
        x=m.search_witness()
        self.assertEqual(x["physical_unique_vectors"],25)
        self.assertEqual(x["references"],588)
        self.assertLess(x["affine_identity_max_a"],1e-12)
        self.assertAlmostEqual(x["literal_identity_max_a"],.8)
        self.assertAlmostEqual(x["literal_even_voltage_error_v"],100.)
        self.assertEqual([r["physical_argmin_misses"] for r in x["cases"]],[0,138,142])
        self.assertEqual([r["partial_nonoptimal_ties"] for r in x["cases"]],[0,48,0])
        self.assertEqual([r["source_equilibrium_argmin_misses"] for r in x["cases"]],[0,12,14])
        for r in x["cases"]:
            self.assertEqual(sum(r["counts"].values()),588)
            self.assertEqual(r["counts"]["outside_hexagon"],6)
            self.assertEqual(r["source_equilibrium_resolved"],36)
        self.assertEqual(m.search(0j)["status"],"sector_tie")
        self.assertEqual(m.search(1.01+0j)["status"],"outside_hexagon")
        self.assertEqual(m.search(.2+.1j)["evaluated"],7)
        with self.assertRaises(ValueError):
            m.search(.2+.1j,ratio=0.)
        with self.assertRaises(ValueError):
            m.search(complex(float("nan"),0))

    def test_native_exact_endpoint_and_domain(self):
        r=m.pulse_witness()
        self.assertEqual(len(r),108)
        self.assertEqual(sum(len(a["patterns"]) for a in r),432)
        self.assertEqual(sum(x["segments"] for a in r for x in a["patterns"])+len(r),1260)
        self.assertLess(max(x["native_reference_max_a"] for a in r for x in a["patterns"]),1e-10)
        two=[a["patterns"] for a in r if len(a["label"])==2]
        self.assertEqual(len(two),72)
        for sy,ab,ba in two:
            self.assertLess(abs(sy["endpoint_delta_torque_nm"]),abs(ab["endpoint_delta_torque_nm"]))
            self.assertLess(abs(sy["endpoint_delta_torque_nm"]),abs(ba["endpoint_delta_torque_nm"]))
        self.assertGreater(max(abs(a[0]["endpoint_delta_torque_nm"]) for a in two),1e-7)
        span=max(max(x["endpoint_delta_torque_nm"] for x in a["patterns"])-
                 min(x["endpoint_delta_torque_nm"] for x in a["patterns"])
                 for a in r if len(a["label"])==3)
        self.assertGreater(span,.003)
        for sequence in ((),((0j,-.5),(1j,1.5)),((0j,.9),),((2+0j,1.),)):
            with self.assertRaises(ValueError):
                m.held(sequence,0.)
        with self.assertRaises(ValueError):
            m.held(((0j,1.),),float("nan"))

    def test_atomic_guard_and_short_write(self):
        with tempfile.TemporaryDirectory() as d:
            td=Path(d).resolve()
            source=td/"source"
            source.mkdir()
            pdf=source/"bad.pdf"
            pdf.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.verify_source(pdf)
            with self.assertRaises(ValueError):
                m.publish(pdf,source/"result.json")
            out=td/"result.json"
            with patch.object(m,"run",return_value={"placeholder":1}):
                m.publish(pdf,out)
                first=out.read_bytes()
                m.publish(pdf,out,verify_only=True)
                with self.assertRaises(FileExistsError):
                    m.publish(pdf,out)
                self.assertEqual(out.read_bytes(),first)
                link=td/"link.json"
                link.symlink_to(out)
                with self.assertRaises(FileExistsError):
                    m.publish(pdf,link)
                with self.assertRaises(ValueError):
                    m.publish(pdf,link,verify_only=True)
                denied=td/"new.json"
                mock=Mock()
                mock.write.return_value=1
                with self.assertRaisesRegex(OSError,"short"):
                    m.stage_bytes(mock,b"more")
                mock.flush.assert_not_called()
                for fn in ("stage_bytes",):
                    with patch.object(m,fn,side_effect=OSError("stage failure")):
                        with self.assertRaises(OSError):
                            m.publish(pdf,denied)
                with patch.object(m.os,"link",side_effect=OSError("collision")):
                    with self.assertRaises(OSError):
                        m.publish(pdf,denied)
                self.assertFalse(denied.exists())
                self.assertEqual(list(td.glob(".gu-virtual-stage-*")),[])
                out.write_bytes(b"tamper")
                with self.assertRaises(ValueError):
                    m.publish(pdf,out,verify_only=True)

    def test_actual_source_and_replay(self):
        pdf=os.getenv("OEAL_GU_VIRTUAL_PDF")
        if not pdf or not shutil.which("pdftotext"):
            self.skipTest("operator-local exact PDF/tool unavailable")
        r=m.run(Path(pdf))
        self.assertEqual(r["source_text_pages9_15_sha256"],m.TEXT_SHA)
        self.assertEqual(len(r["source_scalars"]),7)
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
        path=os.getenv("OEAL_GU_VIRTUAL_RESULT")
        if path:
            self.assertEqual(json.loads(Path(path).read_bytes()),json.loads(json.dumps(r)))
