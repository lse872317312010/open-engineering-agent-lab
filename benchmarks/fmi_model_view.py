"""Read-only FMI 2.0 servo view: actual descriptor and frozen evidence, no execution."""

import csv
import hashlib
import io
import json
import math
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

CASES = ("nominal", "reverse", "loaded-board", "mismatch", "mismatch-fine", "unreachable")
STATE_NAMES = ("id_a", "iq_a", "motor_angle_rad", "motor_speed_rad_s", "load_angle_rad",
               "load_speed_rad_s", "winding_c", "case_c", "board_c", "input_energy_j",
               "load_work_j", "ambient_heat_j")
PARAMETERS = ("stator_resistance_ohm", "d_inductance_h", "q_inductance_h",
              "flux_linkage_wb", "pole_pairs", "inertia_kg_m2", "viscous_friction_nms")
PORT_NAMES = (*STATE_NAMES, "vd_v", "vq_v", "load_nm", "board_w", "internal_step_s",
              "shaft_nm", *PARAMETERS)
PORT_UNITS = ("A", "A", "rad", "rad/s", "rad", "rad/s", "degC", "degC", "degC",
              "J", "J", "J", "V", "V", "N*m", "W", "s", "N*m", "ohm", "H", "H",
              "Wb", "1", "kg*m^2", "N*m*s")
WAVE_COLUMNS = ("time_s", *STATE_NAMES, "shaft_torque_nm")
CONTROL_COLUMNS = (*WAVE_COLUMNS, "vd_v", "vq_v", "load_nm", "board_power_w",
                   "id_reference_a", "iq_reference_a", "voltage_limited", "current_limited")
JOINT_COLUMNS = ("time_s", "joint_angle_rad", "joint_speed_rad_s", "reference_rad",
                 "reference_speed_rad_s", "shaft_torque_nm")
CSV_COLUMNS = (*CONTROL_COLUMNS, *("reference_" + n for n in STATE_NAMES[:9]),
               "balance_j", "reference_rad", "reference_speed_rad_s")
BINARY = "binaries/linux64/oeal_servo.so"
SOURCE = "resources/joint.c"
CONTRACT = "resources/contract.md"
SUPPORTED_SOURCE_SHA256 = "3349128d39aba2fbd2d45c9179adc90c70870f6253fcc6f8309dee0d3d0afd6c"
SUPPORTED_CONTRACT_SHA256 = "8faed38b4fab201306d8a14e5b621d28f14ec3e5b327c3f430c31701e1333e10"
MAX_FMU_SIZE = 4_000_000
MAX_DESCRIPTOR_SIZE = 65_536
DEPENDENCY_KINDS = {"dependent", "constant", "fixed", "tunable", "discrete"}


def _require(condition, detail):
    if not condition:
        raise ValueError("FMI model view evidence mismatch: " + detail)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical_sha(value):
    # Same canonicalization as oeal.ir.document_hash; no solver/backend import.
    return _sha(json.dumps(value, sort_keys=True, separators=(",", ":"),
                           allow_nan=False).encode())


def _digest(text, size=64):
    return isinstance(text, str) and re.fullmatch(r"[0-9a-f]{" + str(size) + "}", text)


def _number(value):
    _require(type(value) in (int, float) and math.isfinite(value), "finite number")
    return value


def _numeric_text(text):
    value = float(text)
    _require(math.isfinite(value), "non-finite numeric text")
    return value


def _json(raw):
    def unique(pairs):
        fields = dict(pairs)
        _require(len(fields) == len(pairs), "duplicate JSON field")
        return fields

    return json.loads(raw, object_pairs_hook=unique, parse_float=_numeric_text,
                      parse_constant=_numeric_text)


def _bytes(path, limit):
    path = Path(path)
    _require(path.is_file() and not path.is_symlink(), "missing/unsafe file " + path.name)
    _require(path.stat().st_size <= limit, "oversized file " + path.name)
    raw = path.read_bytes()
    _require(len(raw) <= limit, "oversized file " + path.name)
    return raw


def _int(text, detail, *, low=0, high=2**32-1):
    _require(isinstance(text, str) and re.fullmatch(r"[0-9]+", text), detail)
    n = int(text)
    _require(low <= n <= high, detail)
    return n


