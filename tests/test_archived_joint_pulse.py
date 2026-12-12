"""Recheck archived numerical evidence without loading the FMU or either host."""

import csv
import hashlib
import json
import math
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1] / "evidence/reviews/2026-12-13/fmu"
SHARED = ROOT / "shared"
STATE = ("id_a", "iq_a", "shaft_nm")
CLOCK = {"dt_s": 5e-6, "ticks": 300, "on_tick": 10, "off_tick": 50, "delay_ticks": 10}
PROVENANCE_SHA256 = "f29b3da0af16facfd9a1c34a73679e0ff1a8c1a56768e40c84bedd2b358d7a05"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def peak_errors(first, second):
    return {
        field: max(abs(a[k] - b[k]) for a, b in zip(first, second, strict=True))
        for k, field in enumerate(STATE, 2)
    }


class ArchivedPulseTests(TestCase):
    def read_waveform(self, name, delay):
        with (SHARED / name).open(newline="", encoding="ascii") as stream:
            reader = csv.reader(stream)
            self.assertEqual(next(reader), ["time_s", "vq_v", *STATE])
            rows = [tuple(map(float, row)) for row in reader]
        self.assertEqual(len(rows), 301)
        for tick, row in enumerate(rows):
            self.assertEqual(len(row), 5)
            self.assertTrue(all(map(math.isfinite, row)))
            self.assertLessEqual(abs(row[0] - tick / 200_000), 2e-12)
            self.assertEqual(row[1], float(10 + delay <= tick < 50 + delay))
        return rows

    def test_host_traces_match_both_archived_comparisons(self):
        index = ROOT / "provenance.json"
        self.assertEqual(sha256(index), PROVENANCE_SHA256)
        records = read_json(index)
        self.assertEqual(read_json(SHARED / "fixture.json"), CLOCK)
        runtime = read_json(SHARED / "simulink.json")
        self.assertEqual(runtime["release"], "2026a")
        self.assertEqual(runtime["arch"], "glnxa64")
        counts = runtime["simulation_warning_counts"]
        self.assertEqual(counts, [0, 0])
        self.assertTrue(all(type(count) is int for count in counts))

        traces = {}
        timing = {}
        payloads = {}
        for host in ("simulink", "fmpy"):
            files = {}
            for suffix, delay in (("", 0), ("-delayed", 10)):
                name = host + suffix + ".csv"
                files[name] = sha256(SHARED / name)
                self.assertEqual(files[name], records["same_waveforms_sha256"][name])
                traces[host + suffix] = self.read_waveform(name, delay)
            if host == "simulink":
                files["simulink.json"] = sha256(SHARED / "simulink.json")
            payloads[host] = files
            original, late = traces[host], traces[host + "-delayed"]
            self.assertAlmostEqual(original[20][3], 0.061875, delta=1e-6)
            self.assertLessEqual(abs(late[20][3]), 1e-10)
            timing[host] = {
                "time_s": 0.0001,
                "iq_a_aligned": original[20][3],
                "iq_a_delayed": late[20][3],
                "delay_s": 5e-5,
                "max_errors": peak_errors(original, late),
            }
            self.assertGreater(timing[host]["max_errors"]["iq_a"], 1e-8)

        errors = {
            key: peak_errors(traces["fmpy" + suffix], traces["simulink" + suffix])
            for key, suffix in (("aligned", ""), ("-delayed", "-delayed"))
        }
        for values in errors.values():
            self.assertLessEqual(max(values.values()), 1e-8)
        for run in records["runs"]:
            folder = ROOT / f"run-{run['run']}"
            with self.subTest(run=run["run"]):
                for host in payloads:
                    receipt = read_json(folder / f"{host}-witness.json")
                    self.assertIs(receipt["passed"], True)
                    self.assertEqual(receipt["host"], host)
                    self.assertEqual(receipt["code_commit"], run["sha"])
                    self.assertEqual(receipt["fmu_sha256"], run["fmu_sha256"])
                    self.assertEqual(receipt["fixture_sha256"], sha256(SHARED / "fixture.json"))
                    self.assertEqual(receipt["payload_sha256"], payloads[host])
                    self.assertEqual(receipt["timing"], timing[host])
                    self.assertEqual(receipt["runtime"], runtime if host == "simulink" else None)

                report = read_json(folder / "parity.json")
                self.assertIs(report["passed"], True)
                self.assertEqual(report["git_sha"], run["sha"])
                self.assertEqual(report["fmu_sha256"], run["fmu_sha256"])
                self.assertEqual(report["fixture"], CLOCK)
                self.assertEqual(report["runtime"], runtime)
                self.assertEqual(report["negative_control"], timing["simulink"])
                self.assertEqual(report["max_errors"], errors)
                self.assertEqual(report["host_state_tolerance"], 1e-8)

    def test_fallback_is_distinct_from_the_simulink_witness(self):
        runs = read_json(ROOT / "provenance.json")["runs"]
        run = next(r for r in runs if r["run"] == 48597656109)
        record = read_json(ROOT / "run-48597656109/fallback/host-selection.json")
        self.assertIs(record["fallback"], True)
        self.assertIs(record["passed"], True)
        self.assertEqual(record["requested"], "auto")
        self.assertEqual(record["selected"], "fmpy")
        self.assertEqual(record["reason"], "matlab_missing")
        self.assertEqual(record["phase"], "complete")
        self.assertEqual(record["code_commit"], run["sha"])
        self.assertEqual(record["fmu_sha256"], run["fmu_sha256"])
        self.assertEqual(record["fixture_sha256"], sha256(SHARED / "fixture.json"))
        attempt = run["simulink_attempt_fields"]
        self.assertEqual(attempt["status"], "started")
        self.assertEqual(attempt["reason"], "simulink_checked_out")
