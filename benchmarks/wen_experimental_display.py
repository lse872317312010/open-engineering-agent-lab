"""Source-only display audit of Wen Fig10–16, not acquisition of raw hardware data."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import secrets
import statistics
import subprocess
from contextlib import contextmanager
from pathlib import Path

DOI = "10.3390/en19163745"
SOURCE_SHA = "ffdfcf894e5a355fd71d86eca161d1befbde0bc07f9c2125600f302f19bdd876"
SOURCE_BYTES = 16547217
SOURCE_URL = "https://mdpi-res.com/d_attachment/energies/energies-19-03745/article_deploy/energies-19-03745.pdf"
RASTERS = {
    15: "1d76d001cded87cc6026402ff7a54360ad96d0002f41e3511ec5749c7438622d",
    16: "67b5ea11926c882fd26ba70985fe4ce1b6d8fb6e524abf5d4580c98ac3cddac0",
    17: "2d77cd2cf42667bea126806a44754622db0aeef331e15f42541fc642d225a850",
    18: "1ed90ab4681c482aa431e08891b3ac454d12c31c7533f7b5c9c300537fdac1eb",
    19: "679a3f0b4421e2c23628a4c185a19249f7f4e75ab1f77715dbab4bafd72c6a23",
}
WIDTH, HEIGHT = 1203, 1700
HEADER = b"P6\n1203 1700\n255\n"
# Page, FFT top and baseline, calibrated px per 1%, first/DC center, pitch (50Hz).
FFT = ((15,445,697,100.,403.,9.52),
       (16,151,409,116.,403.,9.8),
       (16,1200,1468,142.5,409.,10.13))
# Source-body values and independent visual labels. Fig11 disagree.
BODY_THD = (14.37,8.61,5.30)
LABEL_THD = (14.37,8.21,5.30)
FUNDAMENTAL_A = (13.11,13.14,13.16)
TORQUE_RIPPLE_PCT = (15.,6.5,4.2)
TRUE_DELTA_MH = (-10.8,19.85)
# P, color, isolated display rectangle, visually calibrated zero marker y,
# grid px per division, displayed scale per division and unit.
STEADY = {
    "fig10_torque": (15,"red",(352,198,794,225),273.,30.4,35.,"Nm"),
    "fig11_torque": (15,"red",(352,1225,789,1245),1297.,30.5,35.,"Nm"),
    "fig12_torque": (16,"red",(350,950,830,975),1025.,32.7,35.,"Nm"),
    "fig10_ed": (15,"green",(356,757,789,818),786.,28.8,2.,"A"),
    "fig10_eq": (15,"yellow",(356,818,789,860),842.,28.8,2.,"A"),
    "fig11_ed": (16,"green",(352,470,800,535),496.,30.,2.,"A"),
    "fig11_eq": (16,"yellow",(352,540,800,580),561.,30.,2.,"A"),
    "fig12_ed": (17,"green",(352,160,813,200),182.,30.4,2.,"A"),
    "fig12_eq": (17,"yellow",(352,225,813,257),243.,30.4,2.,"A"),
    "fig11_dld": (16,"blue",(352,650,800,675),649.,30.,10.,"mH"),
    "fig11_dlq": (16,"red",(352,613,800,637),649.,30.,10.,"mH"),
    "fig12_dld": (17,"blue",(352,350,813,390),335.,30.4,10.,"mH"),
    "fig12_dlq": (17,"red",(352,260,813,294),335.,30.4,10.,"mH"),
}
# Fixed plateau windows, away from transitions. Fig14a/b timebase differs.
TRANSIENT = {
    "fig13_iq_before": (17,"magenta",(370,1120,450,1140),1183.,27.75,5.,"A"),
    "fig13_iq_middle": (17,"magenta",(540,1174,575,1194),1183.,27.75,5.,"A"),
    "fig13_iq_after": (17,"magenta",(650,1120,750,1140),1183.,27.75,5.,"A"),
    "fig13_id": (17,"blue",(370,1203,750,1222),1183.,27.75,5.,"A"),
    "fig13_dld": (17,"green",(370,1275,750,1288),1266.,27.75,20.,"mH"),
    "fig13_dlq": (17,"cyan",(370,1231,750,1249),1266.,27.75,20.,"mH"),
    "fig14_speed_increment": (18,"green",(730,266,820,282),322.,31.0,166.,"rpm"),
    "fig14_iq_before": (18,"magenta",(380,592,480,616),653.,32.6,5.,"A"),
    "fig14_iq_middle": (18,"magenta",(535,586,625,607),653.,32.6,5.,"A"),
    "fig14_id": (18,"blue",(380,677,800,696),653.,32.6,5.,"A"),
    "fig14_dld": (18,"cyan",(380,760,800,778),751.,32.6,20.,"mH"),
    "fig14_dlq": (18,"green",(380,711,800,729),751.,32.6,20.,"mH"),
    "fig15_iq_before": (19,"magenta",(370,168,450,187),242.,30.1,5.,"A"),
    "fig15_iq_middle": (19,"magenta",(540,228,575,249),242.,30.1,5.,"A"),
    "fig15_iq_after": (19,"magenta",(630,168,740,187),242.,30.1,5.,"A"),
    "fig15_id": (19,"blue",(370,262,740,284),242.,30.1,5.,"A"),
    "fig15_dld": (19,"cyan",(370,358,740,378),332.,30.1,10.,"mH"),
    "fig15_dlq": (19,"green",(370,294,740,316),362.,30.1,10.,"mH"),
    "fig16_iq_before": (19,"magenta",(370,495,450,513),565.,30.,5.,"A"),
    "fig16_iq_middle": (19,"magenta",(540,555,575,574),565.,30.,5.,"A"),
    "fig16_iq_after": (19,"magenta",(630,495,740,513),565.,30.,5.,"A"),
    "fig16_id": (19,"blue",(370,585,740,607),565.,30.,5.,"A"),
    "fig16_dld": (19,"cyan",(370,675,740,693),655.,30.,10.,"mH"),
    "fig16_dlq": (19,"green",(370,616,740,638),685.,30.,10.,"mH"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_source(path):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size!=SOURCE_BYTES:
        raise ValueError("exact unlinked Wen PDF required")
    raw=p.read_bytes()
    if len(raw)!=SOURCE_BYTES or sha(raw)!=SOURCE_SHA:
        raise ValueError("Wen PDF hash mismatch")
    return raw


def render_pages(raw):
    # The exact pinned bytes arrive on stdin; no raw pages written by CLI.
    pages={}
    for page,digest in RASTERS.items():
        data=subprocess.run(["pdftoppm","-f",str(page),"-l",str(page),"-scale-to","1700",
                             "-singlefile","-"],input=raw,capture_output=True,check=True,
                            timeout=30).stdout
        if sha(data)!=digest or not data.startswith(HEADER):
            raise ValueError("exact Wen PPM render mismatch")
        pixels=data[len(HEADER):]
        if len(pixels)!=WIDTH*HEIGHT*3:
            raise ValueError("Wen PPM geometry mismatch")
        pages[page]=pixels
    return pages


def color(rgb,key):
    r,g,b=rgb
    if key=="fft":
        return r<50 and 60<g<160 and b>150 and b-g>45
    return {
        "red":r>170 and g<100 and b<100,
        "green":g>180 and r<140 and b<180,
        "yellow":r>190 and g>190 and b<140,
        "blue":b>140 and r<100 and g<100,
        "magenta":r>150 and b>150 and g<120,
        "cyan":g>140 and b>140 and r<120,
    }[key]


def crop_rows(pixels, key,box):
    x0,y0,x1,y1=box
    if not 0<=x0<x1<=WIDTH or not 0<=y0<y1<=HEIGHT:
        raise ValueError("invalid display crop")
    ys=[]
    columns=0
    for x in range(x0,x1):
        col=[]
        for y in range(y0,y1):
            i=3*(y*WIDTH+x)
            if color(pixels[i:i+3],key):
                col.append(y)
        if col:
            columns+=1
            ys.extend(col)
    if not ys:
        raise ValueError("missing source display stroke")
    return ys,columns/(x1-x0)


def interval(value,scale,span,allow=2.):
    if not (math.isfinite(value) and scale>0 and span>allow>0):
        raise ValueError("invalid display calibration")
    options=[(value+a)*scale/(span+b) for a in (-2*allow,2*allow)
             for b in (-allow,allow)]
    return [min(options),max(options)]


def display(pages,spec):
    page,key,box,zero,span,scale,unit=spec
    ys,coverage=crop_rows(pages[page],key,box)
    if coverage<.3:
        raise ValueError("weak source display column coverage")
    center=zero-statistics.median(ys)
    amplitude=[zero-max(ys),zero-min(ys)]
    pp=max(ys)-min(ys)
    bounds=interval(center,scale,span)
    wide=interval(center,scale,span,4.)
    return dict(page=page,unit=unit,pixel_count=len(ys),column_coverage=coverage,
                center=scale*center/span,center_interval=bounds,wide_center_interval=wide,
                visible_min=scale*amplitude[0]/span,visible_max=scale*amplitude[1]/span,
                visible_peak_to_peak=scale*pp/span,
                peak_to_peak_interval=[max(0.,v) for v in interval(pp,scale,span)],
                wide_peak_to_peak_interval=[max(0.,v) for v in interval(pp,scale,span,4.)])


def fft_summary(pages):
    rows=[]
    for n,(page,top,zero,span,x0,pitch) in enumerate(FFT):
        parts=[]
        for k in range(2,40):  # exclude DC & truncated 50Hz fundamental
            x=round(x0+k*pitch)
            ys,_=crop_rows(pages[page],"fft",(x-1,top,x+2,zero))
            height=zero-min(ys)
            if min(ys)<=top+2:
                raise ValueError("nonfundamental source bar is clipped")
            parts.append((height/span,interval(height,1.,span)))
        center=math.hypot(*(a for a,_ in parts))
        lower=math.hypot(*(max(0.,b[0]) for _,b in parts))
        upper=math.hypot(*(max(0.,b[1]) for _,b in parts))
        # Independent direct sum-of-squares implementation.
        independent=math.sqrt(sum(a*a for a,_ in parts))
        rows.append(dict(figure=10+n,body_thd_pct=BODY_THD[n],graphic_thd_pct=LABEL_THD[n],
             body_graphic_rounding_compatible=abs(BODY_THD[n]-LABEL_THD[n])<=.01,
             fundamental_label_A=FUNDAMENTAL_A[n],visible_harmonic_count=len(parts),
             visible_100_to_1950Hz_rss_pct=center,partial_display_rss_interval_pct=[lower,upper],
             independent_difference_pct=abs(center-independent),
             conditional_unshown_rss_pct_interval=[
                 math.sqrt(max(0.,LABEL_THD[n]**2-upper**2)),
                 math.sqrt(max(0.,LABEL_THD[n]**2-lower**2))],
             complete_thd_from_display=False))
    return rows


def run(pdf):
    raw=exact_source(pdf)
    pages=render_pages(raw)
    steady={name:display(pages,spec) for name,spec in STEADY.items()}
    transient={name:display(pages,spec) for name,spec in TRANSIENT.items()}
    for n in range(10,13):
        d=steady[f"fig{n}_torque"]
        d["body_ripple_pct"]=TORQUE_RIPPLE_PCT[n-10]
        d["conditional_pp_over_75Nm_pct"]=100*d["visible_peak_to_peak"]/75
        d["conditional_pp_over_75Nm_interval_pct"]=[100*x/75 for x in d["peak_to_peak_interval"]]
        d["conditional_wide_pp_over_75Nm_interval_pct"]=[
            100*x/75 for x in d["wide_peak_to_peak_interval"]]
    return dict(doi=DOI,source_url=SOURCE_URL,source_sha256=SOURCE_SHA,
        source_bytes=SOURCE_BYTES,source_license="CC BY 4.0",source_kind="publisher VOR",
        code_sha256=sha(Path(__file__).read_bytes()),
        raster_sha256={str(k):v for k,v in RASTERS.items()},
        source_conditions=dict(mechanical_speed_rpm=600.,load_nm=75.,pole_pairs=5,
             electrical_frequency_hz=600*5/60,nominal_mechanical_power_kw=75*600*2*math.pi/60/1000,
             control_period_us=100.,source_rls_update_us_approx=32.,
             source_ld_mH=21.6,source_lq_mH=39.7,true_delta_mH=TRUE_DELTA_MH,
             body_rls_no_pi_delta_mH=(-4.,8.),body_rls_pi_delta_mH=(-10.6,18.),
             transient_iq_ref_A=(10.,0.,10.),source_speed_step_rpm=(330.,600.),
             fig14_a_time_ms_div=40.,fig14_b_time_ms_div=10.,
             half_flux_in_algorithm_only=True,half_R_in_algorithm_only=True),
        source_fft=fft_summary(pages),steady_display=steady,transient_display=transient,
        flux_half_minus_R_half_center_A={
            q:transient[f"fig15_iq_{q}"]["center"]-transient[f"fig16_iq_{q}"]["center"]
            for q in ("before","middle","after")},
        flux_vs_R_display_intervals_overlap={
            q:max(transient[f"fig15_iq_{q}"]["center_interval"][0],
                  transient[f"fig16_iq_{q}"]["center_interval"][0])
              <=min(transient[f"fig15_iq_{q}"]["center_interval"][1],
                    transient[f"fig16_iq_{q}"]["center_interval"][1])
            for q in ("before","middle","after")},
        display_only=True,raw_data_available=False,raw_rows=0,
        source_fig13_caption_direction="0 to 10",source_fig13_body_direction="10 to 0",
        source_fig13_display_has_both=True,
        display_pixel_allowance=2.,wide_pixel_allowance=4.,
        source_ripple_definition_known=False,
        source_adc_synchronous_voltage_and_pi_gains_known=False,
        scientific_acceptance=False,hardware_acceptance=False)


@contextmanager
def output_directory(path):
    p=Path(path).absolute()
    if ".." in p.parts or not p.name:
        raise ValueError("fresh normalized output required")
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
            raise FileExistsError("output already exists")
        raw=(json.dumps(run(pdf),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        tmp=".wen-stage-"+secrets.token_hex(16)
        stage=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            with os.fdopen(stage,"wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            with output_directory(p) as (_,check):
                a,b=os.fstat(fd),os.fstat(check)
                if (a.st_dev,a.st_ino)!=(b.st_dev,b.st_ino):
                    raise ValueError("output parent changed")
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
