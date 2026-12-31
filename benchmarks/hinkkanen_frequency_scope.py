"""Conditional harmonic tracking of reviewed Hinkkanen Eq. 32, not author measurements."""

import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import hinkkanen_reference as ref
from benchmarks import reproduce_hinkkanen as h
from benchmarks.paper_replay_evidence import reviewed
from oeal.algorithm_model import compile_model

N = 20  # Ts=.5 ms, 100 Hz source design alpha -> one coherent period.
P = 1 - math.exp(-h.ALPHA * h.TS)
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "examples/paper/hinkkanen_syrm.md": h.SOURCE,
    "benchmarks/reproduce_hinkkanen.py": (
        "3dc8b4f7d663060b778ab0bf6c809beb006173f8f361d34ce8e44af4261866e3"
    ),
    "benchmarks/hinkkanen_reference.py": (
        "23f7b1603aeac56680687f0ea66b03593343cf4bd6dfbad1d45f63edd1fb5345"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}



def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def branch_spec(source, name):
    design = 4 if name.startswith("d4") else 2
    spec = h.proposal(source, design, printed=name.endswith("printed"))
    if name == "d2_endpoint":
        f, _ = h.plant(design=2)
        _, g0 = h.plant(rs=0)
        for prefix, mat in zip(("kt", "ki", "k1", "k2"),
                               h._placement(f, g0, 1 - P), strict=True):
            for pair, value in zip(("dd", "dq", "qd", "qq"), mat.flat, strict=True):
                spec["parameters"][prefix + "_" + pair]["value"] = round(float(value), 11)
        spec["id"] = "hinkkanen_endpoint_frequency_probe"
        spec["assumptions"].append("Prior post hoc endpoint hypothesis, not author design.")
    gains = [np.array([spec["parameters"][p + "_" + q]["value"]
                      for q in ("dd", "dq", "qd", "qq")]).reshape(2, 2)
             for p in ("kt", "ki", "k1", "k2")]
    return spec, gains


def response(gains, f, g, z):
    """Independent complex balance from current, old sum, previous command equations."""
    kt, ki, k1, k2 = gains
    i = np.eye(2)
    zero = np.zeros((2, 2))
    # z I_phys = F I_phys + G U_old; z X = X+R-I_phys; z U_old=command
    mat = np.block([[z * i - f, zero, -g],
                    [i, (z - 1) * i, zero],
                    [k1, -ki, z * i + k2]])
    return np.linalg.solve(mat, np.vstack((zero, i, kt)))


def encode_complex(value):
    return {"real": value.real.tolist(), "imag": value.imag.tolist()}


def verify_dependencies():
    for name, expected in PINS.items():
        path = ROOT / name
        if path.resolve() != path or not path.is_file() or digest(path) != expected:
            raise ValueError("reviewed Hinkkanen dependency differs")


def experiment():
    verify_dependencies()
    source = reviewed(h.PAPER_PATH, h.DOI, h.SOURCE)
    f, g = ref._sample(1.0)  # independent stationary flux DOP853 basis
    z = np.exp(2j * math.pi / N)
    target = P / (z * (z - (1 - P)))
    clock = h.Case(h.R, h.LD, 200, h.TS, 1, 0)
    motor = h._SynRM(h.LQ)
    result = {}
    for name in ("d4_eq", "d4_printed", "d2_eq", "d2_printed",
                 "d2_endpoint", "d4_old_angle"):
        spec, gains = branch_spec(source, name)
        wrong = name == "d4_old_angle"
        # Negative uses old issue angle: physical held vector is rotated by -omega Ts
        # relative to prior command's expected frame. Keep controller memory unchanged.
        geff = g @ ref._rotation(-h.W * h.TS) if wrong else g
        phasor = response(gains, f, geff, z)
        model = compile_model(spec, source)
        recovered = np.zeros((2, 2), complex)
        parity = current_closure = sum_closure = held_closure = 0.
        peak_command = 0.
        for axis in range(2):
            initial = phasor[:, axis].real
            current = initial[:2].copy()
            state = dict(zip(
                ("x_d", "x_q", "held_d", "held_q"), map(float, initial[2:]), strict=True
            ))
            data = []
            for k in range(N):
                time = k * h.TS
                r = np.eye(2)[axis] * (z**k).real
                data.append(current.copy())
                parity = max(parity, float(abs(current - (phasor[:2, axis] * z**k).real).max()))
                output = model.step(dict(i_d=float(current[0]), i_q=float(current[1]),
                                         r_d=float(r[0]), r_q=float(r[1])), state)
                cmd = [output["outputs"]["cmd_d"], output["outputs"]["cmd_q"]]
                peak_command = max(peak_command, float(np.linalg.norm(cmd)))
                held = h.inverse_park(state["held_d"], state["held_q"],
                                      h.W * (time - h.TS if wrong else time))
                current = h.advance_electrical(clock, motor, current, time, *held, 64)
                state = output["state"]
            current_closure = max(current_closure, float(abs(current - initial[:2]).max()))
            sum_closure = max(sum_closure, abs(state["x_d"] - initial[2]),
                              abs(state["x_q"] - initial[3]))
            held_closure = max(held_closure, abs(state["held_d"] - initial[4]),
                               abs(state["held_q"] - initial[5]))
            recovered[:, axis] = 2 / N * np.exp(-2j * math.pi * np.arange(N) / N) @ np.array(data)
        result[name] = dict(
            response_a_per_a=encode_complex(recovered),
            reference_a_per_a=encode_complex(phasor[:2]),
            cross_axis_max_a_per_a=float(max(abs(recovered[1, 0]), abs(recovered[0, 1]))),
            target_complex_max_error=float(abs(recovered - target*np.eye(2)).max()),
            reference_max_error_a=max(parity, float(abs(recovered - phasor[:2]).max())),
            periodic_current_closure_a=current_closure,
            periodic_sum_closure_a=sum_closure,
            periodic_held_closure_v=held_closure,
            peak_sampled_command_v=peak_command,
        )
    return dict(
        schema="oeal.hinkkanen-frequency-scope/1", doi=h.DOI,
        source_transcription_sha256=h.SOURCE, code_sha256=digest(__file__),
        prior_runner_sha256=digest(h.__file__), reference_sha256=digest(ref.__file__),
        dependency_sha256=PINS,
        native_core_sha256={m.__name__: digest(m.__file__) for m in
                            (h.pmsm, h.multiphysics, h.transforms)},
        period_s=h.TS, electrical_frequency_hz=200, reference_frequency_hz=100,
        peak_reference_a=1., native_holds=6*2*N, rk4_substeps=6*2*N*64,
        target=encode_complex(np.array(target)),
        scope="Reviewed transcription, nominal linear SyRM, periodic steady-state initialization, "
        "ideal unlimited stationary holds. Not source sinusoidal test, measured FRF, startup, "
        "PWM, general stability or original/hardware acceptance. No new source PDF retrieved. "
        "Endpoint prior hypothesis only.",
        cases=result,
    )


def write_result(output):
    output = Path(output).absolute()
    if output.parent.resolve() != output.parent or not output.parent.is_dir():
        raise ValueError("output parent must be an existing real directory")
    if os.path.lexists(output):
        raise FileExistsError(output)
    data = json.dumps(experiment(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    with tempfile.TemporaryDirectory(dir=output.parent) as root:
        staged = Path(root) / "aggregate.json"
        staged.write_text(data, encoding="utf-8")
        # Exclusive publication of a complete file; competing writers cannot overwrite it.
        os.link(staged, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_result(args.output)
