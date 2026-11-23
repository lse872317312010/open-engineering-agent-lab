"""Qualify paired steady dq windows and export a P8 magnetic reference."""

import argparse
import csv
import io
import json
import math
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from import_magnetic_points import REQUIRED, convert, validate_metadata
from p8_fit_external import file_hash, positive_number

FIELDS = ("id_A", "iq_A", "ud_V", "uq_V", "speed_rpm", "winding_temperature_C", "rs_phase_ohm")
LIMITS = ("min_speed_separation_rpm", "max_current_mismatch_a", "max_target_current_error_a",
          "max_temperature_mismatch_c", "max_temperature_deviation_c",
          "max_flux_instrument_bound_wb")
ERRORS = ("voltage_v", "current_a", "speed_rpm", "temperature_c", "phase_resistance_ohm")


@dataclass(frozen=True)
class Window:
    label: str
    current: complex
    voltage: complex
    rpm: float
    temperature: float
    resistance: float
    torque: float | None


def read_capture(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    names = reader.fieldnames or []
    if len(set(names)) != len(names) or not {"point_id", "window_id", *FIELDS}.issubset(names):
        raise ValueError("capture requires unique column names and all steady-window fields")
    has_torque = "torque_Nm" in names
    groups, windows = defaultdict(list), set()
    for row in reader:
        line = reader.line_num
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"wrong field count at capture row {line}")
        point, window = row["point_id"].strip(), row["window_id"].strip()
        if not point or not window or window in windows:
            raise ValueError(f"missing point ID or missing/reused window ID at capture row {line}")
        try:
            d, q, ud, uq, rpm, temp, resistance = (float(row[key]) for key in FIELDS)
            torque = float(row["torque_Nm"]) if has_torque else None
        except ValueError as exc:
            raise ValueError(f"invalid numeric field at capture row {line}") from exc
        values = (d, q, ud, uq, rpm, temp, resistance)
        if (not all(map(math.isfinite, values)) or resistance <= 0
                or (has_torque and not math.isfinite(torque))):
            raise ValueError(f"nonfinite sample or nonpositive resistance at capture row {line}")
        groups[point].append(Window(window, complex(d, q), complex(ud, uq),
                                    rpm, temp, resistance, torque))
        windows.add(window)
    if not groups or any(len(pair) != 2 for pair in groups.values()):
        raise ValueError("capture requires exactly two windows for each point ID")
    return groups, has_torque


def validate_capture_metadata(metadata, has_torque):
    validate_metadata(metadata)
    if metadata.get("reference_kind") not in ("measured", "synthetic"):
        raise ValueError("capture reference_kind must be measured or synthetic")
    if metadata["phase_sequence"] not in ("abc", "acb"):
        raise ValueError("capture phase_sequence must be declared as abc or acb")
    if metadata["temperature_c"] is None:
        raise ValueError("capture requires a winding temperature setpoint in temperature_c")
    fields = ("acquisition_id", "window_definition", "angle_reference", "voltage_basis",
              "resistance_basis")
    if has_torque:
        fields += ("torque_basis",)
        if metadata.get("torque_convention") != "electromagnetic_total_Nm":
            raise ValueError("torque_Nm requires electromagnetic_total_Nm convention")
    for key in fields:
        value = metadata.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"capture requires non-empty {key}")


def read_budgets(protocol, has_torque):
    limit_keys, error_keys = LIMITS, ERRORS
    if has_torque:
        limit_keys += ("max_torque_mismatch_nm",)
        error_keys += ("torque_nm",)
    limits = {key: positive_number(protocol["limits"], key) for key in limit_keys}
    errors = {}
    for key in error_keys:
        value = protocol["instrument_error_per_window"][key]
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"instrument_error_per_window.{key} must be finite and nonnegative")
        errors[key] = float(value)
    return limits, errors


