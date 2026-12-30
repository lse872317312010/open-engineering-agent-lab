"""Sun author-PDF vector figure geometry and metric audit, not waveform recovery."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from oeal.models.pmsm import MotorParameters, PMSMState, electromagnetic_torque

DOI = "10.1109/TIE.2025.3552258"
SOURCE_SHA256 = "9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17"
SOURCE_BYTES = 6566355
# Exact source page 9871 drawing indices, visually audited at PyMuPDF 1.26.6.
DUPLICATION = (
    ("MPCC", (752,851,852,853), (4287,4386,4387,4388), (8015,8513,4772,8544),
     (8015,8513,4772,8545)),
    ("MFPCC", (1665,1766,1767,1768), (5200,5301,5302,5303), (8059,8508,4847,8508),
     (8059,8508,4847,8508)),
    ("MFPCC-ESO", (2502,2603,2604,2605), (6037,6138,6139,6140), (8055,8656,4675,8719),
     (8055,8656,4674,8719)),
    ("VSINC-MFPCC-ESO", (3417,3516,3517,3518), (6952,7051,7052,7053),
     (7868,8602,4658,8611), (7867,8602,4658,8611)),
)
# PDF point translation between the two visually corresponding plot frames.
SHIFT = np.array([263.565,-142.583])
COLORS = ((0.,0.,1.),(0.,1.,1.),(1.,0.,0.),(0.,1.,0.))
PORTS = ("phase_a","iq","iq_ref","id")
# page index, panel, first cyan path, path counts, 0A line, -2A border, sigma_d Table III.
PANELS = (
    (6,"11a",6003,(8507,4661,8597),286.436,293.726,5.5013),
    (6,"11b",7084,(8522,4812,8601),286.213,293.503,5.4073),
    (6,"11c",8158,(8648,4670,8695),438.473,445.778,2.9374),
    (6,"11d_under",9199,(8647,4670,8695),438.393,445.699,2.5929),
    (6,"11d_top",9203,(8605,4630,8687),438.393,445.699,2.5929),
    (7,"12a",1213,(8581,4574,8454),130.051,137.396,3.0470),
    (7,"12b",2525,(8483,4775,8465),130.006,137.348,3.1331),
    (7,"12c",3818,(8696,4642,8582),287.045,294.347,3.0260),
    (7,"12d",5110,(8535,4559,8561),287.014,294.316,2.5787),
)
WINDOWS = ((0.,.6),(.15,.28),(.45,.58))


def _verified_pdf(path):
    path=Path(path)
    if path.stat().st_size != SOURCE_BYTES:
        raise ValueError("exact authorized Sun PDF size required")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SOURCE_SHA256:
        raise ValueError("exact authorized Sun PDF digest required")
    return raw


def _vertices(drawings,index,color,count):
    p=drawings[index]
    a=p["items"]
    if p["type"]!="s" or p.get("color")!=color or len(a)!=count:
        raise ValueError("source drawing structure differs; check decoder/version")
    if any(s[0]!="l" for s in a):
        raise ValueError("unbound non-polyline drawing")
    v=np.array([[a[0][1].x,a[0][1].y]]+[[s[2].x,s[2].y] for s in a])
    start=np.array([[s[1].x,s[1].y] for s in a])
    if (not np.all(np.isfinite(v)) or not np.array_equal(start,v[:-1])
            or np.any(np.diff(v[:,0]) < -1e-4)):
        raise ValueError("disconnected, reversed or nonfinite source path")
    return v


def _path_compare(a,b):
    """Ordered polyline matching, allowing one redundant intermediate vertex."""
    if len(a)==len(b):
        return float(np.max(np.linalg.norm(a-b,axis=1))),0
    if abs(len(a)-len(b))!=1:
        raise ValueError("path count difference exceeds reviewed one-vertex case")
    short,long=(a,b) if len(a)<len(b) else (b,a)
    n=len(short)
    prefix=np.r_[0,np.maximum.accumulate(np.linalg.norm(long[:-1]-short,axis=1))]
    suffix=np.r_[np.maximum.accumulate(np.linalg.norm(long[1:]-short,axis=1)[::-1])[::-1],0]
    err=np.maximum(prefix,suffix)
    j=int(np.argmin(err))
    z=long[j]
    if 0<j<n:
        left,right=short[j-1],short[j]
        q=right-left
        s=float(np.clip(np.dot(z-left,q)/np.dot(q,q),0,1)) if np.dot(q,q)>0 else 0.
        distance=np.linalg.norm(z-left-s*q)
    else:
        distance=np.linalg.norm(z-short[0 if j==0 else -1])
    return float(max(err[j],distance)),1


def _window_stats(v, x0, x1, zero, scale, left, right):
    """Visible polyline geometry, time-weighted, not original sampled statistics."""
    t=.6*(v[:,0]-x0)/(x1-x0)
    y=(zero-v[:,1])/scale
    ta,tb=t[:-1],t[1:]
    ya,yb=y[:-1],y[1:]
    active=(tb>=left)&(ta<=right)
    t0,t1=np.maximum(ta,left),np.minimum(tb,right)
    live=active&(tb>ta)&(t1>t0)
    dt=t1[live]-t0[live]
    if abs(float(dt.sum())-(right-left))>2e-4:
        raise ValueError("source path does not cover requested visible window")
    av=ya[live]+(yb[live]-ya[live])*(t0[live]-ta[live])/(tb[live]-ta[live])
    bv=ya[live]+(yb[live]-ya[live])*(t1[live]-ta[live])/(tb[live]-ta[live])
    vert=active&(tb==ta)
    values=np.r_[av,bv,ya[vert],yb[vert]]
    mean=float(np.sum(dt*(av+bv)/2)/sum(dt))
    mean2=float(np.sum(dt*(av*av+av*bv+bv*bv)/3)/sum(dt))
    return {
        "minimum_A":float(values.min()),"maximum_A":float(values.max()),
        "peak_to_peak_A":float(np.ptp(values)),"geometric_mean_A":mean,
        "geometric_std_A":float(np.sqrt(max(0,mean2-mean*mean))),
        "window_s":[left,right],"vertical_segments":int(np.sum(vert)),
    }


def replay(path):
    raw=_verified_pdf(path)
    try:
        import fitz
    except ImportError as exc:
        raise ValueError("optional PyMuPDF required for private source vector extraction") from exc
    with fitz.open(stream=raw,filetype="pdf") as pdf:
        if len(pdf)!=10 or DOI not in pdf[0].get_text():
            raise ValueError("source article identity/page count mismatch")
        source_body=pdf[7].get_text()
        if "0.0179 A" not in source_body or "further simulation" not in source_body:
            raise ValueError("source body ambiguity anchors absent")
        drawings={k:pdf[k].get_drawings() for k in (5,6,7)}
        duplicates=[]
        for name,a,b,n,m in DUPLICATION:
            for port,color,i,j,ni,nj in zip(PORTS,COLORS,a,b,n,m,strict=True):
                x=_vertices(drawings[5],i,color,ni)
                y=_vertices(drawings[5],j,color,nj)-SHIFT
                error,extra=_path_compare(x,y)
                repeated=_vertices(drawings[5],j+3535,color,nj)-SHIFT
                overlay_error,_=_path_compare(y,repeated)
                duplicates.append({
                    "method":name,"port":port,"segments":[ni,nj],
                    "max_ordered_geometry_error_pdf_pt":error,
                    "redundant_vertex_count":extra,
                    "fig8_repeated_layer_max_geometry_error_pt":overlay_error,
                    "translation_match_within_0p003_pt":error<.003,
                    "negative_unshifted_max_bbox_error_pt":float(np.max(np.abs(
                        np.array([x.min(axis=0),x.max(axis=0)])
                        -np.array([(y+SHIFT).min(axis=0),(y+SHIFT).max(axis=0)])
                    ))),
                })
        # Plot geometry for mismatch figures. Axis anchors verified visually:
        # horizontal red reference is 0 A, lower black border is -2 A.
        panels=[]
        for page,label,i,counts,zero,bottom,sigma in PANELS:
            v=[_vertices(drawings[page],i+j,c,n) for j,(c,n) in enumerate(
                zip(COLORS[1:],counts,strict=True)
            )]
            x0,x1=float(v[0][0,0]),float(v[0][-1,0])
            scale=(bottom-zero)/2
            for trace in v:
                if abs(trace[0,0]-x0)>.01 or abs(trace[-1,0]-x1)>.01:
                    raise ValueError("current/reference plot axes disagree")
            metrics=[]
            for left,right in WINDOWS:
                metrics.append({p:_window_stats(t,x0,x1,zero,scale,left,right)
                                for p,t in zip(PORTS[1:],v,strict=True)})
            pp=metrics[0]["id"]["peak_to_peak_A"]
            # Conservative ±0.25 A per visible endpoint for mapping/line thickness;
            # Popoviciu bound applies only to distributions supported on visible range.
            sigma_max=(pp+.5)/2
            panels.append({
                "panel":label,"pdf_page_index":page,"paths":list(counts),"metrics":metrics,
                "table_III_sigma_id_A":sigma,
                "visible_range_with_margin_STD_upper_A":sigma_max,
                "table_sigma_exceeds_visible_STD_bound":sigma>sigma_max,
            })
        # Fig11(d) lower layer compared after the two independently read axis maps.
        under_errors={}
        for j,(port,color,n,m) in enumerate(zip(PORTS[1:],COLORS[1:],
                                      PANELS[2][3],PANELS[3][3],strict=True)):
            a=_vertices(drawings[6],8158+j,color,n)
            b=_vertices(drawings[6],9199+j,color,m)
            b[:,0]=a[0,0]+(b[:,0]-b[0,0])*(a[-1,0]-a[0,0])/(b[-1,0]-b[0,0])
            b[:,1]=438.473+(b[:,1]-438.393)*(445.778-438.473)/(445.699-438.393)
            under_errors[port]=_path_compare(a,b)[0]
        # The source motor is nominal SPMSM. OEAL native torque scalar verifies Eq2
        # current scale only; no friction/load trajectory claim.
        nominal=MotorParameters(.3,.00029,.00029,.1,16,.02)
        iq=10/(1.5*16*.1)
        eq2=electromagnetic_torque(PMSMState(0.,iq,0.,0.),nominal)
        if abs(eq2-10)>1e-12:
            raise ValueError("native torque-scale cross-check failed")
    return {
        "doi":DOI,"source_sha256":SOURCE_SHA256,"source_bytes":SOURCE_BYTES,
        "source_origin":"authorized user-supplied exact issue PDF",
        "scope":"published path geometry, manual source-table facts; no raw waveform recovery",
        "pdf_decoder_version":fitz.VersionBind,
        "fig7_fig8": {
            "translation_pdf_pt":SHIFT.tolist(),"paths":duplicates,
            "translation_matching_paths":sum(x["translation_match_within_0p003_pt"]
                                               for x in duplicates),
            "max_geometry_error_pdf_pt":max(x["max_ordered_geometry_error_pdf_pt"]
                                             for x in duplicates),
            "conditions":"different source captions: speed step vs load step",
            "printed_THD_percent_in_both_figures":[16.72,16.95,8.81,8.43],
            "interpretation":"near-identical published geometry; raw experiment identity unknown",
        },
        "fig11_fig12":panels,
        "fig11d_layers":"two complete dq sets present, retained separately; no raw attribution",
        "fig11d_under_vs_fig11c_axis_affine_error_pt":under_errors,
        "table_III_conflict":{
            "200pct_MPCC_q_error_table_A":.1179,"200pct_MPCC_q_error_prose_A":.0179,
            "50pct_q_ripple_ESO_A":2.6928,"50pct_q_ripple_VSINC_A":2.9318,
            "50pct_q_error_ESO_A":.4206,"50pct_q_error_VSINC_A":.4297,
            "q_ripple_change_percent":100*(2.9318/2.6928-1),
            "q_error_change_percent":100*(.4297/.4206-1),
            "sigma_definition_window_unknown":True,
            "simulation_vs_experiment_label_disagreement":True,
        },
        "nominal_eq2_10Nm_iq_A":iq,"native_torque_scale_crosscheck_Nm":eq2,
        "scientific_validation":"not_independently_validated",
        "native_closed_loop":"not_evaluated",
        "original_paper_numerical_reproduction":"not_evaluated",
        "hardware_acceptance":"not_evaluated",
    }


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf",type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        result=replay(args.source_pdf)
    except (ValueError,OSError,IndexError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
