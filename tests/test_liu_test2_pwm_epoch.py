import os
import unittest

from benchmarks import liu_test2_pwm_epoch as m


class LiuEpochTest(unittest.TestCase):
    def test_domain(self):
        with self.assertRaises(ValueError):
            m.local_case("unknown","5us_immediate")
        with self.assertRaises(ValueError):
            m.local_case("cta","unknown")
        with self.assertRaises(ValueError):
            m.verified(__file__)

    @unittest.skipUnless(os.getenv("OEAL_LIU_TEST2_PDF"),"exact source required")
    def test_actual(self):
        a=m.run(os.environ["OEAL_LIU_TEST2_PDF"])
        self.assertEqual(len(a["rows"]),12)
        self.assertEqual(a["native_local_periods"],24240)
        for v in a["rows"]:
            self.assertAlmostEqual(v["load_acceleration_jump_rad_s2"],-1000/3)
            self.assertLess(max(v["all_interval_residual_maxima"].values()),1e-5)
        for i in (0,4,8):
            rows=a["rows"][i:i+4]
            self.assertTrue(all(x["initial_state"]==rows[0]["initial_state"] for x in rows))
            self.assertTrue(all(x["initial_controller_memory"]==rows[0]["initial_controller_memory"]
                                for x in rows))
            self.assertEqual([x["event_applied_age_us"] for x in rows],[0,0,50,100])
            self.assertEqual([x["post_age_min_max_us"] for x in rows],
                             [[0,0],[0,95],[0,95],[100,195]])
            self.assertEqual(rows[0]["candidate_applied_max_delta_V"],0)
        self.assertFalse(a["author_test2_history_reproduced"])
        self.assertFalse(a["original_numerical_acceptance"])
