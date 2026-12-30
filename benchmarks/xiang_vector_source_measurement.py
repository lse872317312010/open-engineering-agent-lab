"""Xiang Fig15–20 original PDF vector-geometry numerical gate; no raw acquisition."""
import argparse
import hashlib
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from oeal import algorithm_model, paper_source

DOI = "10.3390/electronics15122722"
PDF_SHA = "8ec57927f34a4438a2e17e6e24d6bc0b8de6c93401beae561e48d45f96099833"
PDF_BYTES = 4649223
EXTRACT_SHA = "89950c46f452ff6e7e51756610b77f70b8c88c4eec065f0256cb6204cf2d4f4e"
NOTE = ("Xiang et al. DOI10.3390/electronics15122722 original PDF "+PDF_SHA+".\n"
        "Eq11/12 Fourier terms: re=i*c/N, im=-i*s/N; c=cos, s=sin of bin phase.\n"
        "Fig15/16 displayed 20 Hz, 0.1 s, 2 cycles; 10000 plotted vertices, "
        "not original samples.\n")
# page16 vector plot stencils, x-axis 0..0.1, y amplitude, spectrum axis max.
WAVE = ((171,190,260.0951,356.4371,4.,2.),(275,296,444.7891,541.1311,5.,3.))
# Fig17–19 activation/terminal display: red paths, x axis, ordinate zero, points/unit.
ID_PLOTS = ((17,"uncompensated_R",(53,54,55,66),190.99652,336.98804,161.5023,16.25996,2.,3.340),
            (17,"uncompensated_L",(119,120),395.29654,541.28809,159.939,31.89508,1.2,1.506),
            (17,"compensated_R",(181,182),190.99652,336.98804,419.8288,23.03563,2.,2.081),
            (17,"compensated_L",(241,),395.29654,541.28809,418.1834,39.4894,1.2,1.247),
            (18,"sensorless_R",(48,49),190.99652,336.98804,253.5918,23.0356,2.,2.113),
            (18,"sensorless_L",(108,),395.29654,541.28809,251.9464,39.4894,1.2,1.263))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj,sort_keys=True,allow_nan=False,indent=2)+"\n").encode()


def checked_source(pdf):
    pdf=Path(pdf)
    if (pdf.is_symlink() or not pdf.is_file() or pdf.stat().st_size!=PDF_BYTES
            or sha(pdf.read_bytes())!=PDF_SHA):
        raise ValueError("Xiang original PDF identity mismatch")
    raw=pdf.read_bytes()
    e=subprocess.run(["pdftotext","-enc","UTF-8","-","-"],input=raw,
                     capture_output=True,check=True,timeout=60)
    if e.stderr or sha(e.stdout)!=EXTRACT_SHA:
        raise ValueError("Xiang raw source extraction mismatch")
    pages=e.stdout.decode().split("\f")[:-1]
    controls=[[i+1,j,ord(c)] for i,p in enumerate(pages) for j,c in enumerate(p)
              if ord(c)<32 and c not in "\r\n\t"]
    if len(pages)!=21 or len(controls)!=16 or {r[0] for r in controls}!={4,7}:
        raise ValueError("Xiang control glyph inventory mismatch")
    try:
        paper_source.ingest_source(pdf,citation=DOI)
    except ValueError as ex:
        if "invalid page text" not in str(ex):
            raise
        strict=str(ex)
    else:
        raise ValueError("Xiang strict importer semantics changed; inspect")
    return raw,{"pdf_sha256":PDF_SHA,"raw_extract_sha256":EXTRACT_SHA,
                "raw_extract_bytes":len(e.stdout),"controls":controls,"strict_rejection":strict,
                "typed_transcription_sha256":sha(NOTE.encode())}


