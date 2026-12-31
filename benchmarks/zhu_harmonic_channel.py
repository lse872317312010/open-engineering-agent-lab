"""Zhu harmonic channel: source-clock covariance and conditional frozen linear response."""

import cmath
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks import frontier_zhu_harmonic as old

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/en19235925"
PINS = {
    "benchmarks/frontier_zhu_harmonic.py": (
        "8c3793801450275f7d50b5e3e947311101e91907b7adbefca6fed50d85961e6d"
    ),
    "benchmarks/frontier_zhu_harmonic.md": (
        "3aa262c3da4eb2ec4e2ed6e3e39aa1e0342bfad0622578d479d343d6252e6278"
    ),
}
SOURCE_URL = "https://www.mdpi.com/1996-1073/19/23/5925"


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def coefficients(w):
    g = cmath.exp(complex(-old.R/old.L, -w)*old.H)
    c = -math.expm1(-old.R/old.L*old.H)/old.R * cmath.exp(-2j*w*old.H)
    return g, c


def step(x, v, w, reproject):
    """Perturbation: current, current-estimate, disturbance, prior issued voltage."""
    g,c = coefficients(w)
    i, ih, f, p = x
    r = cmath.exp(-1j*w*old.H) if reproject else 1
    nh = ih + old.H*(f+old.ALPHA*r*p) - old.B1*(ih-i)
    nf = f - old.B2*(ih-i)
    cmd = -nh/(old.ALPHA*old.H)-nf/old.ALPHA+v
    return np.array([g*i+c*p,nh,nf,cmd],dtype=complex)


def scalar_transfer(z, w, reproject):
    """Independent elimination of observer and explicit delayed voltage states."""
    g,c = coefficients(w)
    r = cmath.exp(-1j*w*old.H) if reproject else 1
    ip = c/(z-g)
    # From (z-1)F=B2(i-ih), substitute into observer recurrence.
    b = old.H*old.B2/(z-1)
    hp = ((old.B1+b)*ip+old.H*old.ALPHA*r)/(z-1+old.B1+b)
    fp = old.B2/(z-1)*(ip-hp)
    return ip/(z+z*hp/(old.ALPHA*old.H)+z*fp/old.ALPHA)


def response(rpm, reproject, sign):
    if rpm not in old.SPEEDS or type(reproject) is not bool or sign not in (-1,1):
        raise ValueError("unsupported frozen channel")
    w=old.POLES*rpm*math.tau/60
    a=np.column_stack([step(x,0,w,reproject) for x in np.eye(4)])
    b=step(np.zeros(4),1,w,reproject)
    z=cmath.exp(1j*sign*6*w*old.H)
    x=np.linalg.solve(z*np.eye(4)-a,b)
    direct=scalar_transfer(z,w,reproject)
    radius=float(max(abs(np.linalg.eigvals(a))))
    parity=abs(x[0]-direct)
    if parity>1e-12 or radius>=1:
        raise ValueError("conditional response discrepancy")
    # Periodic state exactly advances by z, not a replay or asymptotic fit.
    closure=float(max(abs(step(x,1,w,reproject)-z*x)))
    return dict(rpm=rpm,seq=sign,reproject=reproject,frequency_Hz=6*w/math.tau,
                gain_real_A_per_V=float(x[0].real),gain_imag_A_per_V=float(x[0].imag),
                gain_abs_A_per_V=abs(x[0]),phase_deg=math.degrees(cmath.phase(x[0])),
                spectral_radius=radius,scalar_parity_A_per_V=parity,periodic_state_residual=closure)


def native_port_probe(rpm):
    w=old.POLES*rpm*math.tau/60
    case=old.plant.Case(old.R,old.L,w/math.tau,old.H,1,1)
    motor=old.pmsm.MotorParameters(old.R,old.L,old.L,old.PSI,old.POLES,.001)
    g,c=coefficients(w)
    i=1j*old.REF
    base=(old.R+1j*w*old.L)*i+1j*w*old.PSI

    def endpoint(current, prior):
        held = prior*cmath.exp(-1j*w*old.H)
        x=old.plant.advance_electrical(
            case,motor,np.array([current.real,current.imag]),0.,held.real,held.imag,4
        )
        return complex(*x)

    y=endpoint(i,base)
    # Arbitrary 1A initial perturbation and 1V issued-prior perturbation
    # isolate each port without changing gains or restarting trajectories.
    e_i=abs(endpoint(i+1.,base)-y-g)
    e_u=abs(endpoint(i,base+1.)-y-c)
    if max(e_i,e_u)>1e-8:
        raise ValueError("native differential port parity differs")
    return dict(rpm=rpm,holds=3,substeps=12,initial_current_port_error_A=e_i,
                issued_prior_port_error_A=e_u)

