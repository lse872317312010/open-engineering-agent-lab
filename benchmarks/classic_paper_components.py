"""Source-bound classic paper components; run with the existing OEAL compiler.

The finite test inputs are explicit fixtures. No original measurements are implied.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source, read_json

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples" / "paper"


def load(name, source_name=None):
    source_name = source_name or name
    path = EXAMPLES / f"classic_{source_name}.md"
    source = ingest_source(
        path, citation=f"Classic paper {source_name}; derived transcription",
        source_kind="transcription",
    )
    spec = read_json(EXAMPLES / f"classic_{name}.json")
    return compile_model(spec, source)


def lugre_features(v, period=0.0001):
    """Return coherent normalized inputs for normalized scalar interpreter."""
    if not math.isfinite(v) or abs(v) > 0.5:
        raise ValueError("velocity outside tested range")
    z_scale = 1.5e-5
    g = (1 + 0.5 * math.exp(-(v / 0.001) ** 2)) / 1e5
    rate = abs(v) / g
    return {
        "drive_rate": v / z_scale, "lambda_rate": rate, "vn": v / 0.001,
        "gain": -math.expm1(-rate * period),
        "target": math.copysign(g / z_scale, v) if v else 0.0,
    }


def thermal_features(speed, coolant_delta, losses=(100.0, 400.0, 150.0, 50.0)):
    """Table I network; boundary deviations from explicitly assumed 25 C."""
    if not 0 <= speed <= 1 or not math.isfinite(coolant_delta):
        raise ValueError("invalid speed or coolant state")
    rc = 0.017 * (1 - 0.0066 * coolant_delta)
    if rc <= 0 or len(losses) != 4 or any(not math.isfinite(p) or p < 0 for p in losses):
        raise ValueError("invalid coolant resistance or external loss")
    cap = {"sy": 5590.0, "sw": 2620.0, "st": 2910.0, "pm": 10800.0}
    edges = [
        ("sy", "sw", 0.289), ("sy", "st", 0.013), ("sw", "st", 0.019),
        ("sw", "pm", 1.149 * math.exp(-speed / 1.013) + 0.361),
        ("st", "pm", 0.599 * math.exp(-speed / 0.781) + 0.093),
    ]
    boundaries = [
        ("sy", rc, coolant_delta),
        ("pm", 2.451 * math.exp(-speed / 0.137) + 0.148, 0.0),
    ]
    inputs = {f"p{n}": float(p) / cap[n] for n, p in zip(cap, losses, strict=True)}
    for a, b, r in edges:
        inputs[f"g{a}{b}"] = 1 / (cap[a] * r)
        inputs[f"g{b}{a}"] = 1 / (cap[b] * r)
    for a, r, value in boundaries:
        inputs[f"g{a}b"] = 1 / (cap[a] * r)
        inputs[f"b{a}"] = float(value)
    return inputs, cap, edges, boundaries


def check_components():
    """Finite independent checks of the same stored, executable source specifications."""
    lugre = load("lugre")
    z = 0.0
    phys = 0.0
    lerr = 0.0
    for v in (0.0, 0.001, 0.4, -0.4, -0.001, 0.0) * 10:
        run = lugre.step(lugre_features(v), {"zn": z})
        g = (1 + 0.5 * math.exp(-1e6 * v * v)) / 1e5
        dz = v - abs(v) * phys / g
        f = 1e5 * phys + math.sqrt(1e5) * dz + 0.4 * v
        lerr = max(lerr, abs(1.5 * run["outputs"]["force_norm"] - f))
        phys = phys if not v else (
            math.copysign(g, v)
            + (phys - math.copysign(g, v)) * math.exp(-abs(v) * 0.0001 / g)
        )
        z = run["state"]["zn"]
        assert abs(z * 1.5e-5 - phys) < 1e-15
    assert lerr < 1e-9

    briz = load("briz")
    error = complex(0.2, -0.7)
    omega = math.tau * 200
    z = complex(0.01, 0.03)
    a = briz.step(
        {"ed": error.real, "eq": error.imag, "omega": omega},
        {"zd": z.real, "zq": z.imag},
    )
    kp, ki = 0.0037 * math.tau * 200, 1.1 * math.tau * 200
    expected = z + 1e-4 * complex(ki, omega * kp) * error
    residual = abs(complex(a["state"]["zd"], a["state"]["zq"]) - expected)
    assert residual < 1e-12

    thermal = load("wallscheid")
    terr = 0.0
    for speed in (0.0, 0.5, 1.0):
        for coolant in (-20.0, 0.0, 60.0):
            inp, cap, edges, boundaries = thermal_features(speed, coolant)
            state = dict(sy=40.0, sw=70.0, st=55.0, pm=30.0)
            result = thermal.step(inp, state)
            raw = dict(zip(cap, (100.0, 400.0, 150.0, 50.0), strict=True))
            for a, b, r in edges:
                flux = (state[b] - state[a]) / r
                raw[a] += flux
                raw[b] -= flux
            for n, r, value in boundaries:
                raw[n] += (value - state[n]) / r
            for n in cap:
                terr = max(terr, abs(result["state"][n] - state[n] - raw[n] / cap[n]))
    assert terr < 1e-10

    old, new = load("katz_old", "katz"), load("katz_new", "katz")
    e, x = 1.0, 0.2
    xold = old.step({"error": e}, {"integral": x})
    xnew = new.step({"error": e}, {"integral": x})
    a = math.exp(-0.5 * 50e-6 / 0.001)
    ki, kp = 1 - a, 0.5 * (math.pi / 10) / (1 - a)
    assert abs(xold["outputs"]["voltage"] - (kp * e + x)) < 1e-12
    assert abs(xnew["outputs"]["voltage"] - (kp * e + x + kp * ki * e)) < 1e-12
    assert xold["state"] == xnew["state"]
    # These are distinct analytical zero locations, not evidence of deployed firmware.
    assert abs((1 / (1 + ki)) - a) > 1e-4
    return dict(lugre_force_error_n=lerr, briz_voltage_error_v=residual,
                thermal_step_error_k=terr, katz_old_zero=a,
                katz_new_literal_zero=1 / (1 + ki),
                scientific_validation="not_evaluated")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    evidence = check_components()
    output.mkdir(parents=True, exist_ok=False)
    for name in ("lugre", "briz", "wallscheid", "katz_old", "katz_new"):
        source = "katz" if name.startswith("katz") else name
        result = load(name, source)
        model = output / f"{name}.json"
        model.write_text(json.dumps(result.description, indent=2) + "\n")
    receipt = output / "receipt.json"
    evidence["models"] = {
        q.name: hashlib.sha256(q.read_bytes()).hexdigest() for q in sorted(output.glob("*.json"))
    }
    receipt.write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
