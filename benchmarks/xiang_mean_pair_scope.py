"""Xiang Fig10/11 source display means and conditional cross-axis phasor discriminator."""

import cmath
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np

from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4

DOI = "10.3390/electronics15122722"
PDF_SHA = "8ec57927f34a4438a2e17e6e24d6bc0b8de6c93401beae561e48d45f96099833"
PDF_BYTES = 4649223
ROOT=Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/xiang_vector_source_measurement.py":"1c91f77571329fcc4e002cc1e4c52a911bd396ec2a8713ca26707c045bf006e4",
    "benchmarks/xiang_dft.py":"8c73bd3bc53eb24908d549df70639a4c9a391d7b8cc685fc5f02c6ee6caf1353",
    "src/oeal/models/pmsm.py":"494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py":"093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
R,L,P,PSI=2.,.0012,4,1.2
FS,FH=10000.,200.
W=1000*P*math.tau/60
H=1/FS
OM=math.tau*FH
MEANS=((1.983,1.216),(1.981,1.221))
# p13 0..4s axes and labelled ordinates independently read; 1pt strokes.
# seq, x-left/grid-right, y-zero, points per rad/ohm/mH, segment count, grid sequence.
PLOTS = (
    (48,191.28634643554688,398.11810302734375,239.1054229736328,
     (239.1054229736328-122.89218139648438)/1.5,5142,(13,16)),
    (107,191.1658172607422,336.88885498046875,598.5762939453125,
     (622.6159057617188-526.4540405273438)/4,5364,(69,72)),
    (172,395.456298828125,541.1289672851562,603.45361328125,
     (622.679931640625-526.5521240234375)/2.5,5352,(130,134)),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(pdf):
    p=Path(pdf).absolute()
    if (p.resolve()!=p or not p.is_file() or p.stat().st_size!=PDF_BYTES
            or sha(p.read_bytes())!=PDF_SHA):
        raise ValueError("Xiang exact PDF required")
    for name,d in PINS.items():
        if sha((ROOT/name).read_bytes())!=d:
            raise ValueError("reviewed dependency differs")
    return p


def display(pdf):
    import fitz

    p=source(pdf)
    doc=fitz.open(p)
    if len(doc)!=21 or fitz.VersionBind!="1.26.6":
        raise ValueError("reviewed vector decoder differs")
    draw={v["seqno"]:v for v in doc[12].get_drawings()}
    rows=[]
    for seq,x0,x1,y0,scale,n,grid in PLOTS:
        v=draw[seq]
        if (v["color"]!=(1.,0.,0.) or v["width"]!=1 or len(v["items"])!=n
                or any(it[0]!="l" for it in v["items"])
                or abs(draw[grid[0]]["rect"].y0-y0)>1e-4
                or abs((y0-draw[grid[1]]["rect"].y0)/scale
                       - {48:1.5,107:3.,172:2.}[seq])>1e-4):
            raise ValueError("reviewed vector geometry differs")
        segments=[]
        for _,a,b in v["items"]:
            if b.x<a.x:
                raise ValueError("backward vector segment")
            segments.append((a.x,a.y,b.x,b.y))
        for index,(a,b) in enumerate(((1.5,2.),(3.5,4.))):
            lo=x0+(x1-x0)*a/4
            hi=x0+(x1-x0)*b/4
            area,dx=[],[]
            ink=[]
            for x,y,X,Y in segments:
                left,right=max(x,lo),min(X,hi)
                if right<=left:
                    continue
                y1=y+(Y-y)*(left-x)/(X-x)
                y2=y+(Y-y)*(right-x)/(X-x)
                dx.append(right-left)
                ink.extend((y1,y2))
                area.append((right-left)*(y1+y2)/2)
            span=math.fsum(dx)
            if abs(span/(hi-lo)-1)>1e-7:
                raise ValueError("display aperture incomplete")
            mid=(y0-math.fsum(area)/span)/scale
            comparison=None if seq==48 else MEANS[index][0 if seq==107 else 1]
            guards={}
            for guard in (.5,1.):
                interval=[mid-guard/scale,mid+guard/scale]
                guards[str(guard)]=dict(
                    mean_interval=interval,
                    printed_overlap=None if comparison is None else
                    interval[0]<=comparison+.0005 and interval[1]>=comparison-.0005,
                )
            rows.append(dict(series={48:"observer_error_rad",107:"R_ohm",172:"L_mH"}[seq],
                             time_s=[a,b],visible_mean=mid,
                             visible_range=[(y0-max(ink))/scale,(y0-min(ink))/scale],
                             coverage=span/(hi-lo),printed_mean=comparison,guards=guards))
    return rows


def mean_pair():
    """Equivalent contrast of printed mean R,L, not a mean/raw impedance ratio."""
    pairs=[complex(r,OM*ind/1000) for r,ind in MEANS]
    central=pairs[1]/pairs[0]
    values=[]
    for offsets in itertools.product((-.0005,.0005),repeat=4):
        z0=complex(MEANS[0][0]+offsets[0],OM*(MEANS[0][1]+offsets[1])/1000)
        z1=complex(MEANS[1][0]+offsets[2],OM*(MEANS[1][1]+offsets[3])/1000)
        values.append(z1/z0)
    # Positive real and imaginary means make modulus and angle extrema attain
    # their independent corner extrema over the printed rectangles.
    return dict(gain_ratio=abs(central),phase_rad=cmath.phase(central),
                equivalent_timing_us=cmath.phase(central)/OM*1e6,
                gain_interval=[min(map(abs,values)),max(map(abs,values))],
                phase_interval_rad=[min(map(cmath.phase,values)),max(map(cmath.phase,values))],
                equivalent_timing_interval_us=[min(map(cmath.phase,values))/OM*1e6,
                                               max(map(cmath.phase,values))/OM*1e6],
                one_sample_phase_rad=OM*H,window_s=1000*H,cycles=1000*H*FH)


def conditional_case(theta,beta,gamma):
    """Fixed estimated-frame offset; beta/gamma cancel d/q cross terms."""
    if theta not in (0.,.3) or beta not in (-1,0,1) or gamma not in (0,1):
        raise ValueError("unsupported conditional angle/port")
    z=complex(R,OM*L)
    d=(1-beta)*W*L
    q=(1-gamma)*W*L
    solution=np.linalg.solve(np.array([[z,-d],[q,z]],complex),np.array([5.,0.],complex))
    calc=z+d*q/z
    ratio=5/solution[0]
    if abs(calc-ratio)>1e-12:
        raise ValueError("independent phasor elimination differs")
    # Independent native rotor-frame perturbation. DC PM exactly cancelled;
    # not a bus-feasible operating point or original observer.
    rot=cmath.exp(1j*theta)
    motor=MotorParameters(R,L,L,PSI,P,2.8e-6)
    x0=np.array([solution[0].real,solution[1].real])

    # Native state derivative speed is rotor mechanical speed, not zero.
    # Set fixed nonzero speed on each call, retaining only current dynamics.
    def rhs_speed(t,x):
        i=complex(*x)
        u=complex(5*math.cos(OM*t)-beta*W*L*i.imag,gamma*W*L*i.real)
        ir=rot*i
        ur=rot*u+1j*W*PSI
        a=state_derivative(PMSMState(ir.real,ir.imag,W/P,0.),
                           PMSMInput(ur.real,ur.imag,0.),motor)
        di=complex(a.id_a,a.iq_a)/rot
        return np.array([di.real,di.imag])

    x=x0.copy()
    for k in range(16):
        x=rk4(rhs_speed,k*H/16,x,H/16)
    exact=np.real(solution*cmath.exp(1j*OM*H))
    error=float(max(abs(x-exact)))
    if error>1e-8:
        raise ValueError("conditional native endpoint differs")
    return dict(theta_rad=theta,beta_d=beta,gamma_q=gamma,
                inferred_R_ohm=ratio.real,inferred_L_mH=ratio.imag/OM*1000,
                q_amplitude_A=abs(solution[1]),scalar_parity_ohm=abs(calc-ratio),
                native_endpoint_error_A=error)


def run(pdf):
    p=source(pdf)
    cases=[conditional_case(t,b,g) for t in (0.,.3) for b,g in ((1,0),(1,1),(0,0),(-1,0),(0,1))]
    return dict(doi=DOI,source_pdf_sha256=PDF_SHA,source_license="CC BY 4.0",
                runner_sha256=sha(Path(__file__).read_bytes()),dependencies=PINS,
                display=display(p),printed_mean_pair=mean_pair(),conditional_cross_axis=cases,
                native_single_intervals=len(cases),native_substeps=16*len(cases),
                printed_flux_Wb=PSI,conditional_PM_q_voltage_V=W*PSI,
                source_angle_usage_unknown=True,raw_waveform_available=False,
                scope="Source Fig10 observer-error display in both intervals is not proof of "
                "actual "
                "Park-frame angle used during encoder operation. Fig11 vector means use time "
                "coordinates, not author raw sample means. Printed mean pair contrast is an "
                "equivalent impedance only; no inferred latency. Constant estimated offset "
                "on isotropic conditional plant, exact PM feedforward, arbitrary q and d "
                "cross-term controls; no bus feasibility or actual observer. Native single "
                "100us sinusoidal intervals, not sampled held-voltage controller replay.",
                original_numerical_acceptance=False,hardware_acceptance=False)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf",type=Path)
    print(json.dumps(run(parser.parse_args().pdf),sort_keys=True,indent=2,allow_nan=False))