def compiled_terms(n):
    digest=sha(NOTE.encode())
    src=paper_source.verify_source({"schema":"oeal.paper-source/1","citation":DOI,
        "source_kind":"transcription","source_sha256":digest,"extractor":"utf8",
        "pages":[{"page":1,"text":NOTE,"sha256":digest}]})
    start=NOTE.index("Eq11")
    anchor={"page":1,"start":start,"end":len(NOTE),"sha256":sha(NOTE[start:].encode())}
    return algorithm_model.compile_model({"schema":"oeal.algorithm-spec/1",
        "id":"xiang-source-display-fourier-terms","source_sha256":digest,"period_s":.1/n,
        "assumptions":["Uniform index approximation of displayed 0.1-second polyline; "
                       "not source hardware sample rate.","Negative exponent phasor convention."],
        "inputs":{"i":"A","c":"1","s":"1"},
        "parameters":{"count":{"unit":"1","value":n}},"states":{},
        "equations":[{"name":name,"unit":"A","expr":expr,"anchor":anchor} for name,expr in
                     (("re","i*c/count"),("im","-i*s/count"))],
        "outputs":{"re":"re","im":"im"},"updates":{}},src)


def drawings(doc,page):
    return {x["seqno"]:x for x in doc[page-1].get_drawings()}


def red_lines(d,ids):
    rows=[]
    for n in ids:
        x=d[n]
        if x["color"]!=(1.,0.,0.) or any(s[0]!="l" for s in x["items"]):
            raise ValueError("Xiang source vector path identity mismatch")
        rows.extend([[[float(p.x),float(p.y)] for p in s[1:]] for s in x["items"]])
    return np.asarray(rows)


def piecewise_fourier(t,y,f):
    # Independent 3-point Gaussian quadrature of piecewise linear display path.
    # Do not fill unobserved end segment; normalize by the displayed 0.1s window.
    a,b=t[:-1],t[1:]
    dt=b-a
    z=0j
    for x,w in ((-math.sqrt(.6),5/9),(0.,8/9),(math.sqrt(.6),5/9)):
        r=(x+1)/2
        z+=sum((y[:-1]*(1-r)+y[1:]*r)*np.exp(-2j*math.pi*f*(a+r*dt))*dt)*(w/2)
    return z/.1


