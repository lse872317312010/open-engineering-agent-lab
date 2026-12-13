"""Validate a local manufacturer model and probe a single, identified SPICE backend."""

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "hu_junction"))
from heat import check, sha, verified, write_json  # noqa: E402
from spice import executable  # noqa: E402

PIN = "d7ba5ecc332a0ea428b659d2663ef57b5ffa9006d80cbc6077a6bf7017878636"
PLAN = json.loads(verified((ROOT / "contract.json").read_bytes(), PIN, "single-device study"))
SOURCE = PLAN["source"]
INIT = "* Fixed local PSpice library input\nunset osdi_enabled\nset ngbehavior=ps\n"
BASE = """OEAL isolated single device - local library
.include fet.lib
.temp 25
.options tnom=27 reltol=1e-7 abstol=1e-12 vntol=1e-9 method=gear maxord=2 itl4=120
"""
CONTROL = """.control
set wr_singlescale
set numdgt=17
"""
FINISH = "quit\n.endc\n.end\n"
PROBE = (
    BASE
    + """Vgg g 0 4.5
Itest 0 d DC 4
Xuut d g 0 CSD17313Q2
"""
    + CONTROL
    + """op
showmod #xuut.nmos : version
wrdata data.dat v(d)
"""
    + FINISH
)


def library_bytes(raw):
    verified(raw, SOURCE["zip_sha256"], "TI SLLM105B")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        data = archive.read(SOURCE["member"])
    return verified(data, SOURCE["member_sha256"], "CSD17313Q2 library")


def acquire(path):
    if path is None:
        with urllib.request.urlopen(SOURCE["library_url"], timeout=45) as response:
            return library_bytes(response.read(65537))
    return library_bytes(path.read_bytes())


def dialect(original, mode):
    verified(original, SOURCE["member_sha256"], "local model input")
    if mode == "original":
        return original
    check(
        mode in ("bsim", "bsim_parameters", "bsim_parameters_res", "bsim_parameters_res_npeak"),
        "unregistered conversion",
    )
    # Exact one-token selector change, no coefficient tuning or version replacement.
    data, n = re.subn(rb"(?i)(\bLEVEL\s*=\s*)7(\s+Version\s*=\s*3\.2\b)", rb"\g<1>8\2", original)
    check(n == 1, "expected one BSIM selector")
    if "parameters" in mode:
        data, n = re.subn(rb"(?im)^(\.PARAM\s+\w+)([ \t]+)", rb"\1=\2", data)
        check(n == 4, "parameter token count")
    if "res" in mode:
        data, n = re.subn(rb"(?i)(\.model\s+rtemp\s+)res\b", rb"\1R", data)
        check(n == 1, "resistor type")
    if "npeak" in mode:
        data, n = re.subn(rb"(?i)\bNCH\b", b"NPEAK", data)
        check(n == 1, "spelling")
    return data


def diagnostic(text):
    patterns = {
        "unrecognized": r"unrecognized|unknown (?:model|device|parameter)|ignored|unsupported",
        "version": r"not matched|using default|use default|not supported",
        "warning": r"\bwarning\b",
        "invalid": r"\berror\b|fatal|aborted|interrupt|singular matrix|failed|timestep too small",
        "parser": r"undefined parameter|syntax error|model type mismatch|unknown parameter",
    }
    return [key for key, pattern in patterns.items() if re.search(pattern, text, re.I)]


def probe_check(code, text, present):
    flags = diagnostic(text)
    kernel = bool(re.search(r"\bbsim3v32\b", text, re.I))
    revision = bool(re.search(r"(?im)^\s*version\s+3\.2\s*$", text))
    ready = bool(code == 0 and present and not flags and kernel and revision)
    return dict(
        exit_code=code,
        produced=present,
        flags=flags,
        bsim3v32=kernel,
        version_3_2=revision,
        accepted=ready,
    )


def execute(engine, folder, deck, model):
    """No inherited per-user settings. Do not persist or send the model or model dump."""
    folder = folder.resolve()
    (folder / "spinit").write_text(INIT, encoding="ascii")
    (folder / "fet.lib").write_bytes(model)
    (folder / "cell.cir").write_text(deck, encoding="ascii")
    env = dict(HOME=str(folder), SPICE_SCRIPTS=str(folder), LC_ALL="C", PATH=os.defpath)
    result = subprocess.run(
        [str(engine), "-n", "-b", "cell.cir"],
        cwd=folder,
        env=env,
        check=False,
        timeout=75,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    path = folder / "data.dat"
    return result.returncode, result.stdout, path.read_bytes() if path.exists() else None


def probe(original, binary, debug=False):
    engine = executable(binary)
    verified(engine.read_bytes(), PLAN["dialect"]["engine_sha256"], "SPICE")
    attempts = []
    for mode in (
        "original",
        "bsim",
        "bsim_parameters",
        "bsim_parameters_res",
        "bsim_parameters_res_npeak",
    ):
        model = dialect(original, mode)
        with tempfile.TemporaryDirectory() as tmp:
            code, log, raw = execute(engine, Path(tmp), PROBE, model)
        text = log.decode("utf-8", "replace")
        if debug:
            print(mode, code, flush=True)
            for line in text.splitlines():
                if re.search(
                    r"warning|error|ignored|unknown|unrecognized|bsim3|version|abort|compatibility|failed",
                    line,
                    re.I,
                ):
                    print(line[:128])
        result = probe_check(code, text, bool(raw))
        attempts.append(dict(mode=mode, derived_sha256=sha(model), **result))
        if result["accepted"]:
            value = float(np.loadtxt(io.BytesIO(raw)).ravel()[-1])
            check(np.isfinite(value), "nonfinite DC observation")
            attempts[-1].update(observation_v=value)
            return dict(backend="ngspice-41", selected=mode, attempts=attempts, passed=True)
    return dict(backend="ngspice-41", selected=None, attempts=attempts, passed=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--ngspice", required=True, type=Path)
    cli.add_argument("--model", type=Path, help="local unmodified SLLM105B ZIP")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    r = probe(acquire(args.model), args.ngspice)
    write_json(args.out, r)
    print(r)
    if not r["passed"]:
        sys.exit(2)
