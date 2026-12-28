"""Source-bound standstill specialization; never grants scientific admission."""

import cmath
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.agent_tools import record_ledger_object
from oeal.algorithm_model import compile_model
from oeal.models import MotorParameters
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_source import ingest_source, read_json

PAPER = Path(__file__).resolve().parents[1] / "examples" / "paper"
TEXT = PAPER / "yuan_standstill.md"
SPEC = PAPER / "yuan_standstill.json"
CITATION = "Yuan et al. 10.1109/TIE.2025.3567673; derived standstill transcription"
R, L, TS, BETA, SIGMA = .6, .0018, .0001, .64, .95
G = 1 - R * TS / L
D = TS / L
RA = BETA * L / TS
XI = RA * D


def sample_sequence():
    return {"inputs": [
        {"ref_q": .1 if k >= 10 else 0., "current_q": ((k * 17) % 19 - 9) * .003}
        for k in range(300)
    ]}


class YuanStandstillTests(unittest.TestCase):
    def setUp(self):
        self.source = ingest_source(TEXT, citation=CITATION, source_kind="transcription")
        self.spec = read_json(SPEC)
        self.model = generate_algorithm(self.spec, self.source)

    def test_old_state_and_signed_recurrence(self):
        # Derive coefficients from the paper's standstill plant and cascade,
        # not the generated model's self-report or its coefficient JSON.
        cols, rows, receipt = run_generated(self.model, self.source, sample_sequence())
        e1 = e2 = v1 = v2 = old = 0.
        for row, sample in zip(rows, sample_sequence()["inputs"], strict=True):
            r, q = sample["ref_q"], sample["current_q"]
            e = r - q
            v = (RA * (e + (SIGMA - G) * e1 + (-SIGMA * G + XI) * e2)
                 + (1 - BETA) * v1 + BETA * v2)
            cmd = v - RA * q - SIGMA * old
            expect = {"output.cmd_q": cmd, "state_before.e1": e1,
                      "state_before.e2": e2, "state_before.v1": v1,
                      "state_before.v2": v2, "state_before.cmd_prev": old,
                      "state_after.e1": e, "state_after.e2": e1,
                      "state_after.v1": v, "state_after.v2": v1,
                      "state_after.cmd_prev": cmd}
            for name, value in expect.items():
                self.assertAlmostEqual(row[cols.index(name)], value, places=10)
            e2, e1, v2, v1, old = e1, e, v1, v, cmd
        self.assertEqual(receipt["scientific_acceptance"], "not_evaluated")
        self.assertEqual(receipt["ticks"], 300)

    def test_standstill_linear_closed_loop_witness(self):
        model = compile_model(self.spec, self.source)
        state = model.initial_state
        q = previous_command = ref1 = expected = 0.
        # Eq. 6 scalar plant; independent reduced transfer beta/(z*(z+beta-1)).
        for k in range(300):
            ref = .1 if k >= 10 else 0.
            self.assertAlmostEqual(q, expected, places=11)
            result = model.step({"ref_q": ref, "current_q": q}, state)
            command = result["outputs"]["cmd_q"]
            state = result["state"]
            q, previous_command = G * q + D * previous_command, command
            expected = (1 - BETA) * expected + BETA * ref1
            ref1 = ref

    def test_feedback_port_conventions_outside_standstill(self):
        # Accepted manuscript, Eqs. 5, 6 and 19. The unsaturated scalar -F*i
        # contribution is rotated together with U_dq1 at the final output.
        # This checks an identity only, without enabling a rotating model.
        for w in (-500, 0, 500):
            delta = D * cmath.exp(-2j * w * TS)
            direct = delta * RA
            compensated = delta * cmath.exp(2j * w * TS) * RA
            self.assertAlmostEqual(abs(compensated - XI), 0, places=14)
            if w:
                self.assertGreater(abs(direct - XI), .06)
            else:
                self.assertEqual(direct, XI)

    def test_native_fixed_speed_plant_witness(self):
        # Native electrical projection only; not an admitted study profile.
        model = compile_model(self.spec, self.source)
        case = Case(R, L, 0, TS, 1, 0)
        motor = MotorParameters(R, L, L, .15, 4, 1)
        astate = nstate = model.initial_state
        q = acmd = ncmd = 0.
        native = np.zeros(2)
        maxerr = 0.
        for k in range(300):
            ref = .1 if k >= 10 else 0.
            ar = model.step({"ref_q": ref, "current_q": q}, astate)
            nr = model.step({"ref_q": ref, "current_q": float(native[1])}, nstate)
            q = G * q + D * acmd
            native = advance_electrical(case, motor, native, k * TS, 0., ncmd, 16)
            maxerr = max(maxerr, abs(q - native[1]))
            acmd, ncmd = ar["outputs"]["cmd_q"], nr["outputs"]["cmd_q"]
            astate, nstate = ar["state"], nr["state"]
        self.assertAlmostEqual(maxerr, .001400097419278476, places=10)
        self.assertAlmostEqual(native[1], .1, places=10)

    def test_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "no reviewed confirmation profile"):
            confirm_generated(self.model, self.source, "yuan-active-resistance-standstill")
        with self.assertRaisesRegex(ValueError, "Fang equation transcription"):
            confirm_generated(self.model, self.source)
        with self.assertRaisesRegex(ValueError, "differs"):
            run_generated(self.model | {"scientific_acceptance": "accepted"},
                          self.source, sample_sequence())

    def test_public_cli_receipt_and_immutable_ledger(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            sequence = root / "sequence.json"
            sequence.write_text(json.dumps(sample_sequence()))

            def cli(*args):
                subprocess.run([sys.executable, "-m", "oeal", *map(str, args)],
                               check=True, capture_output=True, text=True)

            cli("paper-ingest", TEXT, "--citation", CITATION, "--source-kind",
                "transcription", "--output", root / "source.json")
            cli("generate-algorithm", SPEC, "--source", root / "source.json",
                "--paper", TEXT, "--output", root / "model.json")
            cli("run-algorithm", root / "model.json", "--source", root / "source.json",
                "--paper", TEXT, "--sequence", sequence, "--output", root / "run")
            receipt = read_json(root / "run/receipt.json")
            trace = root / "run/trace.csv"
            self.assertEqual(
                receipt["trace_sha256"], hashlib.sha256(trace.read_bytes()).hexdigest()
            )
            self.assertEqual(receipt["ticks"], 300)
            with trace.open(newline="") as file:
                self.assertEqual(len(list(csv.reader(file))), 301)
            self.assertEqual(receipt["scientific_acceptance"], "not_evaluated")
            ledger = root / "ledger"
            ledger.mkdir()
            record = {
                "evidence_level": "model_simulated", "receipt": receipt,
                "scientific_acceptance": "not_evaluated",
                "closed_loop_admission": "blocked_no_reviewed_profile",
            }
            digest = record_ledger_object(ledger, record)
            self.assertEqual(digest, record_ledger_object(ledger, record, verify_existing=True))
            with self.assertRaisesRegex(ValueError, "corrupt"):
                record_ledger_object(ledger, record | {"scientific_acceptance": "accepted"},
                                     verify_existing=True)

