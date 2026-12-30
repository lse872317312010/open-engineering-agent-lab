"""Wang 2026 SSFM: exact Fig.5 display audit and conditional native ports."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.20965/jrm.2026.p0928"
URL = "https://www.jstage.jst.go.jp/article/jrobomech/38/3/38_928/_pdf/-char/en"
PDF_SHA = "4d8a19aca868ee76953fba9c89d3033d4dfc63fdc5b9585ec99fd5f3b3461cf6"
FIG_SHA = "937605835579cfc953f0f382222004ea379d55214dc98764ffe723d8344edd8c"
P = (.70644, .62438, .017762, .36018)
MODEL_SHA = "7db4e89af38941e383c5fd2d04cad5ed024cf9fcbb8c76b3b96b1623ff7e3b82"
BETA = 70.
Q, R = 1e-6, .1
SPEEDS = tuple(i/20 for i in range(1, 11)) + tuple(i/4 for i in range(3, 9))
TEXT = (
    "Wang equations 2 and 3: a Gaussian-weighted friction coefficient multiplied "
    "by an odd sigmoid, with a linear viscous term. Equations 8 through 12: "
    "scalar random-walk current estimate, covariance prediction, measurement "
    "gain, posterior estimate and posterior covariance. Equation 5 binds "
    "steady driving current to torque through a torque constant."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def model():
    digest = sha(TEXT.encode())
    source = verify_source(dict(
        schema="oeal.paper-source/1", citation=DOI, source_kind="transcription",
        source_sha256=digest, extractor="utf8",
        pages=[dict(page=1, text=TEXT, sha256=digest)],
    ))
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=digest)
    eq = [
        ("torque", "(fc+(fs-fc)*gaussian)*sigmoid+visc*v"),
        ("pp", "cov+q"), ("gain", "pp/(pp+r)"),
        ("xp", "est+gain*(z-est)"), ("pc", "(1-gain)*pp"),
        ("ic", "torque/kt"),
    ]
    return compile_model(dict(
        schema="oeal.algorithm-spec/1", id="wang-ssfm-conditional",
        source_sha256=digest, period_s=1.,
        assumptions=[
            "Normalized numeric ports; angular interpretation is conditional.",
            "External stable tanh and Gaussian; no author sample-clock binding.",
            "Filter iteration index only, not seconds or motor-control rate.",
            "No source torque constant or plant inertia; kt is explicit input.",
        ],
        inputs={n: "1" for n in ("fc", "fs", "gaussian", "sigmoid", "visc",
                                  "v", "cov", "q", "r", "est", "z", "kt")},
        parameters={}, states={}, updates={},
        outputs={n: n for n, _ in eq},
        equations=[dict(name=n, expr=e, unit="1", anchor=anchor) for n, e in eq],
    ), source)


def evaluate(m, v, *, p=P, est=0., cov=1., z=0., kt=1., q=Q, r=R):
    if not all(math.isfinite(x) for x in (v,*p,est,cov,z,kt,q,r)):
        raise ValueError("nonfinite port")
    fc, fs, vs, visc = p
    if min(fc,fs,vs,kt,r) <= 0 or min(visc,cov,q) < 0:
        raise ValueError("invalid coefficient/covariance/torque constant")
    # The source Fs<Fc is retained, not silently reordered.
    ratio = abs(v/vs)
    gaussian = math.exp(-ratio*ratio) if ratio < 30 else 0.
    return m.step(dict(fc=fc,fs=fs,gaussian=gaussian,
        sigmoid=math.tanh(BETA*v/2),visc=visc,v=v,cov=cov,q=q,r=r,
        est=est,z=z,kt=kt), {})["outputs"]


def reference(v, p=P):
    fc,fs,vs,visc=p
    x=abs(v)
    e=math.exp(-min(x/vs,30.)**2)
    s=math.exp(-BETA*x)
    return math.copysign((fc+(fs-fc)*e)*(1-s)/(1+s)+visc*x,v)


def source_identity(path):
    p=Path(path)
    if not p.is_file() or p.is_symlink() or p.stat().st_size != 3845104:
        raise ValueError("wrong exact Wang PDF")
    if sha(p.read_bytes()) != PDF_SHA:
        raise ValueError("wrong exact Wang PDF")


def display(path):
    source_identity(path)  # before optional decoder imports
    import fitz
    import numpy as np

    with fitz.open(path) as doc:
        if len(doc)!=10 or 52 not in {x[0] for x in doc[5].get_images()}:
            raise ValueError("wrong Fig5 source page/xref")
        pix=fitz.Pixmap(doc,52)
        if (pix.width,pix.height,pix.n,pix.alpha)!=(3024,2423,3,0):
            raise ValueError("wrong Fig5 pixel identity")
        raw=pix.samples
        if sha(raw)!=FIG_SHA:
            raise ValueError("wrong Fig5 decoded RGB")
    rgb=np.frombuffer(raw,dtype=np.uint8).reshape(2423,3024,3).astype(int)
    rr,gg,bb=rgb.transpose(2,0,1)
    grey=(rr==223)&(gg==223)&(bb==223)
    # Grid lines in original raster, checked without scaled page screenshot.
    if not all(grey[:,x].sum()>1500 for x in (432,740,1048,1357,1665,1973,2282,2590,2898)):
        raise ValueError("wrong horizontal chart grid")
    if not all(grey[y].sum()>2500 for y in (186,628,1071,1514,1956)):
        raise ValueError("wrong vertical chart grid")
    x0,sx,y0,sy=1665.,616.5,1071.,885.
    blue=(bb>150)&(rr<100)&(gg<100)
    red=(rr>150)&(rr-gg>50)&(rr-bb>50)
    rows=[]
    for v in (-np.array(SPEEDS[::-1])).tolist()+[0.]+list(SPEEDS):
        x=round(x0+sx*v)
        ys,_=np.where(blue[:,x-13:x+14])
        ys=ys[ys<=y0+13] if v>=0 else ys[ys>=y0-13]
        if len(ys)<50:
            raise ValueError("missing Fig5 blue aperture")
        low,high=(y0-int(ys.max())-2)/sy,(y0-int(ys.min())+2)/sy
        center=(low+high)/2
        # Blue occlusion can remove marker arms; this is visible center only.
        if v:
            yr=np.where(red[:,x])[0]
            yr=yr[yr<=y0+30] if v>0 else yr[yr>=y0-30]
            if len(yr)<5:
                raise ValueError("missing Fig5 fit line aperture")
            fitlo,fithi=(y0-int(yr.max())-2)/sy,(y0-int(yr.min())+2)/sy
            fit=(fitlo+fithi)/2
        else:
            # Nearly vertical line at x=0 cannot be quantified from one column.
            fitlo=fithi=fit=None
        rows.append(dict(v=v,low=low,high=high,center=center,
                         fitlo=fitlo,fithi=fithi,fit=fit))
    pos=[r for r in rows if r["v"]>0]
    neg=[r for r in rows if r["v"]<0][::-1]
    mirror=max(abs(a["center"]+b["center"]) for a,b in zip(pos,neg,strict=True))
    xv=np.array([r["v"] for r in pos])
    yv=np.array([r["center"] for r in pos])
    fv=np.array([r["fit"] for r in pos])
    # Printed table, angular interpreted as recorded numeric speed. Compare
    # numeric values only: plot labels N and r/s versus table Nm and m/s.
    literal=np.array([reference(v) for v in xv])
    table2=np.array([reference(v,(P[0],P[1],P[2],P[3]/2)) for v in xv])
    swapped=np.array([reference(v,(P[1],P[0],P[2],P[3])) for v in xv])
    tail=xv>=.5
    slope,intercept=np.polyfit(xv[tail],fv[tail],1)
    # R2 center-only diagnostic; no source claim because raw observations absent.
    def score(pred):
        return dict(rmse=float(np.sqrt(np.mean((pred-yv)**2))),
                    r2=float(1-np.sum((pred-yv)**2)/np.sum((yv-yv.mean())**2)),
                    fit_center_rmse=float(np.sqrt(np.mean((pred-fv)**2))),
                    overlap_fit=int(sum(r["fitlo"]<=p<=r["fithi"]
                                        for r,p in zip(pos,pred,strict=True))))
    # Parameter Jacobian in relative coordinates; no source fit/training.
    jac=np.array([[(reference(v,tuple(p*(1+1e-4) if j==k else p for j,p in enumerate(P)))-
                    reference(v,tuple(p*(1-1e-4) if j==k else p for j,p in enumerate(P))))/2e-4
                   for k in range(4)] for v in xv])
    sv=np.linalg.svd(jac,compute_uv=False)
    all_center=np.array([r["center"] for r in rows])
    all_fit=np.array([r["fit"] if r["fit"] is not None else 0. for r in rows])
    # Symmetric plotting can inflate R2 relative to positive-only estimation.
    return dict(marker_count=len(rows),positive_count=len(pos),negative_count=len(neg),
        mirror_center_max=mirror,plot_tail_slope=float(slope),plot_tail_intercept=float(intercept),
        plot_tail_sigma_ratio=float(slope/P[3]),
        positive_display_fit=score(fv),literal_table=score(literal),
        half_visc_conditional=score(table2),swapped_conditional=score(swapped),
        signed_display_r2=float(1-np.sum((all_fit-all_center)**2)/np.sum((all_center-all_center.mean())**2)),
        positive_relative_parameter_singular_values=sv.tolist(),
        positive_relative_condition=float(sv[0]/sv[-1]),
        source_reported_r2=.998,
        samples=[dict(plot_speed=r["v"],marker_display=[r["low"],r["high"]],
                      fitted_display=[r["fitlo"],r["fithi"]],literal_table=reference(r["v"]))
                 for r in pos if r["v"] in (.05,.1,.5,1.,2.)])


def filter_probe(m):
    covariance=1.
    estimate=0.
    # Independent information posterior for variance and weighted update.
    ref_p,ref_x=1.,0.
    worst=0.
    first90=None
    last=None
    for n in range(2000):
        truth=0. if n<1000 else 1.
        z=truth
        a=evaluate(m,0,est=estimate,cov=covariance,z=z)
        covariance,estimate=a["pc"],a["xp"]
        pred=ref_p+Q
        ref_p=1/(1/pred+1/R)
        ref_x=ref_p*(ref_x/pred+z/R)
        worst=max(worst,abs(ref_p-covariance),abs(ref_x-estimate))
        if n>=1000 and estimate>=.9 and first90 is None:
            first90=n-999
        last=estimate
    pss=(-Q+math.sqrt(Q*Q+4*Q*R))/2
    gain=(pss+Q)/(pss+Q+R)
    return dict(steps=2000,max_independent_error=worst,
        steady_gain=gain,steady_time_constant_samples=-1/math.log1p(-gain),
        step90_samples=first90,last_estimate=last,
        final_covariance=covariance,no_sample_clock=True)


def native_probe(m):
    import numpy as np

    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, simulate
    # Entire electrical plant is synthetic, not inferred from author's joint.
    p=MotorParameters(.5,.003,.003,.1,4,.02,0.)
    kt=1.5*p.pole_pairs*p.flux_linkage_wb
    results=[]
    for branch in ("matched","no_compensation","sign_reversed","double_viscous"):
        errors=[]
        for v in [-x for x in SPEEDS]+list(SPEEDS):
            torque=reference(v)
            ic=evaluate(m,v,kt=kt)["ic"]
            if branch=="no_compensation":
                ic=0.
            elif branch=="sign_reversed":
                ic=-ic
            elif branch=="double_viscous":
                ic+=P[3]*v/kt
            init=PMSMState(0.,ic,v,0.)
            # Start at exact dq electrical equilibrium for each assumed torque.
            cmd=PMSMInput(-p.pole_pairs*v*p.q_inductance_h*ic,
                          p.stator_resistance_ohm*ic+p.pole_pairs*v*p.flux_linkage_wb,
                          torque)
            result=simulate(p,cmd,.001,.0001,init)
            errors.append(float(abs(result.states[-1,2]-v)))
            if not np.all(np.isfinite(result.states)):
                raise ValueError("nonfinite native trace")
        results.append(dict(branch=branch,holds=32*10,max_speed_change=max(errors),
                            rms_speed_change=math.sqrt(sum(x*x for x in errors)/len(errors))))
    return dict(cases=results,holds=4*320,clock_s=.0001,
                source_plant=False,assumed_torque_constant=kt)


def run(path=None):
    m=model()
    speeds=[i/1000 for i in range(-2000,2001)]
    error=max(abs(evaluate(m,v)["torque"]-reference(v)) for v in speeds)
    dissipative=min(v*evaluate(m,v)["torque"] for v in speeds)
    odd=max(abs(evaluate(m,v)["torque"]+evaluate(m,-v)["torque"]) for v in speeds)
    out=dict(doi=DOI,source_pdf_sha=PDF_SHA,fig_rgb_sha=FIG_SHA,
        source_url=URL,license="CC BY-ND 4.0; no source derivative redistributed",
        model_sha=document_hash(m.description),compiled_probes=len(speeds),
        static_error=error,odd_error=odd,min_dissipation=dissipative,
        near_zero_derivative=P[1]*BETA/2+P[3],fs_lt_fc=P[1]<P[0],
        filter=filter_probe(m),full_publication_acceptance=False,
        hardware_acceptance=False)
    if document_hash(m.description)!=MODEL_SHA:
        raise ValueError("reviewed compiler model identity differs")
    if path is not None:
        out["source_display"]=display(path)
        out["native_conditional"]=native_probe(m)
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    raw=(json.dumps(run(args.pdf),sort_keys=True,indent=2,allow_nan=False)+"\n")
    if args.output:
        args.output.write_text(raw)
    else:
        print(raw,end="")


if __name__=="__main__":
    main()
