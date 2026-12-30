"""Zhou et al. deadbeat current zero-crossing VSI source audit."""
from __future__ import annotations

import argparse
import cmath
import hashlib
import itertools
import json
import math
import os
import secrets
import subprocess
from contextlib import contextmanager
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source
from oeal.transforms import clarke, inverse_clarke, inverse_park, park

DOI="10.3390/wevj12010017"
PDF_SHA="5584272594e3bb8a8bfe24e638a898be18e065289a71a23fbbd0316488d7be6c"
PDF_BYTES=7566034
ROOT=Path(__file__).resolve().parents[1]
CORE_PINS={
    "src/oeal/algorithm_model.py":"4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":"811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py":"2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/models/pmsm.py":"494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
PAGE_PINS={
    3:"196222de18d41f52e9138275278b7299652a7b0ef562a7825364b42eba51f795",
    4:"b0c15f3cd60f2e7174a2fe835b3aab18be44f3904266a277872eb8d712f99263",
    5:"c5e49c1bec51a07dc1abf1612087eca5b54a98d36315d492f8ad9d2df3b32389",
    7:"b45b41962363e4f082d67cfdc013fcd8d934d2a2e8906e347bcd176f2a8555ac",
    9:"b16eb681fba297ea7cf2e77d2943476a2d13c9e838af1d1fd3d66728ffe44d98",
    20:"035fd221f55c83a0a17ec3516ee335335a3abef13d6bb25f4ab7495768299a62",
}
RENDER_PINS={
    4:"f15b7256a9e1cb0478bbee9d16944046a644bbadddcc16622868502c436d5b61",
    5:"b3cc84bbfc5e96f27ad561e614a9067d81d52b6eb1953f01b2c0abcc68a49eae",
    9:"b9a141a1fa15bf84404d8416bd9c1d6278b671269afdce1e3d2683d25312ac4f",
    10:"6c0676455fd07d83f9e46ad8e84a79de23b42f961ead61aff1877718eb95027d",
    13:"a5ad59b0c11e27ba79bf830442d020eff68a7c380d965734ac8f97e47872757a",
    20:"ca2d57d553f60eed47498d6426087d96213d9b2277f6869742f86c70a09473f3",
}
R,L,PSI,P,TS,VDC=1.86,.0028,.1091,4,83.3e-6,60.
TON,TOFF,TD,VSAT,VD=.49e-6,.86e-6,4e-6,2.75,2.4
W=150*math.tau/60*P


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_core():
    for name,digest in CORE_PINS.items():
        p=ROOT/name
        if p.resolve()!=p or not p.is_file() or sha(p.read_bytes())!=digest:
            raise ValueError("Zhou reviewed core identity differs: "+name)
    from oeal.models import pmsm
    for fn,k in ((compile_model,"src/oeal/algorithm_model.py"),
                 (ingest_source,"src/oeal/paper_source.py"),(park,"src/oeal/transforms.py"),
                 (pmsm.state_derivative,"src/oeal/models/pmsm.py")):
        if Path(fn.__code__.co_filename).resolve()!=ROOT/k:
            raise ValueError("Zhou reviewed core import differs")


def source(path):
    p=Path(path).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("exact unlinked Zhou DP-CZD PDF required")
    with p.open("rb") as f:
        raw=f.read(PDF_BYTES+1)
    if len(raw)!=PDF_BYTES or sha(raw)!=PDF_SHA:
        raise ValueError("wrong Zhou DP-CZD PDF identity")
    verify_core()
    manifest=ingest_source(p,citation=DOI)
    if manifest["source_sha256"]!=PDF_SHA or len(manifest["pages"])!=22 or any(
            manifest["pages"][n-1]["sha256"]!=v for n,v in PAGE_PINS.items()):
        raise ValueError("Zhou reviewed text source identity differs")
    for n,v in RENDER_PINS.items():
        raster=subprocess.run(["pdftoppm","-f",str(n),"-l",str(n),"-r","180","-"],
                              input=raw,capture_output=True,check=True,timeout=20).stdout
        if sha(raster)!=v:
            raise ValueError("Zhou reviewed source raster differs")
    pages=subprocess.run(["pdftotext","-layout","-","-"],input=raw,capture_output=True,
                         check=True,timeout=20).stdout.decode().split("\f")
    if len(pages)!=23 or not all(x in pages[10] for x in
            ("60 V","600 rpm","3A","2.8 mH","109.1 mWb","1.86","0.49","0.86","83.3","2.75","2.4")):
        raise ValueError("Zhou source parameter table differs")
    if not all(x in pages[13] for x in ("0.54%","0.17%","0.45%","0.06%","0.28 A","0.07 A")):
        # Text order depends on the physical page; confirm exact source prose.
        if not any(all(x in pg for x in ("0.54%","0.17%","0.45%","0.06%","0.28 A","0.07 A"))
                   for pg in pages[11:15]):
            raise ValueError("Zhou measured source prose differs")
    # Exact visual read of labelled source Fig12 page13. Not reconstructed raw current.
    fft=[dict(controller="FOC",method="DM",thd_percent=3.72,h5_percent=1.093,h7_percent=.4549),
         dict(controller="FOC",method="DP",thd_percent=2.02,h5_percent=.5484,h7_percent=.174),
         dict(controller="predictive",method="DM",thd_percent=3.32,
              h5_percent=.9503,h7_percent=.2826),
         dict(controller="predictive",method="DP",thd_percent=2.07,
              h5_percent=.4532,h7_percent=.06049)]
    for q in fft:
        q["h5_h7_rss_percent"]=math.hypot(q["h5_percent"],q["h7_percent"])
        q["conditional_remaining_thd_rss_percent"]=math.sqrt(q["thd_percent"]**2-
                                                   q["h5_h7_rss_percent"]**2)
    reductions=[dict(controller=fft[i]["controller"],
                     thd_absolute_pp=fft[i]["thd_percent"]-fft[i+1]["thd_percent"],
                     thd_relative_reduction_percent=100*(fft[i]["thd_percent"]-
                       fft[i+1]["thd_percent"])/fft[i]["thd_percent"]) for i in (0,2)]
    return manifest,dict(
        source_generic_ingest=True,source_page_sha256=PAGE_PINS,render_sha256=RENDER_PINS,
        motor=dict(r_ohm=R,ld_h=L,lq_h=L,flux_wb=PSI,pole_pairs=P,dc_bus_v=VDC,
                   rated_rpm=600.,rated_current_a=3.),
        inverter=dict(td_s=TD,ton_s=TON,toff_s=TOFF,ts_s=TS,vsat_max_v=VSAT,vd_max_v=VD,
                      origin="datasheet at 25 C; not measured operating-point voltage drop"),
        source_figure12=fft,source_figure12_reductions=reductions,source_rpm=150.,source_load_nm=1.,
        source_prose_dp_harmonics_percent=[[.54,.17],[.45,.06]],
        source_reported_current_pulsation_a=[[.28,.07],[.20,.08]],
        source_figure19_21_thd_approx_percent=[2.1,2.,2.1],
        source_mismatch_ratios=[.5,1.5],source_threshold_a=None,
        source_observed_zero_crossing_fluctuation_a=.1,source_raw_rows=0)


def model(s):
    if s["source_sha256"]!=PDF_SHA or any(
            s["pages"][n-1]["sha256"]!=v for n,v in PAGE_PINS.items()):
        raise ValueError("Zhou exact source manifest required")
    def anchor(n,lo,hi):
        return dict(page=n,start=lo,end=hi,sha256=sha(s["pages"][n-1]["text"][lo:hi].encode()))
    a3,a5,a7,a9,a10,a12,a1=(anchor(n,lo,hi) for n,lo,hi in (
        (3,1000,1147),(4,0,267),(5,1153,1240),(7,35,228),(7,455,735),
        (9,40,367),(20,450,615)))
    eq=[
        ("vdead","(td+ton-toff)/(3*ts)*(vdc-vsat+vd)+ (vsat+vd)/6","V",a3),
        ("dd","2*(sa*ca+sb*cb+sc*cc)","1",a5),
        ("dq","2*(-sa*xa-sb*xb+sc*xc)","1",a5),
        ("idpred","(1-r*ts/l)*idc+ts*w*iq+ud*ts/l","A",a9),
        ("iqpred","(1-r*ts/l)*iq-ts*w*idc+uq*ts/l-ts*w*psi/l","A",a9),
        ("vdp","(r-l/ts)*idpred-l*w*iqpred+l/ts*rd","V",a10),
        ("vqp","(r-l/ts)*iqpred+l*w*idpred+l/ts*rq+w*psi","V",a10),
        ("idreal","l/lr*idpred+ts/lr*(r-rr)*idc+(1-l/lr)*idc+(1-l/lr)*ts*w*iq","A",a12),
        ("iqliteral","l/lr*iqpred+ts/lr*(r-rr)*iq+(1-l/lr)*iq+"
                     "(1-l/lr)*ts*w*idc+ts*w/lr*(psi-psir)","A",a12),
        ("iqcorrect","l/lr*iqpred+ts/lr*(r-rr)*iq+(1-l/lr)*iq-"
                     "(1-l/lr)*ts*w*idc+ts*w/lr*(psi-psir)","A",a12),
        ("err","desired+dd*estimate","V",a7),
        ("literal","estimate+2*eta*dd*err","V",a7),
        ("appendix","estimate-2*eta*dd*err","V",a1),
    ]
    units=dict(td="s",ton="s",toff="s",ts="s",vdc="V",vsat="V",vd="V",
               r="V/A",l="V*s/A",rr="V/A",lr="V*s/A",psi="V*s",psir="V*s",
               w="1/s",idc="A",iq="A",rd="A",rq="A",ud="V",uq="V",
               sa="1",sb="1",sc="1",ca="1",cb="1",cc="1",xa="1",xb="1",xc="1",
               desired="V",estimate="V",eta="1")
    return compile_model(dict(schema="oeal.algorithm-spec/1",id="zhou-dp-czd",
        source_sha256=PDF_SHA,period_s=TS,assumptions=[
            "Typed SI arithmetic; angle trig and polarity evaluated outside the compiler.",
            "Eq12 corrected candidate separately retained; Eq7 literal vs Appendix A1 sign."],
        inputs=units,parameters={},states={},updates={},
        equations=[dict(name=n,expr=e,unit=u,anchor=a) for n,e,u,a in eq],
        outputs={n:n for n,_,_,_ in eq}),s)


def ev(m,**kw):
    d=dict.fromkeys("idc iq rd rq ud uq sa sb sc ca cb cc xa xb xc desired estimate".split(),0.)
    return m.step(d|dict(td=TD,ton=TON,toff=TOFF,ts=TS,vdc=VDC,vsat=VSAT,vd=VD,
                        r=R,l=L,rr=R,lr=L,psi=PSI,psir=PSI,w=W,eta=.001)|kw)["outputs"]


def source_sign(v):
    if not math.isfinite(v):
        raise ValueError("invalid Zhou current sign")
    return 1 if v>=0 else -1


def choose(measured,predicted,threshold):
    if not math.isfinite(threshold) or threshold<=0 or len(measured)!=3 or len(predicted)!=3:
        raise ValueError("invalid Zhou phase polarity threshold")
    if any(not math.isfinite(v) for v in (*measured,*predicted)):
        raise ValueError("invalid Zhou phase measurement")
    return tuple(source_sign(p if abs(m)<threshold else m)
                 for m,p in zip(measured,predicted,strict=True))


def trig(theta,signs):
    return dict(sa=signs[0],sb=signs[1],sc=signs[2],ca=math.cos(theta),
                cb=math.cos(theta-math.tau/3),cc=math.cos(theta+math.tau/3),
                xa=math.sin(theta),xb=math.sin(theta-math.tau/3),xc=math.sin(theta-math.pi/3))


def dcoef(theta,signs):
    # Independent native Clarke/Park of source Eq4, normalized by Vdead.
    return complex(*park(*clarke(*(3*v-sum(signs) for v in signs))[:2],theta))


def phase(i,theta):
    return inverse_clarke(*inverse_park(i.real,i.imag,theta))


def audit(m):
    transform_error=0.
    for theta in (0.,.2,1.,math.pi,-2.):
        for signs in itertools.product((-1,1),repeat=3):
            q=ev(m,**trig(theta,signs))
            transform_error=max(transform_error,abs(complex(q["dd"],q["dq"])-dcoef(theta,signs)))
    mismatch=[]
    # A nonzero id witness is essential: source id=0 experiments hide the sign difference.
    for velocity,lratio,idc in itertools.product((0.,W,-W),(.5,1.,1.5),(0.,.8)):
        q=ev(m,w=velocity,l=L*lratio,idc=idc,iq=1.5,ud=-.8,uq=11.)
        actual=complex((1-R*TS/L)*idc+TS*velocity*1.5-.8*TS/L,
                       (1-R*TS/L)*1.5-TS*velocity*idc+11*TS/L-TS*velocity*PSI/L)
        mismatch.append(dict(w_rad_s=velocity,model_l_ratio=lratio,id_a=idc,
            corrected_error_a=abs(actual-complex(q["idreal"],q["iqcorrect"])),
            literal_error_a=abs(actual-complex(q["idreal"],q["iqliteral"]))))
    vdead=ev(m)["vdead"]
    traces=[]
    for name in ("literal","appendix"):
        estimate=0.
        for _ in range(240):
            q=ev(m,**trig(.35,(1,-1,-1)),estimate=estimate,
                 desired=-dcoef(.35,(1,-1,-1)).real*vdead)
            estimate=q[name]
        traces.append(dict(branch=name,assumed_eta=.001,steps=240,final_v=estimate,
                           final_error_v=abs(estimate-vdead)))
    return dict(transform_cases=40,transform_max_error=transform_error,vdead_datasheet_v=vdead,
                eq12=mismatch,lms=traces,
                lms_target_v=vdead,source_actual_lms_gain_known=False)


def native(m):
    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
    mot=MotorParameters(R,L,L,PSI,P,.01)
    wm=W/P
    target=1j/(1.5*P*PSI)
    lam=-R/L-1j*W
    ex=cmath.exp(lam*TS)
    vdead=ev(m)["vdead"]
    scenarios=(("nominal",1.,1.,1.),("r_half",.5,1.,1.),("r_high",1.5,1.,1.),
               ("l_half",1.,.5,1.),("l_high",1.,1.5,1.),
               ("psi_half",1.,1.,.5),("psi_high",1.,1.,1.5))
    branches=("DM_held","DP_held","DP_oracle_voltage","DP_stale_angle")
    rows=[]
    for label,rratio,lratio,pratio in scenarios:
        options=[(b,.1) for b in branches]
        if label=="nominal":
            options.extend([("DP_held",.05),("DP_held",.2)])
        for branch,threshold in options:
            i=target
            command=R*i+1j*W*(L*i+PSI)
            # Command for k was selected previously. Keep distinct selected polarities.
            previous_selected=None
            previous_comp=0j
            peak=residual_sq=err_sq=reference_error=voltage_check=current_check=0.
            miss=0
            n=sats=tail_count=used_prediction=0
            rejected=False
            for tick in range(1200):
                theta=W*TS*tick
                future=theta+W*TS
                actual=tuple(source_sign(v) for v in phase(i,theta))
                physical=dcoef(theta,actual)*vdead
                applied=command+physical  # literal Eq2 polarity convention
                if previous_selected is not None and tick>=600:
                    miss+=sum(a!=b for a,b in zip(actual,previous_selected,strict=True))
                    residual_sq+=abs(physical-previous_comp)**2
                    err_sq+=abs(i-target)**2
                    tail_count+=1
                used_v=applied if branch=="DP_oracle_voltage" else command
                q=ev(m,r=R*rratio,l=L*lratio,psi=PSI*pratio,
                     idc=i.real,iq=i.imag,rd=target.real,rq=target.imag,
                     ud=used_v.real,uq=used_v.imag)
                pred=complex(q["idpred"],q["iqpred"])
                desired=complex(q["vdp"],q["vqp"])
                expected_i=i+TS*(used_v-R*rratio*i-1j*W*(L*lratio*i+PSI*pratio))/(L*lratio)
                expected_v=R*rratio*pred+L*lratio*(target-pred)/TS+1j*W*(L*lratio*pred+PSI*pratio)
                voltage_check=max(voltage_check,abs(desired-expected_v))
                current_check=max(current_check,abs(pred-expected_i))
                # Synthetic sign-channel noise only near zero; no noise in dq predictor input.
                measured=tuple(v+.08*(-1)**(tick+j) if abs(v)<.1 else v
                               for j,v in enumerate(phase(i,theta)))
                predicted=phase(pred,theta if branch=="DP_stale_angle" else future)
                if branch=="DM_held":
                    selected=tuple(source_sign(v) for v in measured)
                else:
                    selected=choose(measured,predicted,threshold)
                    used_prediction+=sum(abs(v)<threshold for v in measured)
                comp=dcoef(future,selected)*vdead
                next_command=desired-comp
                if abs(next_command)>VDC/math.sqrt(3):
                    sats+=1
                    next_command*=VDC/math.sqrt(3)/abs(next_command)
                exact=ex*i+(applied-1j*W*PSI)/L*(ex-1)/lam
                def slope(z,applied=applied):
                    d=state_derivative(PMSMState(z.real,z.imag,wm,0.),
                                       PMSMInput(applied.real,applied.imag,0.),mot)
                    return complex(d.id_a,d.iq_a)
                h=TS/8
                for _ in range(8):
                    aa=slope(i)
                    bb=slope(i+h*aa/2)
                    cc=slope(i+h*bb/2)
                    dd=slope(i+h*cc)
                    i+=h*(aa+2*bb+2*cc+dd)/6
                n+=1
                reference_error=max(reference_error,abs(i-exact))
                peak=max(peak,abs(i))
                if not math.isfinite(abs(i)) or peak>10:
                    rejected=True
                    break
                command=next_command
                previous_selected=selected
                previous_comp=comp
            rows.append(dict(scenario=label,r_ratio=rratio,l_ratio=lratio,psi_ratio=pratio,
                branch=branch,threshold_a=threshold,holds=n,rejected=rejected,
                voltage_cap_events=sats,peak_current_a=peak,selected_predicted_phase=used_prediction,
                tail_count=tail_count,tail_wrong_signs=miss,
                tail_tracking_rms_a=math.sqrt(err_sq/tail_count) if tail_count else None,
                tail_residual_rms_v=math.sqrt(residual_sq/tail_count) if tail_count else None,
                native_exact_max_a=reference_error,compiler_voltage_max_v=voltage_check,
                compiler_current_max_a=current_check))
    return dict(rows=rows,holds=sum(q["holds"] for q in rows),
        substeps=8*sum(q["holds"] for q in rows),conditional_iq_target_a=target.imag,
        source_thd_reproduced=False,conditional_near_zero_noise_a=.08,
        assumed_noise_aperture_a=.1,source_threshold_unknown=True,
        source_vdead_lms_closed_loop_reproduced=False,conditional_current_abort_a=10.,
        conditional_voltage_cap_v=VDC/math.sqrt(3),held_dq_average_voltage=True)


def run(pdf):
    s,d=source(pdf)
    m=model(s)
    return dict(doi=DOI,source_pdf_sha256=PDF_SHA,source_license="CC BY 4.0",
                code_sha256=sha(Path(__file__).read_bytes()),core_sha256=CORE_PINS,source=d,
                audit=audit(m),native=native(m),source_closed_loop_reproduced=False,
                scientific_acceptance=False,hardware_acceptance=False)


@contextmanager
def output_directory(path):
    p=Path(path).absolute()
    if ".." in p.parts or not p.name:
        raise ValueError("Zhou fresh normalized output required")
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
            raise FileExistsError("Zhou output already exists")
        raw=(json.dumps(run(pdf),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        tmp=".zhou-stage-"+secrets.token_hex(16)
        stage=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            with os.fdopen(stage,"wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            with output_directory(p) as (_,check):
                a,b=os.fstat(fd),os.fstat(check)
                if (a.st_dev,a.st_ino)!=(b.st_dev,b.st_ino):
                    raise ValueError("Zhou output parent changed")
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
