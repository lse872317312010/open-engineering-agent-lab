"""Frikha Table8/10/13 sampled dq subsystem, not a six-phase drive reproduction."""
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

DOI="10.3390/en19215286"
PDF_SHA="04d2556d7154d084057deb616ace7ee94a318fc27bb85b417b5fff997c5eb961"
PDF_BYTES=28935658
CORE={
    "benchmarks/frontier_frikha_table10.py":
        "e10903fe3b027c7bf92d1902484c20a0c0dc86d6d292f2d0140b8e4ab78a6ad1",
    "src/oeal/current_control.py":
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    "src/oeal/multiphysics.py":
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
TS=1e-4
R_NOM,L_NOM,PM_NOM=.003,65e-6,.0234
R_MAP=.004997
KP,KI=.387,260.
W=500*5*2*math.pi/60
BUS=48.
TABLE8=dict(fc_Hz=953.63,pm_deg=66.88,gm_dB=14.40,bw_Hz=1575.60,overshoot_pct=8.32)
TABLE13=(
    ((0.,100.),70.71,70.73,70.63,1.20,1.35,1.40,(.85,100.005)),
    ((-50.,50.),50.,50.034,49.943,1.40,1.60,1.55,(-49.999,50.009)),
    ((-100.,0.),70.71,70.713,70.716,1.10,1.25,1.30,(-99.983,.8379)),
)
CASES=(
    ("literal","map",.5,(-20.,20.),(-50.,50.)),
    ("reciprocal_candidate","map",.5,(-20.,20.),(-50.,50.)),
    ("nominal","nominal",.5,(-20.,20.),(-50.,50.)),
    ("literal","nominal",.5,(-20.,20.),(-50.,50.)),
    ("literal","map",0.,(-20.,20.),(-50.,50.)),
    ("literal","map",1.,(-20.,20.),(-50.,50.)),
    ("literal","opposed",.5,(-20.,20.),(-50.,50.)),
    ("literal","map",.5,(-5.,80.),(0.,100.)),
    ("literal","map",.5,(-80.,5.),(-100.,0.)),
    ("reciprocal_candidate","map",.5,(-5.,80.),(0.,100.)),
    ("reciprocal_candidate","map",.5,(-80.,5.),(-100.,0.)),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_source_core(pdf):
    p=Path(pdf).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("exact unlinked Frikha VOR required")
    raw=p.read_bytes()
    if not raw.startswith(b"%PDF-") or len(raw)!=PDF_BYTES or sha(raw)!=PDF_SHA:
        raise ValueError("Frikha PDF identity differs")
    root=Path(__file__).resolve().parents[1]
    for name,digest in CORE.items():
        q=root/name
        if q.resolve()!=q or sha(q.read_bytes())!=digest:
            raise ValueError("Frikha core identity differs")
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
        raise ValueError("crossing not bracketed")
    for _ in range(65):
        mid=(lo+hi)/2
        fm=fun(mid)
        if fm*fl>0:
            lo,fl=mid,fm
        else:
            hi=mid
    return (lo+hi)/2


def continuous_metrics():
    import numpy as np
    # Analytic magnitude crossover independent of delay (all-pass).
    w=math.sqrt((KP*KP-R_NOM*R_NOM+math.sqrt((R_NOM*R_NOM-KP*KP)**2
                 +4*L_NOM*L_NOM*KI*KI))/(2*L_NOM*L_NOM))
    tau=TS/2
    rows=[]
    for kind in ("no_delay","exact_delay","pade1_hypothesis","pade2_hypothesis"):
        def delay(f,kind=kind):
            z=1j*f*tau
            if kind=="no_delay":
                return 1.
            if kind=="exact_delay":
                return cmath.exp(-z)
            if kind=="pade1_hypothesis":
                return (1-z/2)/(1+z/2)
            return (1-z/2+z*z/12)/(1+z/2+z*z/12)

        def g(f):
            return (KP+KI/(1j*f))/(R_NOM+1j*f*L_NOM)*delay(f)

        pm=180+math.degrees(cmath.phase(g(w)))
        gm=None
        if kind!="no_delay":
            # First -180 degree crossing, before phase-delay wrap.
            f180=bisect(lambda f: math.atan(KI/(KP*f))+math.atan(L_NOM*f/R_NOM)
                         -cmath.phase(delay(f))-math.pi,1000,50000)
            gm=-20*math.log10(abs(g(f180)))
        bw=bisect(lambda f: abs(g(f)/(1+g(f)))-1/math.sqrt(2),100,50000)
        # Step response residues of rational transfer candidates; exact delay not
        # falsely transformed into finite rational state space.
        os_pct=None
        if kind!="exact_delay":
            num,den=([1.],[1.]) if kind=="no_delay" else (
                ([-tau/2,1.],[tau/2,1.]) if kind=="pade1_hypothesis" else
                ([tau*tau/12,-tau/2,1.],[tau*tau/12,tau/2,1.]))
            n=np.polymul([KP,KI],num)
            d=np.polyadd(np.polymul([L_NOM,R_NOM,0.],den),n)
            p=np.roots(d)
            if max(p.real)>=0:
                raise ValueError("unstable continuous rational hypothesis")
            c=np.array([np.polyval(n,r)/(r*np.polyval(np.polyder(d),r)) for r in p])
            t=np.linspace(0,.02,20001)
            y=1+np.real(np.exp(np.outer(t,p))@c)
            os_pct=float(100*(max(y)-1))
        rows.append(dict(branch=kind,fc_Hz=w/(2*math.pi),pm_deg=pm,gm_dB=gm,
                         bw_Hz=bw/(2*math.pi),overshoot_pct=os_pct))
    return rows


def sampled_scalar(delay_fraction):
    import numpy as np

    from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
    from oeal.multiphysics import rk4

    old=TS*delay_fraction
    new=TS-old
    rate=R_NOM/L_NOM
    a=math.exp(-rate*TS)
    bo=math.exp(-rate*new)*(-math.expm1(-rate*old))/R_NOM
    bn=-math.expm1(-rate*new)/R_NOM
    k=KP+KI*TS
    A=np.array([[a-bn*k,bn,bo],[-KI*TS,1.,0.],[-k,1.,0.]])
    B=np.array([bn*k,KI*TS,k])
    poles=np.linalg.eigvals(A)
    radius=float(max(abs(poles)))
    p=CurrentPIParameters(KP,KI,KP,KI,1000.,100.,2000.)
    state=CurrentPIState()
    x=np.zeros(1)
    previous=0.
    ref=np.zeros(3)
    errors=[]
    samples=[]
    for _ in range(300):
        out=current_control_step(p,state,reference_d_a=1.,reference_q_a=0.,
                       measured_d_a=float(x[0]),measured_q_a=0.,period_s=TS)
        for volts,dt in ((previous,old),(out.vd_v,new)):
            if dt:
                for j in range(8):
                    x=rk4(lambda t,i,volts=volts:(volts-R_NOM*i)/L_NOM,j*dt/8,x,dt/8)
        ref=A@ref+B
        errors.append(abs(float(x[0])-float(ref[0])))
        samples.append(float(x[0]))
        state=out.next_state
        previous=out.vd_v
    if max(errors)>1e-8:
        raise RuntimeError("scalar sampled native/exact difference")
    def mag(f):
        z=cmath.exp(2j*math.pi*f*TS)
        return abs(np.linalg.solve(z*np.eye(3)-A,B)[0])
    grid=np.linspace(1,4999,2001)
    idx=[j for j in range(len(grid)-1) if mag(grid[j])>=1/math.sqrt(2)>mag(grid[j+1])]
    bw=bisect(lambda f:mag(f)-1/math.sqrt(2),grid[idx[0]],grid[idx[0]+1]) if idx else None
    return dict(delay_fraction=delay_fraction,holds=300,pole_radius=radius,
                max_native_exact_A=max(errors),sampled_overshoot_pct=100*(max(samples)-1),
                sampled_bw_Hz=bw)


def domain(x):
    import numpy as np
    if (not np.all(np.isfinite(x)) or x[0]>1e-9 or x[1]<-1e-9
            or np.linalg.norm(x)>100.+1e-9):
        raise ValueError("outside identified quadrant/current domain")


def coefficients(model):
    import numpy as np

    from benchmarks.frontier_frikha_table10 import _coefficients
    if model=="nominal":
        return np.array([[PM_NOM,L_NOM,0.,0.,0.,0.],[0.,0.,L_NOM,0.,0.,0.]])
    return _coefficients(model)


def flux(c,x):
    import numpy as np
    d,q=x
    return c@np.array([1.,d,q,d*d,q*q,d*q])


def jac(c,x):
    import numpy as np
    d,q=x
    return np.array([c[:,1]+2*c[:,3]*d+c[:,5]*q,
                     c[:,2]+2*c[:,4]*q+c[:,5]*d]).T


def independent_flux(c,x):
    import numpy as np
    d,q=map(float,x)
    return np.array([math.fsum((float(a[0]),float(a[1])*d,float(a[2])*q,
                 float(a[3])*d*d,float(a[4])*q*q,float(a[5])*d*q)) for a in c])


def invert_flux(c,p,seed):
    import numpy as np
    x=seed.copy()
    for _ in range(12):
        error=independent_flux(c,x)-p
        if np.max(np.abs(error))<1e-15:
            domain(x)
            return x
        h=1e-4
        # Independent central finite difference, no native Jacobian reuse.
        J=np.column_stack([(independent_flux(c,x+h*e)-independent_flux(c,x-h*e))/(2*h)
                           for e in np.eye(2)])
        x-=np.linalg.solve(J,error)
    raise RuntimeError("flux inverse failed")


def advance(c,R,x,u,dt):
    import numpy as np

    from oeal.multiphysics import rk4
    if not dt:
        return x,0.
    def rhs(_,i):
        domain(i)
        J=jac(c,i)
        if min(np.linalg.eigvalsh((J+J.T)/2))<=0:
            raise ValueError("nonpositive differential map")
        p=flux(c,i)
        return np.linalg.solve(J,u-R*i+W*np.array([p[1],-p[0]]))
    native=x.copy()
    try:
        for j in range(4):
            native=rk4(rhs,j*dt/4,native,dt/4)
        domain(native)
    except ValueError as exc:
        raise ValueError("native: "+str(exc)) from exc
    # Flux state integration with separate inverse (smaller steps).
    p=independent_flux(c,x)
    def f(p):
        i=invert_flux(c,p,x)
        return u-R*i+W*np.array([p[1],-p[0]])
    h=dt/8
    try:
        for _ in range(8):
            a=f(p)
            b=f(p+h*a/2)
            c1=f(p+h*b/2)
            d=f(p+h*c1)
            p+=h*(a+2*b+2*c1+d)/6
        ref=invert_flux(c,p,native)
    except ValueError as exc:
        raise ValueError("independent flux: "+str(exc)) from exc
    err=float(np.linalg.norm(ref-native))
    if err>1e-7:
        raise RuntimeError("independent flux-state witness failed")
    return native,err


def map_case(model,feed,delay,start,target):
    import numpy as np

    from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
    c=coefficients(model)
    R=R_NOM if model=="nominal" else R_MAP
    f=coefficients("nominal") if feed=="nominal" else c
    p=CurrentPIParameters(KP,KI,KP,KI,BUS/math.sqrt(3),100.,2000.)
    x=np.array(start)
    # Exact equilibrium initial integral avoids arbitrary initial drive impulse.
    pf=flux(f,x)
    pc=flux(c,x)
    ff=W*np.array([-pf[1],pf[0]])*(-1 if feed=="opposed" else 1)
    previous=R*x+W*np.array([-pc[1],pc[0]])
    state=CurrentPIState(*(previous-ff))
    records=[]
    maxerr=0.
    failure=None
    clips=0
    for k in range(300):
        pf=flux(f,x)
        ff=W*np.array([-pf[1],pf[0]])*(-1 if feed=="opposed" else 1)
        out=current_control_step(p,state,reference_d_a=target[0],reference_q_a=target[1],
            measured_d_a=float(x[0]),measured_q_a=float(x[1]),period_s=TS,
            feedforward_d_v=float(ff[0]),feedforward_q_v=float(ff[1]))
        u=np.array([out.vd_v,out.vq_v])
        try:
            for v,dt in ((previous,TS*delay),(u,TS*(1-delay))):
                x,err=advance(c,R,x,v,dt)
                maxerr=max(maxerr,err)
        except ValueError as exc:
            failure=dict(tick=k,reason=str(exc))
            break
        state=out.next_state
        previous=u
        clips+=int(out.voltage_limited)
        records.append([*x,*u])
    a=np.array(records)
    transient=None
    if len(a):
        delta=a[:,:2]-np.array(target)
        direction=np.sign(np.array(target)-np.array(start))
        transient=dict(max_completed_current_norm_A=float(np.max(np.linalg.norm(a[:,:2],axis=1))),
                       peak_tracking_error_A=np.max(np.abs(delta),axis=0).tolist(),
                       directional_overshoot_A=np.max(delta*direction,axis=0).tolist())
    tail=None
    if len(a)>=100:
        tail=a[-100:]
        tail=dict(mean_dq_A=np.mean(tail[:,:2],axis=0).tolist(),
                  tracking_rms_A=np.sqrt(np.mean((tail[:,:2]-np.array(target))**2,
                                                 axis=0)).tolist(),
                  mean_voltage_V=np.mean(tail[:,2:],axis=0).tolist(),
                  conditional_balanced_phase_rms_A=float(np.sqrt(np.mean(
                      np.sum(tail[:,:2]**2,axis=1)/2))))
    return dict(model=model,feedforward=feed,delay_fraction=delay,start_dq_A=start,
                target_dq_A=target,holds=len(a),clipped_completed_holds=clips,
                max_independent_flux_state_A=maxerr,failure=failure,
                transient=transient,tail=tail,tail_is_completed_full_case=len(a)==300)


def source_static():
    import numpy as np
    rows=[]
    for ref,analytic,dt,measured,athd,dthd,mthd,mdq in TABLE13:
        x=np.array(ref)
        out={}
        for model in ("literal","reciprocal_candidate","nominal"):
            p=flux(coefficients(model),x)
            R=R_NOM if model=="nominal" else R_MAP
            out[model]=(R*x+W*np.array([-p[1],p[0]])).tolist()
        rms=math.hypot(*ref)/math.sqrt(2)
        try:
            domain(np.array(mdq))
            measured_inside=True
        except ValueError:
            measured_inside=False
        rows.append(dict(reference_dq_A=ref,source_analytic_phase_rms_A=analytic,
                         source_dt_phase_rms_A=dt,source_measured_phase_rms_A=measured,
                         source_analytic_thd_pct=athd,source_dt_thd_pct=dthd,
                         source_measured_thd_pct=mthd,source_measured_mean_dq_A=mdq,
                         source_measured_mean_inside_map_domain=measured_inside,
                         conditional_balanced_phase_rms_A=rms,
                         conditional_rms_minus_measured_A=rms-measured,
                         map_steady_voltage_V=out))
    return rows


def run(pdf):
    refusal=verify_source_core(pdf)
    rows=[map_case(*spec) for spec in CASES]
    return dict(doi=DOI,source_sha256=PDF_SHA,source_bytes=PDF_BYTES,
                source_kind="publisher VOR",source_license="CC BY 4.0",
                generic_source_refusal=refusal,generic_source_cap_bytes=20*1024**2,
                code_sha256=sha(Path(__file__).read_bytes()),core_sha256=CORE,
                source_table8=TABLE8,continuous=continuous_metrics(),
                sampled_scalar=[sampled_scalar(q) for q in (0.,.5,1.)],
                source_table13_static=source_static(),nonlinear_dq_cases=rows,
                dq_holds=sum(q["holds"] for q in rows),source_control_hz=10000,
                source_pwm_hz=20000,source_bus_V=48.,mechanical_rpm=500.,
                reference_R_map_temperature_C=32.3,conditional_voltage_limit_V=BUS/math.sqrt(3),
                dq_subsystem_only=True,full_six_phase_normalization_resolved=False,
                raw_source_data=False,source_thd_reproduced=False,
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
        tmp=".frikha-stage-"+secrets.token_hex(16)
        stage=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            with os.fdopen(stage,"wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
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
    a=p.parse_args()
    publish(a.pdf,a.output)


if __name__=="__main__":
    main()
