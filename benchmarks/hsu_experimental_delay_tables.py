"""Hsu source-indexed experimental delay tables; no waveform or native replay."""
import argparse
import hashlib
import json
import os
import re
import secrets
import stat
from decimal import Decimal as D
from pathlib import Path

from benchmarks import jakobeit_stratified as atom
from benchmarks import reproduce_hsu_fft_delay as prior

ROOT=Path(__file__).resolve().parents[1]
DOI="10.1109/ACCESS.2025.3609303"
SOURCE="benchmarks/hsu_experimental_delay_tables.md"
PINS={
    SOURCE:"bf527a0d73dd94fa737836ebfdfbc395fe555d18a2f54e2cb75aa31d8056db97",
    "benchmarks/reproduce_hsu_fft_delay.py":
        "28a0a2a007d7578629231f93490bd2018477c5cfc7986c455aec7e50511538fd",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}
MEANS={9:D("51.85"),10:D("16.50"),11:D("47.27"),12:D("15.96")}
HALF_F=D(".005")
HALF_P=D(".0005")
HALF_D=D(".0005")
HALF_MEAN=D(".005")
MILLION=D(1000000)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source():
    for rel,pin in PINS.items():
        p=ROOT/rel
        if p.resolve()!=p or sha(p.read_bytes())!=pin:
            raise ValueError("reviewed source transcription or dependency identity differs")
    return (ROOT/SOURCE).read_text()


def parse(text,table):
    line=next(v for v in text.splitlines() if v.startswith(f"Table{table} "))
    rows=[tuple(D(x) for x in row.split(",")) for row in re.findall(r"\(([0-9.,]+)\)",line)]
    expected=3 if table<13 else 6
    if len(rows)!=4 or any(len(row)!=expected for row in rows):
        raise ValueError("indexed table shape differs")
    if any(not x.is_finite() or x<=0 for row in rows for x in row):
        raise ValueError("nonpositive or nonfinite source cell")
    return rows


def overlap(a,b):
    return max(a[0],b[0])<=min(a[1],b[1])


def mean(v):
    return sum(v)/len(v)


def eq45(f,p,t):
    if not all(x.is_finite() and x>0 for x in (f,p,t)) or f<=HALF_F or p<=HALF_P:
        raise ValueError("invalid phase/frequency/delay aperture")
    interval=(MILLION*(p-HALF_P)/(360*(f+HALF_F)),
              MILLION*(p+HALF_P)/(360*(f-HALF_F)))
    calc=MILLION*p/(360*f)
    return dict(frequency_Hz=float(f),phase_deg=float(p),printed_delay_us=float(t),
                calculated_delay_us=float(calc),
                calculated_rounding_interval_us=list(map(float,interval)),
                printed_aperture_overlap=overlap(interval,(t-HALF_D,t+HALF_D)),
                calculated_minus_printed_us=float(calc-t))


def summary(pwm,frequencies,delay_values):
    fs=list(map(D,frequencies))
    vs=list(map(D,delay_values))
    m=mean(vs)
    spread=max(vs)-min(vs)
    fit=sum(f*f*d for f,d in zip(fs,vs,strict=True))/sum(f*f for f in fs)
    phase_err=max(abs(360*f*(d-m)/MILLION) for f,d in zip(fs,vs,strict=True))
    # A hypothetical delay consistency check on the printed values, not authors' rule.
    timing=prior.Timing(pwm,2*pwm)
    cap=timing.assumed_delay_s*.1
    try:
        gain=prior.tuned_gain(timing,
                              {"mean_delay_s":float(m)/1e6,"spread_s":float(spread)/1e6},
                              max_spread_s=cap)
    except ValueError:
        gain=None
    if gain is not None:
        analytic=prior.L/(2*(timing.assumed_delay_s-float(m)/1e6))
        if abs(gain-analytic)>1e-12:
            raise ValueError("independent conditional gain check differs")
    return dict(mean_delay_us=float(m),spread_us=float(spread),
                through_origin_phase_fit_us=float(fit),
                phase_residual_constant_mean_max_deg=float(phase_err),
                assumed_total_delay_us=timing.assumed_delay_s*1e6,
                conditional_spread_cap_us=cap*1e6,
                conditional_guard_pass=gain is not None,
                conditional_nominal_L_Kp_V_per_A=gain)


def bins(pwm,frequencies):
    M=256 if pwm==10000 else 1024
    k=7 if pwm==10000 else 9
    expected=[D(2*pwm)*k*n/M for n in range(1,5)]
    return dict(conditional_Fs_Hz=2*pwm,M=M,k=k,
                indexed_text_fundamental_Hz=500,
                exact_bin_frequencies_Hz=list(map(float,expected)),
                all_printed_intervals_match=all(abs(a-b)<=HALF_F
                       for a,b in zip(frequencies,expected,strict=True)),
                literal_500_Hz_coherent=(500*M)%(2*pwm)==0)


