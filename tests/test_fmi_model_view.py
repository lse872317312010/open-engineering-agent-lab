"""Adversarial read-only FMI model view checks (synthetic fixtures, no execution)."""

import copy
import hashlib
import io
import json
import unittest
import zipfile
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from benchmarks import fmi_model_view as view


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical_sha(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":"),
                          allow_nan=False).encode())


def descriptor():
    root = ElementTree.Element(
        "fmiModelDescription", fmiVersion="2.0", modelName="OEALConfigurableJoint",
        guid="{a5505b9e-0ea1-4060-b701-000000000020}",
    )
    ElementTree.SubElement(root, "CoSimulation", modelIdentifier="oeal_servo")
    variables = ElementTree.SubElement(root, "ModelVariables")
    defaults = dict(zip(view.PARAMETERS, (.3, .0008, .0008, .03, 7, 5e-5, 1e-5), strict=True))
    for i, (name, unit) in enumerate(zip(view.PORT_NAMES, view.PORT_UNITS, strict=True)):
        causality = ("output" if i < 12 or i == 17
                     else "parameter" if i == 16 or i >= 18 else "input")
        node = ElementTree.SubElement(
            variables, "ScalarVariable", name=name, valueReference=str(i),
            causality=causality, variability="fixed" if causality == "parameter" else "continuous",
        )
        attributes = {"unit": unit}
        if causality == "parameter":
            start = defaults.get(name, 5e-6)
            attributes.update(start=str(start), min=str(start/2), max=str(start*2))
        ElementTree.SubElement(node, "Real", **attributes)
    structure = ElementTree.SubElement(root, "ModelStructure")
    for phase in ("Outputs", "InitialUnknowns"):
        phase_node = ElementTree.SubElement(structure, phase)
        for index in (*range(1, 13), 18):
            ElementTree.SubElement(phase_node, "Unknown", index=str(index))
    return root


def xml_bytes(root):
    return ElementTree.tostring(root, encoding="utf-8")


def synthetic_asset():
    source = b"return 80 * (x[2]/10-x[4]) + .15 * (x[3]/10-x[5]);"
    contract = b"Tshaft_ref=Kp*(qref-ql)+Kd*(vref-wm/10)\nTshaft_ref=Kp*(qref-ql)+Kd*(vref-wl)"
    binary = b"synthetic; never executed"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, raw in (
            ("modelDescription.xml", xml_bytes(descriptor())), (view.BINARY, binary),
            (view.SOURCE, source), (view.CONTRACT, contract),
            ("resources/LICENSE", b""), ("resources/THIRD_PARTY.txt", b""),
        ):
            z.writestr(name, raw)
    raw = buffer.getvalue()
    metadata = dict(archive_sha256=sha(raw), binary_sha256=sha(binary), source_sha256=sha(source))
    files = {Path("report/oeal-servo.fmu"): raw, Path("report/contract.md"): contract}
    return metadata, files


@contextmanager
def bound_synthetic_asset(metadata, files):
    contract_hash = sha(files[Path("report/contract.md")])
    with (patch.object(view, "_bytes", side_effect=lambda path, limit: files[path]),
          patch.object(view, "SUPPORTED_SOURCE_SHA256", metadata["source_sha256"]),
          patch.object(view, "SUPPORTED_CONTRACT_SHA256", contract_hash)):
        yield


