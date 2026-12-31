"""Lu Fig7–9 original display bounds and conditional ideal torque port."""
import argparse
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

from benchmarks import frontier_lu_composite as lu
from benchmarks import jakobeit_stratified as atom
from oeal.models import pmsm

ROOT=Path(__file__).resolve().parents[1]
PINS={
    "benchmarks/frontier_lu_composite.py":
        "3182a6ae96f5f31c470028a38f5e677f43ebad1f13f2d147b4c39b345eec649b",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
PIXELS=(
    "b315cd18df4c4a4d55cbd0a13d2f29b39843d4d2d12c76d8908afc6d5c4f84da",
    "649e1bb05fefda070cdded935a36db0275d47e457817b9cf2850658657bdd74e",
    "559684c4c643bfb11e40b9f980da53bbbe197e2990b4abb9ccd25babcd74499c",
    "144dcf72bd74691a4c24da7d3b8d173b79cbd9a4b92caaba53a1cb1f35d8e228",
)
SIZES=((1022,438),(1181,1374),(1171,1309),(1172,1062))
PAGE2_PNG_SHA="ca56a7e69cf177888dc6447cf4464032611c304fd6ff61864e485078320fc5e0"
PAGE5_PNG_SHA="049ecaa90c66e88cfecee2f698d8f2d3fa4770fff567e8846c9e7ddc8378168d"
# (figure index, method, window x0,x1,y0,y1, color, high y,low y,high value,low value)
INSETS=(
    (1,"PI",(800,1120,230,469),"yellow",(230,469,620.,580.)),
    (1,"composite",(815,1130,1018,1255),"magenta",(1018,1255,620.,580.)),
    (2,"PI",(825,1145,154,395),"magenta",(154,395,4.,2.)),
    (2,"composite",(825,1145,886,1127),"magenta",(886,1127,4.,2.)),
    (3,"PI",(830,1150,10,255),"magenta",(50,214,7.,5.)),
    (3,"composite",(830,1150,619,855),"magenta",(660,824,7.,5.)),
)
SPEED_STEPS=(
    ("PI",400,(250,500,240,447),"yellow",(143,573,600.,0.),83.),
    ("PI",600,(680,950,110,305),"yellow",(143,573,600.,0.),83.),
    ("composite",400,(250,500,1045,1235),"magenta",(930,1360,600.,0.),83.),
    ("composite",600,(680,950,900,1090),"magenta",(930,1360,600.,0.),83.),
)


def check_code():
    for rel,mod in zip(PINS,(lu,atom,pmsm),strict=True):
        p=ROOT/rel
        if (p.resolve()!=p or Path(mod.__file__).resolve()!=p
                or lu.sha(p.read_bytes())!=PINS[rel]):
            raise ValueError("reviewed runtime identity differs: "+rel)
    return lu.sha(Path(__file__).read_bytes())


def decode(pdf):
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        subprocess.run(["pdfimages","-f","4","-l","5","-png",str(pdf),str(p/"fig")],
                       check=True,capture_output=True,timeout=30)
        subprocess.run(["pdftoppm","-f","5","-l","5","-r","180","-png",str(pdf),str(p/"page")],
                       check=True,capture_output=True,timeout=30)
        subprocess.run(["pdftoppm","-f","2","-l","2","-r","180","-png",str(pdf),str(p/"page")],
                       check=True,capture_output=True,timeout=30)
        if lu.sha((p/"page-2.png").read_bytes())!=PAGE2_PNG_SHA:
            raise ValueError("Lu page2 torque equation render differs")
        if lu.sha((p/"page-5.png").read_bytes())!=PAGE5_PNG_SHA:
            raise ValueError("Lu page5 rendered axis annotation differs")
        files=sorted(p.glob("fig-*.png"))
        if len(files)!=len(PIXELS):
            raise ValueError("Lu embedded raster count differs")
        images=[]
        for f,size,digest in zip(files,SIZES,PIXELS,strict=True):
            with Image.open(f) as im:
                rgb=im.convert("RGB")
                if rgb.size!=size or lu.sha(rgb.tobytes())!=digest:
                    raise ValueError("Lu raster identity differs")
                images.append(np.asarray(rgb,dtype=np.int16))
        return images


def mask(a,color,threshold):
    r,g,b=a.transpose(2,0,1)
    if color=="yellow":
        return (r>b+threshold)&(g>b+threshold)
    if color=="magenta":
        return (r>g+threshold)&(b>g+threshold)
    raise ValueError("invalid reviewed stroke")


def calibration(y,axes,aperture=0):
    top,bottom,high,low=axes
    vals=[high-(yy-t)/(b-t)*(high-low)
          for yy in (y-aperture,y+aperture) for t in (top-2,top+2)
          for b in (bottom-2,bottom+2)]
    return [min(vals),max(vals)]


def nominal(y,axes):
    top,bottom,high,low=axes
    return high-(y-top)/(bottom-top)*(high-low)


def inset(a,window,color,axes):
    x0,x1,y0,y1=window
    variants=[]
    for t in (15,30,45):
        yy,xx=np.where(mask(a,color,t)[y0:y1,x0:x1])
        if len(set(xx))<.9*(x1-x0):
            raise ValueError("insufficient visible source stroke")
        variants.append(dict(threshold=t,columns=len(set(xx)),pixels=len(yy),
                             min_y=int(min(yy)+y0),max_y=int(max(yy)+y0),
                             median_y=float(np.median(yy)+y0)))
    top=[z["min_y"] for z in variants]
    bottom=[z["max_y"] for z in variants]
    med=[z["median_y"] for z in variants]
    bounds={}
    for aperture in (4,8):
        highs=[v for y in top for v in calibration(y,axes,aperture)]
        lows=[v for y in bottom for v in calibration(y,axes,aperture)]
        centers=[v for y in med for v in calibration(y,axes,aperture)]
        pp=[max(0,min(highs)-max(lows)),max(highs)-min(lows)]
        bounds[str(aperture)]=dict(visible_high=[min(highs),max(highs)],
              visible_low=[min(lows),max(lows)],median=[min(centers),max(centers)],
              peak_to_peak=pp,half_peak_to_peak=[v/2 for v in pp])
    return dict(window_px=window,color=color,axis_y_values=axes,variants=variants,
                nominal_high=nominal(top[1],axes),nominal_low=nominal(bottom[1],axes),
                nominal_median=nominal(med[1],axes),bounds=bounds)


def display_step(a,window,color,axes,target,px_s):
    d=inset(a,window,color,axes)
    for w in d["bounds"].values():
        w["overshoot_above_target"]=[x-target for x in w["visible_high"]]
    x0,x1,y0,y1=window
    cases=[]
    # Conditional centerline 10-rpm settling from first visible 10% crossing,
    # not a measured command edge or source-defined criterion.
    for threshold in (15,30,45):
        m=mask(a,color,threshold)
        centers=[]
        for x in range(x0,x1):
            yy=np.flatnonzero(m[y0:y1,x])
            centers.append(nominal(float(np.median(yy))+y0,axes) if len(yy) else None)
        first=next((j for j,v in enumerate(centers)
                    if v is not None and v>=target-180),None)
        settle=None
        if first is not None:
            width=math.ceil(.5*px_s)
            for j in range(first,len(centers)-width+1):
                if all(v is not None and abs(v-target)<=10 for v in centers[j:j+width]):
                    settle=(j-first)/px_s
                    break
        cases.append(dict(threshold=threshold,visible_10pct_crossing_px=first+x0
                          if first is not None else None,
                          first_halfsecond_within_10rpm_s=settle))
    d.update(target_rpm=target,conditional_centerline_timing=cases,
             time_origin_is_visible_response_not_command=True)
    return d


def torque_port(iq,idq=0.):
    motor=pmsm.MotorParameters(lu.R,lu.L,lu.L,lu.PSI,lu.P,.001)
    state=pmsm.PMSMState(idq,iq,0.,0.)
    torque=pmsm.electromagnetic_torque(state,motor)
    expected=1.5*lu.P*lu.PSI*iq
    if not math.isclose(torque,expected,abs_tol=1e-12):
        raise ValueError("ideal native torque port disagreement")
    return float(torque)


def torque_compare(i,t):
    a=i["bounds"]["8"]["median"]
    b=t["bounds"]["8"]["median"]
    native=[torque_port(x) for x in a]
    alternate=[torque_port(x*math.sqrt(2)) for x in a]
    literal=[1.5*lu.P*x*(lu.PSI-lu.L*x) for x in a]
    return dict(current_display_median_A=a,torque_display_median_Nm=b,
                conditional_peak_convention_torque_Nm=native,
                hypothetical_RMS_current_torque_Nm=alternate,
                display_median_ratio_not_synchronized_Nm_A=[b[0]/a[1],b[1]/a[0]],
                printed_eq2_first_line_conditional_id0_Nm=literal,
                peak_overlap=not (native[1]<b[0] or b[1]<native[0]),
                hypothetical_RMS_overlap=not (alternate[1]<b[0] or b[1]<alternate[0]),
                independent_native_torque_max_Nm=max(abs(torque_port(x,z)-1.5*lu.P*lu.PSI*x)
                    for x in a for z in (-1.,0.,1.)))


def replay(pdf):
    from PIL import __version__ as pillow_version
    runner=check_code()
    source=lu.source(pdf)
    images=decode(pdf)
    d=[]
    for image,name,window,color,axes in INSETS:
        d.append(dict(figure=image+6,method=name,**inset(images[image],window,color,axes)))
    steps=[dict(method=name,**display_step(images[1],window,color,axes,target,px_s))
           for name,target,window,color,axes,px_s in SPEED_STEPS]
    ports=[dict(method=i["method"],**torque_compare(i,t))
           for i,t in zip(d[2:4],d[4:6],strict=True)]
    return dict(doi=lu.DOI,source_pdf_sha256=lu.PDF_SHA,source_license="CC BY-NC-ND 4.0",
                source_table=source,decoded_RGB_hashes=PIXELS,page5_png_sha256=PAGE5_PNG_SHA,
                page2_png_sha256=PAGE2_PNG_SHA,
                source_eq2_first_line_differs_from_second_at_nonzero_iq=True,
                runner_sha256=runner,core_pins=PINS,runtime=dict(python=platform.python_version(),
                    numpy=np.__version__,pillow=pillow_version),insets=d,speed_steps=steps,
                ideal_torque_ports=ports,ideal_torque_coefficient_Nm_A=1.5*lu.P*lu.PSI,
                original_current_torque_sampling_synchronized=False,
                source_torque_measurement_or_computation_unknown=True,
                original_settling_threshold_unknown=True,source_original_controller_reproduced=False,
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
        name=".lu-display-stage-"+secrets.token_hex(16)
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
