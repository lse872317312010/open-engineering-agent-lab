"""Source Fig.5 display geometry; load and velocity transients only."""

import argparse
import hashlib
import json
import math
import os
import secrets
from contextlib import contextmanager
from pathlib import Path

DOI="10.1109/TIE.2025.3591680"
DATASET="10.5281/zenodo.15233529"
SOURCE_SHA="aee15df57bd89194a9f059779935f9590cd31694be9d6ba99fbbae35e29e3ee3"
SOURCE_BYTES=4640883
PAGE=8
FITZ_VERSION="1.26.6"
# Path groups blue actual measured display, green authored Euler, red authored DTM.
# Tick indexes are left-side vector strokes, in ascending labelled value order.
PANELS=(
    ("load","id","A",((190,),(191,),(192,)),(180,184),(-.8,.8),(800,800,400)),
    ("load","iq","A",((228,),(229,230),(231,)),(218,222),(1.5,5.5),(800,797,400)),
    ("load","if","A",((267,),(268,),(269,)),(257,261),(-20.,20.),(797,600,400)),
    ("load","Te","Nm",((305,),(306,),(307,)),(295,299),(.9,2.9),(800,800,400)),
    ("velocity","id","A",((343,),(344,),(345,)),(333,337),(-.8,.8),(800,800,400)),
    ("velocity","iq","A",((381,),(382,),(383,)),(371,375),(3.1,4.7),(800,800,400)),
    ("velocity","if","A",((419,),(420,),(421,)),(409,413),(-20.,20.),(797,600,400)),
    ("velocity","Te","Nm",((457,),(458,),(459,)),(447,451),(1.7,2.5),(800,800,400)),
)
COLORS=((0.,0.,1.),(50/255,205/255,50/255),(1.,0.,0.))
X_PINS={"load":(245.17770385742188,384.4752197265625),
        "velocity":(411.4360656738281,550.7335815429688)}
WINDOWS=(("pre",-20.,0.),("post",0.,20.),("pre_inner",-19.,-1.),("post_inner",1.,19.))
SOURCE_DATA_PENDING=dict(archive_bytes=144624617,archive_md5="a6bda045a0f5183017c0585a564d9798",
    velocity_member_range=[123075628,144103798],velocity_member_size=24480139,
    velocity_member_crc32="3d9bd083",status="official HTTP 429 at 2026-12-30T17:18:45Z",
    raw_bytes_acquired=False)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(path):
    p=Path(path).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=SOURCE_BYTES:
        raise ValueError("exact unlinked Zezula PDF required")
    with p.open("rb") as f:
        raw=f.read(SOURCE_BYTES+1)
    if sha(raw)!=SOURCE_SHA:
        raise ValueError("wrong Zezula source PDF identity")
    return raw


def quadratic_rms(intervals):
    """Integral of squared linear difference, excluding vertical/gap intervals."""
    length=exact=gauss=bias=0.
    for a,b,d0,d1 in intervals:
        if not all(math.isfinite(q) for q in (a,b,d0,d1)) or b<=a:
            raise ValueError("nonfinite or collapsed common interval")
        h=b-a
        length+=h
        exact+=h*(d0*d0+d0*d1+d1*d1)/3
        # Independent two-node Gauss-Legendre integration on the same interval.
        m=(d0+d1)/2
        half=(d1-d0)/(2*math.sqrt(3))
        gauss+=h*((m-half)**2+(m+half)**2)/2
        bias+=h*m
    if length<=0:
        raise ValueError("no common source path support")
    return length,math.sqrt(exact/length),math.sqrt(gauss/length),bias/length


def bound(center,scale_num,span,epsilon):
    # RMS triangle inequality with independent per-trace vertical stroke allowance
    # epsilon (PDF points) and tick span ±.5 point calibration.
    if center<0 or scale_num<=0 or span<=.5 or epsilon<=0:
        raise ValueError("invalid display interval bounds")
    return [max(0.,center-2*epsilon)*scale_num/(span+.5),
            (center+2*epsilon)*scale_num/(span-.5)]


def segments(drawings,indices,color,count,xlim):
    values=[]
    total=vertical=0
    for j in indices:
        d=drawings[j]
        if d["type"]!="s" or d["fill"] is not None or d["color"] is None or any(
                abs(a-b)>1e-6 for a,b in zip(d["color"],color,strict=True)):
            raise ValueError("wrong reviewed source path style")
        if not 1.8<d["width"]<2.1:
            raise ValueError("wrong reviewed stroke width")
        total+=len(d["items"])
        for item in d["items"]:
            if item[0]!="l":
                raise ValueError("nonlinear source path item")
            a,b=item[1:]
            if b.x<a.x-1e-6:
                raise ValueError("reverse source path segment")
            if abs(a.x-b.x)<1e-6:
                vertical+=1
                continue
            if a.x<xlim[0]-.001 or b.x>xlim[1]+.001:
                raise ValueError("source segment outside reviewed x-axis")
            values.append((a.x,b.x,a.y,b.y))
    if total!=count:
        raise ValueError("wrong source path item inventory")
    values.sort()
    if any(a[1]>b[0]+1e-5 for a,b in zip(values,values[1:],strict=False)):
        raise ValueError("overlapping source horizontal intervals")
    return values,dict(paths=len(indices),items=total,vertical_items=vertical,
                       positive_width_segments=len(values))


