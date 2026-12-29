"""Source-bound classic paper components; run with the existing OEAL compiler.

The finite test inputs are explicit fixtures. No original measurements are implied.
"""

import argparse
import hashlib
import json
import math
from numbers import Real
from pathlib import Path

from benchmarks.classic_armstrong_delay import check as check_armstrong_delay
from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source, read_json, validate_anchors

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples" / "paper"


# Adapter clocks also bind models without a period_s equation parameter.
_PERIODS = {
    "lugre": 1e-4, "briz": 1e-4, "wallscheid": 1.0, "katz_old": 50e-6,
    "katz_new": 50e-6, "gao": .001, "wensing": .001, "zmood": 50e-6,
    "zmood_half": 50e-6, "letien": 50e-6, "colgate": .001, "colgate_slow": .01,
    "deluca": .001, "han_eso": .002, "gao_bandwidth": .001,
    "kircanski_ports": .001, "kircanski_literal": .001, "zhu_cogging": 50e-6,
    "boglietti": 1., "haddadin": .0001,
    "liu_adaline": 83.3e-6, "ichikawa": .0002, "armstrong_delay": .001, "jansen": 1/16000,
}


def source_name_for(name):
    """Resolve the shared transcription for a reviewed model variant."""
    for stem in ("katz", "zmood", "colgate", "kircanski"):
        if name == stem or name.startswith(stem + "_"):
            return stem
    return name


def load(name, source_name=None):
    source_name = source_name or source_name_for(name)
    path = EXAMPLES / f"classic_{source_name}.md"
    source = ingest_source(
        path, citation=f"Classic paper {source_name}; derived transcription",
        source_kind="transcription",
    )
    spec = read_json(EXAMPLES / f"classic_{name}.json")
    model = compile_model(spec, source)
    if name not in _PERIODS or spec["period_s"] != _PERIODS[name]:
        raise ValueError("classic fixture clock mismatch")
    # Classic transcriptions bind full assignments, unlike general paper excerpts.
    equations = spec["equations"]
    excerpts = validate_anchors(source, (eq["anchor"] for eq in equations))
    if excerpts != [f"{eq['name']} = {eq['expr']}" for eq in equations]:
        raise ValueError("classic equation differs from its transcription")
    return model


def _real(x):
    """Normalize real scalar measurements before abs, subtraction or native step."""
    if isinstance(x, bool) or not isinstance(x, Real):
        raise ValueError("expected a real scalar")
    try:
        x = float(x)
    except OverflowError as exc:
        raise ValueError("expected a finite scalar") from exc
    if not math.isfinite(x):
        raise ValueError("expected a finite scalar")
    return x


def lugre_features(v, period=0.0001):
    """Return coherent normalized inputs for normalized scalar interpreter."""
    v, period = _real(v), _real(period)
    if abs(v) > 0.5 or period != 0.0001:
        raise ValueError("velocity or clock outside tested range")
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
    speed, coolant_delta = _real(speed), _real(coolant_delta)
    losses = tuple(map(_real, losses))
    if not 0 <= speed <= 1:
        raise ValueError("invalid speed or coolant state")
    rc = 0.017 * (1 - 0.0066 * coolant_delta)
    if rc <= 0 or len(losses) != 4 or any(p < 0 for p in losses):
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
    v, temp_c, load_permille = map(_real, (velocity_deg_s, temp_c, load_permille))
    if abs(v) > 100 or not 14 <= temp_c <= 40 or abs(load_permille) > 480:
        raise ValueError("outside tested Gao source domain")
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
    values = tuple(map(_real, values))
    if any(not lo <= x <= hi for x, (lo, hi) in zip(values, bounds, strict=True)):
        raise ValueError("outside tested Wensing fixture bounds")
    b, ell, inertia, radius, ki, series = values
    return {"b": b, "ell": ell, "j": inertia / radius**2, "ki": ki, "ks": series / radius**2}


