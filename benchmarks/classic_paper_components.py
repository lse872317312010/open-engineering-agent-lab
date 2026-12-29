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


def gao_features(velocity_deg_s, temp_c, load_permille):
    """Coherent Eq. 16 features; output friction is in rated-output permille."""
    if (not all(math.isfinite(x) for x in (velocity_deg_s, temp_c, load_permille))
            or abs(velocity_deg_s) > 100 or not 14 <= temp_c <= 40
            or abs(load_permille) > 480):
        raise ValueError("outside tested Gao source domain")
    v = velocity_deg_s
    return {
        "sgn_v": float((v > 0) - (v < 0)), "temperature_c": float(temp_c),
        "abs_load": abs(float(load_permille)),
        "load_exp": math.exp(-abs(v) / 2.585),
        "visc_factor": -math.expm1(-abs(v) / (12.32 + 3.125 * temp_c)),
    }


def wensing_features(body_kg, leg_kg, inertia_kg_m2, radius_m, interface_n_m, series_nm_rad):
    """Physical SI inputs normalized to reference mass 1 kg; strict fixture bounds."""
    values = (body_kg, leg_kg, inertia_kg_m2, radius_m, interface_n_m, series_nm_rad)
    bounds = ((1, 100), (0.1, 20), (1e-4, 1), (0.01, 1), (1e4, 1e7), (1, 1e6))
    if any(not math.isfinite(x) or not lo <= x <= hi
           for x, (lo, hi) in zip(values, bounds, strict=True)):
        raise ValueError("outside tested Wensing fixture bounds")
    return {"b": float(body_kg), "ell": float(leg_kg),
            "j": inertia_kg_m2 / radius_m**2, "ki": float(interface_n_m),
            "ks": series_nm_rad / radius_m**2}


def wensing_frequencies(outputs):
    """Stable positive-frequency roots of lambda^2-B*lambda+C; return Hz."""
    b, c = outputs["sea_b"], outputs["sea_c"]
    disc = b*b - 4*c
    if not math.isfinite(disc) or disc < 0 or b <= 0 or c <= 0:
        raise ValueError("invalid modal coefficient domain")
    high = 0.5 * (b + math.sqrt(disc))
    return math.sqrt(c/high)/math.tau, math.sqrt(high)/math.tau


def check_mechanical_components():
    """Bounded arithmetic checks; no paper-wide or physical acceptance."""
    import numpy as np

    gao, wensing = load("gao"), load("wensing")
    gerr, werr, n = 0.0, 0.0, 0
    for v in (-100., -80., -50., -1., 0., 1., 50., 80., 100.):
        for temp in (14., 15., 25., 40.):
            for load_value in (-480., -450., 0., 450., 480.):
                f = gao.step(gao_features(v, temp, load_value), {})["outputs"]["friction_norm"]
                amp = 58.47 + (0.114+0.02908*math.exp(-abs(v)/2.585))*abs(load_value)
                amp += (322.6-1.374*temp)*(1-math.exp(-abs(v)/(12.32+3.125*temp)))
                expected = math.copysign(amp, v) if v else 0.
                gerr = max(gerr, abs(f-expected))
                assert f*v >= 0
    witness = gao.step(gao_features(80., 15., 450.), {})["outputs"]["friction_norm"]
    assert abs(witness - 334) < 0.5 and gerr < 1e-10
    for i in (0.001, 0.01, 0.1):
        for ml in (0.3, 3., 10.):
            for ks in (10., 70., 1000., 100000.):
                b, r, ki = 32., .1, 1e6
                y = wensing.step(wensing_features(b, ml, i, r, ki, ks), {})["outputs"]
                # Independent physical mass/stiffness matrix, not polynomial formula.
                H = np.diag([b, ml, i])
                a, j = np.array([1/r, -1/r, 1.]), np.array([0., 1., 0.])
                K = ks*np.outer(a, a) + ki*np.outer(j, j)
                root_h = np.diag(1/np.sqrt(np.diag(H)))
                expected = np.sqrt(np.linalg.eigvalsh(root_h@K@root_h)[1:])/math.tau
                got = wensing_frequencies(y)
                werr = max(werr, float(np.max(np.abs(expected - got))))
                n += 1
    assert werr < 1e-6
    y = wensing.step(wensing_features(32., 3., .01, .1, 1e6, 70.), {})["outputs"]
    rigid = math.sqrt(y["rigid_freq_sq"])/math.tau
    low = wensing_frequencies(y)[0]
    assert abs(low-13.5) < .1
    assert abs(rigid-79.88062491629279) < 1e-10
    # Preserve failed strict original-value gate; source parameters described as approximate.
    assert abs(rigid-79.7) > .1
    return dict(gao_grid_error_permille=gerr, gao_source_witness_permille=witness,
                wensing_grid_cases=n, wensing_mode_error_hz=werr,
                wensing_rigid_hz=rigid, wensing_sea_low_hz=low,
                wensing_rigid_printed_value_gate="not_passed")


def letien_features(joint, measured_speed, motor_torque, observed_transmission, period=50e-6):
    """Table I joint1/2/4/7; torque normalized by 1 Nm, full torque port explicit."""
    cases = {1: (.6504, 700.), 2: (1.2681, 400.),
             4: (.2984, 700.), 7: (.2984, 700.)}
    if (type(joint) is not int or joint not in cases or period != 50e-6
            or not all(math.isfinite(x) for x in
                       (measured_speed, motor_torque, observed_transmission))
            or abs(measured_speed) > 2 or abs(motor_torque) > 200
            or abs(observed_transmission) > 200):
        raise ValueError("outside tested Le Tien source hold fixture")
    j, rate = cases[joint]
    return {"m": rate*j*measured_speed, "net": float(motor_torque-observed_transmission),
            "gain": -math.expm1(-rate*period)}


