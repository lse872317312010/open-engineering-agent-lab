"""Exact-source conditional Ichikawa continuously scheduled observer coordinates."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.multiphysics import rk4

DOI = "10.1109/tie.2006.870875"
PDF_SHA = "3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998"
ROOT = Path(__file__).resolve().parents[1]
CORE = "src/oeal/multiphysics.py"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
SOURCE_NOTE = "benchmarks/classic_ichikawa_gain_coordinate.md"
SOURCE_NOTE_SHA = "3ed3d462aa06c73821fbe7c49d7ffe85eed75221cfbeb7c0ced514f1c78a0d3b"
TS = .0002
P = 2
DURATION = 2.
NU = (.25,1.,2.)
GL_X, GL_W = np.polynomial.legendre.leggauss(8)


def source_verify(pdf):
    p = Path(pdf).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != 274133:
        raise ValueError("exact unlinked Ichikawa source required")
    if hashlib.sha256(p.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("source identity differs")
    if hashlib.sha256((ROOT/SOURCE_NOTE).read_bytes()).hexdigest() != SOURCE_NOTE_SHA:
        raise ValueError("reviewed source note differs")
    if hashlib.sha256((ROOT/CORE).read_bytes()).hexdigest() != CORE_SHA:
        raise ValueError("native core identity differs")


def omega(rpm):
    return rpm*P*math.tau/60


def hold_reference(x, w0, wd, nu, h):
    # Independent integrating factor for variation of constants, using
    # Gauss quadrature on one tiny time interval, not RK4 derivatives.
    a0, ad = nu*w0, nu*wd
    u = (GL_X+1)*h/2
    exp = np.exp(-a0*(h-u)-ad*(h*h-u*u)/2)
    a = a0+ad*u
    v = w0+wd*u
    force = np.array([a*v,a*a,a*a+ad])
    return x*math.exp(-a0*h-ad*h*h/2) + (force*exp)@GL_W*h/2


def ramp(start_rpm, end_rpm, nu, h=TS):
    w0 = omega(start_rpm)
    wd = (omega(end_rpm)-w0)/DURATION
    if min(start_rpm,end_rpm) <= 0 or not math.isfinite(nu) or nu <= 0:
        raise ValueError("positive speed/gain schedule only")
    n = round(DURATION/h)
    if abs(n*h-DURATION)>1e-12:
        raise ValueError("exact conditional ramp clock required")
    def derivative(t, x):
        w = w0+wd*t
        a = nu*w
        # ehat quadrature/psi in source rotating orientation; two separate
        # xi-current normalized basis terms, xi/(Ld*Id).
        # The PM basis is common. i=Id rotating with rotor, not actual injection.
        return np.array([-a*x[0]+a*w,
                         -a*(x[1]-a),
                         -a*(x[2]-a)+nu*wd])
    a = nu*w0
    native = np.array([w0,a,a])
    ref = native.copy()
    max_direct_amp_lag = max_literal = max_correct = max_parity = max_remap = 0.
    amp_lag_ref = 0.
    max_literal_scalar_parity = 0.
    scalar_literal = 0.
    for k in range(n):
        t = k*h
        wk = w0+wd*t
        native = rk4(derivative,t,native,h)
        ref = hold_reference(ref,wk,wd,nu,h)
        # Independent difference equation: y'=−a*y−νωdot (current-coordinate basis).
        a0, ad = nu*wk, nu*wd
        u = (GL_X+1)*h/2
        weight = np.exp(-a0*(h-u)-ad*(h*h-u*u)/2)
        scalar_literal = (scalar_literal*math.exp(-a0*h-ad*h*h/2)
                          - nu*wd*h/2*float(weight@GL_W))
        w = w0+wd*(t+h)
        a_next = nu*w
        max_parity=max(max_parity,float(np.max(abs(native-ref))))
        lit = float(native[1]-a_next)
        correct = float(native[2]-a_next)
        max_literal = max(max_literal,abs(lit))
        max_correct = max(max_correct,abs(correct))
        max_literal_scalar_parity=max(max_literal_scalar_parity,abs(lit-scalar_literal))
        max_direct_amp_lag=max(max_direct_amp_lag,abs(native[0]-w))
        amp_lag_ref=max(amp_lag_ref,abs(ref[0]-w))
        # Discrete coordinate change at fixed current: remap xi by delta G*i;
        # no remap causes a jump in ehat even with no plant motion at the boundary.
        max_remap=max(max_remap,abs((a0+(a_next-a0))-a_next))
    a_end = nu*omega(end_rpm)
    return {
        "start_rpm":start_rpm,"end_rpm":end_rpm,"nu_conditional":nu,"clock_s":h,
        "steps":n,"direct_EEMF_amplitude_lag_per_Wb_rad_s":max_direct_amp_lag,
        "direct_reference_amplitude_lag_per_Wb_rad_s":amp_lag_ref,
        "literal_gain_coordinate_error_per_HA_rad_s":max_literal,
        "chain_rule_coordinate_error_per_HA_rad_s":max_correct,
        "literal_end_signed_per_HA_rad_s":float(native[1]-a_end),
        "chain_rule_end_per_HA_rad_s":float(native[2]-a_end),
        "native_reference_error_normalized_rad_s":max_parity,
        "literal_scalar_difference_parity_rad_s":max_literal_scalar_parity,
        "sample_update_without_remap_jump_per_HA_rad_s":abs(nu*wd*h),
        "sample_update_without_remap_signed_per_HA_rad_s":-nu*wd*h,
        "sample_update_with_remap_jump_per_HA_rad_s":max_remap,
    }


def run(pdf):
    source_verify(pdf)
    cases=[ramp(a,b,nu,h) for a,b in ((500.,1000.),(1000.,500.))
           for nu in NU for h in (TS,TS/2)]
    constant = ramp(500.,500.,1.)
    # Eq9 literal a=νω, b=ω, frozen observer poles −a ± j b.
    guards=[]
    for speed in (-500.,0.,500.):
        for nu in NU:
            a=nu*omega(speed)
            guards.append({"speed_rpm":speed,"nu_conditional":nu,
                           "literal_pole_real_rad_s":-a,
                           "strict_damping":a>0,
                           "abs_speed_damping_candidate":nu*abs(omega(speed))>0})
    return {
        "doi":DOI,"source_pdf_sha256":PDF_SHA,"source_pdf_bytes":274133,
        "source_note_sha256":SOURCE_NOTE_SHA,
        "core_sha256":CORE_SHA,"runner_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_fig5_positive_speed_rpm":[500,1000,500],
        "scope": ("conditional normalized observer-coordinate identity; "
                  "no author observer or motor replay"),
        "cases":cases,"constant_speed_negative":constant,"frozen_pole_guards":guards,
    }


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf",type=Path,required=True)
    print(json.dumps(run(parser.parse_args().pdf),indent=2,sort_keys=True,allow_nan=False))
