"""Wan exact Fig8 plateau feasibility and conditional multi-angle OVM step."""
import argparse
import hashlib
import itertools
import json
import math
import os
import secrets
import stat
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks import frontier_wan_overmodulation as old
from benchmarks import jakobeit_stratified as atom
from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal import transforms
from oeal.models import pmsm

ROOT = Path(__file__).resolve().parents[1]
PDF_SHA = "9c471000a5d88bdf9647c76520e36a68dfaac6e5b94c26b37b5ee65448c68cb2"
IMAGE_SHA = "1511d5fab6c493e3d9651831f91d71ef79ca6460e3e0241d81e6272c14b1e3a8"
PINS = {
    "benchmarks/frontier_wan_overmodulation.py":
        "8fb538b5fbcd9c23f0a79e4f307638a02960d14f0a12995f6f38ac8c4493f919",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    **{name:digest for _,name,digest in old.NATIVE_PINS},
}
# Exact Fig8 final plateau separate apertures, y0, +15A grid gap, x-range, q and d ROI.
PLOTS = ((1500,9.,322,268,(950,1010),(43,60),(432,450)),
         (2500,6.75,324,269,(2120,2200),(110,128),(401,425)),
         (3000,4.5,1089,272,(1530,1600),(943,960),(1140,1158)))
KP = np.array([19.792,26.7035])
KI = 1193.8052
KA = np.array([.050525,.037448])
TS = old.TS
TABLE = {"T":((.72,1.22),(1.20,1.90),(-6.62,-3.31)),
         "M":((.70,1.09),(1.15,2.40),(-10.67,-3.31)),
         "D":((.71,1.02),(1.20,1.60),(-7.03,-3.31))}
MODES = ("T_radial","M","D_capped","D_strict","D_literal_extrapolation")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(pdf):
    p=Path(pdf).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=2844856:
        raise ValueError("exact unlinked Wan publisher PDF required")
    raw=p.read_bytes()
    if sha(raw)!=PDF_SHA:
        raise ValueError("Wan original source identity differs")
    for name,digest in PINS.items():
        q=ROOT/name
        if q.resolve()!=q or sha(q.read_bytes())!=digest:
            raise ValueError("reviewed Wan native dependency differs")
    old._pins()
    txt=subprocess.run(["pdftotext","-layout","-","-"],input=raw,check=True,
                       capture_output=True,timeout=30).stdout.decode()
    for token in ("19.7920","26.7035","1193.8052","0.050525","0.037448",
                  "0.72–1.22","−10.67–−3.31","1500 r/min"):
        if token not in txt:
            raise ValueError("Wan reviewed conditions differ")
    return p


def read_fig8(pdf):
    from PIL import Image

    p=source(pdf)
    with tempfile.TemporaryDirectory() as d:
        prefix=Path(d)/"fig"
        subprocess.run(["pdfimages","-f","15","-l","15","-j",str(p),str(prefix)],
                       check=True,capture_output=True,timeout=30)
        path=Path(d)/"fig-000.jpg"
        if sha(path.read_bytes())!=IMAGE_SHA or len(list(Path(d).iterdir()))!=1:
            raise ValueError("Wan exact embedded Fig8 identity differs")
        with Image.open(path) as im:
            a=np.asarray(im.convert("RGB"),dtype=int)
    if a.shape!=(1554,2400,3):
        raise ValueError("Wan source image dimensions differ")
    rows=[]
    for rpm,torque,z,dy,xspan,qroi,droi in PLOTS:
        bounds={}
        for channel,roi in (("q",qroi),("d",droi)):
            x0,x1=xspan
            y0,y1=roi
            b=a[y0:y1,x0:x1]
            yy,xx=np.nonzero((b[:,:,0]>100)&(b[:,:,0]-np.maximum(b[:,:,1],b[:,:,2])>50))
            coverage=len(set(xx))/(x1-x0)
            if coverage < (.95 if channel=="q" else .4):
                raise ValueError("insufficient plateau red ink coverage")
            ylo,yhi=int(min(yy)+y0),int(max(yy)+y0)
            values={}
            for guard in (3,5):
                v=[(zz-y)*15/dd for zz,dd,y in itertools.product(
                    (z-1,z+1),(dy-2,dy+2),(ylo-guard,yhi+guard))]
                values[str(guard)]=[min(v),max(v)]
            bounds[channel]=dict(coverage=coverage,y_bounds=[ylo,yhi],guards=values,
                                 center_A=(z-(ylo+yhi)/2)*15/dy)
        rows.append(dict(rpm=rpm,torque_command_Nm=torque,display=bounds))
    return rows


