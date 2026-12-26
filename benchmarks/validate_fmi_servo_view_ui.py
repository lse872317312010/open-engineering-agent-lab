"""Read-only browser regression for the evidence-bound configurable FMI report."""

import argparse
import csv
import hashlib
import json
import math
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from playwright.sync_api import sync_playwright


CASES = ("nominal", "reverse", "loaded-board", "mismatch", "mismatch-fine", "unreachable")


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _number_equal(actual, expected):
    assert math.isclose(float(actual), float(expected), rel_tol=1e-12, abs_tol=1e-15), (
        actual, expected
    )


def _descriptor_check(report, summary, view):
    """Independently read FMI XML, not the projection's parser or source generator."""
    boundary = view["boundary"]
    assert boundary["fmu_sha256"] == summary["metadata"]["archive_sha256"]
    assert boundary["fmu_sha256"] == _sha256(report / "oeal-servo.fmu")
    with zipfile.ZipFile(report / "oeal-servo.fmu") as archive:
        xml = archive.read("modelDescription.xml")
        assert b"<!DOCTYPE" not in xml.upper()
        assert boundary["xml_sha256"] == hashlib.sha256(xml).hexdigest()
        for field, member in (
            ("source_sha256", "resources/joint.c"),
            ("binary_sha256", "binaries/linux64/oeal_servo.so"),
        ):
            assert boundary[field] == hashlib.sha256(archive.read(member)).hexdigest()
            assert boundary[field] == summary["metadata"][field]
    descriptor = ElementTree.fromstring(xml)
    assert descriptor.attrib["fmiVersion"] == boundary["fmi_version"] == "2.0"
    assert descriptor.attrib["modelName"] == boundary["model_name"]
    assert descriptor.attrib["guid"] == boundary["guid"]
    assert descriptor.find("CoSimulation").attrib["modelIdentifier"] == boundary["model_identifier"]

    raw_variables = descriptor.findall("ModelVariables/ScalarVariable")
    projected = boundary["variables"]
    assert len(raw_variables) == len(projected) == 25
    assert [v["index"] for v in projected] == list(range(1, 26))
    by_name = {v["name"]: v for v in projected}
    assert len(by_name) == 25
    for index, (actual, port) in enumerate(zip(raw_variables, projected, strict=True), 1):
        assert port["index"] == index
        assert port["value_reference"] == int(actual.attrib["valueReference"])
        for attr in ("name", "causality", "variability", "initial"):
            assert port[attr] == actual.get(attr)
        typed = list(actual)
        assert len(typed) == 1
        assert port["type"] == typed[0].tag
        assert port["unit"] == typed[0].get("unit")
        for attr in ("start", "min", "max"):
            expected = typed[0].get(attr)
            if expected is None:
                assert port[attr] is None
            else:
                _number_equal(port[attr], expected)

    # ModelStructure uses one-based XML variable index, NOT the valueReference.
    unknowns = descriptor.findall("ModelStructure/Outputs/Unknown")
    output_indices = {int(u.attrib["index"]) for u in unknowns}
    assert len(unknowns) == len(output_indices) == 13
    assert output_indices == {p["index"] for p in projected if p["causality"] == "output"}
    for unknown in unknowns:
        assert "dependencies" not in unknown.attrib
        port = projected[int(unknown.attrib["index"]) - 1]
        dependency = port["output_dependencies"]
        assert dependency["state"] == "omitted"
        assert all(dependency[key] is None for key in ("indices", "names", "kinds"))
    assert all(p["output_dependencies"] is None for p in projected
               if p["causality"] != "output")
    assert by_name["shaft_nm"]["index"] == 18
    assert by_name["shaft_nm"]["value_reference"] == 17
    assert projected[16]["name"] == "internal_step_s"
    assert projected[16]["unit"] == "s"
    assert by_name["shaft_nm"]["unit"] == "N*m"
    assert by_name["shaft_nm"]["trace_column"] == "shaft_torque_nm"
    assert by_name["shaft_nm"]["trace_kind"] == "derived"
    assert by_name["internal_step_s"]["trace_kind"] == "not_recorded"
    return by_name