def wensing_frequencies(outputs):
    """Stable positive-frequency roots of lambda^2-B*lambda+C; return Hz."""
    b, c = map(_real, (outputs["sea_b"], outputs["sea_c"]))
    disc = b*b - 4*c
    if not math.isfinite(disc) or disc < 0 or b <= 0 or c <= 0:
        raise ValueError("invalid modal coefficient domain")
    high = 0.5 * (b + math.sqrt(disc))
    return math.sqrt(c/high)/math.tau, math.sqrt(high)/math.tau


def _require_assertions():
    """Never emit a diagnostic receipt with numerical guards disabled."""
    if not __debug__:
        raise RuntimeError("classic component checks require assertions enabled")


def check_mechanical_components():
    """Bounded arithmetic checks; no paper-wide or physical acceptance."""
    import numpy as np

    _require_assertions()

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
    measured_speed, motor_torque, observed_transmission, period = map(
        _real, (measured_speed, motor_torque, observed_transmission, period)
    )
    if (type(joint) is not int or joint not in cases or period != 50e-6
            or abs(measured_speed) > 2 or abs(motor_torque) > 200
            or abs(observed_transmission) > 200):
        raise ValueError("outside tested Le Tien source hold fixture")
    j, rate = cases[joint]
    return {"m": rate*j*measured_speed, "net": float(motor_torque-observed_transmission),
            "gain": -math.expm1(-rate*period)}


def check_observer_components():
    """Exact held-step independent reference; source continuous evidence separate."""
    _require_assertions()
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
    angle, stiffness, virtual_damping, physical_damping = map(_real, values)
    if (abs(angle) > 1
            or not 0 < stiffness <= 1000 or abs(virtual_damping) > 1
            or not 0 < physical_damping <= 1):
        raise ValueError("outside tested Colgate wall fixture")
    return {"angle": float(angle), "k": float(stiffness), "B": float(virtual_damping),
            "b": float(physical_damping), "abs_b_virtual": abs(float(virtual_damping))}


def check_colgate_component():
    """Exact sample torque and strict passivity margin, not physical stability."""
    _require_assertions()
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


def check_momentum_and_eso():
    """Independent exact held integral and vector affine ESO reference."""
    import numpy as np

    _require_assertions()

    d, eso = load("deluca"), load("han_eso")
    z, integral, derr = 0., 0., 0.
    gain = -math.expm1(-.025)
    for k in range(1500):
        pm = 4.0*math.sin(k*.057) + (0.02*k if k < 500 else 10.)
        torque = 3.*math.cos(k*.013) + (35. if 500 <= k < 750 else 0.)
        step = d.step({"p_scaled": 25*pm, "tau": torque}, {"z": z})
        derr = max(derr, abs(step["outputs"]["residual_norm"] - 25*(pm-integral)))
        integral = (1-gain)*integral + gain*(pm+torque/25)
        z = step["state"]["z"]
        derr = max(derr, abs(z-25*integral))
    assert derr < 1e-9
    h = .002
    L = np.array([1., 1/(3*h), 2/(64*h*h)])
    A = np.array([[1.,h,0.],[0.,1.,h],[0.,0.,1.]])
    F = A - np.outer(L,[1.,0.,0.])
    assert max(abs(np.linalg.eigvals(F))) < 1
    ref = np.zeros(3)
    state = dict(z1=0.,z2=0.,z3=0.)
    eerr = 0.
    for k in range(4000):
        y = math.sin(.01*k) + (1. if k >= 2000 else 0.)
        acc = 7.*math.cos(.024*k)
        step = eso.step({"y": y,"acc": acc},state)
        eerr = max(eerr,abs(step["outputs"]["disturbance"]-ref[2]))
        ref = F@ref + L*y + np.array([0.,h*acc,0.])
        state = step["state"]
        eerr = max(eerr,float(np.max(np.abs(np.array(list(state.values()))-ref))))
    assert eerr < 1e-7
    return dict(deluca_held_error_nm=derr, han_linear_eso_error=eerr,
                deluca_samples=1500, han_eso_samples=4000)


