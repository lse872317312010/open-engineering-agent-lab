"""Exact source controller replay, separate logged and post-policy commands."""
import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import lizarraga_firmware_replay as m

SOURCE=os.getenv("OEAL_LIZARRAGA_FIRMWARE_SOURCE")
RESULT=os.getenv("OEAL_LIZARRAGA_FIRMWARE_RESULT")


class Firmware(unittest.TestCase):
    def test_rounding_and_policy(self):
        self.assertEqual(m.round_away(0.5),1)
        self.assertEqual(m.round_away(-0.5),-1)
        f=np.float32
        p=dict(kp=f(10.),ki=f(1.),kd=f(.1),dt=f(.025),deadband=f(.5),
               r=np.array([0.,1.,1.,1.],dtype=f),y=np.array([0.,0.,.8,.8],dtype=f))
        a=m.project(p)
        self.assertNotEqual(a["command"][2],0)
        self.assertEqual(a["effective"][2],0)
        self.assertEqual(a["command"][0],0)
        self.assertEqual(a["deadband_ticks"],2)
        self.assertGreater(m.compare(m.project(p,"stale_y")["command"],
                                     a["command"])["mismatch_ticks"],0)
        with self.assertRaises(ValueError):
            m.project(p,"invalid")

    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"tree.json").write_text("{}")
            with self.assertRaises(ValueError):
                m.pinned(p)

    @unittest.skipUnless(SOURCE,"exact operator-local Git objects")
    def test_exact_source(self):
        files,cohorts=m.pinned(SOURCE)
        self.assertEqual([len(v[1]) for v in cohorts.values()],[20,8])
        self.assertIn(m.C_FILE,files)

    @unittest.skipUnless(SOURCE and importlib.util.find_spec("scipy") and shutil.which("g++"),
                         "optional SciPy and C++ host compiler")
    def test_actual_firmware(self):
        r=m.replay(SOURCE)
        self.assertEqual(r["command_samples"],3388)
        self.assertEqual(r["actual_controller_updates"],3360)
        self.assertTrue(all(x["command"]["mismatch_ticks"]==0 for x in r["rows"]))
        self.assertEqual(sum(x["wrong_postpolicy_as_logged"]["mismatch_ticks"]
                             for x in r["rows"]),138)
        files,cohorts=m.pinned(SOURCE)
        state,logs=cohorts[m.COHORTS[0]]
        e=m.decode(files[logs[0]])["E"]
        e["data"]["t_ms"][1]=26
        with self.assertRaises(ValueError):
            m.prepare(e)

    @unittest.skipUnless(RESULT,"exact reviewed result")
    def test_frozen_result(self):
        raw=Path(RESULT).read_bytes()
        self.assertEqual(m.sha(raw),
            "9ae8a19a4d44cf62bd23168f8011aa30f07abd854e9fcf5122389beb379200ef")
        r=json.loads(raw)
        self.assertEqual(r["runner_sha256"],m.sha(Path(m.__file__).read_bytes()))
        self.assertFalse(r["native_closed_loop"])
        self.assertFalse(r["actual_firmware_binary_verified"])
        self.assertFalse(r["source_paper_campaign_mapping_verified"])
