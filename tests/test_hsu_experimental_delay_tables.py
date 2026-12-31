import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path
from unittest.mock import patch

from benchmarks import hsu_experimental_delay_tables as b


class HsuTables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=b.replay()

    def test_exact_indexed_arithmetic(self):
        r=self.r
        self.assertEqual(r["printed_eq45_cell_count"],16)
        self.assertEqual(r["printed_eq45_cell_overlap_count"],16)
        self.assertTrue(all(x["mean_rounding_aperture_overlap"]
                            for x in r["nominal_tables"]))
        for x,y in zip(r["nominal_tables"],(51.8505,16.4995,47.269,15.96175),strict=True):
            self.assertAlmostEqual(x["mean_delay_us"],y,places=8)
        self.assertEqual([x["fft_bins"]["k"] for x in r["nominal_tables"][2:]],[7,9])
        self.assertTrue(all(x["fft_bins"]["all_printed_intervals_match"]
                            and not x["fft_bins"]["literal_500_Hz_coherent"]
                            for x in r["nominal_tables"][2:]))
        self.assertFalse(r["source_pdf_bytes_verified"])
        self.assertFalse(r["source_pixels_verified"])
        self.assertFalse(r["source_raw_measurements_available"])

    def test_positional_scope(self):
        r=self.r
        rows=r["positional_tables"]
        self.assertEqual(r["positional_cell_count"],40)
        self.assertEqual(r["conditional_positional_guard_pass_count"],7)
        self.assertEqual(r["C2_means_round_to_prose"],[True,True])
        misses=[(x["table"],x["position"]) for x in rows if not x["conditional_guard_pass"]]
        self.assertEqual(misses,[(13,"C1"),(14,"C1"),(14,"C2")])
        self.assertTrue(all(x["C0_numeric_match_prior_FFT_table"]
                            and not x["physical_parameter_label_verified"] for x in rows))
        self.assertGreater(rows[2]["mean_delta_vs_C0_percent"],16)
        self.assertGreater(rows[7]["mean_delta_vs_C0_percent"],20)
        self.assertFalse(r["source_header_labels_verified"])
        self.assertFalse(r["prior_simulation_ceiling_replayed"])
        self.assertFalse(r["independent_hardware"])

    def test_negative(self):
        for v in (D(0),D(-1),D("NaN"),D("Infinity")):
            with self.assertRaises(ValueError):
                b.eq45(v,D(1),D(1))
        with self.assertRaises(ValueError):
            b.parse("Table13 nope",13)
        self.assertFalse(b.eq45(D(1000),D(3.6),D(20))["printed_aperture_overlap"])

    def test_atomic(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()
            out=p/"new.json"
            with patch.object(b,"replay",return_value={"ok":True}):
                b.main(["--output",str(out)])
                b.main(["--output",str(out),"--verify-only"])
                with self.assertRaises(ValueError):
                    b.main(["--output",str(out)])
                out.write_text("wrong")
                with self.assertRaises(ValueError):
                    b.main(["--output",str(out),"--verify-only"])
                alias=p/"alias.json"
                alias.symlink_to(p/"missing.json")
                with self.assertRaises(ValueError):
                    b.main(["--output",str(alias)])
            failed=p/"failed.json"
            with (patch.object(b,"replay",return_value={"ok":True}),
                  patch.object(b.atom,"write_stage",side_effect=OSError("injected"))):
                with self.assertRaises(OSError):
                    b.main(["--output",str(failed)])
            self.assertFalse(failed.exists())
            self.assertFalse(list(p.glob(".hsu-tables-stage-*")))


if __name__=="__main__":
    unittest.main()