def _case_checks(report, evidence_root, summary, view):
    """Compare each embedded sample with the full CSV and bound case files."""
    assert tuple(c["id"] for c in summary["cases"]) == CASES
    assert set(view["cases"]) == set(CASES)
    result_cases = {}
    for case in summary["cases"]:
        key = case["id"]
        proof = view["cases"][key]
        assert proof["csv_sha256"] == _sha256(report / (key + ".csv"))
        assert proof["raw_sha256"] == case["raw_sha256"]
        assert proof["raw_sha256_verified"] is True
        assert proof["passed"] is case["passed"] is (key != "unreachable")
        assert proof["physical_parameters"] == case["physical_parameters"]
        assert proof["nominal_parameters"] == case["nominal_parameters"]
        assert proof["raw_rows"] == case["rows"] == 5001
        assert proof["waveform_rows"] == case["waveform_rows"]
        indices = proof["sample_to_raw_row"]
        assert indices == list(range(0, case["rows"], 10))
        assert len(indices) == len(case["samples"])
        assert len(case["columns"]) == len(set(case["columns"]))
        with (report / (key + ".csv")).open(newline="") as stream:
            reader = csv.reader(stream)
            assert next(reader) == case["columns"]
            matched, count = 0, 0
            for row_index, row in enumerate(reader):
                assert len(row) == len(case["columns"])
                if matched < len(indices) and row_index == indices[matched]:
                    assert [float(value) for value in row] == case["samples"][matched]
                    matched += 1
                count += 1
            assert matched == len(case["samples"])
            assert count == proof["raw_rows"]
        evidence = evidence_root / key
        inputs = evidence / "input.json"
        assert proof["input_sha256"] == _sha256(inputs)
        assert proof["input_sha256"] == _sha256(report / "evidence" / key / "input.json")
        assert proof["result_sha256"] == _sha256(evidence / "result.json")
        spec = json.loads(inputs.read_text())
        assert spec["id"] == key
        assert spec["backend"] == "fmi"
        assert spec["model"]["profile"] == "fmi_servo_v2"
        canonical = json.dumps(spec, sort_keys=True, separators=(",", ":"), allow_nan=False)
        assert proof["experiment_sha256"] == hashlib.sha256(canonical.encode()).hexdigest()
        settings = spec["settings"]
        timing = proof["timing"]
        _number_equal(timing["control_period_s"], settings["control_period_s"]["value"])
        _number_equal(timing["control_period_s"], 50e-6)
        _number_equal(timing["communication_step_s"], settings["integration_step_s"]["value"])
        _number_equal(timing["communication_step_s"], 2.5e-6 if key == "mismatch-fine" else 5e-6)
        assert timing["communication_substeps"] == (20 if key == "mismatch-fine" else 10)
        _number_equal(timing["display_period_s"], 0.5e-3)
        assert timing["endpoint_is_new_command"] is False
        _number_equal(timing["internal_step_s"], settings["integration_step_s"]["value"])
        _number_equal(timing["declared_internal_step_s"], 5e-6)
        result_cases[key] = case
    # One independent raw-result anchor, not a numerical replay or new experiment.
    nominal = json.loads((evidence_root / "nominal" / "result.json").read_text())
    assert nominal["raw_sha256"] == result_cases["nominal"]["raw_sha256"]
    control = nominal["streams"]["control"]
    sample = result_cases["nominal"]["samples"][123]
    assert result_cases["nominal"]["columns"][:len(control["columns"])] == control["columns"]
    assert sample[:len(control["columns"])] == control["samples"][1230]
    return result_cases