def parse_fmi_descriptor(xml):
    """Parse FMI 2.0 CoSimulation declared interface and ModelStructure indices.

    Directly declared XML fields only, not an inference of physical connections.
    An absent dependencies attribute means unspecified structure. An explicit empty
    attribute declares no dependencies on the relevant knowns for that phase.
    """
    _require(len(xml) <= MAX_DESCRIPTOR_SIZE, "descriptor size")
    text = xml.decode("utf-8")
    _require("\0" not in text and "<!DOCTYPE" not in text.upper()
             and "<!ENTITY" not in text.upper(), "unsafe XML")
    root = ElementTree.fromstring(text)
    cs = root.find("CoSimulation")
    _require(root.tag == "fmiModelDescription" and root.get("fmiVersion") == "2.0"
             and cs is not None and root.find("ModelExchange") is None, "FMI 2.0 CS only")
    nodes = root.findall("./ModelVariables/ScalarVariable")
    variables = []
    names = set()
    for index, node in enumerate(nodes, 1):
        name = node.get("name")
        _require(bool(name) and name not in names, "duplicate or missing variable name")
        names.add(name)
        _require(len(node) == 1 and node[0].tag in
                 {"Real", "Integer", "Boolean", "String", "Enumeration"}, "scalar type")
        scalar = node[0]
        values = {}
        for key in ("start", "min", "max"):
            value = scalar.get(key)
            if value is not None and scalar.tag in {"Real", "Integer", "Enumeration"}:
                value = _numeric_text(value)
                if scalar.tag != "Real":
                    _require(value.is_integer(), "integer scalar value")
                    value = int(value)
            values[key] = value
        variables.append(dict(
            index=index, value_reference=_int(node.get("valueReference"), "valueReference"),
            name=name, causality=node.get("causality"), variability=node.get("variability"),
            initial=node.get("initial"), type=scalar.tag, unit=scalar.get("unit"),
            declared_type=scalar.get("declaredType"), **values,
            output_dependencies=None, initial_dependencies=None,
        ))
    _require(bool(variables), "empty ModelVariables")
    for phase, field in (("Outputs", "output_dependencies"),
                         ("InitialUnknowns", "initial_dependencies")):
        seen = set()
        for unknown in root.findall("./ModelStructure/" + phase + "/Unknown"):
            index = _int(unknown.get("index"), phase + " index",
                         low=1, high=len(variables))
            _require(index not in seen, "duplicate " + phase + " Unknown")
            seen.add(index)
            target = variables[index-1]
            if phase == "Outputs":
                _require(target["causality"] == "output", "Unknown is not output")
            raw = unknown.get("dependencies")
            kinds = unknown.get("dependenciesKind")
            if raw is None:
                _require(kinds is None, "dependency kinds without dependencies")
                dependency = dict(state="omitted", indices=None, names=None, kinds=None)
            else:
                indices = [_int(token, "dependency index", low=1, high=len(variables))
                           for token in raw.split()]
                _require(len(set(indices)) == len(indices), "duplicate dependency")
                kinds = kinds.split() if kinds is not None else ([] if not indices else None)
                _require(kinds is None or (len(kinds) == len(indices)
                         and set(kinds) <= DEPENDENCY_KINDS), "dependency kinds/count")
                dependency = dict(state="explicit" if indices else "empty", indices=indices,
                                  names=[variables[i-1]["name"] for i in indices], kinds=kinds)
            target[field] = dependency
        if phase == "Outputs":
            _require(seen == {v["index"] for v in variables if v["causality"] == "output"},
                     "output ModelStructure coverage")
    experiment = root.find("DefaultExperiment")
    return dict(fmi_version=root.get("fmiVersion"), guid=root.get("guid"),
                model_name=root.get("modelName"), model_identifier=cs.get("modelIdentifier"),
                variables=variables,
                default_experiment=dict(experiment.attrib) if experiment is not None else {})


