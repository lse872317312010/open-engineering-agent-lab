"""Transfer an already validated plant into the pinned servo test without rebuilding it."""

import hashlib
import json
import math
import tempfile
from dataclasses import dataclass
from pathlib import Path

from oeal.backends import fmi_servo

FMU = "oeal-servo.fmu"
REPORT = "validation.json"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _fields(items):
    fields = dict(items)
    if len(fields) != len(items):
        raise ValueError("duplicate plant validation field")
    return fields


def _finite(text):
    number = float(text)
    if not math.isfinite(number):
        raise ValueError("non-finite plant validation number")
    return number


def _require(condition, detail):
    if not condition:
        raise ValueError("configurable FMI evidence mismatch: " + detail)


def _bytes(path):
    _require(path.is_file() and not path.is_symlink(), path.name)
    return path.read_bytes()


def _report_metadata(raw):
    data = json.loads(raw, object_pairs_hook=_fields, parse_float=_finite, parse_constant=_finite)
    _require(isinstance(data, dict) and data.get("passed") is True, "validation failed")
    cases = data.get("cases")
    _require(
        isinstance(cases, list)
        and all(isinstance(c, dict) and c.get("passed") is True for c in cases)
        and [c.get("id") for c in cases] == ["default", "mismatch", "salient-pp4"],
        "plant cases",
    )
    return data.get("metadata")


@dataclass(frozen=True)
class Receipt:
    metadata: dict
    validation_sha256: str | None

    def verify(self, plant, destination):
        """Check the actual files again before the final servo receipt is written."""
        for folder in (plant, destination):
            _require(_sha(_bytes(folder / FMU)) == self.metadata["archive_sha256"], "archive")
        if self.validation_sha256 is not None:
            _require(_sha(_bytes(plant / REPORT)) == self.validation_sha256, "plant report")


def stage(plant, destination, commit, build, *, required):
    """CI requires the first report. A present but invalid report always blocks fallback."""
    report = plant / REPORT
    if required or report.exists() or report.is_symlink():
        raw = _bytes(report)
        metadata = _report_metadata(raw)
        digest = _sha(raw)
    else:
        _, metadata = build()
        digest = None
    _require(isinstance(metadata, dict), "metadata")
    _require(metadata.get("code_commit") == commit, "code commit")
    _require(metadata.get("fmpy") == "0.3.26", "FMPy")
    _require(metadata.get("binary_sha256") == fmi_servo.BINARY_SHA256, "binary")
    _require(metadata.get("source_sha256") == fmi_servo.SOURCE_SHA256, "source")
    expected = metadata.get("archive_sha256")
    # load_asset checks the registered C source, library, descriptor and FMI ports.
    _require(fmi_servo.load_asset(plant)["hashes"]["archive_sha256"] == expected, "archive")
    payload = _bytes(plant / FMU)
    _require(_sha(payload) == expected, "archive changed during copy")
    _require(plant.resolve() != destination.resolve(), "same output directory")
    destination.mkdir(parents=True, exist_ok=True)
    receipt = Receipt(metadata, digest)
    with tempfile.TemporaryDirectory(dir=destination) as scratch:
        folder = Path(scratch)
        (folder / FMU).write_bytes(payload)
        receipt.verify(plant, folder)
        (folder / FMU).replace(destination / FMU)
    return receipt
