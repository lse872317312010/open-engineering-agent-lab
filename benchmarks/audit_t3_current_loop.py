"""Independent raw-data check for the frozen OEAL T3 current-loop slice."""

import argparse
import csv
import hashlib
import itertools
import json
import math
import shutil
import tempfile
from pathlib import Path

PERIOD = 50e-6
DELAYS = (0.0, 5.0, 25.0, 50.0)
DIRECTIONS = (1.0, -1.0)
SUBSTEPS = (5.0, 2.5)
SPEEDS = (125.0, 70000 / 60)
SCALES = (0.7, 1.0, 1.3)
CONTROLLERS = ("pi", "hu_dual")
SCREEN_OVERSHOOT = 0.10


def require(condition, message):
    if not condition:
        raise ValueError(message)


def same(recomputed, declared, field):
    require(math.isclose(recomputed, float(declared), rel_tol=1e-8, abs_tol=1e-12), field)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def samples(path, ref_name, ref, start, count):
    rows = read_csv(path)
    require(len(rows) == count, f"{path.name}: sample count")
    for i, row in enumerate(rows):
        same(i * PERIOD, row.get("time_s", row.get("# time_s")), f"{path.name}: sample clock")
        same(ref if i >= start else 0, row[ref_name], f"{path.name}: reference")
        require(all(math.isfinite(float(row[axis])) for axis in ("id_a", "iq_a")),
                f"{path.name}: nonfinite current")
    return rows


def audit_delay(root):
    summary = read_json(root / "summary.json")
    require(summary["evidence_level"] == "model_simulated", "PI evidence grade")
    require(summary["experiment_integrity_passed"] is True, "PI producer integrity")
    rows = read_csv(root / "matrix.csv")
    fields = ("delay_us", "target_a", "integration_max_step_us")
    seen, by_delay, raw = set(), {}, {}
    for row in rows:
        delay, sign, dt = key = tuple(float(row[name]) for name in fields)
        require(key not in seen, "duplicate PI row")
        require(delay in DELAYS and sign in DIRECTIONS and dt in SUBSTEPS, "unexpected PI row")
        seen.add(key)
        group = root / f"delay-{delay:g}us" / ("pos" if sign > 0 else "neg") / f"dt-{dt:g}us"
        trace_file, cfg_file = group / "trace.csv", group / "config.json"
        for path, field in ((trace_file, "trace_sha256"), (cfg_file, "config_sha256")):
            raw[str(path.relative_to(root))] = actual = digest(path)
            require(actual == row[field], f"PI {field} mismatch")
        cfg = read_json(cfg_file)
        control = cfg["control"]
        for actual, expected in ((cfg["actuation_delay_s"], delay * 1e-6),
                                 (control["integration_step_s"], dt * 1e-6),
                                 (control["control_period_s"], PERIOD),
                                 (control["step_time_s"], 20 * PERIOD),
                                 (control["iq_reference_a"], sign), (control["vdc_v"], 48)):
            same(expected, actual, "PI fixture mismatch")
        trace = samples(trace_file, "iq_reference_a", sign, 20, 401)
        active = trace[20:]
        iq = [float(x["iq_a"]) for x in active]
        overshoot = max(0, max(sign * x - abs(sign) for x in iq))
        last_outside = max((i for i, x in enumerate(iq) if abs(x - sign) > 0.02 * abs(sign)),
                           default=-1)
        require(last_outside + 1 < len(active), "PI did not settle")
        settling = (last_outside + 1) * PERIOD
        same(overshoot, row["overshoot_a"], "PI raw overshoot mismatch")
        same(settling, row["settling_time_s"], "PI raw settling mismatch")
        for x in trace[:-1]:
            require(math.hypot(float(x["vd_v"]), float(x["vq_v"])) <= 48 / math.sqrt(3) + 1e-10,
                    "PI applied voltage outside linear circle")
            same(0, x["voltage_limited"], "PI raw reports limiting")
        accepted = overshoot <= SCREEN_OVERSHOOT * abs(sign)
        require(accepted == (delay in (0, 5)), "PI screening outcome changed")
        by_delay.setdefault(str(int(delay)), []).append({
            "target_a": sign, "integration_max_us": dt, "overshoot_a": overshoot,
            "settling_s": settling, "screened_in": accepted,
        })
    require(seen == set(itertools.product(DELAYS, DIRECTIONS, SUBSTEPS)), "incomplete PI matrix")
    return {"screen_overshoot_ratio": SCREEN_OVERSHOOT, "screen": by_delay, "hashes": raw}


