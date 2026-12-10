"""Select a host only for the frozen OEAL joint pulse witness, never for arbitrary models."""

import argparse
import json
import os
import platform
import subprocess
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import pulse

HERE = Path(__file__).resolve().parent
MATLAB_OUTPUTS = ("simulink.csv", "simulink-delayed.csv", "simulink.json")
MAPPING = (
    ("id_a", "0", "output", "A"), ("iq_a", "1", "output", "A"),
    ("motor_angle_rad", "2", "output", "rad"), ("motor_speed_rad_s", "3", "output", "rad/s"),
    ("load_angle_rad", "4", "output", "rad"), ("load_speed_rad_s", "5", "output", "rad/s"),
    ("winding_c", "6", "output", "degC"), ("case_c", "7", "output", "degC"),
    ("board_c", "8", "output", "degC"), ("input_energy_j", "9", "output", "J"),
    ("load_work_j", "10", "output", "J"), ("ambient_heat_j", "11", "output", "J"),
    ("vd_v", "12", "input", "V"), ("vq_v", "13", "input", "V"),
    ("load_nm", "14", "input", "N*m"), ("board_w", "15", "input", "W"),
    ("internal_step_s", "16", "parameter", "s"), ("shaft_nm", "17", "output", "N*m"),
)
UNAVAILABLE = {"simulink_not_installed", "simulink_checkout_refused", "matlab_missing"}


class GateError(Exception):
    """Stable, publishable reason for holding the experiment without substitution."""


def verify_compatible(bundle, expected_commit):
    provenance = pulse.verify(bundle, expected_commit)
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("fixture host ABI is not Linux x86-64")
    # Trusted OEAL build input only. Hash checks do not authenticate arbitrary native FMUs.
    with ZipFile(bundle / pulse.FMU_NAME) as fmu:
        names = fmu.namelist()
        if len(names) != len(set(names)) or "binaries/linux64/oeal_joint.so" not in names:
            raise ValueError("unexpected FMU archive entries")
        info = fmu.getinfo("modelDescription.xml")
        if info.file_size > 64 * 1024:
            raise ValueError("unexpected model description size")
        xml = ET.fromstring(fmu.read(info))
        with fmu.open("binaries/linux64/oeal_joint.so") as binary:
            head = binary.read(20)
        if head[:6] != b"\x7fELF\x02\x01" or head[16:20] != b"\x03\x00\x3e\x00":
            raise ValueError("FMU binary is not a Linux x86-64 shared object")
    cs = xml.find("CoSimulation")
    if (
        xml.tag != "fmiModelDescription" or xml.get("fmiVersion") != "2.0"
        or xml.get("modelName") != "OEALJointPlant" or cs is None
        or cs.get("modelIdentifier") != "oeal_joint" or xml.find("ModelExchange") is not None
    ):
        raise ValueError("incompatible FMI experiment type")
    values = tuple(
        (
            v.get("name"), v.get("valueReference"), v.get("causality"),
            v.find("Real").get("unit") if v.find("Real") is not None else None,
        )
        for v in xml.findall("./ModelVariables/ScalarVariable")
    )
    if values != MAPPING:
        raise ValueError("incompatible flat FMU port ordering, type or unit")
    return provenance


def resolve_matlab(command):
    if os.path.dirname(command):
        if not Path(command).is_absolute():
            raise GateError("matlab_path_must_be_absolute")
        paths = [Path(command)]
    else:
        paths = [Path(directory or ".") / command
                 for directory in os.environ.get("PATH", os.defpath).split(os.pathsep)]
    uncertified = False
    for name in paths:
        try:
            name.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            uncertified = True
            continue
        if name.is_file() and os.access(name, os.X_OK):
            # Preserve launcher symlinks; only anchor the discovered path to the caller's cwd.
            return name.absolute()
        uncertified = True
    if uncertified:
        raise GateError("matlab_path_not_executable_or_unknown")
    return None


