"""Focused source, projection and optional real-data checks."""

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_khorshidi_spot_contact as b


class TestKhorshidiSpotContact(unittest.TestCase):
    def test_source_identity(self):
        raw = b"exact"
        git_blob = hashlib.sha1(b"blob 5\0"+raw).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)/"data"
            p.write_bytes(raw)
            self.assertEqual(b.read_pin(p,len(raw),b.sha(raw),git_blob),raw)
            p.write_bytes(b"other")
            with self.assertRaisesRegex(ValueError,"identity|SHA256"):
                b.read_pin(p,len(raw),b.sha(raw),git_blob)
            link = Path(temp)/"link"
            link.symlink_to(p)
            with self.assertRaisesRegex(ValueError,"regular"):
                b.read_pin(link,len(raw),b.sha(raw),git_blob)

    def test_kinematics_and_invalid_quaternion(self):
        chain = [
            (np.array((.2,.1,0)),np.array((1,0,0))),
            (np.array((0,.1,0)),np.array((0,1,0))),
            (np.array((0,0,-.3)),np.array((0,1,0))),
            (np.array((0,0,-.3)),None),
        ]
        chains = [chain]*4
        q = np.r_[np.array((.1,.2,.3,0,0,0,1)),np.tile((.1,.6,-1.2),4)]
        j = b.analytic_contact_jacobian(chains,q,[0])
        fd = b.fd_contact_jacobian(chains,q,[0])
        self.assertLess(b.error(j-fd),1e-8)
        with self.assertRaisesRegex(ValueError,"No active"):
            b.analytic_contact_jacobian(chains,q,[])
        q[3:7] = 0
        with self.assertRaisesRegex(ValueError,"quaternion"):
            b.analytic_contact_jacobian(chains,q,[0])

    def test_projector_and_rank_guard(self):
        j = np.eye(18)[:9]
        p,qr,rank,_,_ = b.projector(j)
        self.assertEqual(rank,9)
        self.assertLess(b.error(p-qr),1e-12)
        self.assertLess(b.error(j@p),1e-12)
        self.assertEqual(np.linalg.matrix_rank(p),9)
        with self.assertRaisesRegex(ValueError,"Rank-deficient"):
            b.projector(np.vstack((j,j[0])))
        with self.assertRaises(ValueError):
            b.projector(np.empty((0,18)))
        with self.assertRaises(ValueError):
            b.projector(np.full((1,18),np.nan))

    def test_array_validation(self):
        self.assertEqual(b.read_array(b"1\t2\n3\t4\n",(2,2)).shape,(2,2))
        with self.assertRaises(ValueError):
            b.read_array(b"1\tnan\n3\t4\n",(2,2))

    def test_atomic_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root/"out"
            with patch.object(b,"render",side_effect=ValueError("failure")):
                with self.assertRaisesRegex(ValueError,"failure"):
                    b.run(root,out)
            self.assertFalse(out.exists())
            with patch.object(b,"render",return_value={"ok": True}):
                b.run(root,out)
                b.run(root,out,verify_only=True)
                (out/"result.json").write_bytes(b"tamper")
                with self.assertRaisesRegex(ValueError,"mismatch"):
                    b.run(root,out,verify_only=True)

    @unittest.skipUnless(os.environ.get("OEAL_KHORSHIDI_SOURCE_ROOT"),"author source absent")
    def test_actual_optional(self):
        r=b.render(Path(os.environ["OEAL_KHORSHIDI_SOURCE_ROOT"]))
        a=r["audit"]
        self.assertEqual((r["raw_samples"],a["attempted"],a["accepted"]),(10500,1050,1050))
        self.assertEqual(a["rank_histogram"],{
            "contact_rank_12_projected_actuation_rank_6":640,
            "contact_rank_9_projected_actuation_rank_9":410,
        })
        self.assertLess(a["max_absolute_residual"]["jacobian_analytic_fd"],1e-8)
        self.assertFalse(r["independent_hardware_verified"])


if __name__=="__main__":
    unittest.main()
