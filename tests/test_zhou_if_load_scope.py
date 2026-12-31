"""Zhou scoped table, source-coordinate model, bounded reference and publication guards."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from benchmarks import zhou_if_load_scope as m


class ZhouIFLoadTests(unittest.TestCase):
    def test_table_conventions_and_ideal_barrier(self):
        rows=m.table_witness()
        self.assertEqual(len(rows),6)
        self.assertTrue(rows[1]["source_lost_sync"])
        a=rows[4]["conditional_pairs"][1]
        self.assertGreater(a["paired_norm_interval_a"][0],15.)
        self.assertTrue(a["conditional_peak_cap_excluded"])
        self.assertTrue(a["rms_cap_as_peak_includes"])
        self.assertAlmostEqual(a["true_rotor_q_conditional_torque_nm"],.455775)
        self.assertTrue(a["conditional_rotor_q_torque_below_demand"])
        # Exact nominal 12/9 magnitude is15, rounding interval straddles.
        self.assertFalse(rows[4]["conditional_pairs"][0]["conditional_peak_cap_excluded"])
        b={(r["mode"],r["new_load_nm"],r["old_load_nm"]):r for r in m.ideal_barriers()}
        self.assertLess(b["fixed10",.4,.2]["effective_potential_gap_nm_rad"],0.)
        self.assertGreater(b["fixed15",.4,.2]["effective_potential_gap_nm_rad"],0.)
        self.assertLess(b["fixed15",.6,.4]["effective_potential_gap_nm_rad"],0.)
        self.assertEqual(b["fixed10",.6,.4]["status"],
                         "missing_old_or_new_stable_equilibrium")
        self.assertLess(b["oracle",.4,.2]["effective_potential_gap_nm_rad"],0.)
        self.assertGreater(m.current_ref("oracle",.6),15.)
        with self.assertRaises(ValueError):
            m.current_ref("unknown",.2)

    def test_native_small_exact_reference_and_domain(self):
        c=m.coordinate_check()
        self.assertEqual(c["cases"],36)
        self.assertLess(c["max_coordinate_a"],1e-12)
        self.assertLess(c["max_torque_nm"],1e-12)
        for mode in ("fixed10","fixed15","oracle"):
            r=m.simulate(mode,steps=300,reference_stride=20)
            self.assertEqual(r["accepted_ticks"],300)
            self.assertEqual(r["status"],"conditional_horizon_complete")
            self.assertLess(r["max_reference_virtual_current_diff_a"],1e-6)
            self.assertLess(r["max_reference_electrical_speed_diff_rad_s"],1e-5)
            self.assertLess(r["max_reference_power_angle_diff_rad"],1e-8)
            self.assertGreater(r["reference_local_checks"],10)
            self.assertEqual(r["voltage_clips"],0)
        with self.assertRaises(ValueError):
            m.simulate("fixed10",steps=0)
        with self.assertRaises(ValueError):
            m.simulate("fixed10",steps=70001)
        with self.assertRaises(ValueError):
            m.simulate("fixed10",reference_stride=0)

    def test_atomic_guard(self):
        with tempfile.TemporaryDirectory() as d:
            td=Path(d).resolve()
            src=td/"source"
            src.mkdir()
            pdf=src/"wrong.pdf"
            pdf.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.verify_source(pdf)
            with self.assertRaises(ValueError):
                m.publish(pdf,src/"result.json")
            out=td/"result.json"
            with patch.object(m,"run",return_value={"placeholder":1}):
                m.publish(pdf,out)
                first=out.read_bytes()
                m.publish(pdf,out,verify_only=True)
                with self.assertRaises(FileExistsError):
                    m.publish(pdf,out)
                self.assertEqual(first,out.read_bytes())
                link=td/"link.json"
                link.symlink_to(out)
                with self.assertRaises(FileExistsError):
                    m.publish(pdf,link)
                with self.assertRaises(ValueError):
                    m.publish(pdf,link,verify_only=True)
                other=td/"new.json"
                short=Mock()
                short.write.return_value=1
                with self.assertRaisesRegex(OSError,"short"):
                    m.stage_bytes(short,b"more")
                short.flush.assert_not_called()
                with patch.object(m,"stage_bytes",side_effect=OSError("stage failure")):
                    with self.assertRaises(OSError):
                        m.publish(pdf,other)
                with patch.object(m.os,"link",side_effect=OSError("collision")):
                    with self.assertRaises(OSError):
                        m.publish(pdf,other)
                self.assertFalse(other.exists())
                self.assertEqual(list(td.glob(".zhou-if-load-stage-*")),[])
                out.write_bytes(b"wrong")
                with self.assertRaises(ValueError):
                    m.publish(pdf,out,verify_only=True)

    def test_actual_source_and_reviewed_result(self):
        pdf=os.getenv("OEAL_ZHOU_IF_PDF")
        result=os.getenv("OEAL_ZHOU_IF_RESULT")
        if not pdf or not result:
            self.skipTest("operator local exact source and reviewed result absent")
        source=m.verify_source(Path(pdf))
        self.assertEqual(source["strict_source_refusal"],"empty or oversized input")
        self.assertEqual(source["text_page_sha256"],m.TEXT_SHA)
        r=json.loads(Path(result).read_bytes())
        self.assertEqual(r["source_sha256"],m.PDF_SHA)
        self.assertEqual(r["runner_sha256"],m.sha(Path(m.__file__).read_bytes()))
        self.assertEqual(r["core_sha256"],m.PINS)
        self.assertEqual(r["source"],source)
        self.assertEqual(r["table10"],json.loads(json.dumps(m.table_witness())))
        self.assertEqual(r["ideal_current_barriers"],m.ideal_barriers())
        self.assertEqual([x["accepted_ticks"] for x in r["native"]],[20525,40608,20534])
        self.assertEqual(sum(a["accepted_ticks"] for a in r["native"]),81667)
        self.assertTrue(all(a["status"]=="conditional_unwrapped_phase_slip" for a in r["native"]))
        self.assertTrue(all(a["voltage_clips"]==0 for a in r["native"]))
        self.assertGreater(r["native"][1]["peak_actual_current_a"],19.)
        self.assertGreater(r["native"][1]["actual_over_cap_1pct_ticks"],0)
        self.assertLess(max(a["max_reference_virtual_current_diff_a"] for a in r["native"]),1e-6)
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
