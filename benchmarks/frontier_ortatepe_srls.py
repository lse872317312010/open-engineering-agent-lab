"""Ortatepe/Özlü sequential RLS: exact source and conditional native regression."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

DOI="10.54287/gujsa.1891854"
PDF_SHA="e338e383ab02d7a530d97a627b9429b270d0fd7cafcec9a7248fe6627aa42ab6"
PDF_BYTES=1423002
R,L,PSI,P,VDC,TS=.154,.000270,.021,15,48.,.00005
LAMBDA,ALPHA=.995,.9
INITIAL=(.2,.0005,.0005,.01)
TEXT=(
    "Eq1 d/q voltage equations with electrical speed. Eq7 d-axis uses previous "
    "q inductance, d-current and d derivative. Eq8 uses same-tick updated R and "
    "Ld, but printed first q-regressor entry is d-current derivative. "
    "Retain both literal and voltage-equation q-derivative candidates. "
    "Eq9-12 scalar innovation and covariance RLS; Eq13-14 lowpass before "
    "current finite difference. Table5 initial estimates, lambda=.995, alpha=.9."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(path):
    p=Path(path).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("exact unlinked SRLS PDF required")
    raw=p.read_bytes()
    if sha(raw)!=PDF_SHA:
        raise ValueError("wrong SRLS PDF identity")
    pages=subprocess.run(["pdftotext","-layout","-","-"],input=raw,
                         capture_output=True,check=True,timeout=20).stdout.decode().split("\f")
    if len(pages)!=16 or "Table 2. Specifications and reference parameters" not in pages[7]:
        raise ValueError("SRLS source pages differ")
    for token in ("0.154","270","0.021","48","15"):
        if token not in pages[7]:
            raise ValueError("SRLS source motor parameters differ")
    if not all(x in pages[12] for x in ("0.995","0.9","0.0005","0.001","20 kHz")):
        raise ValueError("SRLS source Table5 differs")
    table=pages[11]
    timing=[]
    for label in ("Standard RLS","Proposed SRLS"):
        m=re.search(r"^\s*"+label+r"\s+.*?\s+(\d+\.\d+)\s+~\s*(\d+\.\d+)%\s*$",
                    table,re.M)
        if not m:
            raise ValueError("SRLS source Table3 row differs")
        timing.append([float(x) for x in m.groups()])
    if timing!=[[25.2,50.4],[14.4,28.8]]:
        raise ValueError("SRLS source Table3 timing differs")
    if not all(x in pages[0]+pages[12] for x in ("26.5µs","53%")):
        raise ValueError("SRLS abstract/conclusion timing differs")
    estimates=[]
    for pattern,scale in ((r"Resistance .*?","ohm"),
                          (r"Inductance .*?","microhenry"),
                          (r"Inductance .*?","microhenry"),
                          (r"Flux Linkage .*?","weber")):
        # Locate rows in order, not substitute another table.
        if not estimates:
            remaining=table.split("Table 4. Comparison",1)[1]
        unit={"ohm":"Ω","microhenry":"µH","weber":"Wb"}[scale]
        m=re.search(r"^\s*"+pattern+r"\s+(\d+(?:\.\d+)?)\s*"+unit+
                    r"\s+(\d+(?:\.\d+)?)\s*"+unit+
                    r"\s+(\d+(?:\.\d+)?)\s*"+unit+r"\s+(\d+\.\d+)\s*%\s*$",
                    remaining,re.M)
        if not m:
            raise ValueError("SRLS source Table4 row differs")
        estimates.append([float(x) for x in m.groups()])
        remaining=remaining[m.end():]
    if estimates!=[[.154,.158,.004,2.59],[270.,258.,12.,4.44],
                   [270.,260.,10.,3.70],[.021,.0215,.0005,2.38]]:
        raise ValueError("SRLS source Table4 numeric values differ")
    return dict(table3_timing_us_percent=timing,abstract_timing_us_percent=[26.5,53.],
                table3_reduction_percent=100*(1-14.4/25.2),
                table4_reference_estimate_abs_relative=estimates,
                recomputed_relative_percent=[100*x[2]/x[0] for x in estimates],
                table5_lambda=LAMBDA,table5_alpha=ALPHA,body_example_alpha=.95,
                effective_memory_samples=1/(1-LAMBDA),
                effective_memory_ms=1000*TS/(1-LAMBDA),
                table5_initial=list(INITIAL),table5_initial_covariance_diagonal=.001)


def model():
    h=sha(TEXT.encode())
    s=verify_source(dict(schema="oeal.paper-source/1",citation=DOI,
        source_kind="transcription",source_sha256=h,extractor="utf8",
        pages=[dict(page=1,text=TEXT,sha256=h)]))
    a=dict(page=1,start=0,end=len(TEXT),sha256=h)
    expr={"yd":"vd+w*lq*iq","yq":"vq-r*iq-w*ld*idc",
          "pred_d":"r*idc+ld*did","pred_q":"lq*diq+w*psi",
          "pred_q_literal":"lq*did+w*psi",
          "filtered":"alpha*old+(1-alpha)*sample"}
    return compile_model(dict(schema="oeal.algorithm-spec/1",id="ortatepe-srls",
        source_sha256=h,period_s=TS,assumptions=[
            "Numeric SI ports; RLS state update and covariance external.",
            "yd uses previous Lq, yq uses same-tick R/Ld.",
            "Literal and voltage-equation q regressor retained."],
        inputs={k:"1" for k in ("vd","vq","w","lq","iq","r","ld","idc",
                                "did","diq","psi","alpha","old","sample")},
        parameters={},states={},updates={},equations=[dict(name=k,expr=v,unit="1",anchor=a)
            for k,v in expr.items()],outputs={k:k for k in expr}),s)


def ev(m, **kw):
    d=dict.fromkeys(("vd","vq","w","lq","iq","r","ld","idc","did","diq",
                     "psi","alpha","old","sample"),0.)
    return m.step({k:float(v) for k,v in (d|kw).items()})["outputs"]


def rank(rows,scale):
    import numpy as np
    a=np.asarray(rows,dtype=float)
    if a.ndim!=2 or len(a)==0:
        raise ValueError("empty regression")
    # Rank on column-scaled physically meaningful sensitivity, not raw units.
    scale=np.asarray(scale,dtype=float)
    if len(scale)!=a.shape[1]:
        raise ValueError("regression scale dimension differs")
    s=np.linalg.svd(a*scale,compute_uv=False)
    threshold=max(float(s[0]),1.)*1e-10
    return dict(rank=int(sum(s>threshold)),singular_values=[float(x) for x in s])


def update(np,theta,cov,x,y):
    u=cov@x
    den=LAMBDA+float(x@u)
    if not math.isfinite(den) or den<=0:
        raise ValueError("nonpositive SRLS denominator")
    k=u/den
    t=theta+k*(y-float(x@theta))
    c=(cov-np.outer(k,u))/LAMBDA
    c=(c+c.T)/2
    if not np.all(np.isfinite(t)) or not np.all(np.isfinite(c)):
        raise ValueError("nonfinite SRLS output")
    return t,c


def batch(np,x,y,initial):
    a=np.asarray(x,float)
    b=np.asarray(y,float)
    weights=LAMBDA**np.arange(len(a)-1,-1,-1)
    prior=LAMBDA**len(a)/.001
    # Independent weighted normal equations of the scalar sequence, with
    # the actual sequential pseudo targets retained as data, not reestimated.
    return np.linalg.solve(a.T@(weights[:,None]*a)+prior*np.eye(len(initial)),
                           a.T@(weights*b)+prior*np.asarray(initial))


def estimate(m,records,branch):
    import numpy as np
    td=np.array(INITIAL[:2])
    tq=np.array(INITIAL[2:])
    cd=np.eye(2)*.001
    cq=cd.copy()
    xd=[]
    xq=[]
    yds=[]
    yqs=[]
    joint=[]
    obs=[]
    gap=0.
    rejected_at=None
    # Independent full joint LS uses all declared samples, even when
    # the recursive candidate hits the engineering guard.
    for idc,iq,did,diq,vd,vq,w in records:
        joint.extend(([idc,did,-w*iq,0.],[iq,w*idc,diq,w]))
        obs.extend((vd,vq))
    scale=np.array([R,L,L,PSI])
    for idc,iq,did,diq,vd,vq,w in records:
        x=np.array([idc,did])
        cross_lq=L if branch=="oracle_nuisance" else float(tq[0])
        y=ev(m,vd=vd,w=w,lq=cross_lq,iq=iq)["yd"]
        gap=max(gap,abs(y-(vd+w*cross_lq*iq)))
        td,cd=update(np,td,cd,x,y)
        xd.append(x)
        yds.append(y)
        x=np.array([did if branch=="literal_d" else diq,w])
        cross_r,cross_ld=(R,L) if branch=="oracle_nuisance" else (float(td[0]),float(td[1]))
        y=ev(m,vq=vq,r=cross_r,iq=iq,w=w,ld=cross_ld,idc=idc)["yq"]
        gap=max(gap,abs(y-(vq-cross_r*iq-w*cross_ld*idc)))
        tq,cq=update(np,tq,cq,x,y)
        xq.append(x)
        yqs.append(y)
        # Conditional guard, not claimed author firmware: preserve first invalid
        # parameter update instead of propagating absurd values into a controller.
        attempt=np.concatenate((td,tq))
        if min(attempt)<=0 or max(abs(attempt/scale))>100:
            rejected_at=len(xd)
            break
    t=np.concatenate((td,tq))
    ref=np.concatenate((batch(np,xd,yds,INITIAL[:2]),batch(np,xq,yqs,INITIAL[2:])))
    joint_a=np.asarray(joint,float)
    joint_t,*_=np.linalg.lstsq(joint_a*scale,np.asarray(obs),rcond=1e-10)
    joint_t=joint_t*scale
    return dict(branch=branch,terminal_estimate=[float(v) for v in t],
                joint_unweighted_ls=[float(v) for v in joint_t],
                joint_rank=rank(joint,[R,L,L,PSI])["rank"],
                joint_max_relative_error=float(max(abs((joint_t-scale)/scale))),d_rank=rank(xd,[R,L])["rank"],
                q_rank=rank(xq,[L,PSI])["rank"],attempted_updates=len(xd),
                rejected_at=rejected_at,accepted_updates=len(xd)-int(rejected_at is not None),
                independent_batch_relative_max=float(max(abs((t-ref)/scale))),
                compiler_label_gap_v=gap,
                max_terminal_relative_error=float(max(abs((t-scale)/scale))),
                d_covariance_max=float(np.linalg.eigvalsh(cd)[-1]))


def algebra(m):
    # Exact no-d excitation leaves Eq7's local information matrix zero,
    # even though q-axis current and speed vary. Do not infer source data.
    d_zero=[[0.,0.] for _ in range(128)]
    q=[(20*math.cos(k/9),300.) for k in range(128)]
    cap=VDC/math.sqrt(3)
    rows=[]
    for rpm in (200.,500.,800.,1000.):
        w=P*rpm*math.tau/60
        rows.append(dict(rpm=rpm,emf_v=w*PSI,linear_cap_v=cap,margin_v=cap-w*PSI))
    # A literal d-derivative q prediction differs if dq slew differs.
    x=ev(m,lq=L,did=0.,diq=1000.,w=300.,psi=PSI)
    return dict(d_zero_rank=rank(d_zero,[R,L])["rank"],q_dynamic_rank=rank(q,[L,PSI])["rank"],
        d_zero_covariance_after_2000=.001/LAMBDA**2000,
        q_derivative_witness_v=x["pred_q"]-x["pred_q_literal"],voltage_headroom=rows)


def native(m):
    import numpy as np

    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
    motor=MotorParameters(R,L,L,PSI,P,.001)
    cap=VDC/math.sqrt(3)
    results=[]
    rejected=[]
    for rpm in (200.,500.,1000.):
        wm=rpm*math.tau/60
        w=P*wm
        if abs(w*PSI)>cap:
            rejected.append(dict(rpm=rpm,reason="no-load EMF exceeds assumed linear cap"))
            continue
        for amp in (0.,.03,.5):
            z=0j
            oracle=[]
            filtered=[]
            aligned=[]
            f=None
            fa=None
            prev_z=None
            prev_v=None
            max_v=0.
            for k in range(2000):
                t=k*TS
                target=complex(amp*math.sin(math.tau*23*(t+TS)),
                               2.+.6*math.sin(math.tau*37*(t+TS)))
                # Explicit synthetic inverse-Euler hold to excite native ports.
                v=R*z+1j*w*(L*z+PSI)+L*(target-z)/TS
                if abs(v)>cap:
                    v*=cap/abs(v)
                max_v=max(max_v,abs(v))
                def slope(x,wm=wm,v=v):
                    d=state_derivative(PMSMState(x.real,x.imag,wm,0.),
                                       PMSMInput(v.real,v.imag,0.),motor)
                    return complex(d.id_a,d.iq_a)
                dz=slope(z)
                oracle.append((z.real,z.imag,dz.real,dz.imag,v.real,v.imag,w))
                # Source processing: one-pole filter then finite backward difference.
                old=f
                raw=np.asarray([z.real,z.imag,v.real,v.imag])
                f=raw.copy() if f is None else ALPHA*f+(1-ALPHA)*raw
                if old is not None:
                    delta=(f[:2]-old[:2])/TS
                    filtered.append((f[0],f[1],delta[0],delta[1],f[2],f[3],w))
                # Separate hypothesis: pair the backward difference with prior
                # held voltage and trapezoidal current on that same interval,
                # then filter all interval quantities together.
                if prev_z is not None:
                    mid=(z+prev_z)/2
                    delta=(z-prev_z)/TS
                    interval=np.asarray([mid.real,mid.imag,delta.real,delta.imag,
                                         prev_v.real,prev_v.imag])
                    fa=interval.copy() if fa is None else ALPHA*fa+(1-ALPHA)*interval
                    aligned.append((*fa,w))
                prev_z=z
                prev_v=v
                dt=TS/4
                for _ in range(4):
                    a=slope(z)
                    b=slope(z+dt*a/2)
                    c=slope(z+dt*b/2)
                    d=slope(z+dt*c)
                    z+=dt*(a+2*b+2*c+d)/6
            # Compare exact-derivative oracle and explicit same-label filtered
            # voltage with backward difference, not author's undisclosed epoch.
            cases=[]
            for mode,data in (("oracle_same_epoch",oracle),("filtered_backward",filtered),
                              ("filtered_interval_aligned",aligned)):
                for branch in ("literal_d","voltage_q","oracle_nuisance"):
                    row=estimate(m,data,branch)
                    row.update(mode=mode,samples=len(data))
                    cases.append(row)
            results.append(dict(rpm=rpm,d_target_amplitude_a=amp,native_holds=2000,
                                max_applied_v=max_v,cases=cases))
    return dict(traces=results,rejected_conditions=rejected,
                native_holds=sum(x["native_holds"] for x in results),
                native_substeps=4*sum(x["native_holds"] for x in results))


def run(pdf):
    s=source(pdf)
    m=model()
    return dict(doi=DOI,source_pdf_sha256=PDF_SHA,source_license="CC BY-SA 4.0",
                code_sha256=sha(Path(__file__).read_bytes()),source_tables=s,
                math=algebra(m),native=native(m),source_raw_rows=0,
                source_experiment_reproduced=False,scientific_acceptance=False,
                hardware_acceptance=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    Path(a.output).write_text(json.dumps(run(a.pdf),sort_keys=True,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