def case_fixture(boundary):
    physical = {v["name"]: v["start"] for v in boundary["variables"]
                if v["name"] in view.PARAMETERS}
    settings = dict(control_period_s=5e-5, integration_step_s=5e-5, duration_s=.0005,
                    delay_samples=0, outer_kp_nm_per_rad=60, outer_kd_nms_per_rad=3)
    units = ("s", "s", "s", "1", "N*m/rad", "N*m*s/rad")
    experiment = dict(id="unreachable", backend="fmi",
                      model=dict(profile="fmi_servo_v2", parameters={}),
                      settings={k: dict(value=v, unit=u) for (k, v), u in
                                zip(settings.items(), units, strict=True)})
    waves = [[i*5e-5, *([0.]*6), 25., 25., 25., 0., 0., 0., 0.] for i in range(11)]
    control = [r + [0.]*8 for r in waves]
    joint = [[r[0], r[5], r[6], 0., 0., r[13]] for r in waves]
    rows = [r + r[1:10] + [0., 0., 0.] for r in control]
    streams = {k: dict(columns=list(c), samples=s) for k, c, s in (
        ("control", view.CONTROL_COLUMNS, control), ("waveforms", view.WAVE_COLUMNS, waves),
        ("joint", view.JOINT_COLUMNS, joint),
    )}
    context = dict(
        source_commit="1"*40, requested_model=experiment["model"], resolved_settings=settings,
        physical_parameters=physical, nominal_parameters=physical,
        fmi_asset_hashes=dict(archive_sha256=boundary["fmu_sha256"],
                              binary_sha256=boundary["binary_sha256"],
                              xml_sha256=boundary["xml_sha256"]),
    )
    result = dict(profile="fmi_servo_v2", backend="fmi", evidence_level="model_simulated",
                  streams=streams, raw_sha256=canonical_sha(streams),
                  experiment_sha256=canonical_sha(experiment), context=context,
                  goal_passed=False, numeric_passed=True, metrics={"synthetic_metric": 1})
    case = dict(id="unreachable", columns=list(view.CSV_COLUMNS), samples=rows[::10],
                rows=len(rows), waveform_rows=len(waves), raw_sha256=result["raw_sha256"],
                passed=False, expected_passed=False, metrics=result["metrics"],
                physical_parameters=physical, nominal_parameters=physical)
    csv_text = ",".join(view.CSV_COLUMNS) + "\n"
    csv_text += "".join(",".join(str(v) for v in row) + "\n" for row in rows)
    files = {
        Path("report/unreachable.csv"): csv_text.encode(),
        Path("evidence/unreachable/input.json"): json.dumps(experiment).encode(),
        Path("evidence/unreachable/result.json"): json.dumps(result).encode(),
    }
    return case, result, files


class DescriptorTest(unittest.TestCase):

    def test_index_and_value_reference_are_not_interchangeable(self):
        ports = view.parse_fmi_descriptor(xml_bytes(descriptor()))["variables"]
        self.assertEqual((ports[17]["index"], ports[17]["value_reference"], ports[17]["name"]),
                         (18, 17, "shaft_nm"))
        self.assertEqual((ports[16]["index"], ports[16]["name"], ports[16]["unit"]),
                         (17, "internal_step_s", "s"))
        self.assertEqual(sum(v["output_dependencies"]["state"] == "omitted"
                             for v in ports if v["output_dependencies"] is not None), 13)

    def test_omitted_empty_explicit_and_phase_are_distinct(self):
        root = descriptor()
        unknown = root.find("./ModelStructure/Outputs/Unknown[@index='18']")
        for attr, expected in (
            (None, ("omitted", None, None)),
            ("", ("empty", [], [])),
            ("13 14", ("explicit", [13, 14], ["vd_v", "vq_v"])),
        ):
            with self.subTest(attr=attr):
                if attr is not None:
                    unknown.set("dependencies", attr)
                else:
                    unknown.attrib.pop("dependencies", None)
                shaft = view.parse_fmi_descriptor(xml_bytes(root))["variables"][17]
                deps = shaft["output_dependencies"]
                self.assertEqual((deps["state"], deps["indices"], deps["names"]), expected)
                self.assertEqual(shaft["initial_dependencies"]["state"], "omitted")

    def test_bad_indices_and_kinds_rejected(self):
        for attrs in (
            {"dependencies": "0"},
            {"dependencies": "26"},
            {"dependencies": "13 13"},
            {"dependencies": "13 14", "dependenciesKind": "dependent"},
            {"dependenciesKind": "dependent"},
        ):
            with self.subTest(attrs=attrs):
                root = descriptor()
                unknown = root.find("./ModelStructure/Outputs/Unknown[@index='18']")
                unknown.attrib.update(attrs)
                with self.assertRaises(ValueError):
                    view.parse_fmi_descriptor(xml_bytes(root))
        root = descriptor()
        root.find("./ModelStructure/Outputs/Unknown[@index='18']").set("index", "17")
        with self.assertRaisesRegex(ValueError, "not output"):
            view.parse_fmi_descriptor(xml_bytes(root))

    def test_unsafe_xml_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsafe XML"):
            view.parse_fmi_descriptor(b"<!DOCTYPE x><x/>")

    def test_historical_a_failed_gate_cannot_be_flipped(self):
        self.assertFalse(view._historical_passed({"passed": False}))
        with self.assertRaisesRegex(ValueError, "historical A"):
            view._historical_passed({"passed": True})

    def test_unsupported_equation_source_rejected(self):
        metadata, files = synthetic_asset()
        with patch.object(view, "_bytes", side_effect=lambda path, limit: files[path]):
            with self.assertRaisesRegex(ValueError, "unsupported C source"):
                view._asset(Path("report"), metadata)

    def test_asset_binds_descriptor_and_distinguishes_host_values(self):
        metadata, files = synthetic_asset()
        with bound_synthetic_asset(metadata, files):
            boundary, contract_hash = view._asset(Path("report"), metadata)
        ports = {v["name"]: v for v in boundary["variables"]}
        self.assertEqual(boundary["fmu_sha256"], metadata["archive_sha256"])
        self.assertEqual(contract_hash, sha(files[Path("report/contract.md")]))
        self.assertEqual((ports["shaft_nm"]["trace_kind"], ports["shaft_nm"]["trace_column"]),
                         ("derived", "shaft_torque_nm"))
        self.assertEqual(ports["board_w"]["trace_column"], "board_power_w")
        self.assertEqual(ports["id_a"]["trace_origin"], "fmu_state")
        self.assertIsNone(ports["internal_step_s"]["trace_column"])
        self.assertEqual(ports["d_inductance_h"]["parameter_key"], "d_inductance_h")
        with bound_synthetic_asset(metadata, files):
            with self.assertRaisesRegex(ValueError, "archive hash"):
                view._asset(Path("report"), dict(metadata, archive_sha256="0"*64))


