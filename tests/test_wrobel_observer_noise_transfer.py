"""Exact source optional; source guards and harmonic transfer algebra independent."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import wrobel_observer_noise_transfer as m


class ObserverNoiseTransfer(unittest.TestCase):
    def test_resolvent_epoch(self):
        f=np.diag([.2,.3,.4,.5])
        k=np.array([1.,2.,3.,4.])
        z=1j
        h=.0005
        g=m.harmonic(z,f,k,h)
        np.testing.assert_allclose((z*np.eye(4)-f)@g,h*k,atol=1e-15)
        np.testing.assert_allclose(abs(g/z),abs(g),atol=1e-15)
        self.assertGreater(float(abs(g/z-g).max()),.001)

    def test_exact_source_and_output_guard(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve()
            source=root/"bad.pdf"
            source.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.run(source)
            out=root/"result.json"
            with patch.object(m,"run",return_value={"ok": True}) as run:
                m.write_result(source,out)
                with self.assertRaises(FileExistsError):
                    m.write_result(source,out)
                linked=root/"linked.json"
                linked.symlink_to(out)
                with self.assertRaises(FileExistsError):
                    m.write_result(source,linked)
                self.assertEqual(run.call_count,1)

    @unittest.skipUnless(os.getenv("OEAL_WROBEL_NOISE_PDF"), "exact authorized VOR required")
    def test_actual(self):
        r=m.run(Path(os.environ["OEAL_WROBEL_NOISE_PDF"]))
        self.assertEqual(r["native_plant_intervals"],448)
        self.assertEqual(r["generated_observer_updates"],4032)
        self.assertTrue(r["conditional_stand_for_p120"])
        self.assertEqual([(x["p_per_s"],x["frequency_hz"]) for x in r["cases"]],
                         [(p,f) for p in (75,120) for f in (10,100,500)])
        for row in r["cases"]:
            np.testing.assert_allclose(row["magnitude_per_unit"],
                                       row["delayed_magnitude_per_unit"],atol=1e-10)
            self.assertLess(row["independent_resolvent_max_error_per_unit"],1e-10)
            self.assertLess(row["common_noise_difference_max_error_pu"],1e-12)
            self.assertLess(row["stale_noise_difference_max_error_pu"],1e-12)
            self.assertLess(row["static_weighted_noise_max_error_pu"],1e-12)
            self.assertLess(row["independent_plant_max_error_pu"],1e-8)
            self.assertGreater(row["delayed_if_mistaken_current_epoch_complex_error"],.3)
        rows = { (x["p_per_s"],x["frequency_hz"]):x for x in r["cases"]}
        self.assertGreater(rows[120,100]["magnitude_per_unit"][3],
                           6*rows[75,100]["magnitude_per_unit"][3])
