"""Validate archived OEAL replay and the new speed path before expensive jobs."""
import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PINS = {
    "audit/repeat.py": "020ee48f2d6d43a43662a2d6039ad1b50ad9d99e57019b152d116faa9619b434",
    "audit/liu_pwm.py": "54bf7e58f2a442c0324bf265f1018a7bb77e29283b01ee93675900e606dedc94",
    "audit/liu_drive.py": "72ac820650825cf8333578e28d1348ecae98ecb03a66e9fcd2a4ba17795e7c87",
    "audit/liu_switch.py": "102e401161f46c663a5ec7298d952b76575cbfec85494a2e6bf2cb22a248fcbf",
    "liu-switch/liu/result.json":
        "f798e42b781775dfeec7147d13d121a20c9df27674f78731d67fb92dbb9f5882",
}
PATCH = "f2c70fe1f1360e5293e0b67f110fc0283dd920ec1043111a432ba0d58593fe73"
DRIVER = "528a7aad7b7d2d2fdf158cc89f2dd206852047ba173681fd508aceb471ba933f"

RESTART = "d80fdd2a9c27a69b961feb788596005e638c302252a9c609ad8c7dc34d7f371d"
RESTART_DELTA = "a97e54fae7f1fe54504445d4676770138c24074cf7a1d49418dd73d1629d94a7"


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def activate(bundle, stage):
    """Apply the published delta to a local copy. Never edit the archive."""
    require(all(sha(bundle / k) == v for k, v in PINS.items()), "archive mismatch")
    require(sha(HERE / "feedback.patch") == PATCH, "wrong delta")
    require(sha(HERE / "restart.patch") == RESTART_DELTA, "wrong restart delta")
    stage.mkdir(parents=True, exist_ok=True)
    for name in ("liu_pwm.py", "repeat.py"):
        if not (stage / name).exists():
            shutil.copyfile(bundle / "audit" / name, stage / name)
        require(sha(stage / name) == PINS["audit/" + name], "bad dependency")
    for original, target, delta, digest in (
        ("liu_drive.py", "liu_sensed.py", "feedback.patch", DRIVER),
        ("liu_pwm.py", "liu_restart.py", "restart.patch", RESTART),
    ):
        driver = stage / target
        if not driver.exists():
            subprocess.run(["patch", "--batch", "-s", "-o", str(driver),
                            str(bundle / "audit" / original)],
                           input=(HERE / delta).read_bytes(), check=True)
        require(sha(driver) == digest, "bad driver " + target)
    sys.path[:0] = [str(stage.resolve()), str(bundle.resolve() / "audit")]
    import liu_drive as direct
    import liu_sensed as sensed
    from benchmarks.track_e import evidence
    old = json.loads((bundle / "liu-switch/liu/result.json").read_bytes())
    require(old["provenance"] == evidence.provenance("liu"), "wrong OEAL")
    require(old["settings"]["implementation"]["native_and_adapter"]
            == sensed.sources()["native_and_adapter"], "wrong adapter")
    require(direct.COLS + ["previous_angle_rad"] == sensed.COLS, "column mismatch")
    return old


def read_csv(folder, run):
    meta = run["trace"]
    path = folder / meta["csv"]
    require(sha(path) == meta["csv_sha256"], "bad archived CSV")
    with path.open() as f:
        it = csv.reader(f)
        require(next(it) == meta["columns"], "columns")
        rows = np.array(list(it), dtype=float)
    require(rows.shape == (meta["rows"], len(meta["columns"])), "row count")
    return rows


def check(bundle, stage):
    old = activate(bundle, stage)
    import liu_drive as direct
    import liu_pwm as pwm
    import liu_sensed as sensed
    from benchmarks.track_e import liu
    require(liu.HZ == 200_000 and pwm.D == .000005 and pwm.N == 20, "units")
    conf = liu.probe()
    checks = {}
    for key in direct.KEYS:
        run = old["runs"][key]
        inp = direct.inputs(key, conf["runs"][key])
        require(inp == sensed.inputs(key, run), "case mismatch")
        arch = bundle / "liu-switch/liu"
        rows = read_csv(arch, run)
        gates = read_csv(arch, old["runs"][key+"_gates"])
        base, base_g = direct.simulate(inp, short=True)
        new, new_g = sensed.simulate(inp, short=True)
        require(np.array_equal(base["samples"], rows[:240]), "direct startup")
        require(np.array_equal(base_g["samples"], gates[:len(base_g["samples"])]), "gates")
        x = dict(zip(direct.COLS, rows.T, strict=True))
        event = int(inp["load_step_s"] * liu.HZ)
        t = np.rint(x["time_s"]*liu.HZ).astype(int)
        for start, mode in ((0, "pulse_secant"), (event-20, "pulse")):
            k = (t >= start) & (t < start+240)
            require(np.array_equal(t[k], np.arange(start, start+240)), "missing ticks")
            src = {c: v[k].tolist() for c, v in x.items()}
            other, states = pwm.run_mode(inp, src, mode)
            witness = other["gates"]["samples"]
            if start == 0:
                require(witness == new_g["samples"], "secant gate mismatch")
                target = dict(zip(sensed.COLS, np.array(new["samples"]).T, strict=True))
                w = target["measured_speed_rad_s"]
                a = target["angle_rad"]
                require(np.array_equal(target["previous_angle_rad"][1:], a[:-1])
                        and np.array_equal(w[1:], np.diff(a)/pwm.D)
                        and w[0] == 0, "secant start")
                require(not np.array_equal(w, target["speed_rad_s"])
                        and not np.array_equal(w[1:], -np.diff(a)/pwm.D)
                        and not np.array_equal(w[1:], 2*np.diff(a)/pwm.D), "negative controls")
            else:
                target = src
                first = np.searchsorted(gates[:, 0], start/liu.HZ)
                require(np.array_equal(witness, gates[first:first+len(witness)]), "load gates")
            require(all(np.array_equal(states[c], target[c]) for c in pwm.COLUMNS),
                    "mismatch " + mode)
        checks[key] = dict(direct_startup_match_ticks=240, direct_load_match_ticks=240,
                           secant_startup_match_ticks=240, sensor_negatives=3)
    return dict(archive_pins=PINS, patch_sha256=PATCH, source=sensed.sources(),
                reference=liu._checks(), gates=pwm.preflight(), checks=checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    require(os.environ.get("OPENBLAS_NUM_THREADS") == "1", "set OPENBLAS_NUM_THREADS=1")
    receipt = check(args.bundle, args.work / "stage")
    (args.work / "probe.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Passed startup, shock and secant startup in {len(receipt['checks'])} runs")