def _binding_checks(report, evidence_root, view):
    summary_path = report / "report-data.json"
    summary = json.loads(summary_path.read_text())
    assert view["schema_version"] == "oeal-fmi-model-view-0.1"
    assert json.loads((report / "model-view.json").read_text()) == view
    assert view["provenance"]["summary_sha256"] == _sha256(summary_path)
    assert view["provenance"]["contract_sha256"] == _sha256(report / "contract.md")
    assert view["provenance"]["code_commit"] == summary["metadata"]["code_commit"]
    assert summary["passed"] is True
    assert summary["legacy_feedback"]["passed"] is False
    by_name = _descriptor_check(report, summary, view)
    result_cases = _case_checks(report, evidence_root, summary, view)
    controller = view["controller"]
    assert controller["revision"] == "B"
    assert controller["position_feedback"] == "load_angle_rad"
    assert controller["velocity_feedback"] == "motor_speed_rad_s / 10"
    assert controller["historical_revision"] == "A"
    assert controller["historical_passed"] is False
    assert controller["historical_raw_file"] == "legacy-load-velocity.json.gz"
    assert controller["historical_raw_sha256"] == _sha256(
        evidence_root / controller["historical_raw_file"]
    )
    witness = controller["witness"]
    assert witness["motor_speed_rad_s"] == 1
    assert witness["load_speed_rad_s"] == witness["velocity_reference_rad_s"] == 0
    assert witness["position_error_rad"] == 0
    _number_equal(witness["B_d_term_nm"], 3 * (0 - witness["motor_speed_rad_s"] / 10))
    _number_equal(witness["A_d_term_nm"], 3 * (0 - witness["load_speed_rad_s"]))
    assert view["shaft"]["trace_kind"] == "derived"
    assert view["shaft"]["trace_column"] == "shaft_torque_nm"
    return by_name, result_cases


def _choose_port(page, port):
    button = page.locator(
        f"#fmi-port-table [data-port-index='{port['index']}']"
    )
    assert button.count() == 1
    assert int(button.get_attribute("data-value-reference")) == port["value_reference"]
    button.click()
    _assert_port(page, port)


def _assert_port(page, port):
    assert page.locator("#fmi-port-name").inner_text() == port["name"]
    assert int(page.locator("#fmi-port-index").inner_text()) == port["index"]
    assert int(page.locator("#fmi-port-vr").inner_text()) == port["value_reference"]
    assert page.locator("#fmi-port-type-unit").inner_text() == f"{port['type']} / {port['unit']}"
    assert page.locator("#fmi-port-causality").inner_text() == (
        f"{port['causality']} / {port['variability']}"
    )
    dep = port["output_dependencies"]
    if dep is not None:
        state = page.locator("#fmi-dependency-state")
        assert state.get_attribute("data-state") == "omitted"
        assert "未声明依赖结构" in state.inner_text()
        # No physical edges/input dependency links can be asserted from omission.
        assert page.locator("#fmi-dependency-list button").count() == 0


def _current_row(page, view, case, port, *, index=None):
    slider = page.locator("#time")
    selected = int(slider.input_value())
    if index is not None:
        assert selected == index
    proof = view["cases"][case["id"]]
    assert page.locator("#case").input_value() == case["id"]
    assert page.locator("#fmi-raw-file").get_attribute("href") == case["id"] + ".csv"
    assert page.locator("#fmi-case-input-file").get_attribute("href") == (
        "evidence/" + case["id"] + "/input.json"
    )
    expected_raw_row = proof["sample_to_raw_row"][selected]
    assert int(page.locator("#fmi-raw-row").get_attribute("data-raw-row")) == expected_raw_row
    timing = proof["timing"]
    timing_el = page.locator("#fmi-port-timing")
    for key in ("control_period_s", "communication_step_s", "display_period_s",
                "internal_step_s", "declared_internal_step_s", "delay_samples",
                "communication_substeps"):
        _number_equal(timing_el.get_attribute("data-" + key.replace("_", "-")), timing[key])
    if selected == len(case["samples"]) - 1:
        assert timing_el.get_attribute("data-endpoint-is-new-command") == "false"
    case_provenance = page.locator("#fmi-case-provenance")
    for key in ("csv_sha256", "raw_sha256", "input_sha256", "result_sha256",
                "experiment_sha256"):
        assert case_provenance.get_attribute("data-" + key.replace("_", "-")) == proof[key]
    assert case_provenance.get_attribute("data-raw-sha256-verified") == "true"
    value = page.locator("#fmi-port-value")
    assert value.get_attribute("data-trace-kind") == port["trace_kind"]
    assert value.get_attribute("data-trace-column") == (port["trace_column"] or "")
    if port["trace_column"] is None:
        assert value.get_attribute("data-raw-value") is None
        assert any(label in value.inner_text() for label in ("未记录", "非 CSV 波形"))
        assert page.locator("#fmi-signal-trace polyline").count() == 0
    else:
        expected = case["samples"][selected][case["columns"].index(port["trace_column"])]
        _number_equal(value.get_attribute("data-raw-value"), expected)
        if port["trace_origin"] == "host_applied_input":
            assert page.locator("#fmi-signal-trace polyline").count() == 0
            assert page.locator("#fmi-signal-trace [data-sample-index]").count() == len(
                case["samples"]
            )
        else:
            assert page.locator("#fmi-signal-trace polyline").count() == 1
    expected_time = case["samples"][selected][case["columns"].index("time_s")]
    assert page.locator("#now").inner_text().startswith(f"{expected_time:.5f} s")
    return selected


