"""Huo source Fig8 simulation Bode and Eq3--5 conditional response audit."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI="10.15938/j.emc.2024.09.014"
PDF_SHA="840e691c5528b51bad8f3c7c7fba9cc621bf63cf60fad1a6a0a417584c0234a9"
PDF_BYTES=11010582
RGB_SHA="cad59d96eb555333da04a636252958988b405ad019223deb5fd3f9e7a094e52b"
MODES=("asynchronous","synchronous","reconstruction")
BANDS=(653,821,1370)
FIG9=((-21.76,-23.9),(-13.52,-18.55),(-7.05,-12.37))
TEXT=(
    "Huo source Eq3--4 closed loop 1/(K Td s squared + K s + 1), "
    "K=R/Ki; Eq5 assumes damping ratio approximately 0.707 and chooses the "
    "lower frequency of absolute -3 dB gain and -45 degree phase crossings. "
    "Eq5 bandwidth (sqrt(3)-1)/(4 pi Td). Asynchronous and synchronous "
    "source lumped delays 2Ts and 1.5Ts. Source simulation Fig8 phase-annotated "
    "bandwidths 653,821,1370 Hz; Fig9 separately reports sine phase values."
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(r):
    return (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def source(p):
    p=Path(p).absolute()
    if not p.is_file() or p.resolve()!=p or p.stat().st_size!=PDF_BYTES:
        raise ValueError("exact unlinked Huo PDF required")
    b=p.read_bytes()
    if sha(b)!=PDF_SHA:
        raise ValueError("Huo source PDF bytes differ")
    return b


def raster(raw):
    import fitz

    doc=fitz.open(stream=raw,filetype="pdf")
    if len(doc)!=8 or not any(v[0]==18 and v[2:4]==(1890,1167)
                               for v in doc[5].get_images()):
        raise ValueError("Huo original Fig8 raster missing")
    pic=fitz.Pixmap(fitz.csRGB,fitz.Pixmap(doc,18))
    b=pic.samples
    if (pic.width,pic.height)!=(1890,1167) or sha(b)!=RGB_SHA:
        raise ValueError("Huo reviewed RGB conversion differs")
    return np.frombuffer(b,np.uint8).reshape(1167,1890,3).astype(int)


def aperture(im,mode,f,which):
    r,g,b=im.transpose(2,0,1)
    x=round(297+(math.log10(f)-1)*377)
    if which=="phase":
        # Visually identified wide bands remove colored compression artifacts
        # far from a plotted curve, not any measured original waveform.
        band=(545,620) if f<=300 else (
            (545,735) if f in BANDS else ((870,962),(800,940),(700,830))[mode])
        y0=550
        scale=370/135
        guard=1.5
    else:
        band=(40,115)
        y0=50
        scale=11.5
        guard=.35
    vals=[]
    missing=0
    for t in (15,20,25):
        m=((b-r>t)&(b-g>5)&(r<190),
           (r-g>t+15)&(r-b>t+10)&(g<130),
           (r-g>t)&(g-b>t+10)&(g>90))[mode]
        for shift in (-2,0,2):
            col=x+shift
            yy=np.where(m[band[0]:band[1],col-1:col+2])[0]+band[0]
            if len(yy)<3:
                missing+=1
                continue
            vals.append(float((y0-np.median(yy))/scale))
    # Only accept a display interval if at least six of nine variants survive.
    return dict(variants=len(vals),missing=missing,interval=(
        [min(vals)-guard,max(vals)+guard] if len(vals)>=6 else None))


def display(im):
    rows=[]
    for j,label in enumerate(MODES):
        for f in (250,300,BANDS[j],2000,5000,8000):
            phase=aperture(im,j,f,"phase")
            gain=aperture(im,j,f,"gain") if f<=BANDS[j] else None
            rows.append(dict(mode=label,frequency_hz=f,phase_deg=phase,gain_dB=gain))
    cutoff=[]
    low=[]
    recovery=[]
    for j,label in enumerate(MODES):
        same=[r for r in rows if r["mode"]==label]
        p=same[2]["phase_deg"]["interval"]
        g=same[2]["gain_dB"]["interval"]
        cutoff.append(dict(mode=label,source_reported_hz=BANDS[j],
                           source_display_phase_contains_minus45=p is not None and p[0]<=-45<=p[1],
                           source_display_gain_interval_dB=g,
                           source_display_gain_contains_minus3=(
                               g[0]<=-3<=g[1] if g is not None else None)))
        for i in range(2):
            q=same[i]["phase_deg"]["interval"]
            val=FIG9[j][i]
            low.append(dict(mode=label,frequency_hz=same[i]["frequency_hz"],
                            fig9_reported_phase_deg=val,fig8_display_phase_interval_deg=q,
                            fig8_interval_contains_fig9=q is not None and q[0]<=val<=q[1]))
        p5=same[4]["phase_deg"]["interval"]
        p8=same[5]["phase_deg"]["interval"]
        recovery.append(dict(mode=label,phase_5kHz_deg=p5,phase_8kHz_deg=p8,
                             definite_phase_recovery=p8 is not None and p5 is not None
                             and p8[0]>p5[1]))
    return dict(source_Fig8_display_cases=rows,source_bandwidth_labels=cutoff,
                fig8_fig9_phase_cross_checks=low,source_phase_recovery_cases=recovery)


def model():
    h=sha(TEXT.encode())
    s=verify_source(dict(schema="oeal.paper-source/1",citation=DOI,source_kind="transcription",
                         source_sha256=h,extractor="utf8",
                         pages=[dict(page=1,text=TEXT,sha256=h)]))
    anchor=dict(page=1,start=0,end=len(TEXT),sha256=h)
    expr=dict(real="1-K*Td*w*w",imag="K*w",mag2="1/(real*real+imag*imag)")
    eq=[dict(name=k,expr=v,unit="1",anchor=anchor) for k,v in expr.items()]
    return compile_model(dict(
        schema="oeal.algorithm-spec/1",id="huo-source-eq4-response",
        source_sha256=h,period_s=50e-6,
        assumptions=["Scalar continuous approximation with externally supplied w,K,Td.",
                     "Not a discrete PWM controller or author frequency response."],
        inputs={x:"1" for x in ("K","Td","w")},parameters={},states={},updates={},
        equations=eq,outputs={x:x for x in expr}),s)


def response(m,f,td):
    w=2*math.pi*f
    k=2*td
    y=m.step(dict(K=k,Td=td,w=w))["outputs"]
    h=1/(1+1j*k*w-k*td*w*w)
    gain=10*math.log10(y["mag2"])
    phase=-math.degrees(math.atan2(y["imag"],y["real"]))
    ref_phase=math.degrees(math.atan2(h.imag,h.real))
    gap=max(abs(gain-20*math.log10(abs(h))),abs(phase-ref_phase))
    if gap>1e-10:
        raise ValueError("Huo Eq4 complex reference differs")
    return gain,phase,gap


def math_audit():
    m=model()
    k=(math.sqrt(3)-1)/(4*math.pi)
    td=[100e-6,75e-6]+[k/f for f in BANDS]
    rows=[]
    for label,t in zip(("asynchronous_2Ts","synchronous_1p5Ts",
                         "inferred_ASM","inferred_SSM","inferred_CRM"),td,strict=True):
        f45=k/t
        f3=1/(2*math.pi*math.sqrt(2)*t)
        gain,phase,gap=response(m,f45,t)
        g3,p3,gap2=response(m,f3,t)
        points=[]
        for f in (250,300,2000,5000,8000):
            g,p,d=response(m,f,t)
            points.append(dict(frequency_hz=f,gain_dB=g,phase_deg=p,reference_error=d))
        if abs(phase+45)>1e-10 or abs(g3+10*math.log10(2))>1e-10 or f45>=f3:
            raise ValueError("Huo source Eq5 phase/magnitude threshold differs")
        if any(a["phase_deg"]<=b["phase_deg"] for a,b in zip(points,points[1:],strict=False)):
            raise ValueError("Huo Eq3 monotonic phase witness differs")
        rows.append(dict(mode=label,Td_s=t,phase45_hz=f45,magnitude3dB_hz=f3,
                         gain_at_phase45_dB=gain,phase_at_magnitude3dB_deg=p3,
                         native_reference_error=max(
                             gap,gap2,*[v["reference_error"] for v in points]),
                         frequency_points=points))
    return dict(conditional_eq3_responses=rows,native_frequency_evaluations=35,
                source_sim_bandwidth_increase_ASM_percent=100*(1370/653-1),
                source_sim_bandwidth_increase_SSM_percent=100*(1370/821-1))


def audit(pdf):
    raw=source(pdf)
    r=math_audit()
    r.update(display(raster(raw)))
    r.update(paper_doi=DOI,source_pdf_sha256=PDF_SHA,source_pages=8,
             source_Fig8_RGB_sha256=RGB_SHA,source_Fig8_size=[1890,1167],
             source_nominal_sim_pwm_hz=20000,source_nominal_sim_bus_V=48,
             source_reported_Bode_labels_hz=list(BANDS),
             source_transcription_sha256=sha(TEXT.encode()),
             native_model_sha256=document_hash(model().description),
             source_raw_measurement_rows=0,author_Simulink_replay=False,
             full_paper_acceptance=False,hardware_acceptance=False)
    return r


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args(argv)
    raw=canonical(audit(a.pdf))
    if a.verify_only:
        if a.out.read_bytes()!=raw:
            raise ValueError("Huo reviewed Bode aggregate differs")
    else:
        with a.out.open("xb") as f:
            f.write(raw)
    print(sha(raw))


if __name__=="__main__":
    main()
