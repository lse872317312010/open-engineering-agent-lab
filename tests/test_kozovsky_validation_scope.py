import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import kozovsky_validation_scope as m


class ValidationScopeTests(unittest.TestCase):
    def test_reported_denominators_and_pairs(self):
        rows, ranges = m.scope_table()
        self.assertEqual(len(rows), 32)
        self.assertEqual(ranges["exact_turn_including_normal"]["sim_meas"], [.333, .451])
        self.assertEqual(ranges["exact_turn_excluding_normal"]["sim_meas"], [.416, .505])
        self.assertEqual(ranges["phase_including_normal"]["sim_meas"], [.8, .854])
        self.assertEqual(ranges["phase_excluding_normal"]["sim_meas"], [.932, .982])
        self.assertTrue(all(q["sim_sim_minus_sim_meas_pp"] > 0
                            and q["meas_meas_minus_sim_meas_pp"] > 0 for q in rows))
        with patch.dict(m.TABLE["sim_meas"], {"RF": (.982,)}):
            with self.assertRaises(ValueError):
                m.scope_table()

    def test_conditional_schedule(self):
        for service, finish, wait, latency in ((18,1800,792,810), (22,2200,1188,1210)):
            q = m.serial_schedule(100, service)
            self.assertEqual(q["hypothetical_final_finish_ms"], finish)
            self.assertEqual(q["hypothetical_last_wait_ms"], wait)
            self.assertEqual(q["hypothetical_last_completion_latency_ms"], latency)
            self.assertGreater(q["utilization"], 1)
        for args in ((0,18), (100,4), (100,18,1)):
            with self.assertRaises(ValueError):
                m.serial_schedule(*args)

    @unittest.skipUnless(os.getenv("OEAL_KOZOVSKY_SCOPE_PDF"), "exact source PDF")
    def test_actual_source_and_atomic(self):
        pdf = os.environ["OEAL_KOZOVSKY_SCOPE_PDF"]
        r = m.replay(pdf)
        self.assertFalse(r["source_data_available"])
        self.assertFalse(r["actual_leakage_occurrence_verified"])
        self.assertFalse(r["figure7_independent_test_verified"])
        self.assertFalse(r["actual_queue_or_parallelism_verified"])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"out.json"
            args = [pdf, "--output", str(p)]
            m.main(args)
            m.main([*args, "--verify-only"])
            with self.assertRaises(ValueError):
                m.main(args)
            with self.assertRaises(ValueError):
                m.main([tmp,"--output",str(Path(tmp)/"missing.json")])