def read_targets(protocol, groups):
    entries = protocol["targets_current_dq_a"]
    if not isinstance(entries, dict):
        raise ValueError("targets_current_dq_a must map point IDs to dq currents")
    if entries.keys() != groups.keys():
        missing = sorted(entries.keys() - groups.keys())
        unexpected = sorted(groups.keys() - entries.keys())
        raise ValueError(f"capture point IDs differ from the frozen current targets "
                         f"(missing: {missing}, unexpected: {unexpected})")
    targets = {}
    for point, dq in entries.items():
        if (not isinstance(dq, list) or len(dq) != 2 or any(
            type(value) not in (int, float) or not math.isfinite(value) for value in dq
        )):
            raise ValueError(f"target current for {point} must contain two finite numbers")
        targets[point] = complex(*dq)
    if len(set(targets.values())) != len(targets):
        raise ValueError("target current coordinates must be unique")
    return targets


def reduce_pair(pair, target, metadata, limits, errors):
    lo, hi = sorted(pair, key=lambda window: window.rpm)
    rpm_gap = hi.rpm - lo.rpm
    lower_gap = rpm_gap - 2 * errors["speed_rpm"]
    speed_factor = 2 * math.pi * metadata["pole_pairs"] / 60
    current = lo.current / 2 + hi.current / 2
    current_mismatch = abs(hi.current - lo.current)
    target_error = max(abs(w.current - target) for w in pair) + errors["current_a"]
    temperature_mismatch = abs(hi.temperature - lo.temperature)
    temperature_deviation = max(abs(w.temperature - metadata["temperature_c"]) for w in pair)
    current_bound = current_mismatch + 2 * errors["current_a"]
    temperature_bound = temperature_mismatch + 2 * errors["temperature_c"]
    checks = {
        "same_direction_with_nonzero_speed": (lo.rpm > errors["speed_rpm"]
                                              or hi.rpm < -errors["speed_rpm"]),
        "speed_separation": lower_gap >= limits["min_speed_separation_rpm"],
        "current_match": current_bound <= limits["max_current_mismatch_a"],
        "target_current": target_error <= limits["max_target_current_error_a"],
        "temperature_match": temperature_bound <= limits["max_temperature_mismatch_c"],
        "temperature_window": temperature_deviation + errors["temperature_c"]
        <= limits["max_temperature_deviation_c"],
        "positive_phase_resistance": min(w.resistance for w in pair)
        > errors["phase_resistance_ohm"],
    }
    flux, flux_bound = None, None
    if lower_gap > 0:
        net_lo = lo.voltage - lo.resistance * lo.current
        net_hi = hi.voltage - hi.resistance * hi.current
        flux = (net_hi - net_lo) / (1j * speed_factor * rpm_gap)
        numerator_error = sum(
            errors["voltage_v"] + w.resistance * errors["current_a"]
            + errors["phase_resistance_ohm"] * (abs(w.current) + errors["current_a"])
            for w in pair
        )
        speed_error = speed_factor * 2 * errors["speed_rpm"]
        flux_bound = (numerator_error + abs(flux) * speed_error) / (speed_factor * lower_gap)
    checks["flux_instrument_bound"] = flux_bound is not None and flux_bound <= limits[
        "max_flux_instrument_bound_wb"
    ]
    data = {
        "window_ids": [lo.label, hi.label], "speed_rpm": [lo.rpm, hi.rpm],
        "speed_separation_lower_bound_rpm": lower_gap,
        "phase_resistance_ohm": [lo.resistance, hi.resistance],
        "winding_temperature_c": [lo.temperature, hi.temperature],
        "current_dq_a": [current.real, current.imag],
        "target_current_dq_a": [target.real, target.imag],
        "target_current_error_bound_a": target_error,
        "current_mismatch_bound_a": current_bound,
        "temperature_mismatch_bound_c": temperature_bound,
        "temperature_deviation_bound_c": temperature_deviation + errors["temperature_c"],
        "flux_dq_wb": [flux.real, flux.imag] if flux is not None else None,
        "flux_instrument_bound_wb": flux_bound,
    }
    if lo.torque is not None:
        torque_bound = abs(hi.torque - lo.torque) + 2 * errors["torque_nm"]
        checks["torque_match"] = torque_bound <= limits["max_torque_mismatch_nm"]
        data.update(torque_total_nm=lo.torque / 2 + hi.torque / 2,
                    torque_mismatch_bound_nm=torque_bound)
    return data | {"checks": checks, "passed": all(checks.values())}


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8")


