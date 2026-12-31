"""Ortatepe resistance display and constant-R electrical held-voltage sensitivity."""
import argparse
import cmath
import json
import math
import os
import platform
import secrets
import stat
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import frontier_ortatepe_srls as ort
from benchmarks import jakobeit_stratified as atom
from oeal.models import pmsm

ROOT=Path(__file__).resolve().parents[1]
PINS={
    "benchmarks/frontier_ortatepe_srls.py":
        "fe336c23be426ac24c54a60d5fd93a3acb27f8f9fc88190244a1f91d472bf373",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
PIXELS=(
    "2031cd8ad5b2f28898199e900e7184f7f28f98eb4d9dcc05401009d8e3783bbb",
    "d5df3c8a6de312db1dada447ebebb254a525754f9b2dfd29e32228d81bc53e8e",
    "73cac67449e1f08702c2423a1694bf2e5afd90d44723a9f15d504d206db28340",
    "db2ba8f02ed696b8f75cc201a802b4deb2ccca7ee7cdae57da73ab386dbd595b",
    "b76b502838625d9dc002b192662c2c9ad9a9cb940c5033c5d27fdb81bd6498ea",
)
SIZES=((1118,670),(1118,670),(1117,670),(1117,670),(1215,635))
PARAMETERS=("resistance","d_inductance","q_inductance","flux")
# Scope panel channels have separate offset/scaling; only within-channel display moves.
SCOPE_WINDOWS=((135,200),(800,920))
THERMAL_X=(186,268,350,432,514,596,678,761,843,925,1007,1089,1171)
THERMAL_RESISTANCES=(.154,.234)
TS=ort.TS


def check_code():
    for rel,mod in zip(PINS,(ort,atom,pmsm),strict=True):
        p=ROOT/rel
        if (p.resolve()!=p or Path(mod.__file__).resolve()!=p
                or ort.sha(p.read_bytes())!=PINS[rel]):
            raise ValueError("reviewed core identity differs: "+rel)
    return ort.sha(Path(__file__).read_bytes())


def decode(pdf):
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        subprocess.run(["pdfimages","-f","9","-l","11","-png",str(pdf),str(p/"fig")],
                       check=True,capture_output=True,timeout=30)
        files=sorted(p.glob("fig-*.png"))
        if len(files)!=5:
            raise ValueError("SRLS figure inventory differs")
        images=[]
        for f,size,digest in zip(files,SIZES,PIXELS,strict=True):
            with Image.open(f) as im:
                rgb=im.convert("RGB")
                if rgb.size!=size or ort.sha(rgb.tobytes())!=digest:
                    raise ValueError("SRLS decoded figure differs")
                images.append(np.asarray(rgb,dtype=np.int16))
        return images


def scope_window(a,color,x):
    y0,y1=80,285
    r,g,b=a.transpose(2,0,1)
    variants=[]
    for threshold in (25,30,40):
        mask=((r>g+threshold)&(r>b+threshold) if color=="red_estimate" else
              (b>r+threshold)&(b>g+threshold))
        yy,xx=np.where(mask[y0:y1,x[0]:x[1]])
        if len(yy):
            variants.append(dict(threshold=threshold,pixels=len(yy),columns=len(set(xx)),
                                 median_y=float(np.median(yy)+y0)))
    if len(variants)!=3 or min(z["columns"] for z in variants)<.25*(x[1]-x[0]):
        return dict(status="insufficient_visible_color",variants=variants)
    # Aperture across thresholds; no actual calibrated parameter units or startup time.
    ys=[z["median_y"] for z in variants]
    return dict(status="visible_color_only",median_y_interval=[min(ys)-4,max(ys)+4],
                variants=variants)


def scope(a,parameter):
    d={}
    for color in ("red_estimate","blue_reference"):
        first,late=[scope_window(a,color,x) for x in SCOPE_WINDOWS]
        shift=None
        if first["status"]==late["status"]=="visible_color_only":
            lo,hi=first["median_y_interval"]
            lo2,hi2=late["median_y_interval"]
            # Pixel shift, positive downward. Approximate grid 70 px/div, not true parameter.
            shift=[(lo2-hi)/70,(hi2-lo)/70]
        d[color]=dict(early=first,late=late,late_minus_early_display_divisions=shift)
    return dict(parameter=parameter,horizontal_s_per_div=.5,
                displayed_channel_V_per_div=.5,view_duration_s=6.,
                absolute_parameter_scale_unknown=True,trigger_time_origin_unknown=True,
                channels=d)


def ohm(y):
    return .24-(y-75)*.1/440


def resistance_marker(a,x,color):
    r,g,b=a.transpose(2,0,1)
    v=[]
    for t in (25,30,35):
        mask=((b>r+t)&(g>r+15)&(b>g+5) if color=="blue_reference" else
              (r>b+50)&(g>b+20)&(r>g+t-10))
        yy,xx=np.where(mask[76:516,x-5:x+6])
        if len(yy):
            v.append(dict(threshold=t,pixels=len(yy),columns=len(set(xx)),
                          low_y=int(min(yy)+76),high_y=int(max(yy)+76),
                          median_y=float(np.median(yy)+76)))
    if not v:
        return dict(status="color_occluded_or_missing",variants=[])
    # Do not turn a partially occluded marker into a center reading.
    if (len(v)!=3 or min(z["pixels"] for z in v)<120
            or min(z["high_y"]-z["low_y"] for z in v)<12):
        return dict(status="partial_visible_ink_not_center",variants=v)
    lo=min(z["median_y"] for z in v)-4
    hi=max(z["median_y"] for z in v)+4
    corners=[.24-(y-top)*.1/(bottom-top)
             for y in (lo,hi) for top in (74,76) for bottom in (514,516)]
    return dict(status="readable_center",variants=v,center_Ohm=ohm(v[1]["median_y"]),
                interval_Ohm=[min(corners),max(corners)])


def resistance_chart(a):
    rows=[]
    for n,x in enumerate(THERMAL_X):
        b=resistance_marker(a,x,"blue_reference")
        e=resistance_marker(a,x,"orange_estimate")
        delta=None
        if b["status"]==e["status"]=="readable_center":
            delta=dict(center_Ohm=e["center_Ohm"]-b["center_Ohm"],
                       interval_Ohm=[e["interval_Ohm"][0]-b["interval_Ohm"][1],
                                     e["interval_Ohm"][1]-b["interval_Ohm"][0]])
        rows.append(dict(minutes=n*30,blue_reference=b,orange_estimate=e,delta=delta))
    for item,target in ((rows[0],THERMAL_RESISTANCES[0]),(rows[-1],THERMAL_RESISTANCES[1])):
        bounds=item["blue_reference"]["interval_Ohm"]
        if not bounds[0]<=target<=bounds[1]:
            raise ValueError("source narrative thermal endpoint outside visible aperture")
    return dict(caption_conflicts_with_resistance_axis=True,
                source_narrative_R_Ohm=THERMAL_RESISTANCES,
                source_minutes=360,rows=rows,paired_readable_centers=sum(x["delta"] is not None
                                                                     for x in rows))


def hold(rpm,iq,actual_r,command_r,steps=600):
    if (rpm not in (200,500) or iq not in (1.,2.,4.) or actual_r not in THERMAL_RESISTANCES
            or command_r not in THERMAL_RESISTANCES or not 1<=steps<=600):
        raise ValueError("invalid bounded thermal voltage hypothesis")
    speed=rpm*math.tau/60
    w=ort.P*speed
    mot=pmsm.MotorParameters(actual_r,ort.L,ort.L,ort.PSI,ort.P,.001)
    initial=1j*iq
    i=initial
    u=command_r*initial+1j*w*(ort.L*initial+ort.PSI)
    if abs(u)>ort.VDC/math.sqrt(3):
        raise ValueError("conditional voltage circle exceeded")
    lam=-actual_r/ort.L-1j*w
    ex=cmath.exp(lam*TS)
    parity=0.
    max_i=abs(i)
    for _ in range(steps):
        exact=ex*i+(u-1j*w*ort.PSI)/ort.L*(ex-1)/lam
        def f(z):
            d=pmsm.state_derivative(pmsm.PMSMState(z.real,z.imag,speed,0.),
                                   pmsm.PMSMInput(u.real,u.imag,0.),mot)
            return complex(d.id_a,d.iq_a)
        h=TS/4
        for _ in range(4):
            a=f(i)
            b=f(i+h*a/2)
            c=f(i+h*b/2)
            d=f(i+h*c)
            i+=h*(a+2*b+2*c+d)/6
        parity=max(parity,abs(i-exact))
        max_i=max(max_i,abs(i))
        if not math.isfinite(abs(i)) or max_i>8:
            raise ValueError("conditional current domain exceeded")
    equilibrium=-(u-1j*w*ort.PSI)/ort.L/lam
    return dict(rpm=rpm,reference_q_A=iq,actual_R_Ohm=actual_r,command_R_Ohm=command_r,
                holds=steps,native_RK4_steps=4*steps,command_V=abs(u),
                max_current_A=max_i,voltage_resistive_mismatch_V=(command_r-actual_r)*iq,
                terminal_current_A=[i.real,i.imag],terminal_error_A=abs(i-initial),
                equilibrium_A=[equilibrium.real,equilibrium.imag],
                terminal_equilibrium_error_A=abs(i-equilibrium),independent_local_error_A=parity)


def replay(pdf):
    from PIL import __version__ as pillow_version
    runner=check_code()
    source=ort.source(pdf)
    images=decode(pdf)
    display=[scope(a,p) for a,p in zip(images[:4],PARAMETERS,strict=True)]
    chart=resistance_chart(images[4])
    rows=[hold(rpm,iq,a,b) for rpm in (200,500) for iq in (1.,2.,4.)
          for a in THERMAL_RESISTANCES for b in THERMAL_RESISTANCES]
    return dict(doi=ort.DOI,source_pdf_sha256=ort.PDF_SHA,source_license="CC BY-SA 4.0",
                source_table=source,decoded_RGB_hashes=PIXELS,runner_sha256=runner,
                runner_entry="benchmarks/ortatepe_resistance_display.py",core_pins=PINS,
                runtime=dict(python=platform.python_version(),numpy=np.__version__,
                             pillow=pillow_version),
                scope_displays=display,thermal_display=chart,conditional_native_rows=rows,
                conditional_fixed_speed_no_thermal_model=True,source_temperature_unknown=True,
                source_original_RLS_trajectory_reproduced=False,
                source_scientific_acceptance=False,independent_hardware=False)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    args=p.parse_args(argv)
    path=atom.checked_output(args.out,args.pdf.parent,args.verify_only)
    with atom.output_directory(path) as fd:
        r=replay(args.pdf)
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        atom.checked_output(path,args.pdf.parent,args.verify_only)
        atom.same_parent(path,fd)
        if args.verify_only:
            f=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
            with os.fdopen(f,"rb") as stream:
                info=os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size!=len(raw)
                        or stream.read(len(raw)+1)!=raw):
                    raise ValueError("existing result differs")
            return
        name=".ortatepe-display-stage-"+secrets.token_hex(16)
        stage=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            atom.write_stage(stage,raw)
            atom.checked_output(path,args.pdf.parent,False)
            atom.same_parent(path,fd)
            os.link(name,path.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(name,dir_fd=fd)


if __name__=="__main__":
    main()
