"""Source-blocked Sun record plus a separate, controller-free native plant fixture."""

import argparse
import math
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from benchmarks import cd_dq
from benchmarks.paper_replay_evidence import PAPER, archive_stream, digest, publish
from oeal.agent_tools import record_ledger_object
from oeal.foc import FOCConfig
from oeal.models import MotorParameters
from oeal.multiphysics import InverterParameters, ThermalParameters, inverter_voltage
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.transforms import inverse_park

DOI = "10.1109/TIE.2025.3552258"
MOTOR = MotorParameters(0.3, 0.0008, 0.0008, 0.03, 7, 0.002)
T, W = 1e-4, math.tau * 100
CTRL = FOCConfig(control_period_s=T, vdc_v=48.0)
THERM = ThermalParameters(switching_hz=1 / T)
COLUMNS = (
    "time_s theta_rad id_a iq_a request_d_v request_q_v applied_d_v applied_q_v "
    "alias_d_v alias_q_v end_d_a end_q_a ref_d_a ref_q_a alt_d_a alt_q_a "
    "error_d_v error_q_v"
)


def fixture(periodic, step):
    inv = InverterParameters(
        deadtime_s=1e-6 if periodic else 0.0, device_drop_v=0.08 if periodic else 0.0
    )
    x = np.array([0.0, 3.0])
    alt = x.copy()
    voltage = np.array([-W * 0.0008 * 3.0, 0.3 * 3 + W * 0.03])
    nominal = cd_dq.matrix(MOTOR, W, T)
    trace = []
    for k in range(2000):
        t = k * T
        motor = replace(MOTOR, stator_resistance_ohm=0.42) if step and k >= 1000 else MOTOR
        command = inverse_park(*voltage, W * t)
        vd, vq, bus = inverter_voltage(t, [*x, W * t / 7], *command, motor, CTRL, THERM, inv)
        u = np.array([vd, vq])
        exact = cd_dq.matrix(motor, W, T) @ np.r_[x, u, 1.0]
        other = np.linalg.solve(nominal[:, 2:4], exact - nominal[:, :2] @ x - nominal[:, 4])
        if max(np.linalg.norm(z) for z in (voltage, u, other)) > bus / math.sqrt(3):
            raise ValueError("port fixture outside modulation domain")
        end = cd_dq.advance(motor, W, x, u, T, 4)
        alt = cd_dq.advance(MOTOR, W, alt, other, T, 4)
        trace.append([t, W * t, *x, *voltage, *u, *other, *end, *exact, *alt, *(voltage - u)])
        x = end
    arr = np.array(trace)
    bins = np.fft.rfft(arr[500:1000, -2:], axis=0) / 250.0
    return trace, dict(
        max_reference_a=float(np.max(abs(arr[:, 10:12] - arr[:, 12:14]))),
        max_alias_a=float(np.max(abs(arr[:, 10:12] - arr[:, 14:16]))),
        peak_terminal_alias_gap_v=float(np.max(np.linalg.norm(arr[:, 6:8] - arr[:, 8:10], axis=1))),
        sixth_v=float(np.linalg.norm(bins[30])),
        inverter=asdict(inv),
        R_step=step,
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    plant = root / "plant_only"
    plant.mkdir()
    streams, cases = {}, {}
    for key, p, s in (
        ("null", False, False),
        ("periodic", True, False),
        ("step", False, True),
        ("mixed", True, True),
    ):
        trace, cases[key] = fixture(p, s)
        streams[key] = archive_stream(
            plant,
            key,
            COLUMNS,
            trace,
            "Synthetic port probe only. Sample at start. Endpoints after one held dq interval. "
            "The alternative plant retains nominal R and receives a different terminal voltage.",
        )
    checks = dict(
        expm=all(m["max_reference_a"] < 1e-7 for m in cases.values()),
        alias=all(m["max_alias_a"] < 1e-6 for m in cases.values()),
        ports=cases["mixed"]["peak_terminal_alias_gap_v"] > 0.1,
        spectrum=cases["periodic"]["sixth_v"] > 0.01 and cases["step"]["sixth_v"] < 1e-10,
    )
    code = publish(
        plant,
        __file__,
        None,
        {},
        streams,
        dict(
            scope="UNATTRIBUTED PLANT ONLY. No paper controller, ESO or VSI law.",
            motor=asdict(MOTOR),
            bus_v=48.0,
            omega_rad_s=W,
            sample_s=T,
            substeps=4,
            steps=2000,
            R_step_ohm=0.42,
            step_tick=1000,
            switching_hz=1 / T,
            initial_dq_a=[0.0, 3.0],
            basis="600 Hz pre-step component over ticks [500,1000), peak vector norm.",
            dq_binding=digest(cd_dq.__file__),
            cases=cases,
        ),
        ["Independent preflight only."],
        checks,
    )
    native = read_json(plant / "evidence.json")
    record = dict(
        doi=DOI,
        status="blocked_source",
        scientific_acceptance="not_evaluated",
        source_scope="metadata_and_abstract_only",
        closed_loop_admission="blocked",
        full_paper_admission="blocked",
        runs={},
        streams={},
        models={},
        checks={},
        binding_sha256=digest(__file__),
        blockers=[
            "No accessible matching full text or accepted manuscript.",
            "ESO update, timing, voltage law, tuning and author settings remain unbound.",
        ],
        settings=dict(
            source_note_sha256=digest(PAPER / "cd_sun.md"),
            public_abstract="https://ieeexplore.ieee.org/document/10944655/",
            closed_record="https://opus.lib.uts.edu.au/handle/10453/188637",
            source_checked="2026-12-29",
            paper_runs=0,
            article_number=10944655,
            independent_preflight=native["ledger_object_sha256"],
        ),
    )
    ledger = root / "ledger"
    ledger.mkdir()
    sha = record_ledger_object(ledger, record)
    record_ledger_object(ledger, record, verify_existing=True)
    _write_json(root / "evidence.json", record | dict(ledger_object_sha256=sha))
    _write_json(
        root / "view.json",
        dict(
            ledger_object_sha256=sha,
            nodes=[],
            signals=[],
            models={},
            settings=record["settings"],
            experiment=record,
        ),
    )
    print(DOI, sha, "blocked_source", "zero paper executions")
    return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
