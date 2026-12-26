"""Positive and negative checks on harmonic readings and the protected archive."""

import json
import math
import tempfile
import unittest
from pathlib import Path

from archive import unpack
from energy import balance, parse
from harmonics import check_header, parse_log
from verify import check, measures


def example():
    # Only a unit-test record. A single nonzero harmonic with a known stress integral.
    gap = 2.735**2 * 1e-6 * 0.01 / 4e-7
    lines = [f"OEAL_ZERO 22.5 0 0 0 -2 {gap} 1 0 258 5 3", "OEAL_H 1 1e-6 0 0.01 0"]
    return ("\n".join(lines + [f"OEAL_H {i} 0 0 0 0" for i in range(2, 259)]) + "\n").encode()


class Scalars(unittest.TestCase):
    def test_radians_weights_and_sign(self):
        for n in (91, 181):
            total = measures([-2.0] * n)
            self.assertAlmostEqual(total["work_j"], -math.pi)
            self.assertAlmostEqual(total["reverse_j"], math.pi)
            self.assertAlmostEqual(total["mean_nm"], -2)
            ramp = measures([k / (n - 1) for k in range(n)])
            self.assertAlmostEqual(ramp["work_j"], math.pi / 4)
            self.assertAlmostEqual(ramp["seam_nm"], 1.0)
        with self.assertRaises(ValueError):
            measures([0] * 90)

    def test_energy_sign_and_interior(self):
        # Constant positive torque corresponds to a decreasing field energy.
        r = balance([1.0] * 3, [math.pi / 2, math.pi / 4, 0.0])
        self.assertEqual(r["peak_abs_j"], 0.0)
        r = balance([1.0] * 3, [math.pi / 2, 0.0, 0.0])
        self.assertEqual(r["end_j"], 0.0)
        self.assertAlmostEqual(r["peak_abs_j"], math.pi / 4)
        self.assertEqual(r["angle_at_peak_deg"], 45.0)
        self.assertAlmostEqual(r["rms_j"], math.pi / (4 * math.sqrt(3)))

    def test_energy_paired_torque_and_mesh(self):
        reading = parse_log(example(), 0)
        gap = 2.735**2 * 1e-6 * 0.01 / 4e-7
        raw = f"OEAL_FIELD -2 {gap} 30 4 0.1 5 3".encode()
        self.assertEqual(parse(raw, reading), (1.5, 0.2, 0.1))
        for before, after in [(b"-2", b"-3"), (b"30", b"inf"), (b"5 3", b"6 4")]:
            with self.assertRaises(ValueError):
                parse(raw.replace(before, after, 1), reading)

    def test_same_solution_and_length(self):
        entry = parse_log(example(), 0)
        self.assertAlmostEqual(entry.block, -0.1)
        self.assertAlmostEqual(entry.gap, entry.harmonic_gap)
        self.assertGreater(entry.gap, 0)

    def test_reject_header_and_field_corruption(self):
        data = example()
        for before, after in (
            (b"22.5", b"23"),
            (b"0 0 0 -2", b"0 1 0 -2"),
            (b"-2", b"nan"),
            (b"1 0 258", b"0.05 0 258"),
            (b"1 0 258", b"1 50 258"),
            (b"0.01", b"0.011"),
            (b"H 2 ", b"H 1 "),
            (b"H 1 1e-6", b"H 1 inf"),
        ):
            with self.subTest(before=before), self.assertRaises(ValueError):
                parse_log(data.replace(before, after, 1), 0)
        for bad in (data + data, data.rsplit(b"OEAL_H", 1)[0]):
            with self.assertRaises(ValueError):
                parse_log(bad, 0)


class Archive(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        unpack(self.folder)

    def test_recompute_readonly(self):
        old = {p: p.read_bytes() for p in self.folder.rglob("*") if p.is_file()}
        result = check(self.folder)
        self.assertEqual(result["native_count"], 181)
        self.assertEqual(len(result["scale"]["controls"]), 4)
        self.assertTrue(result["matches_reference_binary"])
        self.assertEqual(old, {p: p.read_bytes() for p in self.folder.rglob("*") if p.is_file()})
        with self.assertRaises(FileExistsError):
            check(self.folder, publish=True)

    def test_incomplete_point(self):
        (self.folder / "001.log").unlink()
        with self.assertRaises(ValueError):
            check(self.folder)

    def test_duplicate_index_and_changed_input(self):
        path = self.folder / "runs.csv"
        data = path.read_bytes()
        for old, new in ((b"\n1,23.0,", b"\n0,23.0,"), (b"\n1,23.0,", b"\n1,23.5,")):
            self.assertIn(old, data)
            path.write_bytes(data.replace(old, new))
            with self.assertRaises(ValueError):
                check(self.folder)
        path.write_bytes(data)
        path = self.folder / "map.csv"
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            check(self.folder)

    def test_reject_forged_report(self):
        path = self.folder / "report.json"
        doc = json.loads(path.read_bytes())
        doc["table"]["work_j"] = 0
        path.write_text(json.dumps(doc, indent=2) + "\n")
        with self.assertRaises(ValueError):
            check(self.folder)

    def test_refuse_changed_energy(self):
        path = self.folder / "energy/090.log"
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "unpaired energy"):
            check(self.folder)

    def test_reject_postprocessing_drift(self):
        path = self.folder / "scale/index.json"
        entry = json.loads(path.read_bytes())[0]
        check_header(entry, 0)
        entry["modified"] = entry["original"]
        with self.assertRaises(ValueError):
            check_header(entry, 0)
        item = self.folder / "scale/000-modified.log"
        item.write_bytes(item.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            check(self.folder)