def check_gao_bandwidth_component():
    """Source Euler component with independently derived affine recurrence."""
    import numpy as np

    _require_assertions()

    m = load("gao_bandwidth")
    h, b0, wc, wo = .001, 40., 150., 40.
    L = np.array([3*wo, 3*wo**2, wo**3])
    U = np.array([-wc**2, -2*wc, -1.])/b0
    B = np.array([0., b0, 0.])
    F = np.array([[0.,1.,0.],[0.,0.,1.],[0.,0.,0.]])-np.outer(L,[1.,0.,0.])
    Q = np.eye(3)+h*(F+np.outer(B,U))
    state = dict(z1=0., z2=0., z3=0.)
    ref = np.zeros(3)
    errors = np.zeros(4)
    for k in range(5000):
        r = min(1., k*.001)
        y = .7*r+.01*math.sin(.03*k)
        out = m.step({"r":r,"y":y},state)
        voltage = float(U@ref + wc**2*r/b0)
        errors[0] = max(errors[0],abs(out["outputs"]["voltage"]-voltage))
        ref = Q@ref + h*(L*y+B*wc**2*r/b0)
        state = out["state"]
        errors[1:] = np.maximum(errors[1:],np.abs(list(state.values())-ref))
    assert max(errors) < 1e-7
    # Independent continuous five-state model: do not silently promote a
    # stable observer component to stable robust plant control.
    for damping in (-30.,1.41,30.):
        A = np.array([[0.,1.],[0.,-damping]])
        G = np.array([0.,23.2])
        J = np.block([[A,np.outer(G,U)],[np.outer(L,[1.,0.]),F+np.outer(B,U)]])
        real_max = max(np.linalg.eigvals(J).real)
        rho = max(abs(np.linalg.eigvals(np.eye(5)+h*J)))
        if damping == -30.:
            assert real_max > 0 and rho > 1
            unstable_real, unstable_rho = float(real_max), float(rho)
        else:
            assert real_max < 0 and rho < 1
    return dict(gao_ladrc_samples=5000, gao_ladrc_voltage_error_v=float(errors[0]),
                gao_ladrc_z1_error=float(errors[1]), gao_ladrc_z2_error_s=float(errors[2]),
                gao_ladrc_z3_error_s2=float(errors[3]),
                gao_ladrc_negative_damping_real_per_s=unstable_real,
                gao_ladrc_negative_damping_euler_spectral_radius=unstable_rho,
                gao_ladrc_robust_gate="not_passed")


def check_quantized_port_energy():
    """Abbott and Okamura Eq3 related fixture; true displacement, not encoder work."""
    import numpy as np

    from oeal.multiphysics import rk4

    _require_assertions()

    model = load("colgate")
    rows = []
    for T in (.001,.00025):
        for label, delta, K, fc in (
            ("baseline",100e-6,300.,.01),
            ("unquantized",0.,300.,.01),
            ("finer_encoder",50e-6,300.,.01),
            ("half_stiffness",100e-6,150.,.01),
            ("finer_with_half_friction",50e-6,300.,.005),
        ):
            b = .2
            endpoints = (99e-6,101e-6,99e-6)
            state = np.array([0.,0.,0.])  # spring, Coulomb, viscous delivered work
            oracle = 0.
            prev = endpoints[0]
            for x0,x1 in zip(endpoints[:-1],endpoints[1:],strict=True):
                xq = x0 if delta == 0. else delta*math.floor(x0/delta)
                torque = -K*max(0.,xq)
                if T == .001:
                    cmd = model.step(colgate_features(xq,K,0.,b),{"prev":prev})
                    assert abs(cmd["outputs"]["torque_norm"]-torque) < 1e-15
                    prev = xq
                dx = x1-x0
                oracle += torque*dx - fc*abs(dx) - (6/5)*b*dx**2/T
                def power(t, _state, T=T, dx=dx, torque=torque, fc=fc, b=b):
                    u = t/T
                    v = dx/T*6*u*(1-u)
                    return np.array([torque*v,-fc*abs(v),-b*v*v])
                dt = T/128
                for i in range(128):
                    state = rk4(power,i*dt,state,dt)
            got = float(sum(state))
            assert abs(got-oracle)<1e-15
            if label in ("baseline","finer_with_half_friction"):
                assert got>0
            else:
                assert got<0
            rows.append(dict(clock_s=T,case=label,work_out_j=got,exact_j=oracle,
                             sampled_limit_nm_rad=2*b/T,
                             quantized_limit_nm_rad=2*fc/delta if delta else None))
    return dict(quantized_port_energy_cases=rows,
                quantized_port_energy_scope="prescribed ideal held spring, not free motion")