def check_observer_components():
    """Exact held-step independent reference; source continuous evidence separate."""
    omega = math.tau*50
    h = 50e-6
    ose = complex(math.cos(omega*h), -math.sin(omega*h))
    pr_volt_err, pr_state_err, dob_err, source_identity = 0., 0., 0., 0.
    for factor, name in ((2, "zmood"), (1, "zmood_half")):
        pr = load(name, "zmood")
        z = complex(.3, -.1)
        state = dict(z1=z.real, z2=z.imag)
        for k in range(1000):
            e = 3*math.cos(omega*k*h) + (1 if k >= 500 else 0)
            result = pr.step({"e": e}, state)
            volts = 200*(.1*e + factor*10/omega*z.imag)
            pr_volt_err = max(pr_volt_err, abs(result["outputs"]["voltage"] - volts))
            z = e + (z-e)*ose
            state = result["state"]
            pr_state_err = max(pr_state_err, abs(complex(state["z1"], state["z2"])-z))
    assert pr_volt_err < 1e-8 and pr_state_err < 1e-8

    dob = load("letien")
    for joint, j, rate, fc, fv in ((1,.6504,700.,1.503,5.64),
                                    (2,1.2681,400.,6.731,24.22),
                                    (4,.2984,700.,4.446,3.82),
                                    (7,.2984,700.,4.106,1.77)):
        z = 0.
        what = 0.
        for k in range(1000):
            w = .5*math.sin(omega*k*h)
            true_net = 3.*math.cos(omega*k*h)
            result = dob.step(letien_features(joint, w, true_net, 0.), {"z": z})
            dob_err = max(dob_err, abs(result["outputs"]["friction_norm"]-rate*j*(what-w)))
            target = w + true_net/(rate*j)
            what = target + (what-target)*math.exp(-rate*h)
            z = result["state"]["z"]
            dob_err = max(dob_err, abs(z-rate*j*what))
        for w in (-2., -.3, 0., .3, 2.):
            for nu in (-2., -.3, 0., .3, 2.):
                for estimate in (-fc, 0., fc):
                    actual = math.copysign(fc,w) if w else 0.
                    direct = w*(estimate-actual+fv*(nu-w)) + fv*nu*(w-nu)
                    corrected = w*(estimate-actual) - fv*(w-nu)**2
                    source_identity = max(source_identity, abs(direct-corrected))
                    assert corrected <= 1e-12
    assert dob_err < 1e-8 and source_identity < 1e-10
    # Case joint1, velocity=filtered velocity=1, Coulomb estimate exact:
    # printed Eq18 -2 fv is not the direct storage derivative (zero).
    return dict(zmood_voltage_error_v=pr_volt_err, zmood_state_error_a=pr_state_err,
                letien_held_error_nm=dob_err,
                letien_corrected_passivity_error_w=source_identity,
                letien_printed_steady_residual_w=-11.28,
                letien_corrected_steady_residual_w=0.0)


def colgate_features(angle, stiffness, virtual_damping, physical_damping):
    """Source inside-wall, coherent damping absolute value, bounded numeric fixture."""
    values = (angle, stiffness, virtual_damping, physical_damping)
    if (not all(math.isfinite(x) for x in values) or abs(angle) > 1
            or not 0 < stiffness <= 1000 or abs(virtual_damping) > 1
            or not 0 < physical_damping <= 1):
        raise ValueError("outside tested Colgate wall fixture")
    return {"angle": float(angle), "k": float(stiffness), "B": float(virtual_damping),
            "b": float(physical_damping), "abs_b_virtual": abs(float(virtual_damping))}


def check_colgate_component():
    """Exact sample torque and strict passivity margin, not physical stability."""
    torque_error, margin_error, n = 0., 0., 0
    for T, model in ((.001,"colgate"),(.01,"colgate_slow")):
        m = load(model, "colgate")
        for B in (-.05,0.,.05):
            b = .22
            for factor in (.8,1.,1.2):
                k = factor*2*(b-abs(B))/T
                prev = 0.
                for x in (-.001, .0003, .001, -.002, 0.)*10:
                    out = m.step(colgate_features(x,k,B,b),{"prev":prev})
                    outputs = out["outputs"]
                    expected = -k*x - B*(x-prev)/T
                    margin = b-k*T/2-abs(B)
                    torque_error = max(torque_error, abs(outputs["torque_norm"]-expected))
                    margin_error = max(margin_error, abs(outputs["margin"]-margin))
                    assert out["state"]["prev"] == x
                    if factor == .8:
                        assert outputs["margin"] > 0
                    elif factor == 1.2:
                        assert outputs["margin"] < 0
                    else:
                        assert abs(outputs["margin"]) < 1e-15
                    prev = x
                    n += 1
    assert torque_error < 1e-12 and margin_error < 1e-12
    return dict(colgate_finite_ticks=n, colgate_normalized_torque_error=torque_error,
                colgate_normalized_margin_error_s=margin_error)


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
                scientific_validation="not_evaluated",
                **check_mechanical_components(), **check_observer_components(),
                **check_colgate_component())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    evidence = check_components()
    output.mkdir(parents=True, exist_ok=False)
    for name in ("lugre", "briz", "wallscheid", "katz_old", "katz_new", "gao", "wensing",
                 "zmood", "zmood_half", "letien", "colgate", "colgate_slow"):
        source = ("katz" if name.startswith("katz") else
                  "zmood" if name.startswith("zmood") else
                  "colgate" if name.startswith("colgate") else name)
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
