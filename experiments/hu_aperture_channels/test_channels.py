"""Frozen time grid, intervention coverage and evidence integrity."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import check_channels as review_channels
import contrast
import numpy as np
from study import CASES, CHANNELS, DIRECTIONS, header, sha, stem, write


def grid(steps, offset):
    halves = 2 * contrast.TICKS
    count = halves * steps
    x = np.arange(count, dtype=float) + offset
    return {
        "edge_half": np.repeat(np.arange(halves), steps),
        "edge_end_s": np.arange(1, count + 1) * (contrast.PERIOD / 2 / steps),
        "edge_ia_a": x + 0.5,
        "edge_ib_a": x - 0.25,
        "edge_vdc_v": x + 48,
        "edge_theta_rad": x / 1000,
    }


class TestAperture(unittest.TestCase):
    def test_target_only_at_used_midpoints(self):
        for n, m in ((4, 8), (8, 4)):
            for group in CHANNELS:
                with self.subTest(n=n, group=group):
                    receiver, donor = grid(n, 10), grid(m, -30)
                    unchanged = copy.deepcopy(receiver)
                    origin = copy.deepcopy(donor)
                    actual = contrast.view(receiver, donor, group)
                    target = (2 * np.arange(284) + 1) * n - 1
                    source = (2 * np.arange(284) + 1) * m - 1
                    for key in receiver:
                        expected = unchanged[key].copy()
                        for phase in CHANNELS[group]:
                            if key == f"edge_i{phase}_a":
                                expected[target] = origin[key][source]
                        np.testing.assert_array_equal(receiver[key], unchanged[key])
                        np.testing.assert_array_equal(donor[key], origin[key])
                        np.testing.assert_array_equal(actual[key], expected)

    def test_shifted_aperture(self):
        x, y = grid(4, 0), grid(8, 1)
        y["edge_end_s"][35 * 8 - 1] += 1e-9
        with self.assertRaisesRegex(ValueError, "shifted ADC"):
            contrast.view(x, y, "both")

    def test_no_missing_half(self):
        x = grid(8, 1)
        x["edge_half"][8:16] = 0
        with self.assertRaisesRegex(ValueError, "missing half"):
            contrast.midpoints(x)

    def test_same_half_counts_once(self):
        x = {f"compare_{p}": np.zeros(570, dtype=int) for p in "abc"}
        y = copy.deepcopy(x)
        self.assertEqual(contrast.halves(x, y), {"count": 0, "first": None})
        for p in "abc":
            y[f"compare_{p}"][37] = 7
        y["compare_b"][569] = 5
        self.assertEqual(contrast.halves(x, y), {"count": 2, "first": 37})

    def test_a_stop_is_not_an_accepted_direction(self):
        positive = dict(
            status="complete", peak_halved=True, within_5ma=True, versus_full=dict(unequal_halves=0)
        )
        rows = {stem(*pos): dict(positive) for pos in CASES}
        rows["n4-ia"] = dict(status="domain_stop", diagnostic_prefix={"complete_ticks": 195})
        rows["n8-both"]["versus_full"] = dict(unequal_halves=1)
        rows["n8-ib"]["within_5ma"] = False
        out = review_channels.aggregate(rows)
        self.assertFalse(any(out["ia"].values()))
        self.assertTrue(out["both"]["both_within_5ma"])
        self.assertFalse(out["both"]["same_latches_as_full"])
        self.assertTrue(out["ib"]["both_halved"])
        self.assertFalse(out["ib"]["both_within_5ma"])


class TestIndex(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        target = Path(root.name)
        self.path = target / "out"
        self.path.mkdir()
        self.pair = {key: SimpleNamespace(key=f"natural-{key}") for key in "AD"}
        donors = {key: target / name.key for key, name in self.pair.items()}
        for key, path in donors.items():
            path.write_text(key)
        sources = patch.object(review_channels, "inputs", return_value=donors)
        sources.start()
        self.addCleanup(sources.stop)
        records = {}
        for n, group in CASES:
            name = stem(n, group)
            peer = DIRECTIONS[n][1]
            path = self.path / (name + ".json")
            write(path, {"test": name})
            records[name] = dict(
                recipient_n=n,
                group=group,
                donor=self.pair[peer].key,
                donor_sha256=sha(donors[peer]),
                trace=path.name,
                sha256=sha(path),
            )
        env = dict(python="3.12", numpy="2.2.6", scipy="1.15.3")
        self.meta = dict(**header(), environment=env, records=records)
        self.manifest = self.path / "manifest.json"
        write(self.manifest, self.meta)
        self.assertEqual(review_channels.index(self.path, self.pair), records)

    def invalid(self, description):
        with self.assertRaisesRegex(ValueError, description):
            review_channels.index(self.path, self.pair)

    def change(self):
        self.manifest.write_text(json.dumps(self.meta, indent=2) + "\n")

    def test_dropped_direction(self):
        del self.meta["records"]["n8-ib"]
        self.change()
        self.invalid("incomplete matrix")

    def test_swapped_file(self):
        self.meta["records"]["n8-ia"]["trace"] = "n4-ia.json"
        self.change()
        self.invalid("trace identity")

    def test_extra_record(self):
        write(self.path / "extra.json", {})
        self.invalid("unregistered")

    def test_duplicate_json_key(self):
        text = self.manifest.read_text()
        self.manifest.write_text(text.replace("{", '{\n  "level": "bogus",', 1))
        self.invalid("manifest shape")

    def test_wrong_donor(self):
        self.meta["records"]["n4-both"]["donor"] = self.pair["A"].key
        self.change()
        self.invalid("wrong metadata")

    def test_changed_result(self):
        (self.path / "n8-ia.json").write_text("{}")
        self.invalid("unrecognized n8-ia")

    def test_reject_overwrite(self):
        with self.assertRaises(FileExistsError):
            write(self.manifest, {})
