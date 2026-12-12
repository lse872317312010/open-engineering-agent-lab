"""Test fixture selection gates without claiming a MATLAB or FMU simulation."""

import importlib
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

EXPERIMENT = Path(__file__).resolve().parents[1] / "experiments/simulink-fmu"
with patch.object(sys, "path", [str(EXPERIMENT), *sys.path]):
    witness = importlib.import_module("run_pulse")
pulse = witness.pulse

COMMIT = "known-fixture-commit"
ELF_HEADER = b"\x7fELF\x02\x01" + 10 * b"\0" + b"\x03\x00\x3e\x00"


class SelectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        self.out = self.root / "out"
        self.matlab = str(self.root / "not-installed")
        pulse.write_json(self.bundle / "fixture.json", pulse.FIXTURE)
        self.write_archive()
        for name, val in (("system", "Linux"), ("machine", "x86_64")):
            fake = patch.object(witness.platform, name, return_value=val)
            fake.start()
            self.addCleanup(fake.stop)

    def write_archive(self, *, unit=None, binary=ELF_HEADER, kind="CoSimulation"):
        desc = ET.Element("fmiModelDescription", fmiVersion="2.0", modelName="OEALJointPlant")
        ET.SubElement(desc, kind, modelIdentifier="oeal_joint")
        variables = ET.SubElement(desc, "ModelVariables")
        for name, ref, section, u in witness.MAPPING:
            v = ET.SubElement(variables, "ScalarVariable", name=name, valueReference=ref,
                              causality=section)
            ET.SubElement(v, "Real", unit=unit if unit is not None and name == "vq_v" else u)
        path = self.bundle / pulse.FMU_NAME
        with ZipFile(path, "w") as out:
            out.writestr("modelDescription.xml", ET.tostring(desc))
            out.writestr("binaries/linux64/oeal_joint.so", binary)
        pulse.write_json(self.bundle / "fmu-build.json", {
            "code_commit": COMMIT, "fmu_sha256": pulse.sha256(path),
        })

    def fake_host_receipt(self, bundle, out, host="fmpy"):
        meta = pulse.verify(bundle)
        pulse.write_json(out / f"{host}-witness.json", {
            **meta, "host": host, "passed": True, "fixture_sha256": pulse.sha256(
                bundle / "fixture.json"
            ),
        })

    def with_matlab(self, status, reason, *, exit_code=0, other=(), raw=False, prefix=None):
        def child(*_args, env, **_kwargs):
            out = Path(env["OEAL_FMU_OUTPUT"])
            base = {"schema": 1, "token": env["OEAL_FMU_TOKEN"], "arch": "glnxa64",
                    "release": "2026a", "status": status, "reason": reason}
            pulse.write_json(out / "matlab-attempt.json", {**base, **dict(other)})
            if prefix is not None:
                path = out / "matlab-attempt.json"
                path.write_text("{" + prefix + "," + path.read_text(encoding="utf-8")[1:],
                                encoding="utf-8")
            if raw:
                (out / "simulink.csv").touch()
            return SimpleNamespace(returncode=exit_code)
        selection = patch.object(witness, "resolve_matlab", return_value=Path("/known-matlab"))
        selection.start()
        self.addCleanup(selection.stop)
        return patch.object(witness.subprocess, "run", side_effect=child)

    def run_selection(self, backend="auto", *, out=None):
        return witness.run(self.bundle, out or self.out, backend, COMMIT, matlab=self.matlab)

    def test_absent_matlab_auto_uses_bound_open_witness(self):
        with patch.object(pulse, "run_open", side_effect=self.fake_host_receipt) as open_host:
            receipt = self.run_selection()
        open_host.assert_called_once()
        self.assertTrue(receipt["fallback"])
        self.assertEqual((receipt["selected"], receipt["reason"]), ("fmpy", "matlab_missing"))

    def test_explicit_matlab_refuses_substitution_even_when_absent(self):
        with patch.object(pulse, "run_open") as open_host:
            with self.assertRaisesRegex(witness.GateError, "matlab_missing"):
                self.run_selection("simulink")
        open_host.assert_not_called()

    def test_explicit_fmpy_does_not_probe_matlab(self):
        with patch.object(witness, "resolve_matlab") as lookup, patch.object(
            pulse, "run_open", side_effect=self.fake_host_receipt
        ):
            receipt = self.run_selection("fmpy")
        lookup.assert_not_called()
        self.assertFalse(receipt["fallback"])
        self.assertEqual(receipt["reason"], "explicit_fmpy")

    def test_present_non_executable_is_unknown_not_unavailable(self):
        Path(self.matlab).touch()
        with patch.object(pulse, "run_open") as open_host:
            with self.assertRaisesRegex(witness.GateError, "matlab_path_not_executable"):
                self.run_selection()
        open_host.assert_not_called()

    def test_checkout_refusal_or_absent_product_can_fall_back_only_in_auto(self):
        for index, reason in enumerate(("simulink_checkout_refused", "simulink_not_installed")):
            with self.subTest(reason=reason), self.with_matlab("unavailable", reason), patch.object(
                pulse, "run_open", side_effect=self.fake_host_receipt
            ) as op:
                good = self.run_selection(out=self.root / f"auto{index}")
                with self.assertRaisesRegex(witness.GateError, reason):
                    self.run_selection("simulink", out=self.root / f"explicit{index}")
                self.assertEqual(good["reason"], reason)
                self.assertTrue(good["fallback"])
                op.assert_called_once()

    def test_ready_simulink_preferred_and_validation_required(self):
        with self.with_matlab("started", "simulink_checked_out"), patch.object(
            pulse, "record_host", side_effect=self.fake_host_receipt
        ) as sim, patch.object(pulse, "run_open") as op:
            receipt = self.run_selection()
        sim.assert_called_once()
        op.assert_not_called()
        self.assertEqual((receipt["selected"], receipt["fallback"]), ("simulink", False))

    def test_synthetic_witness_error_is_not_an_open_fallback(self):
        with self.with_matlab("started", "simulink_checked_out"), patch.object(
            pulse, "record_host", side_effect=ValueError("rejected numeric evidence")
        ), patch.object(pulse, "run_open") as op:
            with self.assertRaisesRegex(witness.GateError, "host_execution_or_evidence_failed"):
                self.run_selection()
        op.assert_not_called()
        record = json.loads((self.out / "host-selection.json").read_text())
        self.assertEqual(record["selected"], "simulink")
        self.assertIs(record["passed"], False)

    def test_early_rc_nonzero_never_reinterpreted_as_no_license(self):
        with self.with_matlab(
            "unavailable", "simulink_checkout_refused", exit_code=1,
        ), patch.object(pulse, "run_open") as op:
            with self.assertRaisesRegex(witness.GateError, "nonzero_no_substitution"):
                self.run_selection()
        op.assert_not_called()

    def test_valid_ready_receipt_with_execution_error_still_stops(self):
        with self.with_matlab("started", "simulink_checked_out", exit_code=1), patch.object(
            pulse, "run_open"
        ) as op:
            with self.assertRaisesRegex(witness.GateError, "nonzero_no_substitution"):
                self.run_selection()
        op.assert_not_called()

    def test_conflicting_execution_status_never_permits_open_fallback(self):
        # The last status alone would allow a successful fallback. The first
        # key contains an escape and decodes to the identical member name.
        with self.with_matlab(
            "unavailable", "simulink_checkout_refused", prefix=r'"st\u0061tus":"started"'
        ), patch.object(pulse, "run_open", side_effect=self.fake_host_receipt) as open_host:
            with self.assertRaisesRegex(witness.GateError, "bad_receipt"):
                self.run_selection()
        open_host.assert_not_called()
        record = json.loads((self.out / "host-selection.json").read_text(encoding="utf-8"))
        self.assertIs(record["passed"], False)
        self.assertIs(record["fallback"], False)
        self.assertEqual(record["error"], "matlab_missing_or_bad_receipt")

    def test_duplicate_build_or_clock_field_stops_before_host_lookup(self):
        cases = (("fmu-build.json", '"code_commit":"another"'), ("fixture.json", '"ticks":20'))
        for name, prefix in cases:
            path = self.bundle / name
            clean = path.read_text(encoding="utf-8")
            path.write_text("{" + prefix + "," + clean[1:], encoding="utf-8")
            with (
                self.subTest(name=name),
                patch.object(witness, "resolve_matlab", return_value=None) as lookup,
                patch.object(pulse, "run_open", side_effect=self.fake_host_receipt) as op,
            ):
                with self.assertRaisesRegex(witness.GateError, "fixture_incompatible_or_invalid"):
                    self.run_selection(out=self.root / name)
                lookup.assert_not_called()
                op.assert_not_called()
            path.write_text(clean, encoding="utf-8")

    def test_unknown_or_wrong_invocation_receipts_do_not_fall_back(self):
        cases = (
            ((("token", "stale"),), False, "bad_receipt"),
            ((("schema", True),), False, "bad_receipt"),
            ((("release", "2025b"),), False, "runtime_incompatible"),
            ((), True, "conflicting_matlab_execution_evidence"),
        )
        for i, (override, raw, expected) in enumerate(cases):
            with self.subTest(expected=expected), self.with_matlab(
                "unavailable", "simulink_not_installed", other=override, raw=raw,
            ), patch.object(pulse, "run_open") as op:
                with self.assertRaisesRegex(witness.GateError, expected):
                    self.run_selection(out=self.root / f"receipt{i}")
                op.assert_not_called()

    def test_timeout_or_launch_error_is_not_absence(self):
        for i, (err, reason) in enumerate((
            (subprocess.TimeoutExpired("matlab", 30), "matlab_timeout_no_substitution"),
            (FileNotFoundError(), "matlab_startup_unknown"),
        )):
            with self.subTest(reason=reason), patch.object(
                witness, "resolve_matlab", return_value=Path("/known-matlab")
            ), patch.object(witness.subprocess, "run", side_effect=err):
                with self.assertRaisesRegex(witness.GateError, reason):
                    self.run_selection(out=self.root / f"bad{i}")

    def test_axis_units_model_kind_binary_and_clock_are_checked_first(self):
        with patch.object(witness, "resolve_matlab") as lookup:
            for i, args in enumerate(({"unit": "A"}, {"kind": "ModelExchange"},
                                      {"binary": b"not an ELF"})):
                self.write_archive(**args)
                with self.assertRaisesRegex(witness.GateError, "fixture_incompatible"):
                    self.run_selection(out=self.root / f"shape{i}")
            self.write_archive()
            pulse.write_json(self.bundle / "fixture.json", {**pulse.FIXTURE, "dt_s": 2e-5})
            with self.assertRaisesRegex(witness.GateError, "fixture_incompatible"):
                self.run_selection(out=self.root / "bad-clock")
        lookup.assert_not_called()

    def test_old_outcomes_cannot_leak_into_fresh_invocation(self):
        self.out.mkdir()
        pulse.write_json(self.out / "host-selection.json", {"passed": True})
        with patch.object(pulse, "run_open") as op:
            with self.assertRaises(FileExistsError):
                self.run_selection()
        op.assert_not_called()

    def test_rehashed_wrong_build_commit_does_not_reach_host(self):
        meta = pulse.verify(self.bundle)
        pulse.write_json(self.bundle / "fmu-build.json", {**meta, "code_commit": "other-source"})
        with patch.object(witness, "resolve_matlab") as lookup:
            with self.assertRaisesRegex(witness.GateError, "fixture_incompatible"):
                self.run_selection()
        lookup.assert_not_called()