def feasibility(row,guard):
    d=row["display"]["d"]["guards"][str(guard)]
    q=row["display"]["q"]["guards"][str(guard)]
    td=row["torque_command_Nm"]
    w=row["rpm"]*math.tau/60
    if max(d)>=0 or min(q)<=0 or old.PSI+old.LD*min(d)<=0:
        raise ValueError("not the stated sign domain")
    gain=[1.5*(old.PSI+(old.LD-old.LQ)*x)*y for x,y in itertools.product(d,q)]
    prange=[td/max(gain),td/min(gain)]
    # For p>=2, both |vd| and vq increase monotonically in p; lower bound is conservative.
    vdl=-old.RS*max(d)+2*w*old.LQ*min(q)
    vql=old.RS*min(q)+2*w*(old.PSI+old.LD*min(d))
    vlo=math.hypot(vdl,vql)
    out=[]
    for pp in (1,2,3,4,5,6):
        voltages=[math.hypot(old.RS*x-pp*w*old.LQ*y,
                   old.RS*y+pp*w*(old.LD*x+old.PSI)) for x,y in itertools.product(d,q)]
        motor=pmsm.MotorParameters(old.RS,old.LD,old.LQ,old.PSI,pp,.001)
        native=[pmsm.electromagnetic_torque(pmsm.PMSMState(x,y,0.,0.),motor)
                for x,y in itertools.product(d,q)]
        if max(abs(min(native)-pp*min(gain)),abs(max(native)-pp*max(gain)))>1e-10:
            raise ValueError("source corner torque differs from native primitive")
        out.append(dict(p=pp,torque_Nm=[pp*min(gain),pp*max(gain)],
                        torque_command_overlap=prange[0]<=pp<=prange[1],
                        voltage_corner_range_V=[min(voltages),max(voltages)]))
    return dict(guard_px=guard,effective_p_range=prange,
                p_ge2_voltage_lower_V=vlo,p_ge2_excluded_by_hexagon=vlo>old.RADIUS,
                integer_branches=out)


def modulate(v,mode):
    if mode not in MODES or not np.isfinite(v).all():
        raise ValueError("nonfinite voltage request")
    m=float(np.linalg.norm(v)/(2*old.VDC/math.pi))
    base=old.project(v)
    outside=bool(np.linalg.norm(v-base)>1e-9)
    if mode=="T_radial":
        return v/max(1.,float(max(old.NORMALS@v))/old.APOTHEM),m,outside,None
    if mode=="M" or not outside:
        return base,m,outside,None
    if mode=="D_strict" and m>1.:
        return None,m,outside,None
    if mode not in MODES:
        raise ValueError("unknown modulation mode")
    gain=old.gamma(min(m,1.) if mode=="D_capped" else m)
    return old.project(v+gain*(old.J@(v-base))),m,outside,gain


def measure(states,ref,abs_tol):
    a=np.asarray(states)
    if len(a)!=61:
        return None
    first10=np.flatnonzero(a[:,1]>=.1*ref[1])
    first90=np.flatnonzero(a[:,1]>=.9*ref[1])
    rise=float((first90[0]-first10[0])*TS*1000) if len(first10) and len(first90) else None
    band=np.maximum(.02*abs(ref),abs_tol)
    outside=np.flatnonzero(np.any(abs(a-ref)>band,axis=1))
    settle=0. if not len(outside) else (
        None if outside[-1]==len(a)-1 else float((outside[-1]+1)*TS*1000))
    return dict(q_rise_10_90_ms=rise,settling_ms=settle,d_min_A=float(min(a[:,0])),
                maximum_dq_A=float(max(np.linalg.norm(a,axis=1))),
                terminal_current_A=a[-1].tolist(),abs_tol_A=abs_tol)


def native(row,angle,mode,delayed=False):
    w=row["rpm"]*math.tau/60  # conditional p=1 only, not a matched torque case
    theta0=math.radians(angle)
    ref=np.array([row["display"][k]["center_A"] for k in ("d","q")])
    motor=pmsm.MotorParameters(old.RS,old.LD,old.LQ,old.PSI,1,.001)
    case=SimpleNamespace(w=w,h=TS)
    x=np.zeros(2)
    integral=np.zeros(2)
    states=[]
    prior=np.array(transforms.inverse_park(0.,w*old.PSI,theta0-21*w*TS))
    max_error=0.
    holds=out_count=out_domain=0
    max_m=max_gain=0.
    digest=hashlib.sha256()
    for k in range(80):
        th=theta0+(k-20)*TS*w
        r=ref if k>=20 else np.zeros(2)
        if k>=20:
            states.append(x.copy())
        e=r-x
        # Eq11-inspired rotating flux feed-forward; exact author PI/Ka epoch unknown.
        ff=np.array([-w*old.LQ*x[1],w*(old.LD*x[0]+old.PSI)])
        raw=KP*e+integral+ff
        stationary=np.array(transforms.inverse_park(*raw,th))
        chosen,m,out,gain=modulate(stationary,mode)
        max_m=max(max_m,m)
        out_domain+=int(m>1.)
        out_count+=int(out)
        if chosen is None:
            return dict(status="unsupported_gain_domain_stop",holds=holds,
                        first_stop_tick=k,maximum_M=max_m,out_of_domain_requests=out_domain,
                        metrics=None,trace_sha256=digest.hexdigest())
        max_gain=max(max_gain,abs(gain or 0.))
        duty,recon=old.reconstruct(chosen)
        if (min(duty)<-1e-10 or max(duty)>1+1e-10
                or np.linalg.norm(recon-chosen)>1e-9):
            raise ValueError("nonphysical OVM duty")
        applied=prior if delayed else recon
        # Conditional same-issue error backcalculation, not source proven implementation.
        correction=np.array(transforms.park(*(recon-stationary),th))
        integral+=KI*TS*(e+KA*correction)
        exact=old.reference_step(x,w,th,applied)
        nxt=advance_electrical(case,motor,x.copy(),th/w,*applied,8)
        max_error=max(max_error,float(max(abs(nxt-exact))))
        if max_error>1e-7 or not np.isfinite(nxt).all():
            raise ValueError("native and independent held flow differ")
        digest.update(np.asarray([*x,*r,*raw,*applied,*nxt],dtype="<f8").tobytes())
        x=nxt
        prior=recon
        holds+=1
    states.append(x.copy())
    return dict(status="conditional_complete",holds=holds,rk4_steps=holds*8,
                reference_A=ref.tolist(),maximum_M=max_m,maximum_abs_gain=max_gain,
                out_of_domain_requests=out_domain,hexagon_limited_requests=out_count,
                max_reference_error_A=max_error,
                metrics=[measure(states,ref,a) for a in (.05,.1)],
                trace_sha256=digest.hexdigest())


