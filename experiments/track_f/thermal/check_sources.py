"""Optional offline byte and printed-value check. No upstream code is executed."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

# The order here follows the names in the dissertation table, with torque omitted.
RAW = (
    "profile_id",
    "ambient",
    "coolant",
    "u_d",
    "u_q",
    "i_d",
    "i_q",
    "motor_speed",
    "pm",
    "stator_yoke",
    "stator_tooth",
    "stator_winding",
)


def parse_display(display, columns=RAW):
    """Transpose the printed pandas blocks, retaining the displayed row indices."""
    rows = {}
    table = display.split("\n\n[13 rows x 1330816 columns]")[0]
    for block in table.strip().split("\n\n"):
        lines = [line.replace("...", "").replace("\\", "").split() for line in block.splitlines()]
        indices = [int(column) for column in lines[0]]
        for name, *values in lines[1:]:
            for index, value in zip(indices, values, strict=True):
                rows.setdefault(index, {})[name] = float(value)
    return [[index, *(row[name] for name in columns)] for index, row in rows.items()]


def _check(data, expected, label):
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected:
        raise ValueError(f"{label} SHA-256 mismatch")
    return digest


def rows_digest(rows):
    data = [list(map(float, row)) for row in rows]
    return hashlib.sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()


def verify(inputs, cell_path, notebook_path, sheng=None):
    from experiments.track_f.minimum import minimum_check
    from experiments.track_f.sheng.model import _conditioning_trace, _feature_trace
    from experiments.track_f.thermal.model import _sensor_check
    excerpt = inputs["feature_excerpt"]
    author = _check(cell_path.read_bytes(), inputs["author_cell"]["sha256"], "author cell")
    data = notebook_path.read_bytes()
    notebook = _check(data, excerpt["source_sha256"], "notebook")
    output = json.loads(data)["cells"][2]["outputs"][0]["data"]["text/plain"]
    display = "".join(output)
    text_hash = _check(display.encode(), excerpt["cell_2_plain_text_sha256"], "transposed data")
    rows = parse_display(display)
    if rows_digest(rows) != excerpt["rows_sha256_float_json"]:
        raise ValueError("input rows differ from printed data")
    match = {}
    # Local temporary traces are discarded. Nothing below emits sensor samples.
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        if len(rows) == 20:
            data = {**excerpt, "rows": rows}
            _sensor_check(data, out / "features.csv")
            match["thermal_minimum"] = minimum_check("thermal", data, out)
        if sheng is not None:
            out = out / "second"
            out.mkdir()
            other = sheng["rounded_author_excerpt"]
            values = {r[0]: r for r in parse_display(display, other["columns"][1:])}
            selected = [values[i] for i in other["indices"]]
            if rows_digest(selected) != other["rows_sha256_float_json"]:
                raise ValueError("Sheng fixture differs from the printed observations")
            match["second_doi"] = sheng["doi"]
            match["second_printed_rows_matched"] = len(selected)
            match["sheng_minimum"] = minimum_check("sheng", {**other, "rows": selected}, out)
            observations = [dict(zip(other["columns"], r, strict=True)) for r in selected]
            _, amps, volts = _feature_trace(observations, out)
            _, cond = _conditioning_trace(observations, out)
            match["max_error_a"] = amps
            match["max_error_v"] = volts
            match["descriptor_check"] = bool(cond)
            if max(amps, volts) > 1e-12 or not cond:
                raise ValueError("separate sensor or descriptor validation failed")
    return {
        **match,
        "doi": inputs["doi"],
        "author_cell_sha256": author,
        "notebook_sha256": notebook,
        "cell_2_plain_text_sha256": text_hash,
        "printed_rows_matched": len(rows),
        "raw_dataset_verified": False,
        "weights_verified": False,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cell", type=Path)
    parser.add_argument("notebook", type=Path)
    parser.add_argument("--sheng", action="store_true", help="also verify Sheng fixture rows")
    args = parser.parse_args()
    inputs = json.loads(Path(__file__).with_name("input.json").read_text(encoding="utf-8"))
    other = Path(__file__).parents[1] / "sheng" / "input.json"
    sheng = json.loads(other.read_text(encoding="utf-8")) if args.sheng else None
    print(json.dumps(verify(inputs, args.cell, args.notebook, sheng), indent=2))