def spectrum(doc):
    d=drawings(doc,16)
    out=[]
    for j,(path,bar,yt,yb,amp,bamp) in enumerate(WAVE):
        seg=red_lines(d,[path])
        if len(seg)!=9999 or not np.array_equal(seg[:-1,1],seg[1:,0]):
            raise ValueError("Xiang source waveform path continuity mismatch")
        xy=np.vstack((seg[0,0],seg[:,1]))
        t=(xy[:,0]-190.99652)/(336.98804-190.99652)*.1
        y=(yb+yt-2*xy[:,1])/(yb-yt)*amp
        if np.any(np.diff(t)<=0) or abs(t[0])>1e-8 or not .09998<t[-1]<.1:
            raise ValueError("Xiang source path x-axis mismatch")
        model=compiled_terms(len(y))
        # Independent FFT; compiled scalar terms on only the four comparison orders.
        fft=np.fft.rfft(y)/len(y)
        orders=(1,4,5,7)
        values=[]
        for order in orders:
            phase=2*math.pi*2*order*np.arange(len(y))/len(y)
            re,im=[],[]
            for x,c,s in zip(y,np.cos(phase),np.sin(phase),strict=True):
                z=model.step({"i":float(x),"c":float(c),"s":float(s)})["outputs"]
                re.append(z["re"])
                im.append(z["im"])
            compiled=complex(math.fsum(re),math.fsum(im))
            if abs(compiled-fft[2*order])>1e-11:
                raise ArithmeticError("Xiang source compiler FFT parity")
            direct=piecewise_fourier(t,y,20*order)
            tail_guard=amp*(.1-float(t[-1]))/.1
            values.append({"order":order,"index_dft_a":float(abs(compiled)),
                           "piecewise_time_integral_a":float(abs(direct)),
                           "compiler_fft_complex_difference_a":float(abs(compiled-fft[2*order])),
                           "unobserved_tail_if_within_axis_a":tail_guard})
        fill=d[bar]
        if fill["fill"]!=(1.,0.,0.) or len(fill["items"])!=12:
            raise ValueError("Xiang source spectrum vector bars mismatch")
        bars=[]
        for k,order in enumerate((1,5,7)):
            s=fill["items"][4*k:4*k+4]
            if any(a[0]!="l" for a in s):
                raise ValueError("Xiang source bar shape mismatch")
            ys=[p.y for a in s for p in a[1:]]
            value=(max(ys)-min(ys))/(yb-yt)*bamp
            outline=d[bar+k+1]["rect"].height/(yb-yt)*bamp
            if abs(value-outline)>5e-5:
                raise ArithmeticError("Xiang source fill/outline parity")
            bars.append({"label_order":order,"bar_a":value,"outline_a":outline})
        fundamental=values[0]["index_dft_a"]
        for v in values:
            v["index_ratio_pct"]=100*v["index_dft_a"]/fundamental
            v["piecewise_ratio_pct"]=100*v["piecewise_time_integral_a"]/values[0]["piecewise_time_integral_a"]
        for b in bars:
            b["ratio_pct"]=100*b["bar_a"]/bars[0]["bar_a"]
        # Two bounded center/axis coordinate regimes (not stroke/raw uncertainty).
        # Include finite tail at axis bound, use worst 7th-order phase perturbation.
        fifth=values[2]
        fourth=values[1]
        bar5=bars[1]
        guards=[]
        for g in (.003,.03):
            yguard=g*4*amp/(yb-yt)
            phase_guard=2*math.pi*20*7*g/(336.98804-190.99652)*.1
            guard=yguard+phase_guard*amp+values[0]["unobserved_tail_if_within_axis_a"]
            bguard=2*g*bamp/(yb-yt)
            guards.append({"coordinate_guard_pt":g,"path_amplitude_guard_a":guard,
                           "bar_amplitude_guard_a":bguard,
                           "fifth_lower_exceeds_bar5_upper":min(fifth["index_dft_a"],
                               fifth["piecewise_time_integral_a"])-guard > bar5["bar_a"]+bguard})
        out.append({"condition":"before" if j==0 else "after","vertex_count":len(y),
                    "display_time_end_s":float(t[-1]),"wave_peak_abs_a":float(max(abs(y))),
                    "harmonics":values,"bars":bars,"coordinate_guard_variants":guards,"bar5_minus_fourth_a":bar5["bar_a"]-fourth["index_dft_a"],
                    "bar5_minus_fifth_a":bar5["bar_a"]-fifth["index_dft_a"],
                                        "source_text_5th_pct":[.36,.03][j],"source_text_7th_pct":[5.23,1.50][j]})
    first,second=out
    change={"fundamental_increase_pct":100*(second["harmonics"][0]["index_dft_a"]/
                                           first["harmonics"][0]["index_dft_a"]-1)}
    for k,order in ((2,5),(3,7)):
        a,b=first["harmonics"][k],second["harmonics"][k]
        change[f"order{order}_absolute_reduction_pct"]=100*(1-b["index_dft_a"]/a["index_dft_a"])
        change[f"order{order}_relative_reduction_pct"]=100*(1-b["index_ratio_pct"]/a["index_ratio_pct"])
    return out,change


def identification_display(doc):
    rows=[]
    for page,name,ids,x0,x1,y0,scale,nominal,reported in ID_PLOTS:
        seg=red_lines(drawings(doc,page),ids)
        data=seg.reshape(-1,2)
        t=2*(data[:,0]-x0)/(x1-x0)
        v=(y0-data[:,1])/scale
        threshold=nominal/2
        # First positive half-nominal crossing in source ink. Not a claimed enable time.
        hit=t[v>=threshold]
        if not len(hit):
            raise ValueError("Xiang source threshold crossing missing")
        start=float(min(hit))
        tail=v[(t>=1.75)&(t<=2.0)]
        if not len(tail):
            raise ValueError("Xiang source terminal aperture missing")
        rows.append({"name":name,"first_visible_half_nominal_s":start,
                     "display_x_guard_s":.1*2/(x1-x0),
                     "terminal_1p75_2s_visible_range":[float(min(tail)),float(max(tail))],
                     "reported_terminal":reported,"nominal":nominal,
                     "reported_in_terminal_guard":float(min(tail))-.1/scale<=reported
                        <=float(max(tail))+.1/scale})
    return rows