def _keyboard(page, key):
    page.locator("#time").focus()
    page.keyboard.press(key)


def _curve_click(page, case, index):
    """Use the actual screen mapping of the shared SVG signal chart."""
    column = case["columns"].index("time_s")
    rows = case["samples"]
    fraction = (rows[index][column] - rows[0][column]) / (
        rows[-1][column] - rows[0][column]
    )
    chart = page.locator("#fmi-signal-trace")
    chart.scroll_into_view_if_needed()
    point = chart.evaluate(
        """(el, x) => {
            const p = el.createSVGPoint();
            p.x = x; p.y = 100;
            const result = p.matrixTransform(el.getScreenCTM());
            return [result.x, result.y];
        }""",
        38 + (872 - 38) * fraction,
    )
    page.mouse.click(*point)


def _existing_report_checks(page, report, case):
    """Keep the original six-case report controls, exports and endpoint checks."""
    page.select_option("#case", case)
    _keyboard(page, "Home")
    assert page.locator("#now").inner_text().startswith("0.00000 s")
    _keyboard(page, "End")
    assert page.locator("#now").inner_text().startswith("0.25000 s")
    assert page.locator("#states .card").count() == 4
    assert page.locator("#trace polyline").count() == 2
    assert page.locator("#parameters tbody tr").count() == 7
    with page.expect_download() as download:
        page.locator("#csv").click()
    downloaded = Path(download.value.path())
    assert _sha256(downloaded) == _sha256(report / (case + ".csv"))


def _browser_checks(page, view, ports, cases, *, desktop):
    assert page.locator("#fmi-model-view").is_visible()
    assert page.locator("#fmi-port-table tbody tr").count() == 25
    assert page.locator("#fmi-node-controller").get_attribute("data-boundary") == "external"
    assert page.locator("#fmi-node-plant").get_attribute("data-boundary") == "fmu"
    assert "motor_speed_rad_s" in page.locator("#fmi-feedback-B").inner_text()
    historical = page.locator("#fmi-feedback-A").inner_text()
    assert view["controller"]["historical_equation"] in historical
    assert "未达标" in historical
    witness = page.locator("#fmi-feedback-witness")
    _number_equal(witness.get_attribute("data-b-d-term-nm"), -0.3)
    _number_equal(witness.get_attribute("data-a-d-term-nm"), 0)
    assert "未达标" in page.locator("#legacy").inner_text()
    assert page.locator("#case option").count() == 6
    assert page.locator("#results tbody tr").count() == 6

    page.select_option("#case", "nominal")
    if desktop:
        for port in ports.values():
            if port["output_dependencies"] is not None:
                _choose_port(page, port)
    page.locator("#fmi-node-shaft").click()
    shaft = ports["shaft_nm"]
    _assert_port(page, shaft)
    _keyboard(page, "Home")
    _current_row(page, view, cases["nominal"], shaft, index=0)
    _keyboard(page, "End")
    _current_row(page, view, cases["nominal"], shaft, index=500)
    equation = page.locator("#fmi-shaft-equation").inner_text()
    assert "80" in equation and ".15" in equation
    assert view["shaft"]["source"] in page.locator("#fmi-shaft-source").inner_text()

    _choose_port(page, ports["internal_step_s"])
    _current_row(page, view, cases["nominal"], ports["internal_step_s"], index=500)
    page.locator("#fmi-node-controller").click()
    _assert_port(page, ports["load_angle_rad"])
    page.locator("#fmi-controller-velocity-port").click()
    motor = ports["motor_speed_rad_s"]
    _assert_port(page, motor)
    _curve_click(page, cases["nominal"], 250)
    # Mobile pixel rounding may move the cursor by one displayed sample.
    # The raw row MUST correspond exactly to the selected index in either viewport.
    chosen = _current_row(page, view, cases["nominal"], motor)
    assert (chosen == 250) if desktop else (abs(chosen - 250) <= 1)

    page.locator("#fmi-controller-position-port").click()
    load = ports["load_angle_rad"]
    _assert_port(page, load)
    _keyboard(page, "End")
    _current_row(page, view, cases["nominal"], load, index=500)
    nominal_end = float(page.locator("#fmi-port-value").get_attribute("data-raw-value"))
    for key in ("mismatch-fine", "unreachable"):
        page.select_option("#case", key)
        _current_row(page, view, cases[key], load, index=0)
        _keyboard(page, "End")
        _current_row(page, view, cases[key], load, index=500)
    assert "未达标" in page.locator("#case-result").inner_text()
    assert page.locator("#results tbody tr").last.locator("td").nth(1).inner_text() == "未达标"
    unreachable_end = float(page.locator("#fmi-port-value").get_attribute("data-raw-value"))
    assert nominal_end != unreachable_end

    page.select_option("#case", "loaded-board")
    board = ports["board_w"]
    _choose_port(page, board)
    _keyboard(page, "End")
    _current_row(page, view, cases["loaded-board"], board, index=500)
    assert board["trace_column"] == "board_power_w"
    _number_equal(page.locator("#fmi-port-value").get_attribute("data-raw-value"), 20)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


