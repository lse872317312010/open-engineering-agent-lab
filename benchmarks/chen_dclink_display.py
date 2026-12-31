"""Chen DC-link Fig16–19 finite display and denominator consistency audit."""
import argparse
import json
import os
import platform
import secrets
import stat
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import chen_dclink_deadtime as chen
from benchmarks import jakobeit_stratified as atom

ROOT=Path(__file__).resolve().parents[1]
SOURCE_SHA="dc7fdb2eeed5f9d58f969b9d6a0a9ce015e873542d2a68313226a48623f45ffe"
SOURCE_BYTES=6556756
CHEN_CODE_SHA="c308fd5a844e7dc8f7355e86a492e354953f4e27fe192e8db12d126881b42a78"
PAGES={
    16:"689a6680b2bffba1c8883a6d669fe10ac093e33b697133f2a006183baae82fd5",
    17:"b0c29d6dacb7efdff604311798a470d843a81fc695128c3979b477a43c90254e",
}
# Plot calibrations: p, first/last marker x, crop y span, top/low axis y/value.
# Exclusion rectangles are source chart legends/maximum text, not chosen by residual.
PLOTS={
    16:{
        "current":(16,245,846,1488,1797,(1488,1796,14.,-2.),[(480,807,1704,1785)]),
        "error":(16,973,1569,1488,1795,(1489,1794,.3,-.6),[(1247,1571,1481,1544)]),
        "relative":(16,1697,2296,1488,1798,(1509,1795,4.,-10.),
                    [(1697,1842,1528,1547),(1950,2277,1488,1550),(1698,1842,1750,1765)]),
    },
    17:{
        "current":(17,236,837,546,854,(556,831,22.,-2.),[(516,841,752,835)]),
        "error":(17,971,1569,546,852,(546,851,.6,-1.),[(1230,1555,549,613)]),
        "relative":(17,1701,2297,545,854,(545,851,5.,-13.),
                    [(1940,2266,545,605),(2165,2304,646,657),(1703,1826,813,827)]),
    },
    18:{
        "current":(17,243,843,1229,1538,(1229,1537,30.,-6.),[(504,829,1440,1521)]),
        "error":(17,962,1563,1232,1537,(1244,1536,.5,-1.6),[(1214,1541,1232,1297)]),
        "relative":(17,1693,2283,1231,1537,(1232,1535,4.,-20.),
                    [(2158,2295,1315,1327),(1697,1822,1493,1508),(2000,2289,1411,1474)]),
    },
    19:{
        "current":(17,250,852,2214,2533,(2214,2532,4.,-4.),[(661,841,2483,2527)]),
        "error":(17,983,1621,2222,2535,(2244,2511,.03,-.03),[]),
        "relative":(17,1729,2274,2240,2526,(2240,2524,3.,-3.),[]),
    },
}
CLAIMS={16:{"blue":1.89,"red":7.51,"black_label":1.74},
        17:{"blue":2.04,"red":10.33,"black_label":2.33},
        18:{"blue":1.99,"red":16.21,"black_label":1.72},19:{"red_limit":2.}}


