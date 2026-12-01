import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_local_field_table import sha  # noqa: E402
from p7_observer_bias import fit, validate_calibration  # noqa: E402


def test_training_uses_first_revolution_and_preserves_sign(tmp_path):
    proto = tmp_path / "effective-protocol.json"
    proto.write_text("{}")
    metadata = dict(protocol_sha256=sha(proto), table_sha256=sha(proto), envelope_sha256=sha(proto))
    (tmp_path / "startup.json").write_text(json.dumps(metadata))
    updates = [
        dict(end_deg=deg, estimated_mnm=i, actual_mnm=2 * i)
        for i, deg in enumerate(range(30, 135, 15))
    ]
    result = dict(schema="oeal.brake-horizon.v1", config=metadata, updates=updates)
    (tmp_path / "horizon.json").write_text(json.dumps(result))
    calibration = fit(tmp_path)
    assert calibration["bias_nm"] == [-0.004, -0.005, 0, -0.001, -0.002, -0.003]
    validate_calibration(calibration, proto, proto)
    with pytest.raises(ValueError, match="field models"):
        validate_calibration(calibration | {"envelope_sha256": "other"}, proto, proto)
    (tmp_path / "horizon.json").write_text(json.dumps(result | {"updates": updates[:5]}))
    with pytest.raises(ValueError, match="six"):
        fit(tmp_path)