def kircanski_law_features(q, q_rate):
    """Restrained signed direction fixture only; no inferred stiction."""
    q, q_rate = map(_real, (q, q_rate))
    if abs(q) > .005 or q_rate == 0 or abs(q_rate) > 1.:
        raise ValueError("outside tested restrained Kircanski fixture")
    return {"q":float(q), "exp_factor":math.exp(-25*q*q),
            "friction_signed":math.copysign(.4,q_rate)}


def check_kircanski_components():
    """Independent virtual-work identity and literal law/negative tangent."""
    _require_assertions()
    ports = load("kircanski_ports","kircanski")
    law = load("kircanski_literal","kircanski")
    pe, qe, le = 0., 0., 0.
    for i in range(500):
        theta = .2*math.sin(i*.01)
        qc = .002*math.cos(i*.02)
        wm = 4*math.cos(i*.03)
        wc = .05*math.sin(i*.02)
        tau = 5*math.sin(i*.04)
        out = ports.step(dict(rotor_angle=theta,load_angle=qc,rotor_speed=wm,
                              load_speed=wc,sensor_tau=tau),{})["outputs"]
        qe = max(qe,abs(out["torsion"]-(theta-51*qc)/50))
        pe = max(pe,abs(tau*out["torsion_rate"]-
                         (out["motor_torque"]*wm-out["load_torque"]*wc)))
        for v in (-.1,.1):
            q = theta/50
            got = law.step(kircanski_law_features(q,v),{})["outputs"]
            expected = q*(6.61*q*q+5.27-7.8*math.exp(-25*q*q))
            le = max(le,abs(got["elastic"]-expected),
                     abs(got["torque"]-expected-math.copysign(.4,v)))
    assert qe < 1e-12 and pe < 1e-12 and le < 1e-12
    ep = law.step(kircanski_law_features(1e-7,.1),{})["outputs"]["elastic"]
    em = law.step(kircanski_law_features(-1e-7,.1),{})["outputs"]["elastic"]
    tangent = (ep-em)/(2e-7)
    assert tangent < 0 and abs(tangent+2.53) < 1e-9
    return dict(kircanski_port_samples=500,kircanski_law_samples=1000,
                kircanski_torsion_error_rad=qe,kircanski_virtual_work_error_w=pe,
                kircanski_law_error_nm=le,kircanski_literal_tangent_nm_rad=tangent,
                kircanski_nonlinear_plant_gate="not_passed")


def zhu_cogging_features(qs, poles, alpha, theta):
    """Coherent finite harmonic projection; no machine-specific torque fit."""
    alpha, theta = map(_real, (alpha, theta))
    if (type(qs) is not int or type(poles) is not int or not 3 <= qs <= 120
            or not 2 <= poles <= 120 or poles % 2 or not 0 <= alpha <= 1
            or abs(theta) > math.tau):
        raise ValueError("outside tested cogging harmonic domain")
    nc = math.lcm(qs, poles)
    result = {}
    for i in (1,2,3):
        x = i*nc*math.pi*alpha/qs
        result[f"k{i}"] = math.sin(x)/x if x else 1.
        result[f"s{i}"] = math.sin(i*nc*theta)
    return result


