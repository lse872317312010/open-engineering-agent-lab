"""Printed IRID composed FOQR observer: source-scoped stability and native port replay."""
from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import secrets
from contextlib import contextmanager
from pathlib import Path

DOI="10.3390/fractalfract10070491"
PDF_SHA="6acb9abc8bc68cc23b4fa066c58e9d495fcc9a8343dcaacb8c3d25fb988b2c20"
PDF_BYTES=22402669
CORE={
    "benchmarks/frontier_wang_foqr.py":
        "3022a04784e7be3321ec8203a2eee9581a0d97193be4ce084ecbcc1a9bccea92",
    "benchmarks/reproduce_hu_fscd.py":
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py":
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/multiphysics.py":
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
FS=16000
TS=1/FS
WO=1000*math.pi
KR=2e5
MU=1.2
R,L,FLUX,POLES=1.875,.0044,.0733,4
PHI=math.radians(10.)
N=3200
TAIL=800
BRANCHES=("eso","ioqr_tustin","ioqr_prewarp","ioqr_detuned",
          "foqr_matched","foqr_equal_numeric_wc","foqr_detuned")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_source_core(pdf):
    p=Path(pdf).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("exact unlinked FOQR VOR required")
    raw=p.read_bytes()
    if not raw.startswith(b"%PDF-") or len(raw)!=PDF_BYTES or sha(raw)!=PDF_SHA:
        raise ValueError("FOQR PDF identity differs")
    root=Path(__file__).resolve().parents[1]
    for name,digest in CORE.items():
        q=root/name
        if q.resolve()!=q or sha(q.read_bytes())!=digest:
            raise ValueError("FOQR core identity differs")
    from oeal.paper_source import MAX_SOURCE_BYTES, ingest_source
    if MAX_SOURCE_BYTES!=20*1024**2:
        raise ValueError("generic PDF cap changed")
    try:
        ingest_source(p,citation=DOI)
    except ValueError as exc:
        if str(exc)!="empty or oversized input":
            raise
    else:
        raise ValueError("expected generic input cap refusal")
    return "empty or oversized input"


def bisect(fun,lo,hi):
    fl,fh=fun(lo),fun(hi)
    if fl*fh>0:
        raise ValueError("FOQR crossing not bracketed")
    for _ in range(65):
        mid=(lo+hi)/2
        fm=fun(mid)
        if fm*fl>0:
            lo,fl=mid,fm
        else:
            hi=mid
    return (lo+hi)/2


def continuous_R(f,wr,wc,mu):
    theta=mu*math.pi/2
    q=(1j*f)**mu
    a=2*wc-2*math.cos(theta)*wr**mu
    return 2*KR*wc*math.sin(theta)*q/(q*q+a*q+wr**(2*mu))


def passband(wr,wc,mu):
    level=abs(continuous_R(wr,wr,wc,mu))/math.sqrt(2)
    low=bisect(lambda w:abs(continuous_R(w,wr,wc,mu))-level,.01*wr,wr)
    high=bisect(lambda w:abs(continuous_R(w,wr,wc,mu))-level,wr,100*wr)
    return low,high


def matched_wc(wr):
    lo,hi=passband(wr,.01*wr,1.)
    width=hi-lo
    def fun(wc):
        a,b=passband(wr,wc,MU)
        return b-a-width
    wc=bisect(fun,1e-6*wr**MU,.2*wr**MU)
    a,b=passband(wr,wc,MU)
    return wc,width,b-a


def filter_coefficients(branch,wr):
    import numpy as np

    from benchmarks.frontier_wang_foqr import DEN, NUM
    if branch=="eso":
        return np.array([0.]),np.array([1.]),None,None,None
    tuned=wr*(1.05 if branch.endswith("detuned") else 1.)
    if branch.startswith("ioqr"):
        wc=.01*tuned
        k=tuned/math.tan(tuned*TS/2) if branch=="ioqr_prewarp" else 2/TS
        n=2*KR*wc*k*np.array([1.,0.,-1.])
        d=k*k*np.array([1.,-2.,1.])+2*wc*k*np.array([1.,0.,-1.])+tuned*tuned*np.array(
            [1.,2.,1.])
        return n/d[0],d/d[0],tuned,wc,None
    wc,width,actual=matched_wc(tuned)
    if branch=="foqr_equal_numeric_wc":
        wc=.01*tuned
        low,high=passband(tuned,wc,MU)
        actual=high-low
    a=2*wc-2*math.cos(MU*math.pi/2)*tuned**MU
    d=np.convolve(NUM,NUM)+a*np.convolve(NUM,DEN)+tuned**(2*MU)*np.convolve(DEN,DEN)
    n=2*KR*wc*math.sin(MU*math.pi/2)*np.convolve(NUM,DEN)
    # Independent factorization using two q roots, not expanded tenth-order polynomial.
    qr=np.roots([1.,a,tuned**(2*MU)])
    factor=np.concatenate([np.roots(NUM-q*DEN) for q in qr])
    direct=np.roots(d)
    diff=max(min(abs(p-q) for q in factor) for p in direct)
    if diff>1e-4:
        raise RuntimeError("FOQR branch polynomial factorization differs")
    return n/d[0],d/d[0],tuned,wc,dict(target_span_rad_s=width,
        candidate_span_rad_s=actual,root_factor_max_difference=float(diff),
        factor_pole_radius=float(max(abs(factor))))


def observer_matrix(b,a):
    import numpy as np
    # DFII transposed state for normalized R/omega_o;
    # z2/omega_o, z3/omega_o^2 in amperes, known derivative in A/s.
    b=b/WO
    n=len(a)-1
    h=TS*WO
    A=np.zeros((3+n,3+n))
    B=np.zeros((3+n,2))
    A[0,0]=1-h*(3+b[0])
    A[0,1]=h
    B[0]=[h*(3+b[0]),TS]
    A[1,:3]=[-3*h,1.,h]
    B[1,0]=3*h
    A[2,:3]=[-h,0.,1.]
    B[2,0]=h
    if n:
        A[0,3]=h
        c=b[1:]-a[1:]*b[0]
        A[3:,0]=-c
        A[3:,3]=-a[1:]
        for j in range(n-1):
            A[3+j,4+j]=1.
        B[3:,0]=c
    return A,B


def continuous_coupled(branch,tuned,wc):
    import numpy as np
    if tuned is None:
        return dict(kind="nominal_ESO",max_real_s_per_s=-WO,stable=True)
    if branch.startswith("ioqr"):
        # Exact literal Eq31 with mu=1, source gains. Compare independent
        # normalized five-state error model with characteristic polynomial.
        p=np.polyadd(np.polymul([1.,3*WO,3*WO**2,WO**3],
                                [1.,2*wc,tuned**2]),[2*KR*wc,0.,0.,0.])
        roots=np.roots(p)
        A=np.array([[-3*WO,WO,0.,WO,0.],[-3*WO,0.,WO,0.,0.],
                    [-WO,0.,0.,0.,0.],[-2*KR*wc/WO,0.,0.,-2*wc,-WO],
                    [0.,0.,0.,tuned**2/WO,0.]])
        ref=np.linalg.eigvals(A)
        diff=float(max(min(abs(z-q) for q in ref) for z in roots))
        if diff>1e-5:
            raise RuntimeError("continuous IOQR polynomial/state roots differ")
        unstable=[z for z in roots if z.real>=0]
        # BEMF numerator (alpha2*s+alpha3)*D_QR, scaled to distinguish
        # the unstable poles from exact cancellation.
        uncancelled=[abs((3*z/WO+1)*(z*z+2*wc*z+tuned*tuned)/WO**2)
                     for z in unstable]
        return dict(kind="literal_continuous_IOQR",max_real_s_per_s=float(max(roots.real)),
                    independent_root_diff_per_s=diff,unstable_count=len(unstable),
                    min_unstable_normalized_numerator=float(min(uncancelled))
                        if uncancelled else None,stable=not unstable)
    # mu=1.2=6/5 and s=WO*v^5, so commensurate order 1/5.
    # Eq31 denominator in v; normalized polynomial avoids dimensional scales.
    base=np.zeros(16)
    base[::5]=[1.,3.,3.,1.]
    den=np.zeros(13)
    den[0]=1.
    den[6]=(2*wc-2*math.cos(MU*math.pi/2)*tuned**MU)/WO**MU
    den[12]=(tuned/WO)**(2*MU)
    p=np.convolve(base,den)
    p[27-16]+=2*KR*wc*math.sin(MU*math.pi/2)/WO**(MU+1)
    roots=np.roots(p)
    residual=float(max(abs(np.polyval(p,roots))))
    if residual>1e-8:
        raise RuntimeError("continuous fractional characteristic root residual")
    angles=np.abs(np.angle(roots))
    unstable=[z for z in roots if abs(cmath.phase(z))<=math.pi/10]
    uncancelled=[abs((3*z**5+1)*np.polyval(den,z)) for z in unstable]
    return dict(kind="conditional_commensurate_mu_6_over_5",
                min_root_arg_deg=float(math.degrees(min(angles))),
                stability_boundary_deg=18.,root_residual=residual,
                unstable_count=len(unstable),
                min_unstable_normalized_numerator=float(min(uncancelled))
                    if uncancelled else None,stable=not unstable)


def stability(branch,wr):
    import numpy as np
    b,a,tuned,wc,match=filter_coefficients(branch,wr)
    A,B=observer_matrix(b,a)
    roots=np.linalg.eigvals(A)
    radius=float(max(abs(roots)))
    iradius=float(max(abs(np.roots(a)))) if len(a)>1 else 0.
    h=WO*TS
    base=np.polyadd(np.polymul([1.,-1+3*h],[1.,-2.,1.]),[3*h*h,-3*h*h+h*h*h])
    independent=np.roots(np.polyadd(np.polymul(base,a),np.polymul(TS*b,[1.,-2.,1.])))
    difference=float(max(min(abs(p-q) for q in independent) for p in roots))
    if difference>2e-4 or abs(radius-max(abs(independent)))>2e-4:
        raise RuntimeError("FOQR coupled state and characteristic poles differ")
    valid=iradius<1. and radius<1.
    result=dict(branch=branch,tuned_wr_rad_s=tuned,wc_numeric=wc,passband_matching=match,
                continuous_coupled=continuous_coupled(branch,tuned,wc),
                isolated_discrete_pole_radius=iradius,coupled_discrete_pole_radius=radius,
                coupled_polynomial_pole_radius=float(max(abs(independent))),
                coupled_root_max_difference=difference,branch_dc_gain=float(sum(b)/sum(a)),
                stable_conditional=valid,
                reject_reason=None if valid else "unit-circle guard: branch or coupled poles")
    # Source continuous Eq32 evaluated at true harmonic; same declared cutoff hypothesis.
    s=1j*wr
    G2=3*WO**2/s+WO**3/s**2
    qr=0. if tuned is None else continuous_R(wr,tuned,wc,MU if branch.startswith("foqr") else 1.)
    result["formal_source_continuous_BEMF_leakage"]=abs(G2/(s+3*WO+G2+qr))
    z=cmath.exp(1j*wr*TS)
    # Even finite unstable frequency evaluations are not valid response claims.
    z2=(np.linalg.solve(z*np.eye(len(A))-A,B))[1,0]*WO
    result["discrete_measured_current_to_z2_formal_gain_per_s"]=float(abs(z2))
    return result,b,a,A,B


def plant_trace(rpm):
    from types import SimpleNamespace

    import numpy as np

    from benchmarks.reproduce_hu_fscd import advance_electrical
    from oeal.models.pmsm import MotorParameters
    from oeal.transforms import inverse_park, park

    w=rpm*2*math.pi*POLES/60
    case=SimpleNamespace(w=w,h=TS)
    motor=MotorParameters(R,L,L,FLUX,POLES,.001)
    x=np.array([0.,2.])  # conditional initial current, not rated-load source value
    data=[]
    maxerr=0.
    decay=math.exp(-R/L*TS)
    phase=cmath.exp(1j*w*TS)
    nominal_dq=np.array([-w*L*2,R*2+w*FLUX])
    gamma_nom=np.array(park(*nominal_dq,PHI))
    for k in range(N):
        t=k*TS
        theta=w*t
        current=np.array(park(*x,PHI))
        disturbance=np.array([.45*math.cos(6*w*t),.22*math.sin(6*w*t)]) if k>=1600 else np.zeros(2)
        # Known command, applied voltage differs by declared synthetic sixth harmonic.
        gamma_applied=gamma_nom-disturbance
        ab=inverse_park(*gamma_applied,theta+PHI)
        known=gamma_nom/L-R/L*current+w*np.array([current[1],-current[0]])
        data.append([*current,*known])
        native=advance_electrical(case,motor,x,t,*ab,4)
        iab=complex(*x)*cmath.exp(1j*theta)
        emf=1j*w*FLUX*cmath.exp(1j*theta)
        exact=(decay*iab+(1-decay)/R*complex(*ab)
               -emf/L*(phase-decay)/(R/L+1j*w))*cmath.exp(-1j*(theta+w*TS))
        err=abs(complex(*native)-exact)
        maxerr=max(maxerr,err)
        x=native
    if maxerr>1e-8:
        raise RuntimeError("FOQR native/independent hold mismatch")
    return np.array(data),maxerr


def observer_run(data,b,a,A,B,rpm):
    import numpy as np
    h=WO*TS
    n=len(a)-1
    b=b/WO
    z=np.zeros((3,2))
    xhist=np.zeros((n,2))
    yhist=np.zeros((n,2))
    state=np.zeros((3+n,2))
    errors=[]
    position=[]
    maxref=0.
    skip=0
    quadrant=0
    for row in data:
        current=row[:2]
        known=row[2:]
        e=current-z[0]
        qr=b[0]*e+b[1:]@xhist-a[1:]@yhist
        nz=np.array([z[0]+TS*known+h*(z[1]+qr+3*e),
                     z[1]+h*(z[2]+3*e),z[2]+h*e])
        if n:
            xhist=np.vstack((e,xhist[:-1]))
            yhist=np.vstack((qr,yhist[:-1]))
        reference=A@state+B@np.vstack((current,known))
        maxref=max(maxref,float(np.max(np.abs(nz-reference[:3]))))
        z=nz
        state=reference
        est=-L*WO*z[1]
        truth=rpm*2*math.pi*POLES/60*FLUX*np.array([math.sin(PHI),math.cos(PHI)])
        errors.append(est-truth)
        if abs(est[1])<1e-6:
            skip+=1
            position.append(None)
        else:
            local=math.atan(est[0]/est[1])
            quadrant+=int(abs(math.atan2(est[0],est[1])-local)>1.)
            position.append(math.degrees(local-PHI))
    if maxref>1e-3:
        raise RuntimeError("FOQR independent sampled observer history mismatch")
    e=np.array(errors)[-TAIL:]
    pos=position[-TAIL:]
    valid=[v for v in pos if v is not None]
    if len(valid)!=TAIL:
        raise RuntimeError("FOQR unobserved tail angle")
    w=rpm*2*math.pi*POLES/60
    ker=np.exp(-1j*6*w*np.arange(TAIL)*TS)
    return dict(observer_ticks=len(data),max_history_vs_state_A=maxref,
        emf_tail_rms_V=np.sqrt(np.mean(e*e,axis=0)).tolist(),
        emf_tail_sixth_harmonic_V=(2*np.abs(ker@e)/TAIL).tolist(),
        angle_tail_RMS_deg=float(np.sqrt(np.mean(np.array(valid)**2))),
        angle_tail_mean_deg=float(np.mean(valid)),angle_tail_peak_deg=float(max(abs(v)
            for v in valid)),angle_local_vs_atan2_quadrant_count=quadrant,
        near_zero_denominator_skips=skip)


def run(pdf):
    refusal=verify_source_core(pdf)
    cases=[]
    traces=[]
    for rpm in (300,600,2000):
        w=rpm*2*math.pi*POLES/60
        stability_cases=[stability(branch,6*w) for branch in BRANCHES]
        # Before replay: all observer stability checks completed, unstable cases retained.
        data,plant_err=plant_trace(rpm)
        traces.append(dict(rpm=rpm,holds=N,native_exact_max_A=plant_err))
        for r,b,a,A,B in stability_cases:
            replay=observer_run(data,b,a,A,B,rpm) if r["stable_conditional"] else None
            cases.append(dict(rpm=rpm,stability=r,observer=replay))
    return dict(doi=DOI,source_sha256=PDF_SHA,source_bytes=PDF_BYTES,
                source_kind="publisher VOR",source_license="CC BY 4.0",
                generic_source_cap_bytes=20*1024**2,generic_source_refusal=refusal,
                code_sha256=sha(Path(__file__).read_bytes()),core_sha256=CORE,
                source_motor=dict(R_ohm=R,L_H=L,flux_Wb=FLUX,pole_pairs=POLES,pwm_hz=FS),
                source_wo_rad_s=WO,source_kr=KR,source_mu=MU,source_ioqr_wc_ratio=.01,
                source_foqr_wc_exact_known=False,native_traces=traces,cases=cases,
                conditional_frame_offset_deg=10.,conditional_initial_iq_A=2.,
                conditional_sixth_disturbance_V=[.45,.22],conditional_disturbance_start_s=.1,
                actual_source_deadtime_us=2.,actual_source_disturbance_amplitude_known=False,
                observer_only=True,full_sensorless_control=False,raw_source_data=False,
                scientific_acceptance=False,hardware_acceptance=False)


@contextmanager
def output_directory(path):
    p=Path(path).absolute()
    if ".." in p.parts or not p.name:
        raise ValueError("fresh normalized output required")
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
    fd=os.open(p.anchor,flags)
    try:
        for part in p.parent.parts[1:]:
            nxt=os.open(part,flags,dir_fd=fd)
            os.close(fd)
            fd=nxt
        yield p,fd
    finally:
        os.close(fd)


def publish(pdf,output):
    with output_directory(output) as (p,fd):
        try:
            os.stat(p.name,dir_fd=fd,follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError("output already exists")
        raw=(json.dumps(run(pdf),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        tmp=".foqr-stage-"+secrets.token_hex(16)
        stage=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            with os.fdopen(stage,"wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            with output_directory(p) as (_,check):
                a,b=os.fstat(fd),os.fstat(check)
                if (a.st_dev,a.st_ino)!=(b.st_dev,b.st_ino):
                    raise ValueError("output parent changed")
                os.link(tmp,p.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(tmp,dir_fd=fd)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True)
    p.add_argument("--output",required=True)
    args=p.parse_args()
    publish(args.pdf,args.output)


if __name__=="__main__":
    main()
