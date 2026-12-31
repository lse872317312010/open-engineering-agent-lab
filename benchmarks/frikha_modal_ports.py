"""Frikha source-indexed modal port compatibility; no recovered six-phase plant."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

DOI = "10.3390/en19215286"
SOURCE = "https://www.mdpi.com/1996-1073/19/21/5286"
R = .003
LDQ = 65e-6
PM_FLUX = .0234
TS = 1 / 10000
PWM = 1 / 20000
OMEGA = 5 * 500 * math.tau / 60
SOURCE_NOTE = Path(__file__).with_name("frikha_modal_ports.md")


def crossover_inductance(kp, ki, fc):
    if not all(math.isfinite(x) and x > 0 for x in (kp, ki, fc)):
        raise ValueError("positive finite gain and frequency required")
    w = math.tau * fc
    discriminant = kp**2 + (ki/w)**2 - R**2
    if discriminant <= 0:
        raise ValueError("no positive inductance at crossover")
    return math.sqrt(discriminant)/w


def bounds():
    # Conventional nearest reported decimal, not author rounding protocol.
    klo, khi = .045, .055
    ilo, ihi = 35.5, 36.5
    flo, fhi = 869.815, 869.825
    wlo, whi = math.tau*flo, math.tau*fhi
    lo = crossover_inductance(klo, ilo, fhi)
    hi = crossover_inductance(khi, ihi, flo)
    # Independent conservative extrema, not a fitted or optimized curve.
    amin, amax = math.atan2(ilo/whi, khi), math.atan2(ihi/wlo, klo)
    bmin, bmax = math.atan2(wlo*lo, R), math.atan2(whi*hi, R)
    pmin = 180-math.degrees(amax+bmax+whi*TS/2)
    pmax = 180-math.degrees(amin+bmin+wlo*TS/2)
    return {
        "nominal_xy_crossover_L_H": crossover_inductance(.05, 36, 869.82),
        "conditional_L_bounds_H": [lo, hi],
        "exact_exponential_PM_outer_deg": [pmin, pmax],
        "source_PM_rounding_deg": [72.485, 72.495],
        "delay_compatible_outer_us": [
            1e6*(math.radians(180-72.495)-amax-bmax)/whi,
            1e6*(math.radians(180-72.485)-amin-bmin)/wlo,
        ],
        "printed_PM_overlaps_exact_half_sample": pmax >= 72.485 and pmin <= 72.495,
    }


def t(theta):
    return (2/3)*np.array([[math.cos(theta+d) for d in (0, -math.tau/3, math.tau/3)],
                           [-math.sin(theta+d) for d in (0, -math.tau/3, math.tau/3)]])


def transform(theta, reflected=False):
    p = np.block([[t(theta), t(theta-math.pi/6)],
                  [t(theta+math.pi/2), t(theta-math.pi/6-math.pi/2)]])/2
    if reflected:
        p[3] *= -1
    return p


def neutral_matrix():
    return np.array([[1.,1.,1.,0.,0.,0.],[0.,0.,0.,1.,1.,1.]])/3


def one_volt_response(inductance, seconds):
    # x + j*y convention in Eq5, v=1+j0 V is a unit sensitivity, not an author input.
    a = complex(-R/inductance, OMEGA)
    return complex(np.expm1(a*seconds))/a/inductance


def rk4_unit_response(inductance, seconds):
    # Independent real-coordinate RK4 reference, zero initial x/y current.
    x, y = 0., 0.
    h = seconds/256
    def f(x, y):
        return (1-R*x)/inductance-OMEGA*y, -R*y/inductance+OMEGA*x
    for _ in range(256):
        k1 = f(x,y)
        k2 = f(x+h*k1[0]/2,y+h*k1[1]/2)
        k3 = f(x+h*k2[0]/2,y+h*k2[1]/2)
        k4 = f(x+h*k3[0],y+h*k3[1])
        x += h*(k1[0]+2*k2[0]+2*k3[0]+k4[0])/6
        y += h*(k1[1]+2*k2[1]+2*k3[1]+k4[1])/6
    return complex(x,y)


def run():
    out = bounds()
    n = neutral_matrix()
    j = np.array([[0.,1.],[-1.,0.]])
    cases = []
    d = np.array([[1.,-1.,0.],[0.,1.,-1.],[-1.,0.,1.]])
    line = np.block([[d,np.zeros_like(d)],[np.zeros_like(d),d]])
    for theta in (0.,math.pi/6,math.pi/2,math.pi):
        p = transform(theta)
        q = transform(theta,True)
        # Analytic derivative of every printed row is J times each pair.
        h = 1e-5
        dp = (transform(theta+h)-transform(theta-h))/(2*h)
        dq = (transform(theta+h,True)-transform(theta-h,True))/(2*h)
        currents = (0.,100.),(-50.,50.),(-100.,0.)
        rms = []
        for current in currents:
            phase = 3*p.T@np.array([*current,0.,0.])
            rms.append(float(np.sqrt(np.mean(phase**2))))
        # Orthogonal positive modal extensions preserve dq block; z chosen
        # equal LDQ in both just to close a mathematical six-dimensional basis.
        # No claim of physical neutral connection or author winding matrix.
        a, b = out["conditional_L_bounds_H"]
        ext = []
        for lxy in (a,b):
            full = np.vstack((q,n))
            diag = np.diag([LDQ,LDQ,lxy,lxy,LDQ,LDQ])
            lphase = 3*full.T@diag@full
            reduced = full@lphase@(3*full.T)
            ext.append((lphase,reduced))
        z = np.array([1.,1.,1.,-1.,-1.,-1.])
        cases.append({
            "theta_rad":theta,
            "P_normalized_gram_error":float(np.max(abs(p@p.T-np.eye(4)/3))),
            "literal_gram_error_from_4_over_3":float(np.max(abs(4*p@p.T-4*np.eye(4)/3))),
            "co_rotating_derivative_error":float(np.max(abs(dp[2:]-j@p[2:]))),
            "literal_xy_counter_rotation_error":float(np.max(abs(dp[2:]+j@p[2:]))),
            "reflected_xy_counter_rotation_error":float(np.max(abs(dq[2:]+j@q[2:]))),
            "dq_reference_spatial_rms_A":rms,
            "line_voltage_rank":int(np.linalg.matrix_rank(line)),
            "line_null_witness":float(np.max(abs(line@z))),
            "two_common_mode_null_error":float(np.max(abs(line@n.T))),
            "dqxy_null_witness":float(np.max(abs(q@z))),
            "balanced_power_metric_error":float(np.max(abs(9*q@q.T-3*np.eye(4)))),
            "full_positive_min_eigen_H":[float(np.linalg.eigvalsh(x[0])[0]) for x in ext],
            "same_dq_block_error_H":float(np.max(abs(ext[0][1][:2,:]-ext[1][1][:2,:]))),
            "phase_inductance_difference_H":float(np.max(abs(ext[0][0]-ext[1][0]))),
        })
    responses = []
    for name, lxy in zip(("low","high"),out["conditional_L_bounds_H"],strict=True):
        for dt in (PWM,TS):
            v = one_volt_response(lxy,dt)
            ref = rk4_unit_response(lxy,dt)
            responses.append({
                "branch": name,"hold_s":dt,"unit_voltage_sensitivity_A_per_V":[v.real,v.imag],
                "rk4_parity_A_per_V":abs(v-ref),
            })
    return {
        "doi":DOI,"source_url":SOURCE,"source_note_sha256":hashlib.sha256(SOURCE_NOTE.read_bytes()).hexdigest(),
        "runner_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_kind": "indexed publisher VOR; no present binary, "
                       "previous exact PDF historical only",
        "scope": "conditional crossover and balanced modal port algebra; no original xy "
                 "identification, control, inverter or hardware replay",
        "bounds":out,"ports":cases,"unit_hold_responses":responses,
    }


if __name__ == "__main__":
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