def check_zhu_cogging_component():
    """Independent continuous-slice integral and finite-step counterexample."""
    import numpy as np

    _require_assertions()
    m = load("zhu_cogging")
    nodes, weights = np.polynomial.legendre.leggauss(48)
    harmonics = np.arange(1,4)
    amps = np.array([.02,.01,.005])
    err, zero, two_slice, samples = 0., 0., 0., 0
    for qs,poles in ((12,4),(6,4),(9,8),(12,10)):
        nc = math.lcm(qs,poles)
        optimum = qs/nc
        assert qs*poles//nc == math.gcd(qs,poles)
        for alpha in (0.,.37*optimum,optimum,.995*optimum):
            for angle in np.linspace(0,math.tau/nc,101):
                got = m.step(zhu_cogging_features(qs,poles,alpha,angle),{})["outputs"]
                skew = math.tau*alpha/qs
                ph = (angle+nodes[:,None]*skew/2)*harmonics*nc
                ref = float(np.sum(weights[:,None]*amps*np.sin(ph))/2)
                err = max(err,abs(got["torque_norm"]-ref))
                samples += 1
                if alpha == optimum:
                    zero = max(zero,abs(got["torque_norm"]))
                    mid = np.array([angle-skew/4,angle+skew/4])[:,None]
                    two_slice = max(two_slice,abs(float(np.sum(
                        amps*np.sin(mid*harmonics*nc))/2)))
    assert err < 1e-12 and zero < 1e-12 and two_slice > .009
    return dict(zhu_cogging_generated_samples=samples,zhu_cogging_integral_error_nm=err,
                zhu_cogging_uniform_zero_nm=zero,zhu_cogging_two_slice_peak_nm=two_slice,
                zhu_cogging_amplitude_gate="not_evaluated")


def boglietti_features(length,area,k,t_hot,t_cold,emissivity,view_factor,h_conv):
    """Explicit SI scalar features; radiating temperatures are absolute Kelvin."""
    names = ("length","area","k","t_hot","t_cold","emissivity","view_factor","h_conv")
    vals = tuple(map(_real,(length,area,k,t_hot,t_cold,emissivity,view_factor,h_conv)))
    limits = ((1e-6,1.),(1e-8,1.),(.01,1000.),(150.,1000.),(150.,1000.),
              (.0001,1.),(.0001,1.),(.01,1e5))
    if any(not lo<=v<=hi for v,(lo,hi) in zip(vals,limits,strict=True)):
        raise ValueError("outside tested thermal feature bounds; absolute Kelvin required")
    return dict(zip(names,vals,strict=True))


def haddadin_line_features(force,moment):
    """Finite pure-force wrench in a common basis, physical SI normalized."""
    fx,fy,fz = map(_real,force)
    mx,my,mz = map(_real,moment)
    fn = math.hypot(fx,fy,fz)
    mn = math.hypot(mx,my,mz)
    if not 1e-6<=fn<=1000. or mn>100. or abs(fx*mx+fy*my+fz*mz)>1e-9*max(1.,fn*mn):
        raise ValueError("force-free or nonpure/out-of-range wrench")
    return dict(fx=fx,fy=fy,fz=fz,mx=mx,my=my,mz=mz)


