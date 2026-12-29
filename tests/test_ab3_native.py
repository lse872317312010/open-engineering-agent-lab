"""Small deterministic unit tests. No archive, network, SciPy or GUI required."""

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import ab3_dong as dong
from benchmarks import ab3_hu as hu
from benchmarks import ab3_native as native
from benchmarks import ab3_verify as verify
from benchmarks import ab_hd as d
from benchmarks import ab_native, ab_verify
from benchmarks.paper_replay_evidence import digest


class HuTests(unittest.TestCase):
    def test_dual_epoch_and_slot_negatives(self):
        s = hu.Setup(12, 1)
        m, samples, slots = hu.simulate(s, 8)
        verify.hu_trace(s, samples, slots)
        self.assertEqual(m["first_load_offset"], 1)
        self.assertGreater(m["split_v"], 1.0)
        self.assertEqual((slots[40]["issued_k"], slots[40]["word"]), (19, 2))
        self.assertEqual((slots[41]["issued_k"], slots[41]["word"]), (20, 1))
        for key in ("issued_k", "epoch", "projection_half", "word", "serial", "alpha_v"):
            altered = slots.copy()
            altered[41] = slots[41] | {key: slots[41][key] + 1}
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify.hu_trace(s, samples, altered)
        with self.assertRaises(ValueError):
            verify.hu_trace(s, samples, slots[:-1])
        collapsed = samples.copy()
        collapsed[20] = samples[20] | hu.xy("u1", verify.vector(samples[20], "u2"))
        with self.assertRaises(ValueError):
            verify.hu_trace(s, collapsed, slots)

    def test_reference_is_independent_of_actuator_records(self):
        s = hu.Setup(13, 2)
        report, samples, _ = hu.simulate(s)
        self.assertLess(report["command_reference_gap_a"], 1e-7)
        altered = [dict(r, u2_q=0) for r in samples]
        self.assertEqual(hu.command_reference(s, altered), report["command_reference_gap_a"])
        altered[28]["iq"] += 0.5
        self.assertGreater(hu.command_reference(s, altered), 0.49)
        self.assertIsNone(hu.command_reference(hu.Setup(13, 2, ratio=1.3), samples))

    def test_stationary_and_full_delay(self):
        s = hu.Setup(12, 1, "ab")
        _, samples, slots = hu.simulate(s, 8)
        verify.hu_trace(s, samples, slots)
        for key in ("alpha_v", "beta_v"):
            self.assertEqual(slots[41][key], slots[42][key])
        full = hu.Setup(13, 4)
        m, samples, slots = hu.simulate(full)
        verify.hu_trace(full, samples, slots)
        self.assertEqual(m["response_tick"], 2)
        self.assertTrue(all(r["word"] == 2 for r in slots))
        self.assertTrue(all(r["u1_d"] == "" for r in samples))
        with self.assertRaises(ValueError):
            hu.Setup(12, 3).plant()
        with self.assertRaises(ValueError):
            hu.equilibrium(hu.Setup(12, 1, flux=0.25))

    def test_eq28_exact_window_and_units(self):
        samples = [dict(k=k, id=k, iq=-2 * k, ref_d=0, ref_q=0) for k in range(23)]
        got = hu.eq28(samples, 1, 1e-3)
        self.assertAlmostEqual(got["iae_d_as"], 0.23)
        self.assertAlmostEqual(got["iae_q_ams"], 460.0)
        for incomplete in (samples[:21], samples[:6] + samples[7:]):
            with self.assertRaises(ValueError):
                hu.eq28(incomplete, 1, 1e-3)

    def test_physical_inductance_stays_fixed(self):
        for ratio in (0.7, 1.0, 1.3):
            s = hu.Setup(14, 1, ratio=ratio)
            self.assertEqual(s.plant().inductance, 0.00375)
            self.assertNotEqual(hu.design(s)[1], hu.design(hu.Setup(14, 1, ratio=1.2))[1])
        fit = hu.bandwidth()
        self.assertLess(abs(fit["hu_hz"] - fit["pi_hz"]), 0.001)
        self.assertGreater(hu.pi_radius(hu.Setup(14, 1, ratio=1.3), fit["tune_per_s"]), 1)

    def test_figure13_holdout_not_forced_to_match(self):
        for m in (1, 2, 3):
            report, _, _ = hu.simulate(hu.Setup(13, m))
            self.assertAlmostEqual(report["first_delta_q_a"], report["algebraic_first_q_a"], 7)
            self.assertGreater(abs(report["delta_from_label_a"]), 0.01)

    def test_clipping_residual_and_injected_response(self):
        m, samples, slots = hu.simulate(hu.Setup(12, 1, flux=0.2), 8)
        self.assertGreater(m["clips"], 0)
        self.assertLess(m["eq18_vs_24_v"], 1e-9)
        verify.hu_trace(hu.Setup(12, 1, flux=0.2), samples, slots)
        s = hu.Setup(15, 2)
        _, samples, slots = hu.simulate(s, 8)
        for j in (1, 2):
            self.assertAlmostEqual(samples[10][f"u{j}_q"] - samples[10][f"raw{j}_q"], 20.0)
        rows, metrics = hu.disturbance(s, samples)
        self.assertEqual(len(rows), 301)
        self.assertLess(metrics["max_complex_error_a_v"], 1e-8)
        samples[31]["clip"] = 1
        with self.assertRaises(ValueError):
            hu.disturbance(s, samples)


