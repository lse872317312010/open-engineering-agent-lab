"""Calibrate one error per 15-degree encoder sector in a 90-degree mechanical period."""

import argparse
import json
import math
from pathlib import Path

from p7_local_field_table import sha


def fit(folder):
    path = folder / "horizon.json"
    history = json.loads(path.read_bytes())
    cfg = json.loads((folder / "startup.json").read_bytes())
    protocol = json.loads((folder / "effective-protocol.json").read_bytes())
    if (
        history.get("schema") != "oeal.brake-horizon.v1"
        or history["config"]["table_sha256"] != cfg["table_sha256"]
        or history["config"]["protocol_sha256"] != cfg["protocol_sha256"]
        or sha(folder / "effective-protocol.json") != cfg["protocol_sha256"]
        or "mean_bias" in protocol
    ):
        raise ValueError("requires a matching uncorrected horizon and startup audit")
    calibration = [None] * 6
    windows = []
    for update in history["updates"]:
        deg = update["end_deg"]
        if deg % 15 or (windows and deg != windows[-1] + 15):
            raise ValueError("training needs consecutive encoder sectors")
        idx = int(deg / 15) % 6
        bias = (update["estimated_mnm"] - update["actual_mnm"]) / 1000
        if not math.isfinite(bias):
            raise ValueError("nonfinite calibration value")
        calibration[idx] = bias
        windows.append(deg)
        if len(windows) == 6:
            break
    if len(windows) != 6:
        raise ValueError("training requires six completed observer windows")
    return dict(
        schema="oeal.mean-observer-bias.v1",
        table_sha256=cfg["table_sha256"],
        envelope_sha256=cfg["envelope_sha256"],
        training_sha256=sha(path),
        sector_end_deg=windows,
        bias_nm=calibration,
    )


def validate_calibration(data, table, envelope):
    if (
        data.get("schema") != "oeal.mean-observer-bias.v1"
        or data.get("table_sha256") != sha(table)
        or data.get("envelope_sha256") != sha(envelope)
    ):
        raise ValueError("observer calibration does not match the field models")
    values = data.get("bias_nm")
    if (
        not isinstance(values, list)
        or len(values) != 6
        or any(type(v) not in (int, float) or not math.isfinite(v) for v in values)
    ):
        raise ValueError("expected six finite sector bias values in N m")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("training_directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(fit(args.training_directory), indent=2, allow_nan=False) + "\n"
    )
