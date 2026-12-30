"""Yu et al. 2026 source-bound LNS disturbance observer and DPCC audit."""
from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import secrets
import subprocess
from contextlib import contextmanager
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

DOI="10.3390/s26144593"
PDF_SHA="95a67d83b1fcfaaa3c78930e49a04bba5caec0ef6968b5ad47bd7056f84d76e7"
PDF_BYTES=29005427
ROOT=Path(__file__).resolve().parents[1]
CORE_PINS={
    "src/oeal/algorithm_model.py":"4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":"811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/models/pmsm.py":"494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
R,L,PSI,J,P,TS=.31,.00173,.05,164.33e-6,1,1/6000
W=3000*math.tau/60
NAMES=("DPCC","LESO","NESO","LNS1","LNS2")
RATIOS=(1.,.5,.3)
SETTINGS={
    "LESO":((1260.,),(53.3,)),
    "NESO":((1260.,.889,4.),(53.3,.5,4.)),
    "LNS1":((1260.,),(40.,40.,180.,.5,4.,9.)),
    "LNS2":((90.,100.,260.,.889,4.,9.),(40.,90.,180.,.5,4.,9.)),
}
TEXT=(
    "Eq8 inverse forward Euler dq. Eq11 mismatch difference uses target minus existing "
    "current; Eq12 references Eq13 target minus next current instead. Eq15 lacks direct "
    "flux mismatch term. Eq17 subtracts acceleration disturbance. Eq18 and 20 "
    "observer z1 derivative is z2 minus correction plus b0 u; z2 derivative is "
    "negative correction. Eq19/21 branch corrections are externally evaluated."
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load_source(path):
    # Dedicated VOR check, not a bypass of general source importer size/glyph limits.
    # Only exact pinned source and bounded bytes; derived manual indexed transcription.
    p=Path(path).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("exact unlinked Yu PDF required")
    with p.open("rb") as f:
        raw=f.read(PDF_BYTES+1)
    if len(raw)!=PDF_BYTES or digest(raw)!=PDF_SHA:
        raise ValueError("wrong Yu source PDF identity")
    pages=subprocess.run(["pdftotext","-layout","-","-"],input=raw,capture_output=True,
                         check=True,timeout=30).stdout.decode().split("\f")
    if len(pages)!=31:
        raise ValueError("Yu source pagination differs")
    if not all(t in pages[11] for t in ("5.5","10.5","380","0.05","0.31","0.00173","164.33")):
        raise ValueError("Yu source Table1 differs")
    if not all(t in pages[13] for t in ("1260","53.3","0.889","180","260","3000 r/min","0.5 Nm",
                                        "4 s","0.5Ls","0.3Ls")):
        raise ValueError("Yu observer source differs")
    if not all(t in pages[12] for t in ("166.67","6 kHz","1 kHz")):
        raise ValueError("Yu clocks differ")
    def tab(page,table,rows):
        part=pages[page-1].split(f"Table {table}.",1)[1]
        record=[]
        for label in rows:
            line=next(x for x in part.splitlines() if x.strip().startswith(label))
            record.append([float(x) for x in line.split()[-3:]])
        return record
    labels=[NAMES[0]]+[f"Improved {n} method" for n in NAMES[1:]]
    thd=tab(16,2,labels)
    improvements=tab(20,3,labels[1:])
    computed=[[round(thd[0][j]-r[j],2) for j in range(3)] for r in thd[1:]]
    return dict(table1=dict(r_ohm=R,l_h=L,flux_wb=PSI,pole_pairs=P,inertia_kg_m2=J,
                             rated_voltage_v=380.,rated_current_a=10.5,rated_power_kw=5.5),
                source_current_hz=6000.,source_speed_hz=1000.,
                source_speed_rpm=3000.,source_load_nm=.5,source_load_duration_s=4.,
                observer_settings=SETTINGS,ratios=RATIOS,table2_thd_percent=thd,
                table3_improvement_percentage_points=improvements,
                calculated_percentage_points=computed,
                table3_discrepancies=[dict(method=NAMES[i+1],ratio=RATIOS[j],
                    calculated=computed[i][j],reported=improvements[i][j])
                    for i in range(4) for j in range(3) if computed[i][j]!=improvements[i][j]],
                independent_relative_reduction_percent=[
                    [100*(thd[0][j]-r[j])/thd[0][j] for j in range(3)] for r in thd[1:]],
                raw_rows=0)


def verify_core():
    for k,v in CORE_PINS.items():
        p=ROOT/k
        if p.resolve()!=p or not p.is_file() or digest(p.read_bytes())!=v:
            raise ValueError("Yu reviewed core identity differs: "+k)
    from oeal.models import pmsm
    for fn,k in ((compile_model,"src/oeal/algorithm_model.py"),
                 (verify_source,"src/oeal/paper_source.py"),
                 (pmsm.state_derivative,"src/oeal/models/pmsm.py")):
        if Path(fn.__code__.co_filename).resolve()!=ROOT/k:
            raise ValueError("Yu reviewed core import differs")


def model():
    h=digest(TEXT.encode())
    s=verify_source(dict(schema="oeal.paper-source/1",citation=DOI,source_kind="transcription",
                         source_sha256=h,extractor="utf8",
                         pages=[dict(page=1,text=TEXT,sha256=h)]))
    anchor=dict(page=1,start=0,end=len(TEXT),sha256=h)
    eq={"vd":"lm*(rd-idc)/ts+r*idc-lm*w*iq",
        "vq":"lm*(rq-iq)/ts+r*iq+lm*w*idc+w*psi",
        "ed":"dl*(rd-nd)/ts+dr*idc-dl*w*iq",
        "eq":"dl*(rq-nq)/ts+dr*iq+dl*w*idc+dpsi*w",
        "u":"lm*((ref-i)/ts-z2)",
        "z1new":"z1+ts*(z2-inj1+up/lm)",
        "z2new":"z2-ts*inj2"}
    inputs="lm rd idc ts r w iq rq psi dl nd dr nq dpsi ref i z2 z1 inj1 inj2 up".split()
    return compile_model(dict(schema="oeal.algorithm-spec/1",id="yu-lns-dpcc",source_sha256=h,
        period_s=TS,assumptions=[
            "Numeric SI scalars; external piecewise injection with explicit gains.",
            "Forward Euler observer and held dq voltage, no source speed loop."],
        inputs={k:"1" for k in inputs},parameters={},states={},updates={},
        equations=[dict(name=k,expr=v,unit="1",anchor=anchor) for k,v in eq.items()],
        outputs={k:k for k in eq}),s)


def ev(m,**kw):
    d=dict.fromkeys("rd idc iq rq dl nd dr nq dpsi ref i z2 z1 inj1 inj2 up".split(),0.)
    return m.step(d|dict(lm=L,ts=TS,r=R,w=W,psi=PSI)|kw)["outputs"]


def injection(e,params):
    if not math.isfinite(e) or len(params) not in (1,3,6) or any(
            not math.isfinite(x) or x<=0 for x in params):
        raise ValueError("invalid Yu injection")
    if len(params)==1:
        return params[0]*e
    if len(params)==3:
        b,a,d=params
        if a>=1:
            raise ValueError("invalid Yu exponent")
        return b*(e/d**(1-a) if abs(e)<=d else math.copysign(abs(e)**a,e))
    b1,b2,b3,a,d1,d2=params
    if a>=1 or d1>=d2:
        raise ValueError("invalid Yu thresholds")
    if abs(e)<=d1:
        return b3*e/d1**(1-a)
    if abs(e)<=d2:
        return b2*math.copysign(abs(e)**a,e)
    return b1*e


def audit(m):
    # Isolate exact Eq11-Eq8 with same input epoch and nonzero voltage/current changes.
    rows=[]
    for speed in (0.,W,-W):
        for diff in (0.,.0004,-.0004):
            for dn in (0.,.3):
                actual=dict(lm=L+diff,r=R+.02,psi=PSI+.005,w=speed,
                            idc=.7,iq=2.,rd=.9,rq=2.4)
                base=ev(m,**(actual|dict(lm=L,r=R,psi=PSI)))
                changed=ev(m,**actual)
                delta=complex(changed["vd"]-base["vd"],changed["vq"]-base["vq"])
                literal=ev(m,**(actual|dict(dl=diff,dr=.02,dpsi=.005,nd=.7+dn,nq=2.-dn)))
                correct=ev(m,**(actual|dict(dl=diff,dr=.02,dpsi=.005,nd=.7,nq=2.)))
                rows.append(dict(w=speed,delta_l=diff,next_delta=dn,
                    corrected_error_v=abs(delta-complex(correct["ed"],correct["eq"])),
                    literal_error_v=abs(delta-complex(literal["ed"],literal["eq"]))))
    boundaries=[]
    for name in ("LNS1","LNS2"):
        for axis,p in enumerate(SETTINGS[name],1):
            if len(p)!=6:
                continue
            for d in p[-2:]:
                left=injection(d,p)
                right=injection(math.nextafter(d,math.inf),p)
                boundaries.append(dict(method=name,correction=axis,boundary_a=d,left=left,
                                       right=right,jump=right-left,
                                       odd_error=abs(injection(-d,p)+left)))
    # Sufficient theorem hypotheses (not necessary; Appendix speed-loop example).
    theorem=[]
    for name in ("LNS1","LNS2"):
        b1,b2,b3,a,_,d2=SETTINGS[name][1]
        n,mr=1,2  # alpha = n/m
        theorem.append(dict(method=name,alpha=a,lhs_2m_beta22=2*mr*b2,
            rhs_m_plus_n_beta23=(mr+n)*b3,left_delta2=d2**(a-1),right_gain_ratio=b1/b3,
            first_equality_met=math.isclose(2*mr*b2,(mr+n)*b3),
            second_equality_met=math.isclose(d2**(a-1),b1/b3)))
    return dict(eq12=rows,eq15_flux_only_missing_term_v=W*.005,boundaries=boundaries,
                sufficient_hypotheses=theorem)


def native(m):
    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
    mot=MotorParameters(R,L,L,PSI,P,J)
    rows=[]
    # Source 0.5 Nm maps to conditional steady q torque request, not measured load trajectory.
    target=1j*.5/(1.5*P*PSI)
    lam=-R/L-1j*W
    ex=cmath.exp(lam*TS)
    for ratio in RATIOS:
        lm=L*ratio
        for name in NAMES:
            for delayed in (False,True):
                i=0j
                z1=0j
                z2=0j
                held=0j
                peak=error=ss=ref_error=observer_error=command_error=0.
                n=sats=0
                rejected=False
                for k in range(600):
                    ref=0j if k<120 else target
                    if name=="DPCC":
                        pred=i+TS*((held-R*i-1j*W*(lm*i+PSI))/lm) if delayed else i
                        q=ev(m,lm=lm,idc=pred.real,iq=pred.imag,rd=ref.real,rq=ref.imag)
                        u=complex(q["vd"],q["vq"])
                        expected=lm*(ref-pred)/TS+R*pred+1j*W*(lm*pred+PSI)
                    else:
                        pred=i+TS*(z2+held/lm) if delayed else i
                        u=complex(*(ev(m,lm=lm,ref=a,i=b,z2=c)["u"] for a,b,c in
                                    ((ref.real,pred.real,z2.real),(ref.imag,pred.imag,z2.imag))))
                        expected=lm*((ref-pred)/TS-z2)
                    command_error=max(command_error,abs(u-expected))
                    if abs(u)>200:
                        sats+=1
                        u*=200/abs(u)
                    applied=held if delayed else u
                    if name!="DPCC":
                        p1,p2=SETTINGS[name]
                        nexts=[]
                        for a,b,c,d in ((z1.real,z2.real,i.real,applied.real),
                                        (z1.imag,z2.imag,i.imag,applied.imag)):
                            in1,in2=injection(a-c,p1),injection(a-c,p2)
                            q=ev(m,lm=lm,z1=a,z2=b,up=d,inj1=in1,inj2=in2)
                            observer_error=max(observer_error,
                                abs(q["z1new"]-(a+TS*(b-in1+d/lm))),
                                abs(q["z2new"]-(b-TS*in2)))
                            nexts.append((q["z1new"],q["z2new"]))
                        z1=complex(nexts[0][0],nexts[1][0])
                        z2=complex(nexts[0][1],nexts[1][1])
                    exact=ex*i+(applied-1j*W*PSI)/L*(ex-1)/lam
                    def f(x,applied=applied):
                        d=state_derivative(PMSMState(x.real,x.imag,W,0.),
                                           PMSMInput(applied.real,applied.imag,0.),mot)
                        return complex(d.id_a,d.iq_a)
                    h=TS/8
                    for _ in range(8):
                        a=f(i)
                        b=f(i+h*a/2)
                        c=f(i+h*b/2)
                        d=f(i+h*c)
                        i+=h*(a+2*b+2*c+d)/6
                    n+=1
                    held=u
                    ref_error=max(ref_error,abs(i-exact))
                    peak=max(peak,abs(i))
                    if not math.isfinite(abs(i)) or peak>30:
                        rejected=True
                        break
                    if k>=120:
                        error+=(abs(i-ref)**2)
                    if k>=580:
                        ss+=abs(i-ref)**2
                rows.append(dict(ratio=ratio,method=name,delayed=delayed,holds=n,
                    rejected=rejected,voltage_cap_events=sats,peak_current_a=peak,
                    terminal_error_a=abs(i-ref),
                    post_step_rms_a=(math.sqrt(error/(n-120)) if n>120 and not rejected else None),
                    tail_rms_a=(math.sqrt(ss/20) if not rejected else None),
                    native_exact_max_a=ref_error,compiler_command_max_v=command_error,
                    compiler_observer_update_max=observer_error,
                    conditional_tail_pass=not rejected and math.sqrt(ss/20)<.1))
    return dict(rows=rows,holds=sum(a["holds"] for a in rows),
                substeps=8*sum(a["holds"] for a in rows),
                conditional_voltage_cap_v=200.,conditional_current_abort_a=30.,
                duration_s=.1,step_s=.02,conditional_tail_rms_threshold_a=.1,
                source_speed_loop_reproduced=False,
                conditional_q_target_a=target.imag)


def run(pdf):
    s=load_source(pdf)
    verify_core()
    m=model()
    return dict(doi=DOI,source_pdf_sha256=PDF_SHA,source_license="CC BY 4.0",
                core_sha256=CORE_PINS,code_sha256=digest(Path(__file__).read_bytes()),
                source=s,audit=audit(m),native=native(m),source_closed_loop_reproduced=False,
                scientific_acceptance=False,hardware_acceptance=False)


@contextmanager
def output_directory(path):
    p=Path(path).absolute()
    if ".." in p.parts or not p.name:
        raise ValueError("Yu fresh normalized output required")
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
            raise FileExistsError("Yu output already exists")
        raw=(json.dumps(run(pdf),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        tmp=".yu-stage-"+secrets.token_hex(16)
        stage=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            with os.fdopen(stage,"wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            with output_directory(p) as (_,check):
                a,b=os.fstat(fd),os.fstat(check)
                if (a.st_dev,a.st_ino)!=(b.st_dev,b.st_ino):
                    raise ValueError("Yu output parent changed")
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
