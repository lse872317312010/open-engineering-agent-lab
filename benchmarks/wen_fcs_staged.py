"""Conditional staged online FCS-MPCC/RLS replay; exact Wen source, not hardware."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import secrets
from contextlib import contextmanager
from pathlib import Path

DOI="10.3390/en19163745"
SOURCE_SHA="ffdfcf894e5a355fd71d86eca161d1befbde0bc07f9c2125600f302f19bdd876"
SOURCE_BYTES=16547217
SOURCE_URL="https://doi.org/10.3390/en19163745"
CORE={
    "benchmarks/frontier_wen_rls.py":
        "c86b6ca675e336d2c1b120f535d44351b3f6585232c5f72a81fe25da67c6e862",
    "benchmarks/reproduce_hu_fscd.py":
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py":
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/multiphysics.py":
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
LD,LQ,FLUX,POLES,TS=.0216,.0397,.92,5,1e-4
W=200*2*math.pi*POLES/60
REF=(-5.,10.)
MODELS={"fig6":(.0108,.05955),"fig7":(.0324,.01985)}
LAMBDA=.995
STAGES=((8000,10000),(11000,12000),(13000,14000))
GATES=((0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,1,1),(0,0,1),(1,0,1),(1,1,1))
# R and dc bus are unknown. These declared conditions are not fitted.
CASES=tuple((model,branch,.3,300.) for model in MODELS for branch in
            ("fixed","direct_increment","rebased_increment","literal_pi_diagonal"))+(
            ("fig6","stale_id_epoch",.3,300.),
            ("fig6","opposed_update_sign",.3,300.),
            ("fig6","direct_increment",.3,150.),
            ("fig6","direct_increment",.6,300.),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_and_core(pdf):
    path=Path(pdf).absolute()
    if path.resolve()!=path or not path.is_file() or path.stat().st_size!=SOURCE_BYTES:
        raise ValueError("exact unlinked Wen VOR required")
    raw=path.read_bytes()
    if not raw.startswith(b"%PDF-") or len(raw)!=SOURCE_BYTES or sha(raw)!=SOURCE_SHA:
        raise ValueError("Wen VOR hash mismatch")
    root=Path(__file__).resolve().parents[1]
    for name,digest in CORE.items():
        path=root/name
        if path.resolve()!=path or not path.is_file() or sha(path.read_bytes())!=digest:
            raise ValueError("Wen core identity differs")


def active_model(initial,theta,sign):
    import numpy as np
    ml=initial-sign*theta
    if not np.all(np.isfinite(ml)) or np.any(ml<=1e-9):
        raise ValueError("nonpositive/nonfinite active inductance")
    return ml


def euler(x,u,ml,resistance):
    import numpy as np
    d,q=x
    vd,vq=u
    ld,lq=ml
    return np.array([d+TS*(vd-resistance*d+W*lq*q)/ld,
                     q+TS*(vq-resistance*q-W*(ld*d+FLUX))/lq])


def candidate(x,held,angle,vectors,ml,resistance):
    import numpy as np

    from oeal.transforms import park
    first=euler(x,park(*vectors[held],angle),ml,resistance)
    second=np.array([euler(first,park(*v,angle+W*TS),ml,resistance) for v in vectors])
    costs=np.sum((second-np.array(REF))**2,axis=1)
    # Independent scalar two-epoch recurrence and complex rotation.
    ld,lq=map(float,ml)
    d,q=map(float,x)
    h=complex(*vectors[held])*complex(math.cos(angle),-math.sin(angle))
    dd=(1-TS*resistance/ld)*d+TS*W*lq/ld*q+TS*h.real/ld
    qq=-TS*W*ld/lq*d+(1-TS*resistance/lq)*q+TS*(h.imag-W*FLUX)/lq
    alt=[]
    for v in vectors:
        a=angle+W*TS
        z=complex(*v)*complex(math.cos(a),-math.sin(a))
        d2=(1-TS*resistance/ld)*dd+TS*W*lq/ld*qq+TS*z.real/ld
        q2=-TS*W*ld/lq*dd+(1-TS*resistance/lq)*qq+TS*(z.imag-W*FLUX)/lq
        alt.append(math.fsum(((REF[0]-d2)**2,(REF[1]-q2)**2)))
    k=int(np.argmin(costs))
    err=max(abs(float(a)-b) for a,b in zip(costs,alt,strict=True))
    regret=alt[k]-min(alt)
    if err>1e-8 or regret>1e-8:
        raise RuntimeError("independent FCS cost witness failed")
    return first,k,err,regret


def update(theta,p,X,target):
    import numpy as np
    px=p@X.T
    gain=np.linalg.solve(LAMBDA*np.eye(2)+X@px,px.T).T
    raw=theta+gain@(target-X@theta)
    nextp=(p-gain@X@p)/LAMBDA
    nextp=(nextp+nextp.T)/2
    # Independent information-form update from same prior before projection.
    inv=np.linalg.inv(p)
    precision=LAMBDA*inv+X.T@X
    reference=np.linalg.solve(precision,LAMBDA*inv@theta+X.T@target)
    theta_error=float(np.max(np.abs(reference-raw)))
    if theta_error>1e-8 or not np.all(np.isfinite(nextp)):
        raise RuntimeError("independent RLS witness failed")
    bound=.5*np.array([LD,LQ])
    projected=np.clip(raw,-bound,bound)
    return projected,nextp,int(np.any(raw!=projected)),theta_error


def summarize(values):
    import numpy as np
    a=np.array(values)
    if not len(a):
        return None
    return dict(samples=len(a),prediction_rms_A=np.sqrt(np.mean(a[:,:2]**2,axis=0)).tolist(),
            prediction_peak_A=np.max(np.abs(a[:,:2]),axis=0).tolist(),
            tracking_rms_A=np.sqrt(np.mean(a[:,2:4]**2,axis=0)).tolist(),
            estimate_mean_mH=(1000*np.mean(a[:,4:6],axis=0)).tolist(),
            estimate_end_mH=(1000*a[-1,4:6]).tolist(),
            active_model_end_mH=(1000*a[-1,6:8]).tolist())


def replay_case(model,branch,resistance,bus):
    from types import SimpleNamespace

    import numpy as np

    from benchmarks.frontier_wen_rls import _exp
    from benchmarks.reproduce_hu_fscd import advance_electrical
    from oeal.models.pmsm import MotorParameters
    from oeal.transforms import clarke, park

    initial=np.array(MODELS[model])
    x=np.array(REF)  # initial state not specified, pre-stage observed after .8s
    p=1e4*np.eye(2)
    theta=np.zeros(2)
    integral=np.zeros(2)
    motor=MotorParameters(resistance,LD,LQ,FLUX,POLES,.01)
    actual=SimpleNamespace(w=W,h=TS)
    vectors=np.array([clarke(*(bus*np.array(g)))[:2] for g in GATES])
    independent=np.array([(0.,0.)]+[(2*bus/3*math.cos(k*math.pi/3),
                  2*bus/3*math.sin(k*math.pi/3)) for k in range(6)]+[(0.,0.)])
    if np.max(np.abs(vectors-independent))>1e-10:
        raise RuntimeError("FCS vector basis differs")
    a=np.array([[-resistance/LD,W*LQ/LD,1/LD,0.,0.],
                [-W*LD/LQ,-resistance/LQ,0.,1/LQ,-W*FLUX/LQ],
                [0.,0.,0.,W,0.],[0.,0.,-W,0.,0.],[0.,0.,0.,0.,0.]])
    exact=_exp(a*TS)
    rows=[[] for _ in STAGES]
    held=0
    max_native=max_cost=max_regret=max_rls=0.
    clips=updates=holds=0
    failure=None
    sign=-1 if branch=="opposed_update_sign" else 1
    gram=np.zeros((2,2))
    for k in range(14000):
        try:
            ml=active_model(initial,theta,sign)
            angle=W*(k*TS)
            first,issued,cost_error,regret=candidate(x,held,angle,vectors,ml,resistance)
            u=np.array(park(*vectors[held],angle))
            ideal=(exact@np.r_[x,u,1.])[:2]
            y=advance_electrical(actual,motor,x,k*TS,*vectors[held],2)
            native=float(np.linalg.norm(y-ideal))
            if not np.all(np.isfinite(y)) or native>1e-8:
                raise RuntimeError("native/exact witness failed")
            max_native=max(max_native,native)
            max_cost=max(max_cost,cost_error)
            max_regret=max(max_regret,regret)
            holds+=1
            ep=y-first
            actual_ep=ep.copy()
            if branch=="stale_id_epoch":
                ep=y-euler(x,park(*vectors[held],angle-W*TS),ml,resistance)
            if k>=10000 and branch!="fixed":
                target=ep.copy()
                if k>=12000:
                    target+=integral
                    integral+=.1*ep
                diagonal=target if branch=="literal_pi_diagonal" else y-x
                ld,lq=ml
                X=np.array([[diagonal[0]/ld,-W*TS*x[1]/ld],
                            [W*TS*x[0]/lq,diagonal[1]/lq]])
                if branch=="rebased_increment":
                    target+=X@theta
                gram+=X.T@X
                theta,p,clip,err=update(theta,p,X,target)
                clips+=clip
                updates+=1
                max_rls=max(max_rls,err)
            for i,(lo,hi) in enumerate(STAGES):
                if lo<=k<hi:
                    rows[i].append([*actual_ep,*(y-np.array(REF)),*theta,*ml])
            x=y
            held=issued
            if np.max(np.abs(x))>100.:
                raise ValueError("conditional current guard >100 A")
        except ValueError as exc:
            failure=dict(tick=k,reason=str(exc))
            break
    sv=np.linalg.eigvalsh(gram)
    return dict(model=model,branch=branch,conditional_resistance_ohm=resistance,
                conditional_bus_V=bus,holds=holds,rls_updates=updates,clipped_updates=clips,
                max_native_exact_A=max_native,max_cost_error_A2=max_cost,
                max_independent_regret_A2=max_regret,max_rls_reference_H=max_rls,
                regressor_gram_eigenvalues=sv.tolist(),failure=failure,
                stage_metrics=[summarize(r) for r in rows])


def source_conflicts():
    return dict(fig6=dict(model_minus_plant_mH=[1000*(a-b) for a,b in
                           zip(MODELS["fig6"],(LD,LQ),strict=True)],
                          source_middle_body_d_mH_approx=5.,
                          source_middle_display_d_mH_approx=-5.,
                          source_middle_q_mH_approx=10.,
                          source_final_dq_mH_approx=[-10.,20.]),
                fig7=dict(model_minus_plant_mH=[1000*(a-b) for a,b in
                           zip(MODELS["fig7"],(LD,LQ),strict=True)],
                          source_final_literal_dq_mH_approx=[-20.,10.],
                          source_final_if_display_labels_swapped_mH_approx=[10.,-20.]),
                source_characteristic=dict(kp=1.,ki_per_s=1000.,Ts_s=TS,
                    polynomial_roots=[0.,.9],stated_pole=.9048,
                    exact_first_order_zoh_pole=math.exp(-.1),
                    conditional_nyquist_gain_forward_euler=.1/1.9,
                    stated_noise_gain_upper=.001,
                    unknown_noise_port=True))


def run(pdf):
    source_and_core(pdf)
    cases=[replay_case(*spec) for spec in CASES]
    return dict(doi=DOI,source_url=SOURCE_URL,source_sha256=SOURCE_SHA,
                source_bytes=SOURCE_BYTES,source_kind="publisher VOR",source_license="CC BY 4.0",
                code_sha256=sha(Path(__file__).read_bytes()),core_sha256=CORE,
                cycle_s=TS,mechanical_rpm=200.,reference_dq_A=REF,
                source_switches_s=[1.,1.2],display_horizon_s=[.8,1.4],stage_tick_windows=STAGES,
                model_initial_H=MODELS,source_plant_H=[LD,LQ],source_P0=1e4,
                source_lambda=LAMBDA,source_PI_kp=1.,source_PI_ki_per_s=1000.,
                source_conflicts=source_conflicts(),cases=cases,
                total_holds=sum(q["holds"] for q in cases),
                total_RLS_updates=sum(q["rls_updates"] for q in cases),
                native_closed_loop_conditional=True,original_reproduction=False,
                author_R_Vbus_deadtime_known=False,actual_raw_data=False,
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
        tmp=".wen-fcs-stage-"+secrets.token_hex(16)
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
