"""TNN author protocol: measured input audit only, never execute notebooks."""
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import tnn_source_protocol as m

LOCAL = all(os.getenv(k) for k in ("OEAL_TNN_TORCH", "OEAL_TNN_TF", "OEAL_TNN_CSV"))


class TNNProtocolTests(unittest.TestCase):
    def test_publish_exact(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d).resolve() / "result"
            m.publish(p, b"reviewed", False)
            m.publish(p, b"reviewed", True)
            with self.assertRaises(ValueError):
                m.publish(p, b"modify", False)
            with self.assertRaises(ValueError):
                m.publish(p, b"modify", True)
            with self.assertRaises(ValueError):
                m.exact(p, len(b"reviewed"), "0"*64)
            link = p.with_name("link")
            link.symlink_to(p)
            with self.assertRaises(ValueError):
                m.exact(link, len(b"reviewed"), m.sha(b"reviewed"))
            self.assertEqual(p.read_bytes(), b"reviewed")

    @unittest.skipUnless(LOCAL, "exact local author notebook/data assets absent")
    def test_actual_dataset_and_demo(self):
        r = m.analyze(
            os.environ["OEAL_TNN_TORCH"], os.environ["OEAL_TNN_TF"], os.environ["OEAL_TNN_CSV"],
        )
        a = r["actual_measured_protocol"]
        self.assertEqual(a["dataset_sample_count"], 1330816)
        self.assertEqual(a["dataset_profile_count"], 69)
        self.assertEqual(a["article_V1_V2_G_one_decimal_hours_match"], [True]*3)
        self.assertEqual([g["samples"] for g in a["profile_groups"]],
                         [67660, 53907, 63904, 1145345, 1266912, 1233488, 33424])
        self.assertEqual(a["demo_effective_test_scale_changes"], 0)
        self.assertIs(a["demo_scaling_code_has_test_input_access"], True)
        self.assertIs(a["demo_actual_scale_difference_on_test_exclusion"], False)
        affected = [v for v in a["six_raw_non_temperature_scales"]
                    if v["conditional_hpo_train_changes_denominator"]]
        self.assertEqual(len(affected), 1)
        self.assertEqual(affected[0]["feature"], "motor_speed")
        self.assertEqual(affected[0]["max_profile_ids"], [4])
        self.assertAlmostEqual(affected[0]["all_max_abs"], 6000.01513671875)
        self.assertAlmostEqual(affected[0]["hpo_shared_train_conditional_max_abs"], 5999.966796875)
        self.assertEqual([b["optimizer"] for b in r["notebook_protocols"]], ["Adam", "Nadam"])
        self.assertEqual([b["lr_halved_after_zero_based_epoch75"]
                          for b in r["notebook_protocols"]], [True, False])
        for key in ("article_local_pdf_bytes_verified", "author_weights_available",
                    "author_notebooks_executed", "author_article_training_reproduced",
                    "full_paper_acceptance", "hardware_acceptance"):
            self.assertIs(r[key], False)