def _asset(report, metadata):
    payload = _bytes(report / "oeal-servo.fmu", MAX_FMU_SIZE)
    fmu_hash = _sha(payload)
    _require(metadata.get("archive_sha256") == fmu_hash, "FMU archive hash")
    if "fmu_sha256" in metadata:
        _require(metadata["fmu_sha256"] == fmu_hash, "conflicting FMU archive hashes")
    allowed = {"modelDescription.xml", BINARY, SOURCE, CONTRACT, "resources/LICENSE",
               "resources/THIRD_PARTY.txt"}
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        entries = archive.infolist()
        _require(len(entries) == len(allowed) and set(archive.namelist()) == allowed,
                 "FMU package members")
        _require(sum(entry.file_size for entry in entries) <= MAX_FMU_SIZE,
                 "FMU inflated size")
        xml, binary, source, contract = (
            archive.read(name) for name in ("modelDescription.xml", BINARY, SOURCE, CONTRACT)
        )
    _require(metadata.get("source_sha256") == _sha(source), "FMU C source hash")
    _require(_sha(source) == SUPPORTED_SOURCE_SHA256, "unsupported C source revision")
    _require(_sha(contract) == SUPPORTED_CONTRACT_SHA256, "unsupported contract revision")
    _require(metadata.get("binary_sha256") == _sha(binary), "FMU binary hash")
    _require(contract == _bytes(report / "contract.md", 1_000_000), "FMU packaged contract")
    boundary = parse_fmi_descriptor(xml)
    _require(boundary["guid"] == "{a5505b9e-0ea1-4060-b701-000000000020}"
             and boundary["model_identifier"] == "oeal_servo", "servo GUID/modelIdentifier")
    ports = boundary["variables"]
    _require(len(ports) == len(PORT_NAMES), "servo port count")
    for i, (port, name, unit) in enumerate(zip(ports, PORT_NAMES, PORT_UNITS, strict=True)):
        causality = ("output" if i < 12 or i == 17
                     else "parameter" if i == 16 or i >= 18 else "input")
        variability = "fixed" if causality == "parameter" else "continuous"
        _require(port["name"] == name and port["value_reference"] == i
                 and port["causality"] == causality and port["variability"] == variability
                 and port["unit"] == unit and port["type"] == "Real", "servo port " + name)
        parameter_key = name if name in PARAMETERS else None
        if i < 12:
            column, kind, origin = name, "recorded", "fmu_state"
        elif causality == "input":
            column = "board_power_w" if name == "board_w" else name
            kind, origin = "recorded", "host_applied_input"
        elif name == "shaft_nm":
            column, kind, origin = "shaft_torque_nm", "derived", "host_derived_from_fmu_state"
        else:
            column, kind, origin = None, "not_recorded", "not_in_control_csv"
        port.update(trace_column=column, trace_kind=kind, trace_origin=origin,
                    parameter_key=parameter_key)
    compact_source = re.sub(r"\s+", "", source.decode("utf-8"))
    _require("return80*(x[2]/10-x[4])+.15*(x[3]/10-x[5]);" in compact_source,
             "shaft source equation")
    contract_text = contract.decode("utf-8")
    _require("Tshaft_ref=Kp*(qref-ql)+Kd*(vref-wm/10)" in contract_text
             and "Tshaft_ref=Kp*(qref-ql)+Kd*(vref-wl)" in contract_text,
             "controller revision A/B contract")
    boundary.update(source_sha256=_sha(source), binary_sha256=_sha(binary),
                    xml_sha256=_sha(xml), fmu_sha256=fmu_hash)
    return boundary, _sha(contract)


def _csv_rows(raw):
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""))
    _require(tuple(next(reader, [])) == CSV_COLUMNS, "CSV columns")
    rows = []
    for row in reader:
        _require(len(row) == len(CSV_COLUMNS), "CSV row width")
        rows.append([_numeric_text(value) for value in row])
    return rows


def _setting(document, resolved, name, unit):
    item = document["settings"][name]
    _require(item["unit"] == unit, "input setting unit " + name)
    value = _number(item["value"])
    _require(resolved[name] == value, "resolved input setting " + name)
    return value