def covariance(rpm, n):
    if rpm not in old.SPEEDS or type(n) is not int or n<3:
        raise ValueError("invalid basis aperture")
    w=old.POLES*rpm*math.tau/60
    t=np.arange(n)*old.H
    y=np.column_stack((np.cos(6*w*t),np.sin(6*w*t)))
    x=np.column_stack((np.ones(n),y))
    eig=np.linalg.eigvalsh(x.T@x/n)
    yeig=np.linalg.eigvalsh(y.T@y/n)
    return dict(samples=n,cycles=n*old.H*6*w/math.tau,
                literal_X_eigenvalues=eig.tolist(),literal_Y_eigenvalues=yeig.tolist(),
                literal_X_normalized_by_energy=(eig/2).tolist())


def run():
    for p,d in PINS.items():
        if digest(ROOT/p)!=d:
            raise ValueError("reviewed legacy pin differs")
    for _, (p,d) in old.PINS.items():
        if digest(ROOT/p)!=d:
            raise ValueError("reviewed physical dependency differs")
    channels=[response(r,re,s) for r in old.SPEEDS for re in (False,True) for s in (-1,1)]
    apertures=[dict(rpm=r,coherent=covariance(r,4000),noncoherent=covariance(r,3999))
               for r in old.SPEEDS]
    # Source Eq3 device drops and timing skew unknown; this is only the
    # ideal nominal magnitude using its stated dead time, bus, and clock.
    vdt=310*2e-6/old.H
    vd=4*vdt/math.pi*(1/5+1/7)
    vq=4*vdt/math.pi*(1/5-1/7)
    # Distinct source metrics must not be conflated. Ratios of printed numbers
    # alone require no assumption about the FFT axis or amplitude convention.
    return dict(
        doi=DOI,source_url=SOURCE_URL,source_status="official_VOR_HTML_reviewed",
        source_pdf_sha256=None,runner_sha256=digest(Path(__file__)),dependency_sha256=PINS,
        physical_dependency_sha256={p:d for _, (p,d) in old.PINS.items()},
        source_clock_s=old.H,source_deadtime_s=2e-6,source_eso_bandwidth_rad_s=old.OMEGA,
        source_profile=dict(speed_rpm=[50,100,250],speed_step_times_s=[1,1.5],
                            load_steps_Nm=[.32,.64],load_step_times_s=[.5,1]),
        source_table3_pp_A=[1.1,.5,.2],source_table4_sixth_amplitude_A=[.21,.168,.075],
        source_table3_fraction_reduction=1-.2/1.1,source_table4_fraction_reduction=1-.075/.21,
        indexed_lambda_X_max=(1+math.sqrt(2))/4,apertures=apertures,
        indexed_lambda_context="Section 4.1 defines R=E[XX^T] then states .6036 for the basis; "
        "effective step normalization follows separately. Raw literal X has fixed DC entry 1. "
        "Centered, energy-normalized, weighted or Y covariance are distinct hypotheses; "
        "no author numerical covariance sample or weighting is supplied.",
        ideal_deadtime=dict(vdt_V=vdt,d_amplitude_V=vd,q_amplitude_V=vq,
                            old_synthetic_d_V=1.,old_synthetic_q_V=.2),
        channels=channels,native_single_hold_port_probes=[native_port_probe(r) for r in old.SPEEDS],
        scope="Conditional frozen perturbation of legacy ESO/plant with external compensation; "
        "not adaptive closed-loop stability, nine native single holds verify only plant ports. "
        "only. Indexed source normalization and FFT metric are unknown. Source speed/load steps "
        "not replayed; old synthetic RMS is distinct from printed pp and harmonic amplitude.",
        original_numerical_acceptance=False,hardware_acceptance=False,
    )


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
