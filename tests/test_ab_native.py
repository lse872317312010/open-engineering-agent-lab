"""Regression tests for the scoped A/B replay. No network or previous output required."""

import math
import tempfile
import unittest
from pathlib import Path

from benchmarks.ab_hd import EPS, A, B, L, T, _matched, _q_pair, exact
from benchmarks.ab_hw import _ar_trial
from benchmarks.ab_native import IDENTITIES, source_hashes
from benchmarks.ab_verify import check_csv, check_index, check_slots, check_sources, verify
from benchmarks.paper_replay_evidence import digest


class EvidenceTests(unittest.TestCase):
    def test_frozen_identity_and_order(self):
        index = [dict(name=n, doi=d, ledger="a"*64) for n, d in IDENTITIES]
        check_index(index)
        for invalid in (index[::-1], index[1:], [dict(index[0], doi="10.0000/other"), *index[1:]],
                        [dict(index[0], ledger="../../other"), *index[1:]]):
            with self.assertRaises(ValueError):
                check_index(invalid)

    def test_rehashed_malformed_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"x.csv"
            for extra in ("1\n", "1,2,3\n", "2,3\n", "\n"):
                path.write_text("x,y\n1,2\n"+extra)
                with self.assertRaises(ValueError):
                    check_csv(path, dict(columns=["x", "y"], rows=1, sha256=digest(path)))

    def test_source_inventory(self):
        sources = source_hashes()
        check_sources(sources)
        key = "benchmarks/lan_lq_pulse.py"
        self.assertIn(key, sources)
        for bad in (sources | {key: "0"*64}, sources | {"../other": "0"*64}, {}):
            with self.assertRaises(ValueError):
                check_sources(bad)

    def test_link_rejected_before_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/"manifest.json").symlink_to("../elsewhere")
            with self.assertRaisesRegex(ValueError, "linked"):
                verify(p)

    def test_wrong_epoch_and_missing_slot(self):
        pair = [dict(cohort=0, slot=j, stage_half=0, load_half=j, time_s=j*25e-6,
                     applied_v=1, staged_v=1) for j in (0, 1)]
        check_slots(pair, 1)
        for bad in (pair[:1], pair[1:], pair[::-1], [pair[0], dict(pair[1], stage_half=1)],
                    [pair[0], dict(pair[1], time_s=0)], pair+[pair[1]]):
            with self.assertRaises(ValueError):
                check_slots(bad, 1)


class MatchedTests(unittest.TestCase):
    def test_equal_and_near_q_against_timer_enumeration(self):
        target = 1j*exact(0j, A, T).imag
        for delta in (0., .5*EPS, -2*EPS, 2*EPS, 1000.):
            b = B-1j*delta*L
            result = _q_pair(0j, A, b, target, False)
            self.assertEqual(result is None, abs(delta)<EPS)
            _, t = _q_pair(0j, A, b, target, True)
            self.assertAlmostEqual(t/1e-6, round(t/1e-6))
            if delta == 0:
                self.assertAlmostEqual(t, 25e-6)
            else:
                self.assertAlmostEqual(t, T)
        # Separate q priority from L1 with an interior target and a perturbed vector.
        b = B-1j
        target -= .037j
        costs = []
        for k in range(51):
            u = k*1e-6
            err = exact(exact(0j, A, u), b, T-u)-target
            costs.append((abs(err.imag), abs(err.real), u))
        self.assertAlmostEqual(_q_pair(0j, A, b, target, True)[1], min(costs)[2])

    def test_resources_alone_do_not_change_actions(self):
        for include in (False, True):
            runs = [_matched(exact(0j, A, T).imag, lazy=lazy, include_equal=include)
                    for lazy in (False, True)]
            self.assertEqual([sum(r.pop("slope_calls") for r in run) for run in runs], [630, 279])
            self.assertEqual(*runs)

    def test_hu_incremental_and_clipped_memory(self):
        metrics, rows = _ar_trial(1000., .00375, 18.)
        self.assertGreater(metrics["clipped"], 0)
        self.assertLess(metrics["eq18_vs_24_v"], 1e-9)
        self.assertLess(metrics["max_native_exact_a"], 1e-7)
        self.assertTrue(any(math.hypot(r["raw2_d_v"], r["raw2_q_v"]) > 300/math.sqrt(3)
                            for r in rows))
        for r in rows:
            self.assertLessEqual(math.hypot(r["stored2_d_v"], r["stored2_q_v"]),
                                 300/math.sqrt(3)+1e-10)
