"""Fixed held-out derivative alignment and independent source guards."""

import importlib.util
import os
import unittest
from pathlib import Path

import numpy as np

from benchmarks import khorshidi_joint_clock_holdout as m


class ClockHoldoutTest(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            m.source(Path(__file__).parent)

    def test_shift_controls(self):
        t=np.arange(3500)*m.DT
        q=np.tile(np.sin(4*t)[:,None],(1,12))
        # Comparator has one row lag, so a +1 row correction should win.
        dq=np.tile((4*np.cos(4*(t-m.DT)))[:,None],(1,12))
        ddq=np.tile((-16*np.sin(4*(t-2*m.DT)))[:,None],(1,12))
        cnt=np.ones((3500,4),dtype=int)
        x=m.block(q,dq,ddq,cnt,"recorded")
        s=m.select(x,x)
        central=[v for v in s if v["metric"]=="central"]
        self.assertEqual([v["calibration_selected_lag_rows"] for v in central],[1,1])
        self.assertTrue(all(v["heldout_frozen_improved"] for v in central))
        self.assertEqual(x["q_to_dq"]["shifts"][0]["central"]["rows"],3300)
        self.assertIsNone(x["q_to_dq"]["shifts"][0]["central"]["transition_window_rmse"])
        with self.assertRaises(ValueError):
            m.block(q[:-1],dq,ddq,cnt,"recorded")

    @unittest.skipUnless(os.getenv("OEAL_KHORSHIDI_CLOCK_SOURCE"),"exact private source required")
    def test_actual_unfiltered(self):
        a=m.source(os.environ["OEAL_KHORSHIDI_CLOCK_SOURCE"])
        results=[m.block(a["q"][lo:hi,7:],a["dq"][lo:hi,6:],
                         a["ddq"][lo:hi,6:],a["contact"][lo:hi],"recorded")
                 for _,lo,hi in m.BLOCKS]
        r=m.select(*results)
        self.assertTrue(all(x["calibration_selected_lag_rows"]==1 for x in r))
        self.assertEqual([x["heldout_frozen_improved"] for x in r],
                         [False,False,True,False,False,True])
        self.assertEqual(results[0]["q_to_dq"]["shifts"][3]["central"]["same_contact_window_rows"],
                         3300)
        self.assertEqual(results[1]["q_to_dq"]["shifts"][3]["central"]["same_contact_window_rows"],
                         2032)

    @unittest.skipUnless(os.getenv("OEAL_KHORSHIDI_CLOCK_SOURCE"),"exact private source required")
    @unittest.skipUnless(importlib.util.find_spec("scipy"),"optional offline filter")
    def test_actual_filter_hypotheses(self):
        r=m.run(os.environ["OEAL_KHORSHIDI_CLOCK_SOURCE"])
        self.assertFalse(r["actual_device_clock_inferred"])
        self.assertFalse(r["old_projection_replayed"])
        self.assertEqual(len(r["modes"]),3)
        for mode in r["modes"]:
            self.assertEqual([x["heldout_frozen_improved"] for x in mode["selection"]],
                             [False,False,True,False,False,True])
        raw,h7,h10=[m["selection"][3]["heldout_zero_rmse"] for m in r["modes"]]
        self.assertLess(h7,h10)
        self.assertLess(h10,raw)