def check_code():
    pins={
      "benchmarks/chen_dclink_deadtime.py": CHEN_CODE_SHA,
      "benchmarks/jakobeit_stratified.py":
          "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    }
    for key,mod in zip(pins,(chen,atom),strict=True):
        p=ROOT/key
        if p.resolve()!=p or Path(mod.__file__).resolve()!=p or chen.sha(p.read_bytes())!=pins[key]:
            raise ValueError("reviewed source/dependency identity differs")
    return chen.sha(Path(__file__).read_bytes()),pins


def source(pdf):
    p=Path(pdf).absolute()
    if (p.resolve()!=p or not p.is_file() or p.stat().st_size!=SOURCE_BYTES
            or chen.sha(p.read_bytes())!=SOURCE_SHA):
        raise ValueError("exact unlinked Chen PDF required")
    raw=subprocess.run(["pdftotext","-layout","-","-"],input=p.read_bytes(),
                       check=True,capture_output=True,timeout=30).stdout.decode()
    if not all(x in raw for x in ("1.89%","2.04%","1.99%","7.51%","16.21%","−10 N·m to 10 N·m")):
        raise ValueError("Chen source prose differs")
    return p


def decode(pdf):
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        subprocess.run(["pdftoppm","-f","16","-l","17","-r","300","-png",str(pdf),str(root/"p")],
                       check=True,capture_output=True,timeout=30)
        out={}
        for page,h in PAGES.items():
            p=root/f"p-{page}.png"
            if chen.sha(p.read_bytes())!=h:
                raise ValueError("reviewed rendered page differs")
            with Image.open(p) as im:
                if im.size!=(2481,3508):
                    raise ValueError("Chen page dimensions differ")
                out[page]=np.asarray(im.convert("RGB"),dtype=np.int16)
        return out


def color_mask(a,c,t):
    r,g,b=a.transpose(2,0,1)
    if c=="blue":
        return (b>r+t)&(b>g+t)
    if c=="red":
        return (r>b+t)&(r>g+t)
    if c=="green":
        return (g>b+t)&(g>r+t)
    raise ValueError("unreviewed color")


def candidates(mask,x,y0,y1,exclusions,thick):
    lo,hi=x-9,x+10
    m=mask[y0:y1,lo:hi].copy()
    for a,b,c,d in exclusions:
        aa,bb=max(a,lo),min(b,hi)
        cc,dd=max(c,y0),min(d,y1)
        if aa<bb and cc<dd:
            m[cc-y0:dd-y0,aa-lo:bb-lo]=False
    # Reject thin dashed guide/link strokes. Relative small markers get 3-row support.
    n=thick//2
    w=m[n:len(m)-n].copy()
    for k in range(thick):
        w &= m[k:k+len(w)]
    yy,xx=np.where(w)
    rows=sorted(set(yy))
    groups=[]
    for y in rows:
        if not groups or y>groups[-1][-1]+2:
            groups.append([y])
        else:
            groups[-1].append(y)
    out=[]
    for g in groups:
        which=np.isin(yy,g)
        if int(np.sum(which))>=3 and len(set(xx[which]))>=2:
            out.append(dict(center_y=float(np.median(yy[which])+y0+n),
                            thick_pixels=int(np.sum(which))))
    return out


def calibrate(y,axis,ap=3):
    top,bot,high,low=axis
    corners=[high-(v-t)*(high-low)/(b-t) for v in (y-ap,y+ap)
             for t in (top-1,top+1) for b in (bot-1,bot+1)]
    return [min(corners),max(corners)]


def plot_read(images,figure,kind,colors,indices):
    page,x0,xn,y0,y1,axis,exclusions=PLOTS[figure][kind]
    n=21 if figure<19 else 11
    rows={}
    for c in colors:
        masks=[color_mask(images[page],c,t) for t in (60,75,90)]
        data=[]
        for i in indices:
            x=round(x0+(xn-x0)*i/(n-1))
            v=[]
            for threshold,m in zip((60,75,90),masks,strict=True):
                found=candidates(m,x,y0,y1,exclusions,3 if figure==19 and kind=="relative" else 5)
                v.append(dict(threshold=threshold,candidates=found))
            selected=[]
            for branch in v:
                f=sorted(branch["candidates"],key=lambda z:-z["thick_pixels"])
                # A distinct second candidate means ambiguous; no selection by expected value.
                if not f or (len(f)>1 and f[0]["thick_pixels"]<2*f[1]["thick_pixels"]):
                    break
                selected.append(f[0]["center_y"])
            r=dict(anchor=i,torque_nominal_label_Nm=(4*i if figure<19 else -10+2*i),
                   x_px=x,variants=v,status="occluded_or_ambiguous")
            if len(selected)==3 and max(selected)-min(selected)<=5:
                ints=[z for yy in selected for z in calibrate(yy,axis)]
                r.update(status="readable_colored_marker",display_interval=[min(ints),max(ints)],
                         representative=axis[2]-(selected[1]-axis[0])*
                         (axis[2]-axis[3])/(axis[1]-axis[0]))
            data.append(r)
        rows[c]=data
    return rows


def absbounds(a):
    return [0 if a[0]<=0<=a[1] else min(abs(x) for x in a),max(abs(x) for x in a)]


def maximum(rows):
    b=[absbounds(a["display_interval"]) for a in rows if a["status"]=="readable_colored_marker"]
    return dict(total_anchors=len(rows),readable=len(b),unreadable=len(rows)-len(b),
                maximum_readable_abs_interval=[max(x[0] for x in b),max(x[1] for x in b)]
                if b else None)


def denom_ratio(error,denom,signed=True):
    if denom[0]<=0<=denom[1]:
        return None
    d=denom if signed else absbounds(denom)
    if min(abs(x) for x in denom)<.1:
        return None
    z=[100*e/x for e in error for x in d]
    return [min(z),max(z)]


def overlap(a,b):
    return None if a is None else not (a[0]>b[1] or b[0]>a[1])


def denominator_cases(current,error,relative,figure):
    # Cross-chart values aligned by nominal display anchor only, not synchronized samples.
    out=[]
    for c in ("blue","red") if figure<19 else ("blue",):
        er=error[c] if figure<19 else error["red"]
        rr=relative[c] if figure<19 else relative["red"]
        for a,b in zip(current[c],er,strict=True):
            k=a["anchor"]
            rel=next(x for x in rr if x["anchor"]==k)
            row=dict(series=c,anchor=k,status="unreadable_cross_chart")
            if all(x["status"]=="readable_colored_marker" for x in (a,b,rel)):
                ci,ei,ri=(x["display_interval"] for x in (a,b,rel))
                # If error = estimator-minus-reference, this is a candidate derived reference.
                ref=[ci[0]-ei[1],ci[1]-ei[0]]
                ratios={name:denom_ratio(ei,d,signed) for name,d,signed in (
                    ("derived_reference_signed",ref,True),("derived_reference_abs",ref,False),
                    ("estimate_signed",ci,True),("estimate_abs",ci,False))}
                row.update(status="conditional_cross_chart",estimate_interval_A=ci,
                           signed_error_interval_A=ei,relative_display_interval_percent=ri,
                           derived_reference_interval_A=ref,conditional_ratio_intervals=ratios,
                           ratio_overlaps={k:overlap(v,ri) for k,v in ratios.items()})
            out.append(row)
    return out


def derived_reference_agreement(rows):
    # Both intervals depend on the assumed signed-error convention, not green/raw truth.
    pairs=[]
    for k in sorted({x["anchor"] for x in rows}):
        group=[x for x in rows if x["anchor"]==k and x["status"]=="conditional_cross_chart"]
        if len(group)==2:
            a,b=[x["derived_reference_interval_A"] for x in group]
            pairs.append(dict(anchor=k,conditional_derived_reference_overlap=overlap(a,b)))
    return pairs


def replay(pdf):
    from PIL import __version__ as pillow_version
    runner,pins=check_code()
    p=source(pdf)
    images=decode(p)
    cases=[]
    for figure in PLOTS:
        subset=(0,5,10,15,20) if figure<19 else tuple(range(11))
        cur=plot_read(images,figure,"current",
                      ("blue","red","green") if figure<19 else ("blue","red"),subset)
        err=plot_read(images,figure,"error",("blue","red") if figure<19 else ("red",),subset)
        rel=plot_read(images,figure,"relative",("blue","red") if figure<19 else ("red",),
                      tuple(range(21 if figure<19 else 11)))
        denominators=denominator_cases(cur,err,rel,figure)
        cases.append(dict(figure=figure,current=cur,signed_error=err,relative=rel,
            source_claims_percent=CLAIMS[figure],
            maxima={c:maximum(v) for c,v in rel.items()},
            denominator_cases=denominators,
            conditional_derived_reference_agreement=derived_reference_agreement(denominators),
            actual_reference_readable=sum(x["status"]=="readable_colored_marker"
                for x in cur["green" if figure<19 else "red"])))
    return dict(doi="10.3390/app16105087",source_sha256=SOURCE_SHA,source_license="CC BY 4.0",
                page_render_sha256=PAGES,runner_sha256=runner,core_pins=pins,
                runtime=dict(python=platform.python_version(),numpy=np.__version__,
                             pillow=pillow_version),cases=cases,
                source_synchronous_samples_available=False,source_relative_denominator_confirmed=False,
                cross_chart_alignment_nominal_anchor_not_exact_torque=True,
                source_black_marker_series_not_independently_resolved=True,
                source_original_hardware_reproduced=False,source_scientific_acceptance=False,
                independent_hardware=False)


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
        name=".chen-display-stage-"+secrets.token_hex(16)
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
