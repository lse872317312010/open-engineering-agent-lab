"""Fig21 finite-angle conditional source and output safety contracts."""

import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import kim_fig21_angle as b


class KimFig21(unittest.TestCase):
    def test_estimator_and_boundaries(self):
        self.assertAlmostEqual(b.ideal(math.radians(50)), -.492403876506104)
        self.assertAlmostEqual(b.ideal(math.radians(90)), 0.)
        self.assertAlmostEqual(b.ideal(math.radians(45)), -.5)
        self.assertAlmostEqual(b.eq5(1., 1, 2*b.TS), b.eq5(1., 1)/2)
        self.assertAlmostEqual(b.eq5(1., -1), -b.eq5(1., 1))
        with self.assertRaises(ValueError):
            b.eq5(1., 0)
        with self.assertRaises(ValueError):
            b.case(5,0,"below",1e-6,True,"torque")
        with self.assertRaises(ValueError):
            b.case(50,0,"below",9e-6,True,"torque")
        with self.assertRaises(ValueError):
            b.replay(Path("/missing"))

    def test_short_native_and_reject(self):
        b.check_code()
        r = b.case(50,0,"below",1e-6,True,"torque",periods=3)
        self.assertEqual(r["periods"],3)
        self.assertIsNone(r["rejected"])
        self.assertLess(r["max_independent_local_A"],1e-10)
        self.assertLess(r["max_volt_second_error_Vs"],1e-12)
        self.assertLess(r["estimates"]["rec_mid"]["pair_mean_rad"],0)
        self.assertIsNone(r["estimates"]["rec_mid_stale_increment"])
        with patch.object(b.seq,"v_mvi",side_effect=ValueError("conditional MVI infeasible")):
            r=b.case(50,0,"below",1e-6,True,"torque",periods=3)
        self.assertEqual(r["periods"],0)
        self.assertIsNotNone(r["rejected"])
        self.assertNotIn("estimates",r)

    def test_atomic_failure(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            source,parent,moved=root/"source",root/"parent",root/"moved"
            source.mkdir()
            parent.mkdir()
            args=[str(source/"article.pdf"),"--out",str(parent/"result.json")]
            with patch.object(b,"replay",return_value={"test":1}):
                b.main(args)
                with self.assertRaises(ValueError):
                    b.main(args)
                b.main(args+["--verify-only"])
                (parent/"result.json").unlink()

            def fail(fd,raw):
                with os.fdopen(fd,"wb") as f:
                    f.write(raw[:3])
                    raise OSError("injected write failure")
            with (
                patch.object(b,"replay",return_value={"test":1}),
                patch.object(b.atom,"write_stage",side_effect=fail),
                self.assertRaises(OSError),
            ):
                b.main(args)
            self.assertEqual(list(parent.iterdir()),[])

            def substitute(_):
                parent.rename(moved)
                parent.symlink_to(source,target_is_directory=True)
                return {"test":1}
            with patch.object(b,"replay",side_effect=substitute),self.assertRaises(ValueError):
                b.main(args)
            self.assertEqual(list(moved.iterdir()),[])
            self.assertEqual(list(source.iterdir()),[])

    @unittest.skipUnless(os.getenv("OEAL_KIM_ANGLE_RESULT"),"reviewed aggregate required")
    def test_actual_reviewed_aggregate(self):
        r=json.loads(Path(os.environ["OEAL_KIM_ANGLE_RESULT"]).read_text())
        self.assertEqual(r["runner_sha256"],b.check_code())
        self.assertEqual(r["core_pins"],b.PINS)
        self.assertEqual(r["source_sha256"],b.prior.PDF_SHA)
        self.assertEqual(len(r["rows"]),len(b.inventory()))
        self.assertEqual(sum(x["periods"] for x in r["rows"]),6528)
        self.assertEqual(sum(x["native_subholds"] for x in r["rows"]),59976)
        self.assertFalse(r["source_scientific_acceptance"])
        self.assertFalse(r["independent_hardware"])
        for x in r["rows"]:
            self.assertIsNone(x["rejected"])
            self.assertLess(x["max_independent_local_A"],1e-10)
            m=x["estimates"]["rec_mid"]["pair_mean_rad"]
            self.assertAlmostEqual(x["estimates"]["rec_mid_2Ts"]["pair_mean_rad"],m/2)
            self.assertAlmostEqual(x["estimates"]["rec_mid_wrong_sign"]["pair_mean_rad"],-m)
            self.assertEqual(x["estimates"]["rec_mid"]["pairs"],8)
            self.assertEqual(x["estimates"]["rec_mid_stale_increment"]["pairs"],7)
            if abs(x["degrees"])==50:
                self.assertLess(abs(m),.51)
                self.assertLess(m*x["degrees"],0)