def check_survey_projections():
    """Finite source-formula checks, not closed-loop or paper acceptance."""
    import numpy as np

    _require_assertions()
    t = load("boglietti")
    c = load("haddadin")
    tr,cr,n = 0.,0.,0
    for t1 in (250.,298.15,353.15,500.):
        for t2 in (250.,298.15,353.15,500.):
            for em in (.25,.85,1.):
                f = boglietti_features(.001,.02,2.5,t1,t2,em,.8,100.)
                out = t.step(f,{})["outputs"]
                ref = 5.669e-8*em*.8*.02*(t1**4-t2**4)
                tr = max(tr,abs(out["q_rad"]-ref))
                assert abs(out["r_cond"]-.02)<1e-12
                assert abs(out["r_conv"]-.5)<1e-12
    rng = np.random.default_rng(2248)
    for _ in range(300):
        f = rng.uniform(-10,10,3)
        m = np.cross(rng.uniform(-.2,.2,3),f)
        out = c.step(haddadin_line_features(f,m),{})["outputs"]
        fx,fy,fz = f
        skew = np.array([[0.,-fz,fy],[fz,0.,-fx],[-fy,fx,0.]])
        ref = np.linalg.pinv(skew.T)@m
        r = np.array([out["rx"],out["ry"],out["rz"]])
        cr = max(cr,float(np.max(np.abs(ref-r))))
        assert abs(r@f)<1e-12
        n += 1
    assert tr<1e-10 and cr<1e-12
    return dict(boglietti_heat_transfer_points=48,boglietti_direct_radiation_error_w=tr,
                haddadin_pure_force_points=n,haddadin_pinv_line_error_m=cr,
                survey_scope="representative components; not original experimental reproduction")


def liu_pair_features(iq0,iq1,id1,ud0,ud1,uq0,uq1,w0,w1):
    """Data0 id=0 and equal-speed direct algebra; host weak-excitation guard."""
    iq0,iq1,id1,ud0,ud1,uq0,uq1,w0,w1 = map(
        _real,(iq0,iq1,id1,ud0,ud1,uq0,uq1,w0,w1))
    if (w0!=w1 or not 1<=abs(w0)<=1e5 or min(abs(iq0),abs(iq1),abs(id1))<.05
            or max(abs(iq0),abs(iq1),abs(id1))>100
            or max(abs(ud0),abs(ud1),abs(uq0),abs(uq1))>1000):
        raise ValueError("outside equal-speed paired-source conditions")
    if abs(iq0-iq1-id1**2/iq1)<.05:
        raise ValueError("weak paired resistance denominator")
    return dict(iq0=iq0,iq1=iq1,id1=id1,ud0=ud0,ud1=ud1,uq0=uq0,uq1=uq1,omega=w0)


def ichikawa_euler_features(a11,a22,b11,b12,b21,b22,period=.0002):
    """Coherent Euler matrix trace and symmetric norm, no axis-label assumption."""
    a11,a22,b11,b12,b21,b22,period = map(_real,(a11,a22,b11,b12,b21,b22,period))
    m1 = b11+b22
    m2 = a11+a22-2
    m3 = math.hypot(b11-b22,b12+b21)
    if (period!=.0002 or not m1>m3+1e-12 or m1>100
            or abs(m2)>100 or abs(b12-b21)>1e-9):
        raise ValueError("invalid source Euler invariant domain")
    return dict(m1=m1,m2=m2,m3=m3)


