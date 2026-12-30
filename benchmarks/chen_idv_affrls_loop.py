"""Conditional Chen Eq7 IDV native loop and source-index AFFRLS diagnostics."""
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

DOI="10.3390/act15090495"
PDF_SHA="db0205c622f38e200e6bc45a1e5f9240a4309661074d3b4bbef22f117bd0f3c9"
PDF_BYTES=9401737
CORE={
    "benchmarks/frontier_chen_idv.py":
        "1d6e2c93b7a1bb0ad21776d08d136db0a8918f54784db33a26e5dc055cbc4e1e",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py":
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/multiphysics.py":
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
R,L,PSI,P,VDC,TS=.17,.00027,.00735,5,24.,66.67e-6
W=1500*math.tau*P/60
REF=1j*.5/(1.5*P*PSI)
N=1500
TAIL=500
LAM_MAX,LAM_MIN,E0,BETA,NEXP=.995,.95,.5,1.,2.
# model R/L multipliers, controller flux multiplier, choice, ID interpretation,
# recorded previous voltage convention, dwell order.
CASES=(
    ("mpvc_nominal",1.,1.,"mpvc","none","start",False),
    ("mpvc_double_rl",2.,1.,"mpvc","none","start",False),
    ("idv_nominal",1.,1.,"idv","none","start",False),
    ("idv_double_flux",1.,2.,"idv","none","start",False),
    ("idv_double_rl",2.,1.,"idv","none","start",False),
    ("affrls_aligned",2.,1.,"idv","aligned","start",False),
    ("affrls_eq21_literal",2.,1.,"idv","eq21","start",False),
    ("affrls_stale_y",2.,1.,"idv","stale_y","start",False),
    ("affrls_dq_mean",2.,1.,"idv","aligned","mean",False),
    ("idv_exact_projection",1.,1.,"projection","none","start",False),
    ("idv_reverse_dwell",1.,1.,"idv","none","start",True),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_core(pdf):
    p=Path(pdf).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("exact unlinked Chen PDF required")
    raw=p.read_bytes()
    if len(raw)!=PDF_BYTES or sha(raw)!=PDF_SHA:
        raise ValueError("Chen PDF identity differs")
    root=Path(__file__).resolve().parents[1]
    for name,digest in CORE.items():
        q=root/name
        if q.resolve()!=q or sha(q.read_bytes())!=digest:
            raise ValueError("Chen native core identity differs")
    from benchmarks.frontier_chen_idv import source
    return source(p)


def voltage_euler(x,y,r=R,inductance=L,flux=PSI):
    return complex(r*x+inductance*(y-x)/TS+1j*W*(inductance*x+flux))


def regression(old,new,branch):
    import numpy as np
    if branch not in ("aligned","eq21","stale_y"):
        raise ValueError("future Eq24 row unavailable online or unknown regressor")
    # old=Δi(k−1); new=Δi(k). Eq6 voltage y=u(k)−u(k−1)
    # is the difference between two completed physical cycles.
    delta=new if branch=="eq21" else old
    q=(new-old)/TS+1j*W*delta
    return np.array([[R*delta.real,L*q.real],[R*delta.imag,L*q.imag]])


def update(theta,p,X,y):
    import numpy as np
    e=y-X@theta
    gamma=float(np.linalg.norm(e))/E0
    threshold=.5**(1/NEXP)
    lam=LAM_MAX if gamma<=threshold else LAM_MAX-(
        LAM_MAX-LAM_MIN)*math.tanh(BETA*(gamma-threshold)**2)
    px=p@X.T
    gain=np.linalg.solve(lam*np.eye(2)+X@px,px.T).T
    raw=theta+gain@e
    nextp=(p-gain@X@p)/lam
    nextp=(nextp+nextp.T)/2
    # independent information form, same current prior before projection
    inv=np.linalg.inv(p)
    ref=np.linalg.solve(lam*inv+X.T@X,lam*inv@theta+X.T@y)
    diff=float(np.max(np.abs(ref-raw)))
    if diff>1e-8 or not np.all(np.isfinite(nextp)):
        raise RuntimeError("Chen RLS independent update differs")
    projected=np.clip(raw,.2,4.)
    return projected,nextp,lam,int(np.any(raw!=projected)),diff


def choose(m,ref,method):
    ref=complex(ref)
    from benchmarks.frontier_chen_idv import projection, sector, select, vectors
    vs=vectors()
    if method=="mpvc":
        k=min((0,1,3,5,7,9,11,13),key=lambda j:(abs(ref-vs[j])**2,j))
        return [(k,1.)],vs[k],0.
    a,b,d,mean,_,g1,g2=select(m,ref)
    independent=sorted((abs(ref-vs[j])**2,j) for j in sector(ref))
    (g1i,ai),(g2i,bi)=independent[:2]
    # Compare ties by cost (two zero labels have same voltage).
    diff=max(abs(g1-g1i),abs(g2-g2i),abs(d-g2i/(g1i+g2i)))
    if diff>1e-9 or abs(vs[a]-vs[ai])>1e-9 or abs(vs[b]-vs[bi])>1e-9:
        raise RuntimeError("Chen independent dual selection differs")
    if method=="projection":
        d,mean=projection(ref,vs[a],vs[b])
    from benchmarks.frontier_chen_idv import expansion
    return expansion(a,d)+expansion(b,1-d),mean,diff


def integrate(x,theta,seq):
    import numpy as np

    from benchmarks.frontier_chen_idv import vectors
    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
    from oeal.multiphysics import rk4
    motor=MotorParameters(R,L,L,PSI,P,.000029)
    vs=vectors()
    t=0.
    mean=0j
    effective=0j
    maxerr=0.
    substeps=0
    for j,f in seq:
        if f<=0:
            raise ValueError("invalid dwell")
        dt=TS*f
        v=vs[j]
        a=theta+W*t
        decay=math.exp(-R/L*dt)
        exact=(x*cmath.exp(1j*a)*decay+(1-decay)/R*v
               -1j*W*PSI*cmath.exp(1j*a)/L*(cmath.exp(1j*W*dt)-decay)/(R/L+1j*W)
               )*cmath.exp(-1j*(a+W*dt))
        def rhs(at,z,v=v,a=a):
            u=v*cmath.exp(-1j*(a+W*at))
            q=state_derivative(PMSMState(*z,W/P,0.),PMSMInput(u.real,u.imag),motor)
            return np.array([q.id_a,q.iq_a])
        z=np.array([x.real,x.imag])
        for i in range(4):
            z=rk4(rhs,i*dt/4,z,dt/4)
        substeps+=4
        x=complex(*z)
        maxerr=max(maxerr,abs(x-exact))
        mean+=f*v
        effective+=f*v*cmath.exp(-1j*(a+W*dt/2))*math.sin(W*dt/2)/(W*dt/2)
        t+=dt
    if abs(t-TS)>1e-12 or maxerr>1e-7:
        raise RuntimeError("Chen native/independent segment mismatch")
    return x,mean*cmath.exp(-1j*theta),effective,maxerr,substeps


def offline_id(currents,voltages):
    import numpy as np
    rows=[]
    oracle=[voltage_euler(a,b) for a,b in zip(currents[:-1],currents[1:],strict=True)]
    start,mean=voltages
    for voltage_label,values in (("oracle_euler_equivalent",oracle),
                                 ("held_mean_start",start),("integrated_dq_mean",mean)):
        for branch in ("aligned","eq21","stale_y"):
            X=[]
            y=[]
            for k in range(3,len(currents)):
                old=currents[k-1]-currents[k-2]
                new=currents[k]-currents[k-1]
                X.append(regression(old,new,branch))
                u=values[k-2]-values[k-3] if branch=="stale_y" else values[k-1]-values[k-2]
                y.append([u.real,u.imag])
            a=np.vstack(X)
            b=np.array(y).ravel()
            theta,_,rank,sv=np.linalg.lstsq(a,b,rcond=None)
            rows.append(dict(voltage_port=voltage_label,regressor=branch,rows=len(X),
                rank=int(rank),unique_identification=bool(rank==2),
                condition_number=float(sv[0]/sv[-1]) if sv[-1]>1e-14 else None,
                estimate_R_ohm=float(theta[0]*R),estimate_L_H=float(theta[1]*L),
                true_parameter_RMS_V=float(np.sqrt(np.mean((a@np.ones(2)-b)**2))),
                fitted_RMS_V=float(np.sqrt(np.mean((a@theta-b)**2)))))
    return rows


def run_case(m,spec):
    import numpy as np

    from benchmarks.frontier_chen_idv import ev
    name,rl,flux_scale,method,idbranch,epoch,reverse=spec
    theta=np.array([rl,rl])
    cov=10*np.eye(2)
    x=REF
    currents=[x]
    starts=[]
    means=[]
    clips=updates=substeps=0
    lams=[]
    max_exact=max_select=max_compiler=max_id=0.
    failure=None
    for k in range(N):
        if k>=2 and idbranch!="none" and (idbranch!="stale_y" or k>=3):
            old=currents[k-1]-currents[k-2]
            new=currents[k]-currents[k-1]
            X=regression(old,new,idbranch)
            vals=means if epoch=="mean" else starts
            u=vals[k-2]-vals[k-3] if idbranch=="stale_y" else vals[k-1]-vals[k-2]
            theta,cov,lam,clip,err=update(theta,cov,X,np.array([u.real,u.imag]))
            lams.append(lam)
            clips+=clip
            updates+=1
            max_id=max(max_id,err)
        rr,ll=theta*np.array([R,L])
        if method=="mpvc":
            u=voltage_euler(x,REF,rr,ll,PSI*flux_scale)
        else:
            # Source initialization is unknown. Use model nominal equilibrium
            # as synthetic prior; flux mismatch not an incremental input.
            base=voltage_euler(REF,REF,rr,ll,PSI) if k==0 else (
                 means[-1] if epoch=="mean" else starts[-1])
            old=0j if k==0 else x-currents[k-1]
            new=REF-x
            u=base+rr*old+ll*(new-old)/TS+1j*ll*W*old
            generated=ev(m,ud0=float(base.real),uq0=float(base.imag),r=float(rr),l=float(ll),
                did=float(old.real),diq=float(old.imag),ndid=float(new.real),ndiq=float(new.imag),w=W)
            max_compiler=max(max_compiler,abs(u-complex(generated["ud"],generated["uq"])))
        theta_e=W*k*TS
        seq,expected,sel=choose(m,u*cmath.exp(1j*theta_e),method)
        if reverse:
            seq=seq[::-1]
        y,start,average,err,steps=integrate(x,theta_e,seq)
        if abs(start*cmath.exp(1j*theta_e)-expected)>1e-10:
            raise RuntimeError("Chen physical dwell mean identity differs")
        starts.append(start)
        means.append(average)
        currents.append(y)
        substeps+=steps
        max_exact=max(max_exact,err)
        max_select=max(max_select,sel)
        x=y
        if abs(x)>50.:
            failure=dict(tick=k,reason="conditional current guard >50A")
            break
    a=np.array(currents[1:])
    tail=a[-TAIL:] if len(a)>=TAIL else None
    if max_compiler>1e-10:
        raise RuntimeError("Chen Eq7 compiler discrepancy")
    return dict(branch=name,model_RL_multiplier=rl,model_flux_multiplier=flux_scale,
        controller=method,id_regressor=idbranch,voltage_epoch=epoch,reverse_dwells=reverse,
        holds=len(a),native_rk4_substeps=substeps,failure=failure,id_updates=updates,
        projected_updates=clips,lambda_range=[min(lams),max(lams)] if lams else None,
        final_estimate_R_ohm=float(theta[0]*R),final_estimate_L_H=float(theta[1]*L),
        max_native_exact_A=max_exact,max_selector_reference=max_select,
        max_eq7_compiler_V=max_compiler,max_independent_id_dimensionless=max_id,
        tail_dq_tracking_RMS_A=[float(np.sqrt(np.mean(tail.real**2))),
                            float(np.sqrt(np.mean((tail.imag-REF.imag)**2)))] if tail is not None
                            else None,
        tail_sampled_torque_peak_to_peak_Nm=float(1.5*P*PSI*(max(tail.imag)-min(tail.imag)))
                                    if tail is not None else None,
        tail_completed_full_case=len(a)==N,
        offline_id=offline_id(currents,(starts,means)) if len(a)>=4 else [])


def run(pdf):
    source=source_core(pdf)
    from benchmarks.frontier_chen_idv import model
    m=model()
    rows=[run_case(m,spec) for spec in CASES]
    return dict(doi=DOI,source_sha256=PDF_SHA,source_bytes=PDF_BYTES,source_kind="publisher VOR",
                source_license="CC BY 4.0",source_tables=source,core_sha256=CORE,
                code_sha256=sha(Path(__file__).read_bytes()),
                source_parameters=dict(R_ohm=R,L_H=L,flux_Wb=PSI,pole_pairs=P,bus_V=VDC,
                    rpm=1500,load_Nm=.5,period_s=TS),
                conditional_ref_dq_A=[0.,REF.imag],
                conditional_affrls=dict(lambda_max=LAM_MAX,lambda_min=LAM_MIN,e0_V=E0,
                    beta=BETA,n=NEXP,xi_equals_gamma=True,P0_scaled=10.,
                    projection_normalized_range=[.2,4.]),
                source_affrls_numeric_parameters_known=False,source_actual_ADC_PWM_epochs_known=False,
                source_eq24_future_row_used_online=False,source_hardware_raw_available=False,
                source_eq24_stale_pair_is_late_evaluation_only=True,
                cases=rows,total_holds=sum(q["holds"] for q in rows),
                total_rk4_substeps=sum(q["native_rk4_substeps"] for q in rows),
                total_id_updates=sum(q["id_updates"] for q in rows),
                native_current_loop_conditional=True,original_hardware_thd_reproduced=False,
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
        tmp=".chen-affrls-stage-"+secrets.token_hex(16)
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