class CaseBindingTest(unittest.TestCase):

    def setUp(self):
        metadata, files = synthetic_asset()
        with bound_synthetic_asset(metadata, files):
            self.boundary, _ = view._asset(Path("report"), metadata)
        self.case, self.result, self.files = case_fixture(self.boundary)

    def project(self):
        with patch.object(view, "_bytes", side_effect=lambda path, limit: self.files[path]):
            return view._case(Path("report"), Path("evidence"), self.case, self.boundary, "1"*40)

    def test_raw_case_and_sample_mapping(self):
        result = self.project()
        self.assertEqual(result["sample_to_raw_row"], [0, 10])
        self.assertEqual(result["raw_rows"], 11)
        self.assertEqual(result["timing"]["communication_substeps"], 1)
        self.assertFalse(result["timing"]["endpoint_is_new_command"])
        self.assertTrue(result["raw_sha256_verified"])
        self.assertFalse(result["passed"])

    def test_fixed_expected_status_cannot_be_flipped(self):
        self.case["expected_passed"] = True
        with self.assertRaisesRegex(ValueError, "stored case gate"):
            self.project()

    def test_forged_display_sample_rejected(self):
        self.case = copy.deepcopy(self.case)
        self.case["samples"][1][1] = 42
        with self.assertRaisesRegex(ValueError, "display samples"):
            self.project()

    def test_forged_raw_hash_rejected_even_before_csv(self):
        self.case["raw_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "raw stream hash"):
            self.project()

    def test_rehashed_raw_but_unchanged_csv_rejected(self):
        self.result["streams"]["control"]["samples"][1][1] = 42
        self.result["raw_sha256"] = canonical_sha(self.result["streams"])
        self.case["raw_sha256"] = self.result["raw_sha256"]
        self.files[Path("evidence/unreachable/result.json")] = json.dumps(self.result).encode()
        with self.assertRaisesRegex(ValueError, "CSV/raw control row"):
            self.project()

    def test_forged_input_identity_rejected(self):
        path = Path("evidence/unreachable/input.json")
        document = json.loads(self.files[path])
        document["settings"]["integration_step_s"]["value"] = 2.5e-5
        self.files[path] = json.dumps(document).encode()
        with self.assertRaisesRegex(ValueError, "experiment hash"):
            self.project()


if __name__ == "__main__":
    unittest.main()
