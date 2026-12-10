"""Recommission the drive and run a user-specified 250-ms operating point."""

import argparse
import json
import math
import tempfile
from pathlib import Path

from p9_deadtime_bridge import SPEC
from p9_resistance_commission import run as commission
from p9_resistance_experiment import ACTUATION, single, write_json
from p9_resistance_verify import check_fixture, field_reader, inspect
from p9_resistance_waveform import SCALES, trace


def validate(r):
    keys = {
        "initial_deg",
        "direction",
        "load_nm",
        "temperature_c",
        "deadtime_ns",
        "method",
        "substeps",
    }
    if not isinstance(r, dict) or set(r) != keys:
        raise ValueError("expected the seven parameters in examples/p9-resistance-case.json")
    for k, lo, hi in (
        ("initial_deg", 0, 360),
        ("load_nm", 0, 0.04),
        ("temperature_c", 0, 100),
        ("deadtime_ns", 0, 2000),
    ):
        if type(r[k]) not in (float, int) or not math.isfinite(r[k]) or not lo <= r[k] <= hi:
            raise ValueError(f"{k} must be in [{lo},{hi}]")
    for k, choices in (("direction", (-1, 1)), ("substeps", (1, 2))):
        if type(r[k]) is not int or r[k] not in choices:
            raise ValueError(k + " is outside its choices")
    if r["method"] not in [*SPEC["policies"], ACTUATION["method"]]:
        raise ValueError("unsupported method")


def run(table, upstream, recipe, output):
    r = json.loads(recipe.read_bytes())
    validate(r)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        result = Path(tmp) / "result"
        s = r["substeps"]
        temp = r["temperature_c"]
        blank = r["deadtime_ns"]
        fit_path = result / f"commissioning/{temp}C-{s}"
        fit = commission(table, upstream, fit_path, float(temp), s, deadtime_ns=blank)
        check_fixture(fit_path, fit)
        case = dict(
            key="custom",
            initial_deg=r["initial_deg"],
            direction=r["direction"],
            load_magnitude_nm=r["load_nm"],
        )
        grade = single((table, upstream, result, case, temp, blank, r["method"], s))
        folder = result / ("primary" if s == 1 else "refined") / grade["key"]
        inspect(folder, grade, fit, *field_reader(table))
        write_json(
            result / "workbench.json",
            dict(
                schema="oeal.p9.resistance-workbench.v1",
                recipe=r,
                fit=fit,
                scales=SCALES,
                record=trace(folder, dense=True),
            ),
        )
        (result / "recipe.json").write_bytes(recipe.read_bytes())
        result.rename(output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("table", "upstream", "recipe", "output"):
        cli.add_argument("--" + name, type=Path, required=True)
    a = cli.parse_args()
    run(a.table, a.upstream, a.recipe, a.output)