def audit_fscd(root):
    summary = read_json(root / "summary.json")
    require(summary["checks_passed"] is True, "FSCD producer integrity")
    require(summary["evidence_level"] == "model_simulated", "FSCD evidence grade")
    require(summary["doi"] == "10.1109/TTE.2025.3619989", "FSCD DOI")
    same(2e-6, summary["thresholds"]["integrator_a"], "FSCD integrator threshold")
    same(0.005, summary["thresholds"]["bandwidth_relative"], "FSCD bandwidth threshold")
    require(0 <= summary["max_exact_vs_rk4_current_a"] <= 2e-6, "FSCD integrator integrity")
    require(0 <= summary["max_relative_q_bandwidth_mismatch"] <= 0.005, "FSCD bandwidth match")

    def key(row):
        return float(row["electrical_hz"]), float(row["inductance_scale"]), row["controller"]

    manifest = {key(x): x for x in summary["step_cases"]}
    expected = set(itertools.product(SPEEDS, SCALES, CONTROLLERS))
    require(len(summary["step_cases"]) == len(expected) and set(manifest) == expected,
            "FSCD summary matrix")
    seen, rows, raw = set(), [], {}
    for row in read_csv(root / "step_matrix.csv"):
        speed, scale, mode = k = key(row)
        require(k in expected and k not in seen, "unexpected or duplicate FSCD row")
        seen.add(k)
        path = root / f"step-{speed:.3f}hz-{scale:.1f}-{mode}.csv"
        raw[path.name] = digest(path)
        trace = samples(path, "iq_ref_a", 0.25, 5, 160)
        peak = max(abs(float(x["id_a"])) for x in trace[5:])
        iae = PERIOD * math.fsum(abs(float(x["iq_a"]) - 0.25) for x in trace[6:26])
        for claimed in (row, manifest[k]):
            same(peak, claimed["peak_d_a"], "FSCD raw peak mismatch")
            same(iae, claimed["q_iae_20_samples_a_s"], "FSCD raw q IAE mismatch")
            same(0, claimed["limited_events"], "FSCD producer reports limiting")
        rows.append({"speed_hz": speed, "l_scale": scale, "controller": mode,
                     "peak_d_a": peak, "q_iae_a_s": iae})
    require(seen == expected, "incomplete FSCD matrix")
    return {"steps": rows, "hashes": raw, "limit_flag_scope": "producer_only"}


def exercises(delay, fscd):
    """Mutate copies, require explicit rejection, leave the primary evidence untouched."""
    expected = ("PI trace_sha256 mismatch", "incomplete PI matrix", "FSCD raw peak mismatch")
    observed = []
    for index, message in enumerate(expected):
        with tempfile.TemporaryDirectory() as folder:
            if index < 2:
                copy = Path(folder) / "delay"
                shutil.copytree(delay, copy)
                if index == 0:
                    target = copy / "delay-0us" / "pos" / "dt-5us" / "trace.csv"
                    target.write_bytes(target.read_bytes() + b"\n")
                else:
                    matrix = copy / "matrix.csv"
                    matrix.write_bytes(b"".join(matrix.read_bytes().splitlines(keepends=True)[:-1]))
                check = audit_delay
            else:
                copy = Path(folder) / "fscd"
                shutil.copytree(fscd, copy)
                src = copy / "summary.json"
                summary = read_json(src)
                line = summary["step_cases"][0]
                old = str(line["peak_d_a"])
                line["peak_d_a"] *= 3
                src.write_text(json.dumps(summary), encoding="utf-8")
                matrix = copy / "step_matrix.csv"
                data = matrix.read_text(encoding="utf-8")
                require(old in data, "mutation did not bind to raw-metric claim")
                matrix.write_text(data.replace(old, str(line["peak_d_a"]), 1), encoding="utf-8")
                check = audit_fscd
            try:
                check(copy)
            except ValueError as exc:
                require(str(exc) == message, f"wrong rejection: {exc}")
                observed.append(message)
            else:
                raise ValueError(f"mutation accepted: {message}")
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("delay", type=Path)
    parser.add_argument("fscd", type=Path)
    parser.add_argument("--exercise-rejections", action="store_true")
    args = parser.parse_args()
    try:
        report = {"evidence_grade": "simulation", "delay": audit_delay(args.delay),
                  "fscd": audit_fscd(args.fscd)}
        if args.exercise_rejections:
            report["negative_controls"] = exercises(args.delay, args.fscd)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"T3 evidence audit failed: {exc}\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