def position_display(doc):
    d=drawings(doc,19)
    out=[]
    for j,ids in enumerate(((49,50,51,52,53),(113,114,115,116,117))):
        pts=red_lines(d,ids).reshape(-1,2)
        x0=(190.99652,395.29654)[j]
        cap=80.2006
        ticks=sorted(set(pts[abs(pts[:,1]-cap)<.012,0]))
        groups=[]
        for x in ticks:
            if not groups or x-groups[-1][-1]>.5:
                groups.append([x])
            else:
                groups[-1].append(x)
        if len(groups)!=4:
            raise ValueError("Xiang source clipped excursions mismatch")
        nonclipped=[]
        for g in (.25,.5,1.,2.):
            mask=np.ones(len(pts),dtype=bool)
            for group in groups:
                mask&=(pts[:,0]<group[0]-g)|(pts[:,0]>group[-1]+g)
            v=(121.66554-pts[mask,1])*.2/(121.66554-cap)
            nonclipped.append({"x_exclusion_pt":g,"remaining_path_max_abs_rad":float(max(abs(v)))})
        out.append({"condition":["nominal","online_identified"][j],"top_axis_rad":.2,
                    "top_clipped_group_count":len(groups),"group_time_apertures_s":[
                        [float((a-x0)*.2/(336.98804-190.99652)-.1) for a in (g[0],g[-1])]
                        for g in groups],"nonclipped_display_only":nonclipped,
                    "reported_max_rad":[.052,.041][j]})
    return out


def run(pdf):
    raw,audit=checked_source(pdf)
    try:
        import fitz
    except ImportError as ex:
        raise ValueError("PyMuPDF optional source-vector decoder required") from ex
    if not re.match(r"1\.26\.6$",fitz.VersionBind):
        raise ValueError("Xiang reviewed vector decoder version differs")
    with fitz.open(stream=raw,filetype="pdf") as doc:
        if len(doc)!=21:
            raise ValueError("Xiang original PDF page inventory differs")
        spec,change=spectrum(doc)
        identify=identification_display(doc)
        pos=position_display(doc)
    return {"doi":DOI,"source_license":"CC BY 4.0","source_audit":audit,
            "decoder_version":fitz.VersionBind,"entry_sha256":sha(Path(__file__).read_bytes()),
            "display_spectrum":spec,"display_spectrum_change":change,
            "identification_display":identify,"position_display":pos,
            "source_hardware_raw_available":False,"source_ffnn_weights_available":False,
            "source_original_numerical_reproduction":False,"hardware_acceptance":False,
            "scope":("Source exact vector path geometry and conditional DFT. Not original hardware "
                     "samples, source acquisition rates, controller/FFNN model or hardware "
                     "validation.")}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    if args.out.exists() or args.out.is_symlink():
        raise ValueError("output must be new")
    raw=encode(run(args.source_pdf))
    with tempfile.TemporaryDirectory(dir=args.out.parent) as d:
        stage=Path(d)/"run"
        stage.mkdir()
        (stage/"result.json").write_bytes(raw)
        (stage/"receipt.json").write_bytes(encode({"result_sha256":sha(raw),
                                                 "source_pdf_sha256":PDF_SHA}))
        if args.out.exists() or args.out.is_symlink():
            raise ValueError("output must be new")
        stage.rename(args.out)


if __name__=="__main__":
    main()