class DongTests(unittest.TestCase):
    def test_event_never_uses_hidden_period(self):
        for k in (1, 2, 10, 30, 60, 77):
            local, reason = dong.decision("event", k, 1, 0j, 0j)
            self.assertEqual((local, reason), ((6, 1, 2), "local"))
        self.assertEqual(dong.decision("event", 30, 1, dong.ONE_D + 0j, 0j)[1], "local")
        e = math.nextafter(dong.ONE_D, math.inf)
        self.assertEqual(dong.decision("event", 31, 1, e + 0j, 0j)[1], "d_excursion")
        self.assertEqual(dong.decision("event", 31, 1, 0j, 3j)[1], "q_jump")

    def test_actual_slope_calls_and_choice(self):
        with patch.object(d, "slopes", wraps=d.slopes) as spy:
            rows = dong.trial("event", True, True)
        self.assertEqual(spy.call_count, 90)
        calls = sum(len(call.args[1]) for call in spy.call_args_list)
        self.assertEqual(calls, dong.summary(rows)["derivative_calls"])
        self.assertLess(calls, 540)
        verify.dong_trace(rows, "event", True, True)
        for field, bad in (("first_s", 0.5e-6), ("trigger", "scheduled"), ("slope_calls", 7)):
            broken = [dict(rows[0], **{field: bad}), *rows[1:]]
            with self.assertRaises(ValueError):
                verify.dong_trace(broken, "event", True, True)

    def test_direction_gate_and_resource_bound(self):
        for include in (False, True):
            full = dong.trial("full", include, True)
            gate = dong.trial("direction", include, True)
            for x, y in zip(full, gate, strict=True):
                for name in ("first", "second", "first_s", "d_a", "q_a"):
                    self.assertEqual(x[name], y[name])
            self.assertLessEqual(
                dong.resource_floor(full)["min_slopes_for_same_primary"],
                dong.summary(gate)["derivative_calls"],
            )
            self.assertEqual(dong.summary(gate)["excluded_better_first"], 0)
            self.assertGreater(
                dong.summary(dong.trial("p5", include, True))["dq_rms_a"],
                dong.summary(full)["dq_rms_a"],
            )

    def test_direction_all_neighborhoods_and_sign_boundaries(self):
        for old in dong.FULL:
            for x in (-4.0, -1e-12, 0.0, 0.3, 3.0):
                for y in (-4.0, -1e-12, 0.0, 0.3, 3.0):
                    i = complex(x, y)
                    a, _ = dong.decision("direction", 12, old, i, 0j)
                    b, _ = dong.decision("full", 12, old, i, 0j)
                    self.assertEqual(
                        dong.choose(i, 0j, a, True)["first"], dong.choose(i, 0j, b, True)["first"]
                    )


class EvidenceTests(unittest.TestCase):
    def test_exact_source_set(self):
        hashes = native.sources()
        self.assertIn("benchmarks/lan_lq_pulse.py", hashes)
        self.assertIn("src/oeal/paper_source.py", hashes)
        for name in ("src/oeal/cli.py", "benchmarks/ab_hd.py"):
            changed = ab_native.source_hashes() | {name: "0" * 64}
            with patch.object(ab_native, "source_hashes", return_value=changed):
                with self.assertRaises(ValueError):
                    native.sources()

    def test_bad_metric_file_key(self):
        for key in ("../foreign", "/tmp/other", "a/b", "a.b.c"):
            with self.assertRaises(ValueError):
                native.gates.data(Path("."), key)

    def test_untrusted_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "wrong.csv").write_text("a,b\n1,2\n3,4,5\n", encoding="utf8")
            with self.assertRaises(ValueError):
                ab_verify.check_csv(
                    folder / "wrong.csv",
                    dict(columns=["a", "b"], rows=2, sha256=digest(folder / "wrong.csv")),
                )
            (folder / "link").symlink_to(folder / "wrong.csv")
            with self.assertRaises(ValueError):
                native.no_links(folder)
        valid = [dict(name=n, doi=d, ledger="a" * 64) for n, d in ab_native.IDENTITIES]
        for bad in (
            valid[::-1],
            [valid[0] | dict(doi="wrong"), *valid[1:]],
            [valid[0] | dict(ledger="../foreign"), *valid[1:]],
        ):
            with self.assertRaises(ValueError):
                ab_verify.check_index(bad)
