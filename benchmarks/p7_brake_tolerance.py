"""Generate matched requests for the 26 rad/s braking voltage and sensor-drift study."""

import argparse
import copy
import json
from pathlib import Path

VOLTAGES = (10.8, 11.4, 12.0)
DRIFTS_MA = (-30, 0, 30)


def requests(base):
    if base.get("allocator") != "period-mean" or base.get("speed_rad_s") != 26:
        raise ValueError("use the 26 rad/s period-mean drive request")
    bridge = base["bridge"]
    if len(bridge["offset_abc_a"]) != 3 or len(bridge["zero_abc_a"]) != 3:
        raise ValueError("three phase sensor offsets and stored zero estimates are required")
    for voltage in VOLTAGES:
        for drift in DRIFTS_MA:
            for amplitude in (0.0, 0.45):
                trial = copy.deepcopy(base)
                trial["dc_bus_v"] = voltage
                trial["ripple_amplitude_a"] = amplitude
                trial["bridge"]["offset_abc_a"] = [
                    round(a + d / 1000, 9)
                    for a, d in zip(bridge["offset_abc_a"], (drift, -drift, 0), strict=True)
                ]
                name = f"v{round(voltage * 10)}-d{drift}-a{round(amplitude * 100)}"
                yield name, trial


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    for name, request in requests(json.loads(args.base.read_text())):
        (args.output / (name + ".json")).write_text(json.dumps(request, indent=2) + "\n")


if __name__ == "__main__":
    main()
