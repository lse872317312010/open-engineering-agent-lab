"""Exercise only the handoff. Real package validation still runs in the FMI workflow."""

import hashlib
import json
from unittest.mock import Mock

import pytest

from benchmarks.servo_receipt import FMU, REPORT, stage
from oeal.backends import fmi_servo

REVISION = "a" * 40
PAYLOAD = b"fixture transported after the host check"


def digest(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def setup(tmp_path, monkeypatch):
    plant = tmp_path / "plant"
    servo = tmp_path / "servo"
    plant.mkdir()
    (plant / FMU).write_bytes(PAYLOAD)
    record = {
        "passed": True,
        "cases": [{"id": name, "passed": True} for name in ("default", "mismatch", "salient-pp4")],
        "metadata": {
            "code_commit": REVISION,
            "binary_sha256": fmi_servo.BINARY_SHA256,
            "source_sha256": fmi_servo.SOURCE_SHA256,
            "archive_sha256": digest(PAYLOAD),
            "fmpy": "0.3.26",
        },
    }
    host = Mock(return_value={"hashes": {"archive_sha256": digest(PAYLOAD)}})
    monkeypatch.setattr(fmi_servo, "load_asset", host)
    return plant, servo, record, host


def forbidden():
    raise AssertionError("building would overwrite the plant evidence")


@pytest.mark.parametrize("required", [True, False])
def test_validation_keeps_the_plant_and_binds_the_copy(setup, required):
    plant, servo, report, host = setup
    raw = json.dumps(report, indent=2).encode()
    (plant / REPORT).write_bytes(raw)
    before = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in plant.iterdir()}
    receipt = stage(plant, servo, REVISION, forbidden, required=required)
    host.assert_called_once_with(plant)
    assert receipt.validation_sha256 == digest(raw)
    assert receipt.metadata == report["metadata"]
    assert (servo / FMU).read_bytes() == PAYLOAD
    assert {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in plant.iterdir()} == before
    receipt.verify(plant, servo)


def test_only_standalone_without_receipt_can_build(setup):
    plant, servo, report, _ = setup
    with pytest.raises(ValueError, match=REPORT):
        stage(plant, servo, REVISION, forbidden, required=True)
    assert not servo.exists()
    builder = Mock(return_value=(None, report["metadata"]))
    receipt = stage(plant, servo, REVISION, builder, required=False)
    builder.assert_called_once_with()
    assert receipt.validation_sha256 is None
    receipt.verify(plant, servo)


@pytest.mark.parametrize(
    "key", ["binary_sha256", "source_sha256", "archive_sha256", "fmpy", "code_commit"]
)
def test_mismatched_identity_cannot_trigger_a_rebuild_or_replace_output(setup, key):
    plant, servo, report, _ = setup
    report["metadata"][key] = "changed"
    (plant / REPORT).write_text(json.dumps(report))
    servo.mkdir()
    (servo / FMU).write_bytes(b"older evidence")
    with pytest.raises(ValueError, match="mismatch"):
        stage(plant, servo, REVISION, forbidden, required=False)
    assert (servo / FMU).read_bytes() == b"older evidence"


@pytest.mark.parametrize(
    "problem",
    [
        "failed",
        "incomplete",
        "repeat",
        "bad_case",
        "duplicate_field",
        "infinite",
        "nan",
        "missing_metadata",
    ],
)
def test_invalid_validation_cannot_authorize_plant(setup, problem):
    plant, servo, report, _ = setup
    if problem == "failed":
        report["passed"] = 1
    if problem == "incomplete":
        report["cases"].pop()
    if problem == "repeat":
        report["cases"][0] = report["cases"][1]
    if problem == "bad_case":
        report["cases"][0]["passed"] = False
    if problem == "missing_metadata":
        del report["metadata"]
    raw = json.dumps(report)
    if problem == "duplicate_field":
        raw = raw.replace('"archive_sha256":', '"archive_sha256": "old", "archive_sha256":')
    if problem in ("nan", "infinite"):
        raw = raw[:-1] + ', "error": ' + ("NaN" if problem == "nan" else "1e500") + "}"
    (plant / REPORT).write_text(raw)
    with pytest.raises(ValueError):
        stage(plant, servo, REVISION, forbidden, required=True)
    assert not servo.exists()


@pytest.mark.parametrize("target", ["source", "copy", "report"])
def test_recheck_before_publishing_servo_summary(setup, target):
    plant, servo, report, _ = setup
    (plant / REPORT).write_text(json.dumps(report))
    receipt = stage(plant, servo, REVISION, forbidden, required=True)
    selected = {"source": plant / FMU, "copy": servo / FMU, "report": plant / REPORT}
    selected[target].write_bytes(b"replacement")
    with pytest.raises(ValueError, match="mismatch"):
        receipt.verify(plant, servo)


def test_host_refusal_is_final(setup):
    plant, servo, report, host = setup
    (plant / REPORT).write_text(json.dumps(report))
    host.side_effect = ValueError("unregistered FMU")
    with pytest.raises(ValueError, match="unregistered"):
        stage(plant, servo, REVISION, forbidden, required=False)
    assert not servo.exists()


def test_file_change_during_copy_cannot_pass(setup):
    plant, servo, report, host = setup
    (plant / REPORT).write_text(json.dumps(report))

    def change_after_load(directory):
        (directory / FMU).write_bytes(b"later build")
        return {"hashes": {"archive_sha256": digest(PAYLOAD)}}

    host.side_effect = change_after_load
    with pytest.raises(ValueError, match="changed during copy"):
        stage(plant, servo, REVISION, forbidden, required=True)
    assert not servo.exists()
