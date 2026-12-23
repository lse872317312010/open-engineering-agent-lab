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


class TestPrediction(unittest.TestCase):
    def setUp(self):
        self.change = {
            "adc_a": {"first": dict(tick=18, receiver_code=-10)},
            "adc_b": {"first": dict(tick=20, receiver_code=-681)},
            "adc_bus": {"first": dict(tick=165, receiver_code=3074)},
            "encoder": {"first": dict(tick=275, receiver_code=5389)},
        }

    def test_include_only_local_measurements(self):
        from countercodes import predict

        for group, tick, name in [
            ("ia", 20, "adc_b"),
            ("ib", 18, "adc_a"),
            ("both", 165, "adc_bus"),
        ]:
            self.assertEqual(
                predict(self.change, group, 285), dict(first_input=tick, input_channels=[name])
            )

    def test_do_not_score_unseen_ticks(self):
        from countercodes import predict

        self.assertEqual(
            predict(self.change, "both", 165), dict(first_input=None, input_channels=[])
        )
        self.assertEqual(predict(self.change, "both", 166)["first_input"], 165)

    def test_wrong_code(self):
        from countercodes import validate

        event = dict(first_input=165, input_channels=["adc_bus"])
        with self.assertRaisesRegex(ValueError, "wrong receiver code"):
            validate(self.change, "both", {"adc_bus": np.zeros(285)}, event, 285)

    def test_simultaneous_event_requires_both(self):
        from countercodes import validate

        self.change["encoder"]["first"]["tick"] = 165
        event = dict(first_input=165, input_channels=["adc_bus"])
        with self.assertRaisesRegex(ValueError, "different first input"):
            validate(self.change, "both", {}, event, 285)


class TestPublishedInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from countercodes import projections
        from study import cold_sources

        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.sources, cls.pair = cold_sources(Path(tmp.name))
        cls.data, cls.original = contrast.baseline(cls.pair)
        cls.projections = {n: projections(n, cls.pair, cls.data) for n in DIRECTIONS}

    def test_known_negative_controls(self):
        r = self.original
        self.assertFalse(r["passes_5ma"])
        self.assertEqual(r["peak_tick"], 179)
        self.assertAlmostEqual(r["peak_a"], 0.00548324702559199, places=13)
        self.assertEqual(r["input_codes"], [-10, -11])
        self.assertEqual(r["timing"]["first_applied_half"], 37)
        for n in ("4", "8"):
            self.assertFalse(r["directions"][n]["single"]["peak_halved"])
            self.assertTrue(r["directions"][n]["whole_history"]["within_5ma"])

    def test_input_discrepancies_on_fixed_paths(self):
        for n, first_b, bus, angle in [(4, 20, 165, 275), (8, 24, 164, 251)]:
            forecast = self.projections[n]
            self.assertEqual(forecast["on_recorded_path"]["ia"]["first_input"], first_b)
            self.assertEqual(forecast["on_recorded_path"]["ib"]["first_input"], 18)
            self.assertEqual(forecast["on_recorded_path"]["both"]["first_input"], bus)
            self.assertEqual(forecast["by_channel"]["encoder"]["first"]["tick"], angle)
            self.assertEqual(
                forecast["by_channel"]["adc_bus"]["first"]["stamp_ns"], bus * 50000 - 25000
            )

    def test_full_history_cannot_be_relabelled(self):
        from independent import observed

        for n, (own, other, full, _) in DIRECTIONS.items():
            point = self.pair[own].cell.point
            edited = contrast.view(self.data[full], self.data[other], "both")
            with (
                self.subTest(n=n),
                self.assertRaisesRegex(ValueError, "wrong aperture code adc_bus"),
            ):
                observed(edited, point)

    def test_physical_clock_must_precede_latch(self):
        from contrasts import prefix

        x = self.data["A"]
        y = {**x, "edge_ia_a": x["edge_ia_a"].copy()}
        y["edge_ia_a"][0] += 1e-7
        with self.assertRaisesRegex(ValueError, "before latch"):
            prefix(x, y, 37)

    def test_peak_is_distinct_from_full_trace_limit(self):
        from independent import current

        r = self.data["D"]
        gap = current(r) - current(self.data["Y"])
        self.assertLess(abs(gap[179]), contrast.LIMIT_A)
        self.assertGreater(max(abs(gap)), abs(gap[179]))