def export_reference(folder, metadata, report, has_torque):
    csv_path = folder / "reference.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow((*REQUIRED, "torque_Nm") if has_torque else REQUIRED)
        for point in report["pairs"].values():
            values = (*point["current_dq_a"], *point["flux_dq_wb"])
            writer.writerow((*values, point["torque_total_nm"]) if has_torque else values)
    sidecar = folder / "reference-metadata.json"
    temperatures = [value for point in report["pairs"].values()
                    for value in point["winding_temperature_c"]]
    write_json(sidecar, metadata | {
        "acquisition_csv_sha256": report["capture_csv_sha256"],
        "acquisition_metadata_sha256": report["capture_metadata_sha256"],
        "reduction_protocol_sha256": report["protocol_sha256"],
        "reference_transform": (
            "signed two-speed slope after per-window phase-resistance correction"
        ),
        "instrument_error_bounds": report["reference_instrument_error_bounds"],
        "observed_winding_temperature_range_c": [min(temperatures), max(temperatures)],
    })
    reference = folder / "reference.npz"
    convert(csv_path, sidecar, reference)
    return file_hash(reference)


def run_capture(capture_path, metadata_path, protocol_path, output):
    if output.exists():
        raise ValueError("output path must not already exist")
    capture, source = capture_path.read_bytes(), metadata_path.read_bytes()
    protocol_raw = protocol_path.read_bytes()
    protocol = json.loads(protocol_raw)
    if not isinstance(protocol, dict):
        raise ValueError("capture protocol must be a JSON object")
    identities = {"capture_csv_sha256": sha256(capture).hexdigest(),
                  "capture_metadata_sha256": sha256(source).hexdigest()}
    for key, digest in identities.items():
        if protocol.get(key) != digest:
            raise ValueError(f"{key} differs from the frozen capture protocol")
    groups, has_torque = read_capture(capture)
    targets = read_targets(protocol, groups)
    metadata = json.loads(source)
    validate_capture_metadata(metadata, has_torque)
    limits, errors = read_budgets(protocol, has_torque)
    pairs = {key: reduce_pair(pair, targets[key], metadata, limits, errors)
             for key, pair in groups.items()}
    coordinates = [tuple(point["current_dq_a"]) for point in pairs.values()]
    if len(set(coordinates)) != len(coordinates):
        raise ValueError("different point IDs resolve to duplicate mean dq current coordinates")
    qualified = sum(point["passed"] for point in pairs.values())
    report = {
        **identities, "protocol_sha256": sha256(protocol_raw).hexdigest(),
        "model_id": metadata["model_id"], "acquisition_id": metadata["acquisition_id"],
        "reference_kind": metadata["reference_kind"], "source_torque_included": has_torque,
        "limits": limits, "instrument_error_per_window": errors,
        "points": len(pairs), "qualified_points": qualified, "passed": qualified == len(pairs),
        "pairs": pairs,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".p8-capture-", dir=output.parent) as tmp:
        folder = Path(tmp) / "reduction"
        folder.mkdir()
        if report["passed"]:
            bounds = {"flux_wb": max(point["flux_instrument_bound_wb"] for point in pairs.values())}
            if has_torque:
                bounds["torque_nm"] = errors["torque_nm"]
            report["reference_instrument_error_bounds"] = bounds
            report["reference_sha256"] = export_reference(folder, metadata, report, has_torque)
        write_json(folder / "summary.json", report)
        folder.rename(output)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", required=True, type=Path)
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = run_capture(args.capture, args.metadata, args.protocol, args.output)
    print(f"Qualified {report['qualified_points']} of {report['points']} two-speed pairs")
    if not report["passed"]:
        raise SystemExit("capture qualification failed; inspect pair checks in summary.json")


if __name__ == "__main__":
    main()
