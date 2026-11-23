"""Compile and call the existing binary32 PI state transition on a Linux host."""

import ctypes
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PI_F32_SOURCE = ROOT / "firmware/oeal_current_pi_f32.c"
PI_F32_HEADER = PI_F32_SOURCE.with_suffix(".h")
PI_F32_FLAGS = (
    "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic",
    "-Wdouble-promotion", "-Wconversion", "-ffp-contract=off",
)
PI_F32_ABS = 2e-4
PI_F32_REL = 2e-5


def f32(values):
    return [ctypes.c_float(value).value for value in values]


class NativePI32:
    def __init__(self, library_path):
        command = ["gcc", *PI_F32_FLAGS, "-shared", "-fPIC", str(PI_F32_SOURCE),
                   "-lm", "-o", str(library_path)]
        subprocess.run(command, check=True)
        compiler = subprocess.check_output(["gcc", "--version"], text=True).splitlines()[0]
        self.build = {"compiler": compiler, "command": command}
        library = ctypes.CDLL(str(library_path.resolve()))
        self.kernel = library.oeal_pi_step_f32
        self.kernel.argtypes = [ctypes.POINTER(ctypes.c_float)] * 4
        self.kernel.restype = ctypes.c_int

    def step(self, parameters, state, inputs):
        p = (ctypes.c_float * 7)(*parameters)
        previous = (ctypes.c_float * 2)(*state)
        sample = (ctypes.c_float * 7)(*inputs)
        output = (ctypes.c_float * 8)(*([999.0] * 8))
        before = (bytes(p), bytes(previous), bytes(sample))
        status = self.kernel(p, previous, sample, output)
        if before != (bytes(p), bytes(previous), bytes(sample)):
            raise AssertionError("C modified read-only input/state buffers")
        return status, list(output)