def common_rows(traces,lo,hi):
    # Common support of all three traces. Gaps or clipped paths are excluded,
    # never filled by interpolation across unobserved intervals.
    knots=sorted({lo,hi,*[x for trace in traces for seg in trace
                          for x in seg[:2] if lo<x<hi]})
    cursors=[0,0,0]
    errors=[[],[]]
    for a,b in zip(knots,knots[1:],strict=False):
        middle=(a+b)/2
        ends=[]
        for k,trace in enumerate(traces):
            j=cursors[k]
            while j<len(trace) and trace[j][1]<=middle:
                j+=1
            cursors[k]=j
            if j>=len(trace) or not trace[j][0]<=middle<=trace[j][1]:
                break
            x0,x1,y0,y1=trace[j]
            if a<x0-1e-6 or b>x1+1e-6:
                raise ValueError("source interval boundary differs")
            slope=(y1-y0)/(x1-x0)
            ends.append((y0+slope*(a-x0),y0+slope*(b-x0)))
        if len(ends)!=3:
            continue
        for q in (1,2):
            # y axis increases downwards, sign of physical value difference opposite.
            errors[q-1].append((a,b,ends[0][0]-ends[q][0],ends[0][1]-ends[q][1]))
    return errors


def run(pdf):
    raw=source(pdf)
    import fitz
    if fitz.VersionBind!=FITZ_VERSION:
        raise ValueError("reviewed PyMuPDF version required")
    with fitz.open(stream=raw,filetype="pdf") as doc:
        if len(doc)!=10:
            raise ValueError("wrong Zezula manuscript pagination")
        p=doc[PAGE-1]
        text=p.get_text()
        if ("Velocity transient with a 2 Nm load" not in text
                or "Load transient with a 50 Nm/s rate" not in text):
            raise ValueError("wrong source Fig5 labels")
        draw=p.get_drawings()
        if len(draw)!=483:
            raise ValueError("wrong source drawing inventory")
    rows=[]
    inventories=[]
    for condition,port,unit,groups,ticks,limits,counts in PANELS:
        xlim=X_PINS[condition]
        strokes=[draw[j] for j in ticks]
        y0,y1=(q["rect"].y0 for q in strokes)  # high y is lower physical value
        if y0<=y1 or any(abs(q["rect"].x0-xlim[0])>1e-4
                           or q["rect"].height!=0 or q["type"]!="s" for q in strokes):
            raise ValueError("wrong reviewed source tick geometry")
        span=y0-y1
        num=limits[1]-limits[0]
        scale=num/span
        dat=[segments(draw,j,c,count,xlim) for j,c,count in zip(groups,COLORS,counts,strict=True)]
        traces=[v[0] for v in dat]
        inventories.append(dict(condition=condition,port=port,unit=unit,scale_per_pdf_point=scale,
                                paths=[v[1] for v in dat]))
        for label,start,end in WINDOWS:
            x0=xlim[0]+(start+20)/40*(xlim[1]-xlim[0])
            x1=xlim[0]+(end+20)/40*(xlim[1]-xlim[0])
            errs=common_rows(traces,x0,x1)
            vals=[quadratic_rms(q) for q in errs]
            coverage=vals[0][0]/(x1-x0)
            if min(coverage,vals[1][0]/(x1-x0))<.9:
                raise ValueError("insufficient common source support")
            ev=[]
            for branch,(_,rms,gauss,bias) in zip(("Euler","Derived"),vals,strict=True):
                ev.append(dict(model=branch,center_rms=rms*scale,
                    independent_quadrature_difference=abs(rms-gauss)*scale,
                    center_bias=bias*scale,primary_interval=bound(rms,num,span,1.25),
                    wide_interval=bound(rms,num,span,2.)))
            rows.append(dict(condition=condition,port=port,unit=unit,window=label,
                display_interval_ms=[start,end],common_coverage=coverage,
                comparisons=ev,primary_derived_lower=ev[1]["primary_interval"][1]<
                    ev[0]["primary_interval"][0],
                wide_derived_lower=ev[1]["wide_interval"][1]<ev[0]["wide_interval"][0]))
    return dict(doi=DOI,source_pdf_sha256=SOURCE_SHA,source_kind="arXiv v1 author preprint",
        source_license="CC BY 4.0",page=PAGE,decoder=FITZ_VERSION,
        code_sha256=sha(Path(__file__).read_bytes()),source_data_pending=SOURCE_DATA_PENDING,
        source_data_raw_rows=0,display_only=True,actual_speed_signal_available=False,
        actual_voltage_signal_available=False,source_torque_processed=True,
        source_conditions=dict(load_transient=dict(electrical_speed_rad_s=1400.,
                    load_nm=[1.,3.],load_rate_nm_s=50.),
                velocity_transient=dict(electrical_speed_rad_s=[1200.,1600.],
                    electrical_accel_rad_s2=10000.,load_nm=2.),
                turns_fraction="10/25",r_fiu_ohm=.00174,r_sc_ohm=.01614),
        primary_stroke_allowance_pt=1.25,wide_stroke_allowance_pt=2.,
        inventories=inventories,rows=rows,
        scientific_acceptance=False,hardware_acceptance=False)


@contextmanager
def output_directory(path):
    p=Path(path).absolute()
    if ".." in p.parts or not p.name:
        raise ValueError("Zezula fresh normalized output required")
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
            raise FileExistsError("Zezula output already exists")
        raw=(json.dumps(run(pdf),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        tmp=".zezula-stage-"+secrets.token_hex(16)
        stage=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            with os.fdopen(stage,"wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            with output_directory(p) as (_,check):
                a,b=os.fstat(fd),os.fstat(check)
                if (a.st_dev,a.st_ino)!=(b.st_dev,b.st_ino):
                    raise ValueError("Zezula output parent changed")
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
