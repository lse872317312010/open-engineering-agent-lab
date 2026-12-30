"""Lu et al. composite speed regulator and deadbeat current-source audit."""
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

DOI="10.1587/elex.23.20260124"
PDF_SHA="f2b8ce09094c5f723f27f030af0c07c84e6c5ee876ffaf722c3a71a78b864de9"
PDF_BYTES=974061
RENDER3_SHA="ad234dbb5242d24a606e854ab99bce5a7effffdf59675a0b80728d53674987c3"
RENDER4_SHA="f7c2e658c04aa852db635ebe06df3356c735e7883a6f70256b5c99839ae298a8"
CORE_PINS={
    "src/oeal/algorithm_model.py":"4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":"811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/models/pmsm.py":"494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
ROOT=Path(__file__).resolve().parents[1]
R,L,PSI,P=2.857,.0085,.175,4
TEXT=(
    "Source Eq5/10 forward Euler electrical-speed PMSM and its one-step "
    "deadbeat inverse. Eq1 includes pole pair again although speed is "
    "defined electrical; Eq4 q derivative omits q voltage. Eq11 is bilinear "
    "mapped second-order band-pass, zero DC response. Figure4 subtracts "
    "the band-pass branch before voltage normalization; proportional gain "
    "and normalization values and actual sample period unreported."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def page_render(raw,page,digest):
    data=subprocess.run(["pdftoppm","-f",str(page),"-l",str(page),"-r","180","-"],
                        input=raw,capture_output=True,check=True,timeout=15).stdout
    if sha(data)!=digest:
        raise ValueError("Lu source page render differs")
    head,sz,maxval,pixels=data.split(b"\n",3)
    if (head,sz,maxval)!=(b"P6",b"1488 2106",b"255") or len(pixels)!=1488*2106*3:
        raise ValueError("Lu source PPM dimensions differ")
    return pixels


def source(path):
    p=Path(path).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("exact unlinked Lu PDF required")
    raw=p.read_bytes()
    if sha(raw)!=PDF_SHA:
        raise ValueError("wrong Lu PDF identity")
    pages=subprocess.run(["pdftotext","-layout","-","-"],input=raw,
                         capture_output=True,check=True,timeout=15).stdout.decode().split("\f")
    if len(pages)!=7 or not all(x in pages[3] for x in ("+16 r/min","−16 r/min","+8 r/min",
            "−10 r/min","0.6 seconds","0.3 seconds","0.7 A","0.4 A","0 Nm to 6 Nm")):
        raise ValueError("Lu source performance prose differs")
    # Source Table I is image-only; exact local page pin binds manual numerical
    # read of the original. No source/derivative image output under NC-ND.
    page_render(raw,4,RENDER4_SHA)
    pix=page_render(raw,3,RENDER3_SHA)
    # Fig3 reviewed log-x frame [911,1291], zero-dB y=504, -30dB y=665.
    # Use unambiguous color masks, ±2 px stroke and ±1 px axes calibration.
    rows=[]
    for col in (950,1037,1165,1250):
        for name,k in (("red",2.),("blue",1.4),("green",.8)):
            ys=[]
            for y in range(470,666):
                at=(1488*y+col)*3
                a,b,d=pix[at:at+3]
                match=(a>b+40 and a>d+40 if name=="red" else
                       d>a+40 and d>b+15 if name=="blue" else b>a+30 and b>d+30)
                if match:
                    ys.append(y)
            if not ys or max(ys)-min(ys)>5:
                raise ValueError("Lu ambiguous display stroke")
            freq=[10**(1+3*(col-912)/382),10**(1+3*(col-910)/378)]
            dy_low=min(ys)-2-505
            dy_high=max(ys)+2-503
            db=[-30*dy_high/159,-30*dy_low/163]
            rows.append(dict(column_px=col,stroke=name,k=k,stroke_y=[min(ys),max(ys)],
                             frequency_rad_s=freq,display_db=db))
    return dict(render3_sha=RENDER3_SHA,render4_sha=RENDER4_SHA,
        table1_manual=dict(rated_voltage_v=380.,r_ohm=R,l_h=L,pole_pairs=P,
                           flux_wb=PSI,rated_rpm=2500,rated_torque_nm=15.),
        source_speed_sequence_rpm=[200,400,600],source_speed_fluctuation_rpm=[[-16,16],[-10,8]],
        source_settling_s=[.6,.3],source_q_ripple_a=[.7,.4],
        source_load_step_nm=[0,6],source_display=rows)


def model():
    h=sha(TEXT.encode())
    s=verify_source(dict(schema="oeal.paper-source/1",citation=DOI,
        source_kind="transcription",source_sha256=h,extractor="utf8",
        pages=[dict(page=1,text=TEXT,sha256=h)]))
    a=dict(page=1,start=0,end=len(TEXT),sha256=h)
    expr={"vd":"(r-l/ts)*idc-l*w*iq+l/ts*refd",
          "vq":"(r-l/ts)*iq+l*w*idc+w*psi+l/ts*refq",
          "id_next":"idc+ts*(vdin-r*idc+l*w*iq)/l",
          "iq_next":"iq+ts*(vqin-r*iq-l*w*idc-w*psi)/l",
          "iq_missing_voltage":"iq+ts*(-r*iq-l*w*idc-w*psi)/l",
          "filter":"b0*x+b2*x2-a1*y1-a2*y2"}
    return compile_model(dict(schema="oeal.algorithm-spec/1",id="lu-composite",
        source_sha256=h,period_s=.0001,assumptions=[
            "Numeric SI ports, declared assumed timing not source.",
            "Bilinear filter coefficients externally calculated; no source speed loop."],
        inputs={k:"1" for k in ("r","l","ts","idc","iq","w","refd","refq","psi",
                                "vdin","vqin","b0","b2","a1","a2","x","x2","y1","y2")},
        parameters={},states={},updates={},equations=[dict(name=k,expr=v,unit="1",anchor=a)
            for k,v in expr.items()],outputs={k:k for k in expr}),s)


def ev(m, **kw):
    d=dict.fromkeys(("idc","iq","w","refd","refq","vdin","vqin","b0","b2",
                     "a1","a2","x","x2","y1","y2"),0.)
    return m.step(d|dict(r=R,l=L,psi=PSI,ts=.0001)|kw)["outputs"]


def coeff(k,w,ts):
    if k<=0 or w<=0 or ts<=0:
        raise ValueError("invalid band-pass design")
    a=2/ts
    den=a*a+k*w*a+w*w
    return k*w*a/den,-k*w*a/den,2*(w*w-a*a)/den,(a*a-k*w*a+w*w)/den


def response(k,w,ts,freq):
    b0,b2,a1,a2=coeff(k,w,ts)
    if freq<0 or freq>=math.pi/ts:
        raise ValueError("frequency outside Nyquist interval")
    u=cmath.exp(-1j*freq*ts)
    return (b0+b2*u*u)/(1+a1*u+a2*u*u)


def filter_audit(m,display):
    rows=[]
    w=math.tau*50
    ts=.0001
    for k in (.5,.8,1.4,1.414,2.):
        b0,b2,a1,a2=coeff(k,w,ts)
        peak=2/ts*math.atan(w*ts/2)
        # Digital pole magnitudes independent quadratic roots.
        disc=cmath.sqrt(a1*a1-4*a2)
        poles=[(-a1+disc)/2,(-a1-disc)/2]
        err=0.
        for freq in (20.,100.,peak,1000.):
            q=2j/ts*math.tan(freq*ts/2)
            expected=k*w*q/(q*q+k*w*q+w*w)
            err=max(err,abs(response(k,w,ts,freq)-expected))
        # Step through generated scalar filter, preserve DC rejection and
        # transient peak, not claim source whole-loop step overshoot.
        y1=y2=x2=x1=0.
        vals=[]
        for _ in range(2000):
            y=ev(m,b0=b0,b2=b2,a1=a1,a2=a2,x=1.,x2=x2,y1=y1,y2=y2)["filter"]
            vals.append(y)
            x2,x1=x1,1.
            y2,y1=y1,y
        rows.append(dict(k=k,peak_frequency_rad_s=peak,peak_gain=abs(response(k,w,ts,peak)),
                         dc_gain=abs(response(k,w,ts,0.)),max_pole=max(map(abs,poles)),
                         transfer_reference_max=err,step_transient_peak=max(vals),
                         step_terminal=vals[-1]))
    comparisons=[]
    for a in display:
        db=[]
        for freq in a["frequency_rad_s"]:
            db.append(20*math.log10(abs(response(a["k"],w,ts,freq))))
        lo,hi=min(db),max(db)
        comparisons.append(a|dict(conditional_db=[lo,hi],
            overlap=max(lo,a["display_db"][0])<=min(hi,a["display_db"][1])))
    # At a common plotted frequency and a shared omega/Ts, Eq11 implies
    # |H|^2=1/(1+(X/k)^2). Infer X from each color display interval without
    # fixing either unknown omega or Ts, preserving incompatibility.
    shared=[]
    for col in (950,1037,1165,1250):
        bands=[]
        for a in display:
            if a["column_px"]!=col:
                continue
            low,high=a["display_db"]
            bands.append([a["k"]*math.sqrt(10**(-high/10)-1),
                          a["k"]*math.sqrt(10**(-low/10)-1)])
        shared.append(dict(column_px=col,shared_shape_intervals=bands,
                           common_parameter_overlap=max(v[0] for v in bands)<=
                                                    min(v[1] for v in bands)))
    return dict(assumed_omega_rad_s=w,assumed_ts_s=ts,rows=rows,comparisons=comparisons,
                shared_shape_checks=shared,finite_dc_gain_load_error_possible=True)


def current(m):
    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
    motor=MotorParameters(R,L,L,PSI,P,.01)
    rows=[]
    for rpm in (200.,400.,600.):
        wm=rpm*math.tau/60
        w=P*wm
        for ts in (50e-6,100e-6,200e-6):
            for label in ("electrical_correct","double_p_literal"):
                z0=1j*2.
                target=z0+.1+.25j
                we=w if label=="electrical_correct" else P*w
                out=ev(m,idc=z0.real,iq=z0.imag,w=we,refd=target.real,refq=target.imag,ts=ts)
                v=complex(out["vd"],out["vq"])
                # Rated 380 V is not a source DC bus value. Keep 200 V cap
                # strictly hypothetical, reject out-of-scope commands.
                if abs(v)>200:
                    rows.append(dict(rpm=rpm,ts_s=ts,branch=label,rejected=True,
                                     command_v=abs(v)))
                    continue
                independent=R*z0+L*(target-z0)/ts+1j*we*(L*z0+PSI)
                q=ev(m,idc=z0.real,iq=z0.imag,w=w,vdin=v.real,vqin=v.imag,ts=ts)
                euler=complex(q["id_next"],q["iq_next"])
                z=z0
                def slope(z,wm=wm,v=v):
                    d=state_derivative(PMSMState(z.real,z.imag,wm,0.),
                                       PMSMInput(v.real,v.imag,0.),motor)
                    return complex(d.id_a,d.iq_a)
                h=ts/8
                for _ in range(8):
                    a=slope(z)
                    b=slope(z+h*a/2)
                    c=slope(z+h*b/2)
                    d=slope(z+h*c)
                    z+=h*(a+2*b+2*c+d)/6
                lam=-R/L-1j*w
                exact=cmath.exp(lam*ts)*z0+(v-1j*w*PSI)/L*(cmath.exp(lam*ts)-1)/lam
                # Previous equilibrium command held for one tick while target
                # changes: ideal stale current remains z0, not instant target.
                rows.append(dict(rpm=rpm,ts_s=ts,branch=label,rejected=False,command_v=abs(v),
                    compiler_voltage_reference_v=abs(v-independent),
                    native_exact_reference_a=abs(z-exact),euler_target_error_a=abs(euler-target),
                    native_target_error_a=abs(z-target),stale_equilibrium_target_error_a=abs(z0-target),
                    missing_q_input_euler_error_a=abs(q["iq_missing_voltage"]-target.imag)))
    return dict(rows=rows,native_holds=sum(not a["rejected"] for a in rows),
                native_substeps=8*sum(not a["rejected"] for a in rows))


def verify_core():
    for name,digest in CORE_PINS.items():
        p=ROOT/name
        if p.resolve()!=p or not p.is_file() or sha(p.read_bytes())!=digest:
            raise ValueError("Lu reviewed core identity differs: "+name)
    # Reject imports from another checkout, even if local pins exist.
    from oeal.models import pmsm
    if any(Path(fn.__code__.co_filename).resolve()!=ROOT/name for fn,name in (
            (compile_model,"src/oeal/algorithm_model.py"),
            (verify_source,"src/oeal/paper_source.py"),
            (pmsm.state_derivative,"src/oeal/models/pmsm.py"))):
        raise ValueError("Lu reviewed core import location differs")
    return dict(CORE_PINS)


def run(pdf):
    s=source(pdf)
    pins=verify_core()
    m=model()
    return dict(doi=DOI,source_pdf_sha256=PDF_SHA,source_license="CC BY-NC-ND 4.0",
                code_sha256=sha(Path(__file__).read_bytes()),core_sha256=pins,source=s,
                filter=filter_audit(m,s["source_display"]),native=current(m),
                source_raw_rows=0,source_speed_loop_reproduced=False,
                scientific_acceptance=False,hardware_acceptance=False)


@contextmanager
def output_directory(path):
    """Pin an existing real directory by descriptor, refusing linked ancestors."""
    p=Path(path).absolute()
    if ".." in p.parts or not p.name:
        raise ValueError("Lu output requires a normalized fresh file path")
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
    fd=os.open(p.anchor,flags)
    try:
        for part in p.parent.parts[1:]:
            sub=os.open(part,flags,dir_fd=fd)
            os.close(fd)
            fd=sub
        yield p,fd
    finally:
        os.close(fd)


def require_fresh(fd,name):
    try:
        os.stat(name,dir_fd=fd,follow_symlinks=False)
    except FileNotFoundError:
        return
    raise FileExistsError("Lu output already exists (including links)")


def publish(pdf,output):
    # Keep the same actual directory open for preflight, computation and
    # publication. Destination cannot alias an existing input inode.
    with output_directory(output) as (p,fd):
        require_fresh(fd,p.name)
        raw=(json.dumps(run(pdf),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        tmp=".lu-stage-"+secrets.token_hex(16)
        stage=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,
                      0o600,dir_fd=fd)
        try:
            with os.fdopen(stage,"wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            # Refuse replacement/rename of the parent observed during run.
            with output_directory(p) as (_,check):
                a,b=os.fstat(fd),os.fstat(check)
                if (a.st_dev,a.st_ino)!=(b.st_dev,b.st_ino):
                    raise ValueError("Lu output parent changed")
                # Atomic no-replace: even a late competing file/symlink
                # causes EEXIST, and no incomplete final file is visible.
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