def validate_fmi_servo_view_ui(report_dir, *, evidence_root=None, chromium_executable=None):
    """Verify an existing report without rebuilding any plant, simulation or plot."""
    report = Path(report_dir).resolve()
    evidence = Path(evidence_root).resolve() if evidence_root else report / "evidence"
    assert (report / "report.pdf").read_bytes().startswith(b"%PDF")
    results = []
    with sync_playwright() as p:
        launch = ({"executable_path": str(chromium_executable)}
                  if chromium_executable else {"channel": "chrome"})
        browser = p.chromium.launch(**launch)
        view, ports, cases = None, None, None
        for viewport in ({"width": 1440, "height": 1000}, {"width": 390, "height": 844}):
            errors, network = [], []
            page = browser.new_page(viewport=viewport, accept_downloads=True)
            try:
                page.on("pageerror", lambda exc, errors=errors: errors.append(str(exc)))
                page.on("request", lambda request, network=network: network.append(request.url)
                        if request.url.startswith(("http://", "https://")) else None)
                page.goto((report / "index.html").as_uri())
                current_view = page.evaluate("data.model_view")
                if view is None:
                    view = current_view
                    ports, cases = _binding_checks(report, evidence, view)
                else:
                    assert current_view == view
                desktop = viewport["width"] > 700
                if desktop:
                    for case in CASES:
                        _existing_report_checks(page, report, case)
                _browser_checks(page, view, ports, cases, desktop=desktop)
                assert not errors, errors
                assert not network, network
                results.append({"viewport": viewport, "page_errors": errors,
                                "external_requests": network})
            finally:
                page.close()
        version = browser.version
        browser.close()
    return {
        "passed": True,
        "browser": version,
        "viewports": results,
        "checks": [
            "actual XML 25 variables; 13 omitted dependencies; index and VR distinct",
            "external controller B feedback and failed historical A retained",
            "shaft torque from source equation, not descriptor edge or direct VR read",
            "six exact sample-to-CSV bindings; raw input and result hashes",
            "one-based descriptor index and zero-based raw control row navigation",
            "declared, unrecorded and derived signals stay distinct",
            "six original CSV exports; expected failure; desktop/mobile no network",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report_dir", type=Path)
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--chromium-executable", type=Path)
    args = parser.parse_args()
    result = validate_fmi_servo_view_ui(
        args.report_dir,
        evidence_root=args.evidence_root,
        chromium_executable=args.chromium_executable,
    )
    print("fmi-servo-view-ui: " + json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