def attempt_matlab(executable, bundle, out, timeout):
    token = uuid.uuid4().hex
    env = {**os.environ, "OEAL_FMU_TOKEN": token, "OEAL_FMU_BUNDLE": str(bundle),
           "OEAL_FMU_OUTPUT": str(out)}
    try:
        child = subprocess.run(
            [str(executable), "-batch", "oeal_simulink_fmu_launch"],
            cwd=HERE, env=env, check=False, capture_output=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise GateError("matlab_timeout_no_substitution") from exc
    except OSError as exc:
        raise GateError("matlab_startup_unknown") from exc
    # A thrown library/checkout error or broken process is not evidence of absence.
    # Do not export license-manager messages or captured stdout/stderr.
    if child.returncode:
        raise GateError("matlab_nonzero_no_substitution")
    return interpret_matlab_receipt(out, token)


def interpret_matlab_receipt(out, token):
    try:
        witness = json.loads((out / "matlab-attempt.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GateError("matlab_missing_or_bad_receipt") from exc
    if (
        not isinstance(witness, dict) or type(witness.get("schema")) is not int
        or witness["schema"] != 1 or witness.get("token") != token
        or witness.keys() != {"schema", "token", "arch", "release", "status", "reason"}
    ):
        raise GateError("matlab_missing_or_bad_receipt")
    status, reason = witness["status"], witness["reason"]
    if witness["arch"] != "glnxa64" or witness["release"] != "2026a":
        raise GateError("matlab_runtime_incompatible")
    if status == "started" and reason == "simulink_checked_out":
        return "simulink", reason
    if status == "unavailable" and reason in (
        "simulink_not_installed", "simulink_checkout_refused",
    ):
        if any((out / path).exists() for path in MATLAB_OUTPUTS):
            raise GateError("conflicting_matlab_execution_evidence")
        return None, reason
    raise GateError("matlab_missing_or_bad_receipt")


def run(bundle, out, requested, expected_commit, *, matlab="matlab", timeout=300):
    if requested not in {"auto", "simulink", "fmpy"}:
        raise GateError("unknown_requested_host")
    bundle, out = bundle.resolve(), out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    record = {"requested": requested, "selected": None, "reason": None, "passed": False,
              "phase": "verify_fixture", "fallback": False}
    report = out / "host-selection.json"
    pulse.write_json(report, record)
    try:
        try:
            provenance = verify_compatible(bundle, expected_commit)
        except (OSError, BadZipFile, KeyError, TypeError, ValueError, ET.ParseError) as exc:
            raise GateError("fixture_incompatible_or_invalid") from exc
        record.update(
            fmu_sha256=provenance["fmu_sha256"], code_commit=provenance["code_commit"],
            fixture_sha256=pulse.sha256(bundle / "fixture.json"), phase="preflight",
        )
        if requested == "fmpy":
            selected, reason = "fmpy", "explicit_fmpy"
        else:
            executable = resolve_matlab(matlab)
            if executable is None:
                selected, reason = None, "matlab_missing"
            else:
                selected, reason = attempt_matlab(executable, bundle, out, timeout)
            if selected is None:
                if requested != "auto" or reason not in UNAVAILABLE:
                    raise GateError(reason)
                selected = "fmpy"
                record["fallback"] = True
        record.update(selected=selected, reason=reason, phase="host_validation")
        pulse.write_json(report, record)
        if selected == "fmpy":
            pulse.run_open(bundle, out)
        else:
            pulse.record_host(bundle, out, "simulink")
        receipt = json.loads((out / f"{selected}-witness.json").read_text(encoding="utf-8"))
        if receipt.get("passed") is not True or receipt.get("host") != selected or any(
            receipt[k] != record[k] for k in ("fmu_sha256", "code_commit", "fixture_sha256")
        ):
            raise GateError("host_evidence_binding_failed")
        record.update(phase="complete", passed=True)
    except GateError as err:
        record.update(error=str(err))
        raise
    except Exception as err:
        record.update(error="host_execution_or_evidence_failed")
        raise GateError("host_execution_or_evidence_failed") from err
    finally:
        pulse.write_json(report, record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("auto", "simulink", "fmpy"), required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--matlab-bin", default="matlab")
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error("--timeout must be positive")
    try:
        run(args.bundle, args.output, args.backend, args.expected_commit,
            matlab=args.matlab_bin, timeout=args.timeout)
    except (GateError, OSError) as exc:
        raise SystemExit(f"Frozen joint pulse blocked: {exc}") from None


if __name__ == "__main__":
    main()
