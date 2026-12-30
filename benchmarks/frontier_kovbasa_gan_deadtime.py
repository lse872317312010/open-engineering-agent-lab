"""Kovbasa et al. GaN inverter correction and measured-table holdout audit."""
from __future__ import annotations

import argparse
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
from oeal.transforms import clarke, inverse_clarke

DOI="10.20535/1813-5420.3.2026.367385"
PDF_SHA="b1e72449ef02c2b0313f75dfb5218439a93ca8b775ab20c38467a2e6c5ab88e2"
PDF_BYTES=593213
ROOT=Path(__file__).resolve().parents[1]
CORE_PINS={
    "src/oeal/algorithm_model.py":"4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":"811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py":"2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
PAGE_PINS={
    2:"514070a1ac20b64d5378d1714bec86d16aff3feaaacde2d3cecbb584e49d3667",
    3:"bc299aacbba4563027414721606e5db60f831e00c46486f290a534dd65811021",
}
RENDER_PINS={
    2:"526431055e40091df260c12452a0e0a606a94bc6895802a8114396126ceca308",
    3:"94dc6775a3c6f2ffa850698316b9b7cf4a5b45e44443d579921409f0d07c3993",
}
DT_US=(.5,1.,1.5,2.,2.5,3.)
VDC,TS,ITH=330.,1e-4,.01


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_core():
    for k,v in CORE_PINS.items():
        p=ROOT/k
        if p.resolve()!=p or not p.is_file() or sha(p.read_bytes())!=v:
            raise ValueError("Kovbasa reviewed core identity differs: "+k)
    for fn,k in ((compile_model,"src/oeal/algorithm_model.py"),
                 (ingest_source,"src/oeal/paper_source.py"),
                 (clarke,"src/oeal/transforms.py"),(inverse_clarke,"src/oeal/transforms.py")):
        if Path(fn.__code__.co_filename).resolve()!=ROOT/k:
            raise ValueError("Kovbasa reviewed core import differs")


def source(path):
    p=Path(path).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("exact unlinked Kovbasa PDF required")
    with p.open("rb") as f:
        raw=f.read(PDF_BYTES+1)
    if len(raw)!=PDF_BYTES or sha(raw)!=PDF_SHA:
        raise ValueError("wrong Kovbasa source PDF identity")
    verify_core()
    manifest=ingest_source(p,citation=DOI)
    if manifest["source_sha256"]!=PDF_SHA or len(manifest["pages"])!=11 or any(
            manifest["pages"][page-1]["sha256"]!=digest for page,digest in PAGE_PINS.items()):
        raise ValueError("Kovbasa generic source extractor identity differs")
    for page,digest in RENDER_PINS.items():
        data=subprocess.run(["pdftoppm","-f",str(page),"-l",str(page),"-r","180","-"],
                            input=raw,capture_output=True,check=True,timeout=15).stdout
        if sha(data)!=digest:
            raise ValueError("Kovbasa visually reviewed equation page render differs")
    pages=subprocess.run(["pdftotext","-layout","-","-"],input=raw,capture_output=True,
                         check=True,timeout=15).stdout.decode().split("\f")
    if len(pages)!=12 or not all(x in pages[4] for x in
            ("0.95","0.91","5.1","0.28","0.27","3.2","2.1","330","10 кГц")):
        raise ValueError("Kovbasa source conditions differ")
    if "0.01 А" not in pages[2] or "2.5 В" not in pages[4] or not all(
            x in pages[6] for x in ("0.94","3 Гц")):
        raise ValueError("Kovbasa source threshold or operating condition differs")
    def table(page,caption,count,cols):
        part=pages[page-1].split(f"Таблиця {caption}",1)[1]
        rows=[]
        for line in part.splitlines():
            words=line.split()
            if len(words)!=cols:
                continue
            try:
                values=[float(x) for x in words]
            except ValueError:
                continue
            rows.append(values)
            if len(rows)==count:
                break
        if len(rows)!=count:
            raise ValueError("Kovbasa source table dimensions differ")
        return rows
    t1=table(7,1,6,9)
    t2=table(9,2,3,5)
    if [x[0] for x in t1]!=list(DT_US) or [x[0] for x in t2]!=[1.,2.,3.]:
        raise ValueError("Kovbasa source dead-time axis differs")
    return manifest,dict(
        source_model="induction motors",source_generic_ingest=True,source_pages=11,
        source_page_sha256=PAGE_PINS,source_render_sha256=RENDER_PINS,
        pwm_hz=10000.,dc_bus_v=VDC,polarity_threshold_a=ITH,
        motor_parameters=[
            dict(power_kw=.75,l1_h=.95,l2_h=.95,lm_h=.91,r1_ohm=11.,r2_ohm=5.1,p=1,
                 ramp_final_d_v=45.),
            dict(power_kw=2.2,l1_h=.28,l2_h=.28,lm_h=.27,r1_ohm=3.2,r2_ohm=2.1,p=2,
                 ramp_final_d_v=25.)],
        source_voltage_proxy="R1*phase_current",source_deadzone_output_threshold_v=2.5,
        source_open_loop_frequency_hz=3.,
        source_flux_start_wb=.02,source_flux_end_wb=.94,source_excitation_s=.75,
        source_speed_ramp_start_s=1.,source_speed_ramp_s=1.,
        table1=t1,table2=t2,raw_rows=0,
        table1_provenance="reported aggregate of experiment/model comparison; trace not labeled",
        table2_provenance="source explicitly summarizes experimental results")


def model(manifest):
    if manifest["source_sha256"]!=PDF_SHA or any(
            manifest["pages"][n-1]["sha256"]!=v for n,v in PAGE_PINS.items()):
        raise ValueError("Kovbasa exact source manifest required")
    def anchor(page,start,end):
        t=manifest["pages"][page-1]["text"][start:end]
        return dict(page=page,start=start,end=end,sha256=sha(t.encode()))
    eq1=anchor(2,2700,2763)
    eq4=anchor(3,390,666)
    # Eq5 beta sqrt3 visually confirmed exact raster; text extractor loses radical.
    eq5=anchor(3,1300,1476)
    simple=anchor(3,1480,1692)
    eq7=anchor(3,2470,2569)
    eqs=[
        ("loss","(td+ton-toff)/ts*vdc",eq1),
        ("comp","td/ts*vdc",simple),
        ("ea","-loss*(2*sa-sb-sc)/3",eq4),
        ("eb","-loss*(2*sb-sa-sc)/3",eq4),
        ("ec","-loss*(2*sc-sa-sb)/3",eq4),
        ("ca","comp*(2*ma-mb-mc)/3",eq5),
        ("cb","comp*(mb-mc)/rt3",eq5),
        ("vaout","va+ca",eq7),
        ("vbout","vb+cb",eq7),
    ]
    inputs=dict(td="s",ton="s",toff="s",ts="s",vdc="V",va="V",vb="V",
                sa="1",sb="1",sc="1",ma="1",mb="1",mc="1",rt3="1")
    return compile_model(dict(schema="oeal.algorithm-spec/1",id="kovbasa-gan-deadtime",
        source_sha256=PDF_SHA,period_s=TS,assumptions=[
            "Amplitude-invariant three-wire Clarke; sqrt3 checked on exact source raster.",
            "External polarity branch; one sample does not establish a period zero-crossing.",
            "No switch-level or motor model; averaged voltage model within source hypothesis."],
        inputs=inputs,parameters={},states={},updates={},
        equations=[dict(name=n,expr=e,unit="V",anchor=a) for n,e,a in eqs],
        outputs={n:n for n,_,_ in eqs}),manifest)


def sign(i,threshold):
    if not math.isfinite(i) or not math.isfinite(threshold) or threshold<0:
        raise ValueError("invalid Kovbasa sign input")
    return 1 if i>threshold else -1 if i<-threshold else 0


def ev(m,td,s,meas,*,ton=0.,toff=0.,vdc=VDC,ts=TS,va=0.,vb=0.):
    if any(not math.isfinite(x) for x in (td,ton,toff,vdc,ts,va,vb)) or (
            not 0<td<ts or min(ton,toff)<0 or not 0<td+ton-toff<ts or vdc<=0
            or len(s)!=3 or len(meas)!=3 or any(x not in (-1,0,1) for x in (*s,*meas))):
        raise ValueError("invalid Kovbasa averaged voltage domain")
    return m.step(dict(td=td,ton=ton,toff=toff,ts=ts,vdc=vdc,va=va,vb=vb,
        sa=s[0],sb=s[1],sc=s[2],ma=meas[0],mb=meas[1],mc=meas[2],
        rt3=math.sqrt(3)))["outputs"]


def fit_table(s):
    table=s["table1"]
    theoretical=4/3*VDC*1e-6/TS
    holdouts=[]
    for j,power in ((1,.75),(5,2.2)):
        for offset,label in ((0,"deadzone_width"),(2,"max_proxy_error")):
            x=DT_US[:3]
            vals=[r[j+offset] for r in table]
            comp=[r[j+offset+1] for r in table]
            meanx=sum(x)/3
            meany=sum(vals[:3])/3
            slope=sum((a-meanx)*(b-meany) for a,b in zip(x,vals[:3],strict=True))/sum(
                (a-meanx)**2 for a in x)
            fixed_intercept=meany-theoretical*meanx
            free_intercept=meany-slope*meanx
            residual_baseline=sum(comp[:3])/3
            rows=[]
            for dt,yv,cv in zip(DT_US[3:],vals[3:],comp[3:],strict=True):
                # Dead-zone width ideal baseline additionally presumes positive
                # ramp origin and exact R*i voltage proxy, not guaranteed by source.
                ideal=theoretical*dt+(2.5 if offset==0 else 0.)
                rows.append(dict(dt_us=dt,observed=yv,observed_compensated=cv,
                    ideal_uncompensated=ideal,physical_slope_train_intercept=theoretical*dt+
                    fixed_intercept,empirical_train_linear=slope*dt+free_intercept,
                    compensated_train_mean=residual_baseline,
                    ideal_compensated=2.5 if offset==0 else 0.))
            def rms(key,target="observed",records=tuple(rows)):
                return math.sqrt(sum((r[key]-r[target])**2 for r in records)/len(records))
            holdouts.append(dict(power_kw=power,metric=label,train_dt_us=list(x),
                holdout=rows,theoretical_v_per_us=theoretical,train_slope_v_per_us=slope,
                physical_fit_intercept_v=fixed_intercept,empirical_intercept_v=free_intercept,
                raw_ideal_rms_v=rms("ideal_uncompensated"),
                calibrated_physical_rms_v=rms("physical_slope_train_intercept"),
                empirical_linear_rms_v=rms("empirical_train_linear"),
                ideal_compensated_proxy_rms_v=rms("ideal_compensated","observed_compensated"),
                compensated_mean_holdout_rms_v=rms("compensated_train_mean","observed_compensated")))
    amplitudes=[]
    for power,j in ((.75,1),(2.2,3)):
        t=s["table2"]
        a,b=t[0][j],t[2][j]
        c,d=t[0][j+1],t[2][j+1]
        amplitudes.append(dict(power_kw=power,uncompensated_drop_percent=100*(a-b)/a,
                               compensated_drop_percent=100*(c-d)/c,
                               corrected_gain_at_3us=d/b))
    return dict(source_table1_holdouts=holdouts,source_table2_amplitude=amplitudes,
                source_table_rows=9,source_table_numeric_cells=60,
                direct_inverter_voltage_measurement=False)


def transforms(m):
    rows=[]
    max_phase=max_comp=max_abc=max_wrong_beta=0.
    for dt in DT_US:
        for s in itertools.product((-1,0,1),repeat=3):
            q=ev(m,dt*1e-6,s,s,va=1.,vb=-2.)
            loss=-dt*1e-6/TS*VDC
            # Independent floating-star neutral projection, then native Clarke.
            neutral=sum(s)/3.
            abc=tuple(loss*(x-neutral) for x in s)
            native=clarke(*abc)
            corrected=(q["vaout"]+native[0],q["vbout"]+native[1])
            max_phase=max(max_phase,abs(native[2]),abs(q["ea"]-abc[0]),
                          abs(q["eb"]-abc[1]),abs(q["ec"]-abc[2]))
            max_comp=max(max_comp,abs(complex(*corrected)-complex(1.,-2.)))
            max_abc=max(max_abc,max(abs(a-b) for a,b in
                         zip(abc,inverse_clarke(*native),strict=True)))
            # Negative extraction branch drops sqrt radical from beta denominator.
            wrong_beta=(-loss)*(s[1]-s[2])/3.
            max_wrong_beta=max(max_wrong_beta,abs(wrong_beta+native[1]))
            rows.append(dict(dt_us=dt,signs=s,residual_a_v=corrected[0]-1.,
                             residual_b_v=corrected[1]+2.))
    return dict(cases=len(rows),max_phase_reference_v=max_phase,
                max_compensation_reference_v=max_comp,
                max_inverse_clarke_reference_v=max_abc,wrong_beta_max_residual_v=max_wrong_beta,
                rows=rows)


def epoch(m):
    # Source frequency 3 Hz, independent stress 100 Hz; synthetic sinusoid with
    # amplitudes from published uncompensated Table2, not a reconstruction.
    rows=[]
    branches=("oracle_same","causal_sample","previous_sample","threshold_noise",
              "source_crossing_zero_oracle","reversed_sign","timing_skew")
    for power,peak in ((.75,.8),(2.2,2.53)):
        for frequency in (3.,100.):
            advance=math.tau*frequency*TS
            for dt in (1.,2.,3.):
                stats={k:dict(sum_sq=0.,peak=0.,nonzero=0) for k in branches}
                crossing=0
                for k in range(720):
                    angle=k*math.tau/720
                    # Assumed middle-of-hold switching event, not actual PWM edges.
                    phases=(angle,angle-math.tau/3,angle+math.tau/3)
                    actual=tuple(sign(peak*math.cos(x+advance/2),0.) for x in phases)
                    now=tuple(sign(peak*math.cos(x),ITH) for x in phases)
                    previous=tuple(sign(peak*math.cos(x-advance),ITH) for x in phases)
                    noise=tuple(sign(peak*math.cos(x)+.015*((-1)**(k+j)),ITH)
                                for j,x in enumerate(phases))
                    crossed=tuple(sign(math.cos(x),0.)!=sign(math.cos(x+advance),0.)
                                  for x in phases)
                    crossing+=sum(crossed)
                    suppressed=tuple(0 if c else v for c,v in zip(crossed,actual,strict=True))
                    options=(actual,now,previous,noise,suppressed,tuple(-v for v in actual),actual)
                    for name,measured in zip(branches,options,strict=True):
                        q=ev(m,dt*1e-6,actual,measured,
                             ton=100e-9 if name=="timing_skew" else 0.)
                        f=clarke(q["ea"],q["eb"],q["ec"])
                        error=abs(complex(q["ca"]+f[0],q["cb"]+f[1]))
                        z=stats[name]
                        z["sum_sq"]+=error**2
                        z["peak"]=max(z["peak"],error)
                        z["nonzero"]+=error>1e-10
                for name,z in stats.items():
                    rows.append(dict(power_kw=power,assumed_peak_a=peak,frequency_hz=frequency,
                                     dt_us=dt,branch=name,samples=720,
                                     crossing_phase_intervals=crossing,
                                     residual_rms_v=math.sqrt(z["sum_sq"]/720),
                                     residual_peak_v=z["peak"],nonzero_samples=z["nonzero"]))
    return dict(rows=rows,compiler_evaluations=len(rows)*720,source_waveform_replayed=False,
                event_epoch="hypothetical midpoint",synthetic_current_noise_a=.015,
                extra_turn_on_s=100e-9)


def run(pdf):
    manifest,s=source(pdf)
    m=model(manifest)
    return dict(doi=DOI,source_pdf_sha256=PDF_SHA,source_license="CC BY 4.0",
                code_sha256=sha(Path(__file__).read_bytes()),core_sha256=CORE_PINS,
                source=s,source_table_analysis=fit_table(s),transforms=transforms(m),
                epoch=epoch(m),native_original_motor_reproduced=False,
                scientific_acceptance=False,hardware_acceptance=False)


@contextmanager
def output_directory(path):
    p=Path(path).absolute()
    if ".." in p.parts or not p.name:
        raise ValueError("Kovbasa fresh normalized output required")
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
            raise FileExistsError("Kovbasa output already exists")
        raw=(json.dumps(run(pdf),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        tmp=".kovbasa-stage-"+secrets.token_hex(16)
        stage=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            with os.fdopen(stage,"wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            with output_directory(p) as (_,check):
                a,b=os.fstat(fd),os.fstat(check)
                if (a.st_dev,a.st_ino)!=(b.st_dev,b.st_ino):
                    raise ValueError("Kovbasa output parent changed")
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