def replay(pdf):
    plateau=read_fig8(pdf)
    rows=[]
    for p in plateau:
        checks=[feasibility(p,g) for g in (3,5)]
        cases=[]
        for angle in range(0,51,10):
            for mode in MODES:
                result=native(p,angle,mode)
                cases.append(dict(angle_mech_deg=angle,mode=mode,delayed=False,**result))
        # A single clock comparator per operating point at 0°, M.
        cases.append(dict(angle_mech_deg=0,mode="M",delayed=True,**native(p,0,"M",True)))
        rows.append(dict(**p,feasibility=checks,native=cases))
    cases=[x for row in rows for x in row["native"]]
    pooled={}
    for label,mode in (("T","T_radial"),("M","M"),("D","D_capped")):
        chosen=[x for x in cases if x["mode"]==mode and not x["delayed"]]
        metrics={}
        for j,abs_tol in enumerate((.05,.1)):
            terms={}
            for key,target in zip(("q_rise_10_90_ms","settling_ms","d_min_A"),
                                  TABLE[label],strict=True):
                v=[x["metrics"][j][key] for x in chosen if x["metrics"] is not None
                   and x["metrics"][j][key] is not None]
                terms[key]=dict(valid=len(v),total=len(chosen),
                                range=None if not v else [min(v),max(v)],
                                source_reported_range=target)
            metrics[str(abs_tol)]=terms
        pooled[label]=metrics
    # Separate source prose approximate final currents at 3600rpm, ±.5A conditional guard.
    # Both components monotonic in p>=1 on the source stated current sign domain.
    w7=3600*math.tau/60
    fig7_bound=math.hypot(old.RS*6+w7*old.LQ*14.5,
                         old.RS*14.5+w7*(old.PSI-old.LD*7))
    return dict(doi=old.DOI,source_sha256=PDF_SHA,source_license="CC BY 4.0",
                image_sha256=IMAGE_SHA,runner_sha256=sha(Path(__file__).read_bytes()),
                core_pins=PINS,source_table3=TABLE,rows=rows,native_cases=len(cases),
                conditional_pooled_comparison=pooled,
                fig7_prose_current_bounds_A=dict(d=[-7.,-6.],q=[14.5,15.5]),
                fig7_p_ge1_voltage_lower_V=fig7_bound,
                native_holds=sum(x["holds"] for x in cases),
                native_completed=sum(x["status"]=="conditional_complete" for x in cases),
                source_pole_pairs_known=False,source_current_normalization_known=False,
                original_operating_point_confirmed=False,original_paper_acceptance=False,
                independent_hardware=False)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args(argv)
    path=atom.checked_output(a.out,a.pdf.parent,a.verify_only)
    with atom.output_directory(path) as fd:
        raw=(json.dumps(replay(a.pdf),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        atom.checked_output(path,a.pdf.parent,a.verify_only)
        atom.same_parent(path,fd)
        if a.verify_only:
            f=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
            with os.fdopen(f,"rb") as stream:
                info=os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size!=len(raw)
                        or stream.read(len(raw)+1)!=raw):
                    raise ValueError("existing result differs")
            return
        name=".wan-step-stage-"+secrets.token_hex(16)
        stage=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            atom.write_stage(stage,raw)
            atom.checked_output(path,a.pdf.parent,False)
            atom.same_parent(path,fd)
            os.link(name,path.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(name,dir_fd=fd)


if __name__=="__main__":
    main()
