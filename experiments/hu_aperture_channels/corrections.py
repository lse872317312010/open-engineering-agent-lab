"""Two extra closed-loop runs, separate from the six primary interventions."""

import argparse
import json
import platform
import tempfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import produce
import scipy
from study import DIRECTIONS, HERE, check, checked, cold_sources, header, inputs, sha, write

REGISTER = "ea2ccd0d38c856b0583ce9b9b5eecd658291e512"
FORECAST = "75f3e2dfa6ad13d7a23c2c4e914a000edaf6dfd77977318131325c27af1d8ec0"
POSITIONS = {4: {165: "adc_bus", 275: "encoder"}, 8: {164: "adc_bus", 211: "adc_bus"}}


def scope():
    predictions = json.loads(checked(HERE / "predictions.json", FORECAST).read_bytes())
    for n, sites in POSITIONS.items():
        result = predictions[str(n)]
        suggested = result["sites"][:2]
        check(result["solutions"] == [[0, 1]], "unexpected digital solutions")
        check({s["tick"]: s["channel"] for s in suggested} == sites, "different sites")
    return dict(
        schema="oeal.hu.aperture-corrections.v1",
        level="model_simulated",
        registration=REGISTER,
        primary=header(),
        predictions_sha256=FORECAST,
        intervention_sha256=sha(HERE / "corrections.py"),
        positions={str(n): [[k, v] for k, v in row.items()] for n, row in POSITIONS.items()},
    )


def correct(n):
    import replay_io

    class Corrected(produce.receiver("both")):
        def capture_half(self, k, state, bus, first):
            channel = POSITIONS[n].get(k + 1)
            if channel == "adc_bus":
                bus = float(replay_io.observation("bus")[k + 1])
            elif channel == "encoder":
                state = replace(state, theta_rad=float(replay_io.observation("encoder")[k + 1]))
            super().capture_half(k, state, bus, first)

    return Corrected


def run(output):
    spec = scope()
    output.mkdir(parents=True, exist_ok=False)
    records = {}
    with tempfile.TemporaryDirectory() as tmp:
        sources, pair = cold_sources(Path(tmp))
        paths = inputs(pair)
        for n in DIRECTIONS:
            with patch.object(produce, "receiver", return_value=correct(n)):
                row = produce.execute(n, "both", pair, paths, sources, output)
            key = f"n{n}-two"
            source = output / row["trace"]
            dest = output / (key + source.suffix)
            check(not dest.exists(), "duplicate")
            source.rename(dest)
            records[key] = dict(row, group="both_plus_two", trace=dest.name)
            print(key, dest.name, row["sha256"], flush=True)
    env = dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__)
    write(output / "manifest.json", dict(**spec, environment=env, records=records))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    run(cli.parse_args().output.resolve())