def _case(report, evidence, case, boundary, commit):
    name = case["id"]
    _require(name in CASES and tuple(case["columns"]) == CSV_COLUMNS, "case ID or columns")
    input_bytes = _bytes(evidence / name / "input.json", 1_000_000)
    result_bytes = _bytes(evidence / name / "result.json", 64_000_000)
    document, result = _json(input_bytes), _json(result_bytes)
    _require(document["id"] == name and document["model"]["profile"] == "fmi_servo_v2"
             and document["backend"] == "fmi", "experiment input identity")
    experiment_sha = _canonical_sha(document)
    _require(result["experiment_sha256"] == experiment_sha, "experiment hash")
    _require(result["profile"] == "fmi_servo_v2" and result["backend"] == "fmi"
             and result["evidence_level"] == "model_simulated", "raw experiment identity")
    streams = result["streams"]
    raw_hash = _canonical_sha(streams)
    _require(_digest(case["raw_sha256"]) and result["raw_sha256"] == raw_hash
             and case["raw_sha256"] == raw_hash, "raw stream hash")
    _require(set(streams) == {"control", "waveforms", "joint"}, "raw streams")
    context = result["context"]
    asset = dict(archive_sha256=boundary["fmu_sha256"], binary_sha256=boundary["binary_sha256"],
                 xml_sha256=boundary["xml_sha256"])
    _require(context["fmi_asset_hashes"] == asset and context["source_commit"] == commit
             and context["requested_model"] == document["model"], "raw result provenance")
    expected = name != "unreachable"
    _require(case.get("expected_passed") is expected and case["passed"] is expected
             and result["goal_passed"] is case["passed"] and result["numeric_passed"] is True
             and result["metrics"] == case["metrics"], "stored case gate/metrics")
    defaults = {v["name"]: v["start"] for v in boundary["variables"]
                if v["name"] in PARAMETERS}
    actual = defaults.copy()
    overrides = document["model"]["parameters"]
    _require(set(overrides) <= set(PARAMETERS), "input parameter names")
    for key, item in overrides.items():
        # IR viscosity uses N*m*s/rad, which is compatible with the XML N*m*s
        # because FMI rad is dimensionless. Keep descriptor unit as declared.
        port_unit = boundary["variables"][PORT_NAMES.index(key)]["unit"]
        _require(item["unit"] == port_unit or (
            key == "viscous_friction_nms" and item["unit"] == "N*m*s/rad"),
            "parameter unit " + key)
        actual[key] = _number(item["value"])
    for key, value in actual.items():
        p = boundary["variables"][PORT_NAMES.index(key)]
        _require(p["min"] <= value <= p["max"], "physical parameter bound " + key)
    _require(actual["pole_pairs"] == int(actual["pole_pairs"]), "integer pole pairs")
    _require(actual == case["physical_parameters"] == context["physical_parameters"]
             and defaults == case["nominal_parameters"] == context["nominal_parameters"],
             "physical/nominal parameter identity")
    csv_raw = _bytes(report / (name + ".csv"), 12_000_000)
    # Use the exact same bytes for hashing and parsing, including the case artifact identity.
    rows = _csv_rows(csv_raw)
    control, wave, joint = (streams[k] for k in ("control", "waveforms", "joint"))
    for stream, columns in ((control, CONTROL_COLUMNS), (wave, WAVE_COLUMNS),
                            (joint, JOINT_COLUMNS)):
        _require(tuple(stream["columns"]) == columns, "raw stream columns")
    raw_rows = len(rows)
    wave_rows = len(wave["samples"])
    _require(raw_rows == case["rows"] == len(control["samples"]) == len(joint["samples"])
             and raw_rows > 1 and wave_rows == case["waveform_rows"]
             and (wave_rows-1) % (raw_rows-1) == 0, "raw row counts")
    substeps = (wave_rows-1)//(raw_rows-1)
    _require(substeps > 0, "communication substeps")
    resolved = context["resolved_settings"]
    period = _setting(document, resolved, "control_period_s", "s")
    maximum_step = _setting(document, resolved, "integration_step_s", "s")
    duration = _setting(document, resolved, "duration_s", "s")
    delay = _setting(document, resolved, "delay_samples", "1")
    kp = _setting(document, resolved, "outer_kp_nm_per_rad", "N*m/rad")
    kd = _setting(document, resolved, "outer_kd_nms_per_rad", "N*m*s/rad")
    _require((kp, kd) == (60, 3), "fixed revision B gains")
    _require(period > 0 and maximum_step > 0 and duration > 0 and delay in (0, 1)
             and math.isclose((raw_rows-1)*period, duration, rel_tol=0, abs_tol=1e-12)
             and substeps == math.ceil(period/maximum_step), "actual clock contract")
    communication_step = period/substeps
    ncontrol = len(CONTROL_COLUMNS)
    for i, (row, control_row, joint_row) in enumerate(
            zip(rows, control["samples"], joint["samples"], strict=True)):
        _require(control_row == row[:ncontrol], "CSV/raw control row " + str(i))
        _require(math.isclose(row[0], i*period, rel_tol=0, abs_tol=1e-12),
                 "control row clock")
        _require(joint_row == [row[0], row[5], row[6], row[-2], row[-1], row[13]],
                 "CSV joint/reference row " + str(i))
        physical_row = wave["samples"][i*substeps]
        _require(math.isclose(row[0], physical_row[0], rel_tol=0, abs_tol=1e-12)
                 and row[1:len(WAVE_COLUMNS)] == physical_row[1:],
                 "control and physical endpoint rows")
        shaft = 80*(row[3]/10-row[5])+.15*(row[4]/10-row[6])
        _require(math.isclose(shaft, row[13], rel_tol=1e-12, abs_tol=1e-12),
                 "host-derived shaft torque row")
    _require(all(math.isclose(row[0], i*communication_step, rel_tol=0, abs_tol=1e-12)
                 for i, row in enumerate(wave["samples"])), "communication waveform clock")
    _require(rows[-1][14:ncontrol] == rows[-2][14:ncontrol], "endpoint held command")
    # The producer stores data[::10] in validation.json; retain exact raw row identities.
    indices = list(range(0, raw_rows, 10))
    _require(case["samples"] == [rows[i] for i in indices], "display samples/raw CSV")
    return dict(csv_sha256=_sha(csv_raw), input_sha256=_sha(input_bytes),
                result_sha256=_sha(result_bytes), experiment_sha256=experiment_sha,
                raw_sha256=raw_hash, raw_sha256_verified=True, raw_rows=raw_rows,
                waveform_rows=wave_rows, sample_to_raw_row=indices, passed=case["passed"],
                expected_passed=case["expected_passed"], numeric_passed=result["numeric_passed"],
                physical_parameters=case["physical_parameters"],
                nominal_parameters=case["nominal_parameters"],
                timing=dict(control_period_s=period, communication_step_s=communication_step,
                            communication_substeps=substeps, display_period_s=period*10,
                            internal_step_s=maximum_step,
                            declared_internal_step_s=boundary["variables"][16]["start"],
                            delay_samples=delay, endpoint_is_new_command=False,
                            source="input/result setting and raw communication waveform clock; "
                                   "internal step is configured maximum, declared step is "
                                   "XML start; neither is measured RK4 step"))


