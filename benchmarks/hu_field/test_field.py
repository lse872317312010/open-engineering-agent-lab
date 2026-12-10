"""Confirm that scalar digests cannot mask independently detectable field or timing errors."""

import argparse
import unittest
from pathlib import Path

import numpy as np
from audit_field import HERE, MapCheck, Reference, check_trace, read


class Corruption(unittest.TestCase):
    def test_raw_witnesses(self):
        cfg = {**read(HERE.parent / "hu_recovery/contract.json"), **read(HERE / "contract.json")}
        ref = Reference(
            cfg,
            0,
            1,
            "hu_return_edge",
            read(self.directory / "manifest.json")["matched_pi_rate_rad_s"],
        )
        model = MapCheck(self.table, cfg)
        with np.load(
            self.directory / "deg52.3_hu_return_edge_+0.80A_n2.npz", allow_pickle=False
        ) as raw:
            z = dict(raw)
        result = check_trace(z, cfg, 52.3, 0.8, 2, ref, model)
        self.assertTrue(result["joint_pass"])
        for field, index, delta in (
            ("field_t_s", 4, 5e-6),
            ("torque_nm", 10, 0.001),
            ("flux_q_wb", 34, 1e-6),
            ("field_id_a", 11, 0.07),
            ("duty_c", 65, 0.002),
            ("request_q_v", 8, 0.5),
            ("trigger_reason", 93, 1),
        ):
            with self.subTest(field=field):
                corrupt = {**z, field: z[field].copy()}
                corrupt[field][index] = float(corrupt[field][index]) + delta
                with self.assertRaises(ValueError):
                    check_trace(corrupt, cfg, 52.3, 0.8, 2, ref, model)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument("--table", type=Path, required=True)
    args = cli.parse_args()
    Corruption.directory, Corruption.table = args.directory, args.table
    unittest.main(argv=[__file__])