class TestLatches(unittest.TestCase):
    def test_slot_order_wrap_and_unused_tail(self):
        from latches import first_change

        zero = np.zeros(3)
        changed = np.array([1, 0, 1])
        base = {"u" + s + p: np.zeros(285) for p in "abc" for s in "12"}
        u1 = first_change(17, changed, changed, base)
        self.assertEqual(u1["first_issue"], 17)
        self.assertEqual(u1["first_applied_half"], 35)
        self.assertEqual(u1["applied_channels"], ["latch_a", "latch_c"])
        u2 = first_change(17, zero, changed, base)
        self.assertEqual(u2["first_applied_half"], 36)
        self.assertEqual(u2["applied_channels"], ["u2a", "u2c"])
        last = first_change(284, zero, changed, base)
        self.assertEqual(last["first_issue"], 284)
        self.assertIsNone(last["first_applied_half"])
        self.assertEqual(last["applied_channels"], [])
        self.assertIsNone(first_change(284, zero, zero, base))

    def test_do_not_promote_stops_or_mismatch(self):
        from latches import crosscheck

        event = dict(first_issue=20, first_applied_half=41, applied_channels=["latch_b"])
        trials = [dict(donor_corrections=[], **event)]
        self.assertIsNone(crosscheck(trials, dict(status="domain_stop")))
        record = dict(status="complete", versus_full=dict(event))
        self.assertTrue(crosscheck(trials, record))
        record["versus_full"]["applied_channels"] = ["latch_a"]
        self.assertFalse(crosscheck(trials, record))
        trials[0]["donor_corrections"] = [0]
        with self.assertRaisesRegex(ValueError, "wrong both prediction"):
            crosscheck(trials, record)

    def test_frozen_predictions_and_coverage(self):
        from study import HERE

        predictions = json.loads((HERE / "predictions.json").read_bytes())
        self.assertEqual(set(predictions), {"4", "8"})
        for n, halves in [("4", 332), ("8", 329)]:
            result = predictions[n]
            trials = result["trials"]
            count = len(result["sites"])
            sets = {tuple(t["donor_corrections"]) for t in trials}
            self.assertEqual(count, 2 if n == "4" else 3)
            self.assertEqual(len(sets), len(trials))
            self.assertEqual(len(sets), 1 << count)
            self.assertIsNone(trials[0]["first_issue"])
            self.assertEqual(trials[-1]["first_applied_half"], halves)
            self.assertEqual(result["minimum"], 2)
            self.assertEqual(result["solutions"], [[0, 1]])


class TestCorrections(unittest.TestCase):
    def test_exactly_two_extra_captures(self):
        from check_corrections import reconstruct

        for n, m, bus, angle in [(4, 8, [165], [275]), (8, 4, [164, 211], [])]:
            receiver = grid(n, 123)
            donor = grid(m, -123)
            expected = grid(n, 123)
            original = grid(m, -123)
            adjusted = reconstruct(receiver, donor, n)
            for key, ticks in (("edge_vdc_v", bus), ("edge_theta_rad", angle)):
                target = [(2 * k - 1) * n - 1 for k in ticks]
                source = [(2 * k - 1) * m - 1 for k in ticks]
                self.assertEqual(list(np.flatnonzero(adjusted[key] != receiver[key])), target)
                np.testing.assert_array_equal(adjusted[key][target], original[key][source])
            for k in receiver:
                np.testing.assert_array_equal(donor[k], original[k])
                np.testing.assert_array_equal(receiver[k], expected[k])

    def test_wrong_correction_tick(self):
        import corrections

        corrections.scope()
        with patch.dict(corrections.POSITIONS, {4: {166: "adc_bus", 275: "encoder"}}):
            with self.assertRaisesRegex(ValueError, "different sites"):
                corrections.scope()