def _historical_passed(historical):
    _require(historical["passed"] is False, "historical A must retain original failed gate")
    return historical["passed"]


def project_fmi_model_view(report_dir, *, evidence_root=None):
    """Bind six frozen servo case exports, not a fresh simulation or acceptance run."""
    report = Path(report_dir)
    evidence = Path(evidence_root) if evidence_root is not None else report / "evidence"
    summary_path = report / "report-data.json"
    if not summary_path.exists():
        summary_path = report / "validation.json"
    summary = _bytes(summary_path, 12_000_000)
    alternate = report / "validation.json"
    if summary_path != alternate and alternate.exists():
        _require(summary == _bytes(alternate, 12_000_000), "ambiguous validation summaries")
    data = _json(summary)
    _require(data["evidence_level"] == "model_simulated" and data["passed"] is True,
             "report evidence/gate")
    metadata = data["metadata"]
    commit = metadata.get("code_commit")
    _require(_digest(commit, 40), "source commit")
    boundary, contract_hash = _asset(report, metadata)
    _require(tuple(c["id"] for c in data["cases"]) == CASES, "six fixed case identities")
    cases = {c["id"]: _case(report, evidence, c, boundary, commit) for c in data["cases"]}
    historical = data["legacy_feedback"]
    historical_passed = _historical_passed(historical)
    return dict(
        schema_version="oeal-fmi-model-view-0.1", boundary=boundary, cases=cases,
        controller=dict(
            revision="B", equation="Tshaft_ref = Kp*(qref-ql) + Kd*(vref-wm/10)",
            source="src/oeal/backends/fmi_servo.py: control; packaged contract: revision B",
            position_feedback="load_angle_rad", velocity_feedback="motor_speed_rad_s / 10",
            historical_revision="A", historical_passed=historical_passed,
            historical_equation="Tshaft_ref = Kp*(qref-ql) + Kd*(vref-wl)",
            historical_source="benchmarks/validate_fmi_servo.py: legacy_feedback",
            kp_nm_per_rad=60, kd_nms_per_rad=3,
            witness=dict(motor_speed_rad_s=1, load_speed_rad_s=0, position_error_rad=0,
                         velocity_reference_rad_s=0, B_d_term_nm=-0.3, A_d_term_nm=0),
        ),
        shaft=dict(
            equation="80*(motor_angle_rad/10-load_angle_rad) + "
                     "0.15*(motor_speed_rad_s/10-load_speed_rad_s)",
            source="FMU resources/joint.c: shaft; host fmi_joint.py: torque",
            trace_column="shaft_torque_nm", trace_kind="derived",
            inputs=["motor_angle_rad", "load_angle_rad", "motor_speed_rad_s", "load_speed_rad_s"],
        ),
        provenance=dict(code_commit=commit, contract_sha256=contract_hash,
                        summary_sha256=_sha(summary), evidence_level="model_simulated",
                        scope="frozen descriptor/asset/input/raw-stream/CSV consistency only; "
                              "independent reference/energy columns not recomputed by view; "
                              "no FMI execution or fresh scientific acceptance"),
    )