def check_identification_projections():
    """Independent parameter recovery on explicit source-bounded model hypotheses."""
    import numpy as np

    _require_assertions()
    liu,ich = load("liu_adaline"),load("ichikawa")
    max_pair,max_iv,n,p = 0.,0.,0,0
    for r in (.373,.787):
        for inductance in (.00324,.007):
            for psi in (.0776,.1):
                for w in (-200.,200.,500.):
                    iq0,iq1,id1 = 3.34,3.46,-2.
                    ud0,uq0=-w*inductance*iq0,r*iq0+w*psi
                    ud1,uq1=r*id1-w*inductance*iq1,r*iq1+w*(inductance*id1+psi)
                    f=liu_pair_features(iq0,iq1,id1,ud0,ud1,uq0,uq1,w,w)
                    y=liu.step(f,{})["outputs"]
                    max_pair=max(max_pair,abs(y["r_est"]-r),abs(y["lq0"]-inductance),
                                 abs(y["ld"]-inductance),abs(y["psi"]-psi))
                    n+=1
    dt=.0002
    for r in (.3,.6):
        for ld,lq in ((.01,.018),(.018,.01),(.01,.01)):
            for t in (0.,.3,.8,math.pi/2):
                q=np.array([[math.cos(t),-math.sin(t)],[math.sin(t),math.cos(t)]])
                b=q@np.diag([dt/ld,dt/lq])@q.T
                a=q@np.array([[1-r*dt/ld,200*lq/ld*dt],
                              [-200*ld/lq*dt,1-r*dt/lq]])@q.T
                f=ichikawa_euler_features(a[0,0],a[1,1],b[0,0],b[0,1],b[1,0],b[1,1])
                y=ich.step(f,{})["outputs"]
                max_iv=max(max_iv,abs(y["r_est"]-r),abs(y["l_min"]-min(ld,lq)),
                           abs(y["l_max"]-max(ld,lq)))
                p+=1
    assert max_pair<1e-10 and max_iv<1e-10
    return dict(liu_pair_oracle_points=n,liu_pair_oracle_max_numeric_error=max_pair,
                ichikawa_invariant_points=p,ichikawa_invariant_max_numeric_error=max_iv,
                identification_original_experiment_gate="not_evaluated")


def jansen_hfi_features(voltage, l_d, l_q, carrier_hz, theta0, theta_hat0,
                        rotor_hz, estimated_hz, tick, period=1/16000):
    """Coherent Eq. 9–16 features at a fixed source sample clock.

    The two electrical angles are constant-speed hypotheses; this arithmetic
    adapter neither estimates them nor tests physical observability.
    """
    voltage, l_d, l_q, carrier_hz, theta0, theta_hat0, rotor_hz, estimated_hz, period = map(
        _real, (voltage, l_d, l_q, carrier_hz, theta0, theta_hat0, rotor_hz, estimated_hz, period))
    if (type(tick) is not int or not 0 <= tick <= 1600000 or period != 1/16000
            or not 0 <= voltage <= 100 or not 1e-5 <= l_d <= .1 or not 1e-5 <= l_q <= .1
            or max(l_d,l_q)/min(l_d,l_q) > 100
            or not 500 <= carrier_hz <= 2000 or max(abs(theta0),abs(theta_hat0)) > math.tau
            or max(abs(rotor_hz),abs(estimated_hz)) > carrier_hz/10):
        raise ValueError("outside source-clock ideal heterodyne fixture")
    t = tick*period
    phi = math.remainder(math.tau*carrier_hz*t,math.tau)
    theta = math.remainder(theta0+math.tau*rotor_hz*t,math.tau)
    theta_hat = math.remainder(theta_hat0+math.tau*estimated_hz*t,math.tau)
    negative = 2*theta-phi
    mix = 2*theta_hat-phi
    return dict(voltage=voltage,omega=math.tau*carrier_hz,l_d=l_d,l_q=l_q,
                cos_phi=math.cos(phi),sin_phi=math.sin(phi),
                cos_negative=math.cos(negative),sin_negative=math.sin(negative),
                cos_mix=math.cos(mix),sin_mix=math.sin(mix),
                sin_fast=math.sin(2*(phi-theta_hat)),sin_error=math.sin(2*(theta-theta_hat)))


