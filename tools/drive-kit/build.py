"""Assemble the portable SPMSM_001 kit from the published load evidence and this checkout."""

import argparse
import hashlib
import io
import json
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--field-table", type=Path)
    parser.add_argument("--cycle-envelope", type=Path)
    parser.add_argument("--cycle-plant", type=Path)
    parser.add_argument("--review-grid", type=Path)
    args = parser.parse_args()
    if args.cycle_plant and not args.cycle_envelope:
        parser.error("cycle plant trials require a cycle envelope")
    if args.cycle_envelope and not args.field_table:
        parser.error("cycle trials use the local transient field table")
    with ZipFile(args.evidence) as evidence, ZipFile(args.output, "w", ZIP_DEFLATED) as out:
        manifest = {}

        def add(name, content):
            manifest[name] = hashlib.sha256(content).hexdigest()
            out.writestr(name, content)

        with ZipFile(io.BytesIO(evidence.read("source.zip"))) as source:
            for name in source.namelist():
                if name.endswith("/") or not name.startswith(("src/", "firmware/", "benchmarks/")):
                    continue
                add(name, (ROOT / name).read_bytes())
        for name in ("p7_drive_experiment.py", "p7_drive_field_point.py", "p7_drive_html.py",
                     "p7_bridge.py", "p7_bridge_audit.py", "p7_current_zero.py"):
            add(f"benchmarks/{name}", (ROOT / "benchmarks" / name).read_bytes())
        if args.field_table:
            for name in ("p7_local_drive.py", "p7_local_field_table.py",
                         "p7_local_field_validation.py", "p7_local_trajectory_audit.py"):
                add(f"benchmarks/{name}", (ROOT / "benchmarks" / name).read_bytes())
            add("model/local-field-table.json", args.field_table.read_bytes())
            request = {"schema": "oeal.local-drive.v1", "profile": "early", "load_mnm": 42,
                       "bandwidth_rad_s": 4500, "target_mnm": -120, "ticks": 80,
                       "angle_deg": .28, "speed_rad_s": 2.}
            add("requests/long.json", (json.dumps(request, indent=2) + "\n").encode())
            trimmed = request | {"speed_rad_s": 0.4, "encoder_offset_deg": 0.015}
            add("requests/long-trimmed.json", (json.dumps(trimmed, indent=2) + "\n").encode())
        if args.cycle_envelope:
            for name in ("p7_cycle_capture.py", "p7_cycle_envelope.py", "p7_cycle_replay.py",
                         "p7_cycle_physics.py", "p7_cycle_verify.py", "p7_peak_replay.py",
                         "p7_mean_brake.py", "p7_mean_brake_replay.py", "p7_cogging_windows.py",
                         "p7_mean_brake_report.py", "p7_mean_mesh_review.py",
                         "p7_ripple_review.py", "p7_ripple_extrema.py"):
                add(f"benchmarks/{name}", (ROOT / "benchmarks" / name).read_bytes())
            add("model/cycle-envelope.json", args.cycle_envelope.read_bytes())
            quarter = trimmed | {"angle_deg": 22.5, "ticks": 16}
            add("requests/quarter.json", (json.dumps(quarter, indent=2) + "\n").encode())
        if args.cycle_plant:
            name = "benchmarks/p7_cycle_plant.py"
            add(name, (ROOT / name).read_bytes())
            add("model/cycle-plant.json", args.cycle_plant.read_bytes())
            add("docs/p7-ripple-brake.md", (ROOT / "docs/p7-ripple-brake.md").read_bytes())
            add("docs/p7-mean-brake.md", (ROOT / "docs/p7-mean-brake.md").read_bytes())
            turn = request | {"speed_rad_s": 20, "ticks": 2400}
            add("requests/turn.json", (json.dumps(turn, indent=2) + "\n").encode())
            mean = turn | {"allocator": "period-mean", "mean_feedback_gain": 0.65,
                           "current_limit_a": 0.88, "dc_bus_v": 11.4}
            add("requests/turn-mean.json", (json.dumps(mean, indent=2) + "\n").encode())
            ripple = mean | {"ripple_amplitude_a": 0.45}
            add("requests/turn-ripple.json", (json.dumps(ripple, indent=2) + "\n").encode())
            examples = (("turn", turn), ("trim", trimmed), ("native", turn | {"ticks": 16}))
            for label, base in examples:
                for tag, mode in (("preview", "preview"), ("slew", "preview-slew")):
                    run = base | {"allocator": mode}
                    add(f"requests/{label}-{tag}.json", (json.dumps(run, indent=2) + "\n").encode())
            margin = turn | {"allocator": "preview", "current_limit_a": 0.92}
            add("requests/turn-margin.json", (json.dumps(margin, indent=2) + "\n").encode())
            margin["allocator"] = "preview-slew"
            for label, changes in (("turn-slew-margin", {}), ("bus-low", {"dc_bus_v": 11.4}),
                                   ("bus-high", {"dc_bus_v": 12.6})):
                payload = json.dumps(margin | changes, indent=2) + "\n"
                add(f"requests/{label}.json", payload.encode())
            for label, voltage in (("guard-low", 11.4), ("guard-nom", 12), ("guard-high", 12.6)):
                payload = margin | {"dc_bus_v": voltage, "current_limit_a": 0.88}
                add(f"requests/{label}.json", (json.dumps(payload, indent=2) + "\n").encode())
            base = margin | {"dc_bus_v": 11.4, "current_limit_a": .88}
            cases = (("zero", 0, 0, 0, 0), ("deadtime", 500, 0, 0, 0),
                     ("device", 0, .035, .7, 0), ("sense", 0, 0, 0, .01),
                     ("sense-neg", 0, 0, 0, -.01), ("combined", 500, .035, .7, .01),
                     ("opposite", 500, .035, .7, -.01), ("power", 500, .035, .7, 0))
            for label, dt, ron, vf, bias in cases:
                bridge = dict(deadtime_ns=dt, on_resistance_ohm=ron, diode_drop_v=vf,
                              offset_abc_a=[bias, -bias, 0])
                payload = base | {"bridge": bridge}
                name = f"requests/bridge-{label}.json"
                add(name, (json.dumps(payload, indent=2) + "\n").encode())
                if label in ("sense-neg", "opposite"):
                    payload["field_substeps"] = 2
                    name = f"requests/bridge-{label}-half.json"
                    add(name, (json.dumps(payload, indent=2) + "\n").encode())
            add("docs/p7-bridge-effects.md", (ROOT / "docs/p7-bridge-effects.md").read_bytes())
            for sample in ("train.csv", "holdout.csv"):
                add("calibration/" + sample, (ROOT / "examples/current-zero" / sample).read_bytes())
            add("docs/p7-current-zero.md", (ROOT / "docs/p7-current-zero.md").read_bytes())
            name = "docs/p7-delay-governor.md"
            add(name, (ROOT / name).read_bytes())
        if args.review_grid:
            add("model/grid2-open/Femm/SPMSM_001_model.fem", args.review_grid.read_bytes())
            for name in ("benchmarks/p7_cycle_mesh.py", "benchmarks/p7_mesh_hotspot.py"):
                add(name, (ROOT / name).read_bytes())
        for name in evidence.namelist():
            if name.startswith(("model/", "evidence/point/", "evidence/static-scan.json",
                                "evidence/runs/early-42/", "evidence/runs/late-39/")):
                add(name, evidence.read(name))
        for name in ("drive.sh", "requirements-drive.txt", "开始.md"):
            add(name, Path(__file__).with_name(name).read_bytes())
        for name in ("LICENSE", "docs/drive-control-knowledge-contract.md",
                     "research/licenses/pyleecan-Apache2.txt"):
            add(name, (ROOT / name).read_bytes())
        presets = (("early-42", "early", 42, 4000), ("late-39", "late", 39, 4000),
                   ("late-38.75", "late", 38.75, 4000), ("early-41.75", "early", 41.75, 4000),
                   ("early-42-bw4500", "early", 42, 4500))
        for label, profile, load, bandwidth in presets:
            request = {"schema": "oeal.drive-request.v1", "profile": profile, "load_mnm": load,
                       "bandwidth_rad_s": bandwidth, "target_mnm": -120}
            add(f"requests/{label}.json", (json.dumps(request, indent=2) + "\n").encode())
        field = {"schema": "oeal.field-request.v1", "angle_deg": .25,
                 "current_abc_a": [0, .4, -.4], "grid": "grid0-open"}
        add("requests/field.json", (json.dumps(field, indent=2) + "\n").encode())
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        out.writestr("manifest.json", json.dumps({"base_commit": head, "sha256": manifest},
                                                 indent=2) + "\n")


if __name__ == "__main__":
    main()