def replay():
    text=source()
    tables={n:parse(text,n) for n in range(9,15)}
    nominal=[]
    for n in range(9,13):
        pwm=10000 if n%2 else 30000
        fs,ps,ts=zip(*tables[n],strict=True)
        m=mean(ts)
        output=summary(pwm,fs,ts)
        tone=[eq45(f,p,t) for f,p,t in tables[n]]
        nominal.append(dict(table=n,source_method="Bode" if n<11 else "FFT",
                            pwm_Hz=pwm,tones=tone,
                            printed_mean_us=float(MEANS[n]),
                            mean_rounding_aperture_overlap=overlap(
                                (m-HALF_D,m+HALF_D),(MEANS[n]-HALF_MEAN,MEANS[n]+HALF_MEAN)),
                            fft_bins=bins(pwm,fs) if n>=11 else None,**output))
    positional=[]
    for n in (13,14):
        pwm=10000 if n==13 else 30000
        fs,*cols=zip(*tables[n],strict=True)
        source_nominal=list(zip(*tables[n-2],strict=True))
        baseline=cols[0]
        if fs!=source_nominal[0] or baseline!=source_nominal[2]:
            raise ValueError("positional C0 no longer numerically matches preceding FFT table")
        for idx,values in enumerate(cols):
            row=summary(pwm,fs,values)
            delta=[D(100)*(v/c-1) for v,c in zip(values,baseline,strict=True)]
            row.update(table=n,position=f"C{idx}",pwm_Hz=pwm,
                       values_us=list(map(float,values)),
                       mean_delta_vs_C0_percent=float(D(100)*(mean(values)/mean(baseline)-1)),
                       per_frequency_delta_vs_C0_percent=list(map(float,delta)),
                       max_abs_delta_vs_C0_percent=float(max(map(abs,delta))),
                       physical_parameter_label_verified=False,
                       C0_numeric_match_prior_FFT_table=True)
            positional.append(row)
    comparison=[]
    for pwm in (10000,30000):
        a,b=[r for r in nominal if r["pwm_Hz"]==pwm]
        comparison.append(dict(pwm_Hz=pwm,bode_mean_us=a["mean_delay_us"],
                               fft_mean_us=b["mean_delay_us"],
                               fft_relative_to_Bode_percent=100*(b["mean_delay_us"]/
                                                                 a["mean_delay_us"]-1)))
    # Source prose and unverified indexed figure descriptions are separate.
    fig=[
        dict(pwm_Hz=10000,without_observer_minus90_Hz=1537,observer_minus90_Hz=1484,
             proposed_minus90_prose_Hz=2175,without_observer_minus3_prose_Hz=2768,
             without_observer_minus3_indexed_visual_Hz=2678,observer_minus3_Hz=1385,
             crossover_Hz=978.5,without_observer_PM_deg=65.5,observer_PM_deg=83.8,
             indexed_figure36_last_Hz=2171.8,table9_last_Hz=2100.50),
        dict(pwm_Hz=30000,without_observer_minus90_Hz=4674,observer_minus90_Hz=4674,
             proposed_minus90_prose_Hz=6700,proposed_minus90_indexed_visual_Hz=6710,
             without_observer_minus3_prose_Hz=6710,observer_minus3_Hz=4143,
             proposed_minus3_prose_Hz=21500,crossover_Hz=2886,
             without_observer_PM_deg=67.6,observer_PM_deg=85.4),
    ]
    for x in fig:
        x["observer_delta_minus90_percent"]=100*(x["observer_minus90_Hz"]/
                                                x["without_observer_minus90_Hz"]-1)
        x["observer_delta_minus3_prose_percent"]=100*(x["observer_minus3_Hz"]/
                                                       x["without_observer_minus3_prose_Hz"]-1)
        x["observer_PM_improvement_deg"]=x["observer_PM_deg"]-x["without_observer_PM_deg"]
        x["proposed_minus90_vs_observer_prose_percent"]=100*(x["proposed_minus90_prose_Hz"]/
                                                           x["observer_minus90_Hz"]-1)
    return dict(doi=DOI,source_license_indexed="CC BY 4.0",
                source_kind="indexed_original_numerical_transcription",
                source_pdf_bytes_verified=False,source_pixels_verified=False,
                source_raw_measurements_available=False,source_header_labels_verified=False,
                source_original_controller_reproduced=False,
                original_numerical_acceptance=False,independent_hardware=False,
                prior_simulation_ceiling_replayed=False,source_transcription_sha256=PINS[SOURCE],
                runner_sha256=sha(Path(__file__).read_bytes()),code_pins=PINS,
                nominal_tables=nominal,positional_tables=positional,
                external_figure_prose_vs_indexed_descriptions=fig,
                Bode_vs_FFT=comparison,source_half_L_prose_average_us=[54.86,19.29],
                C2_means_round_to_prose=[round(x["mean_delay_us"],2)==v
                    for x,v in zip((x for x in positional if x["position"]=="C2"),
                                   (54.86,19.29),strict=True)],
                source_eq47_reciprocal_extraction_ambiguous=True,
                printed_eq45_cell_count=sum(len(r["tones"]) for r in nominal),
                printed_eq45_cell_overlap_count=sum(t["printed_aperture_overlap"]
                      for r in nominal for t in r["tones"]),
                positional_cell_count=40,conditional_positional_guard_pass_count=
                sum(x["conditional_guard_pass"] for x in positional))


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args(argv)
    path=atom.checked_output(a.output,ROOT,a.verify_only)
    with atom.output_directory(path) as fd:
        raw=(json.dumps(replay(),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        atom.checked_output(path,ROOT,a.verify_only)
        atom.same_parent(path,fd)
        if a.verify_only:
            f=os.open(path.name,os.O_NOFOLLOW|os.O_NONBLOCK|os.O_RDONLY,dir_fd=fd)
            with os.fdopen(f,"rb") as stream:
                info=os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size!=len(raw)
                        or stream.read(len(raw)+1)!=raw):
                    raise ValueError("exact existing result differs")
            return
        name=".hsu-tables-stage-"+secrets.token_hex(16)
        stage=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            atom.write_stage(stage,raw)
            atom.checked_output(path,ROOT,False)
            atom.same_parent(path,fd)
            os.link(name,path.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(name,dir_fd=fd)


if __name__=="__main__":
    main()