def check_jansen_hfi_component():
    """Independent rotated inverse-inductance projection; no estimator admission."""
    import numpy as np

    _require_assertions()
    model = load("jansen")
    maximum = 0.
    n = 0
    dt = 1/16000
    for ld,lq in ((.002,.004),(.003,.003),(.004,.002)):
        for carrier in (500.,1000.,2000.):
            for rotor,est in ((0.,0.),(30.,20.),(-30.,-20.)):
                for tick in (0,1,17,63,999):
                    theta = .31+math.tau*rotor*tick*dt
                    estimate = -.1+math.tau*est*tick*dt
                    phi = math.tau*carrier*tick*dt
                    vec = np.array([math.cos(phi),math.sin(phi)])*5/(math.tau*carrier)
                    u = np.array([[math.cos(theta),-math.sin(theta)],
                                  [math.sin(theta),math.cos(theta)]])
                    current = u@np.diag([1/ld,1/lq])@u.T@vec
                    beat = 2*estimate-phi
                    raw = current[1]*math.cos(beat)-current[0]*math.sin(beat)
                    iq_negative = 5/(2*math.tau*carrier)*(1/ld-1/lq)
                    low = iq_negative*math.sin(2*(theta-estimate))
                    out = model.step(jansen_hfi_features(
                        5.,ld,lq,carrier,.31,-.1,rotor,est,tick),{})["outputs"]
                    maximum = max(maximum,abs(out["i_d"]-current[0]),abs(out["i_q"]-current[1]),
                                  abs(out["raw_error"]-raw),abs(out["expanded_error"]-raw),
                                  abs(out["ideal_filtered_error"]-low),
                                  abs(out["local_error_gain"]-2*iq_negative))
                    n += 1
    def diagnostic(ld, lq, a):
        return model.step(jansen_hfi_features(
            5.,ld,lq,500.,a,-.1,0.,0.,17),{})["outputs"]

    nominal = diagnostic(.002,.004,.31)
    symmetric = diagnostic(.003,.003,.31)
    reversed_axis = diagnostic(.004,.002,.31)
    ambiguous = diagnostic(.002,.004,.31+math.pi)
    assert maximum < 1e-11
    assert symmetric["i1"] == symmetric["local_error_gain"] == 0.
    assert symmetric["ideal_filtered_error"] == 0.
    assert abs(nominal["i1"]+reversed_axis["i1"]) < 1e-12
    assert max(abs(nominal[k]-ambiguous[k]) for k in nominal) < 1e-12
    return dict(jansen_hfi_oracle_points=n,jansen_hfi_max_numeric_error_a=float(maximum),
                jansen_zero_anisotropy_gain_a=symmetric["local_error_gain"],
                jansen_axis_ambiguity_electrical_rad=math.pi,
                jansen_original_experiment_gate="not_evaluated")




def check_components():
    """Finite independent checks of the same stored, executable source specifications."""
    _require_assertions()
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
    voltage = complex(a["outputs"]["vd"], a["outputs"]["vq"])
    residual = max(residual, abs(voltage - (kp * error + z)))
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
                armstrong_delay=check_armstrong_delay(),
                **check_mechanical_components(), **check_observer_components(),
                **check_colgate_component(), **check_momentum_and_eso(),
                **check_gao_bandwidth_component(), **check_quantized_port_energy(),
                **check_kircanski_components(), **check_zhu_cogging_component(),
                **check_survey_projections(), **check_identification_projections(),
                **check_jansen_hfi_component())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    evidence = check_components()
    output.mkdir(parents=True, exist_ok=False)
    for name in ("lugre", "briz", "wallscheid", "katz_old", "katz_new", "gao", "wensing",
                 "zmood", "zmood_half", "letien", "colgate", "colgate_slow", "deluca", "han_eso",
                 "gao_bandwidth", "kircanski_ports", "kircanski_literal", "zhu_cogging",
                 "boglietti", "haddadin", "liu_adaline", "ichikawa", "armstrong_delay", "jansen"):
        result = load(name)
        model = output / f"{name}.json"
        model.write_text(json.dumps(result.description, indent=2) + "\n",
                         encoding="utf-8", newline="\n")
    receipt = output / "receipt.json"
    evidence["models"] = {
        q.name: hashlib.sha256(q.read_bytes()).hexdigest() for q in sorted(output.glob("*.json"))
    }
    receipt.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
