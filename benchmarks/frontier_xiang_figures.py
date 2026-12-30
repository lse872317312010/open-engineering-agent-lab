"""Xiang source-figure static calibration audit, not FFNN reconstruction."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

DOI = "10.3390/electronics15122722"
URL = "https://www.mdpi.com/2079-9292/15/12/2722"
FIG13 = (
    "https://mdpi-res.com/electronics/electronics-15-02722/article_deploy/html/images/"
    "electronics-15-02722-g013.png",
    (1000, 703),
    "15ac95f212f44b875703ec7e80fa12dc891da379952b640f1b838715a1a176f1",
    "8a96736a9e9ef5f446193953f1b443b93892a8cc7c4349c805dbd55e495f64ec",
)
FIG14 = (
    "https://mdpi-res.com/electronics/electronics-15-02722/article_deploy/html/images/"
    "electronics-15-02722-g014.png",
    (1000, 365),
    "95be7c8084dd5a00756a62ac9b0bd8ad4f36617812abaee74bf9c1b99c73b97d",
    "b98d2db8c7a3cd2a5efb05d0631c878116557b0e9635adf275b82fbdde918a1f",
)
SOURCE_TEXT = (
    "Xiang, Zhou, Wang, DOI 10.3390/electronics15122722; typed transcription.\n"
    "Eq21: u_ref = R_s * i + delta_u for standstill steady d-axis current.\n"
    "Eq22: R_s = average adjacent outer-point voltage/current slopes; "
    "U_dead = average(u_ref - R_s*i) over those points.\n"
    "Fig13: 20 groups, 14 inside and 6 outside dashed region. "
    "Fig14: separate log-step verification at initial current .02 A; "
    "reported maximum error less than .05 V.\n"
)
SOURCE_SHA256 = "9823034bf63efa8090c8cd349784331064206df9e346c98ac319d153fd228dc0"


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _read_figure(b, descriptor):
    """Pinned decoded RGB, distinguishing original fetched bytes from equivalent PNG."""
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("optional Pillow required for local PNG source decoding") from exc
    if len(b) > 2_000_000:
        raise ValueError("unexpected figure file size")
    with Image.open(io.BytesIO(b)) as im:
        if im.format != "PNG" or im.size != descriptor[1]:
            raise ValueError("source PNG format/size mismatch")
        rgb = np.array(im.convert("RGB"), dtype=np.uint8)
    digest = _sha(rgb.tobytes())
    if digest != descriptor[3]:
        raise ValueError("source RGB figure digest mismatch")
    return rgb, {
        "url": descriptor[0], "input_sha256": _sha(b), "decoded_rgb_sha256": digest,
        "matches_fetched_png_bytes": _sha(b)==descriptor[2],
        "width": descriptor[1][0], "height": descriptor[1][1],
    }


def _components(mask):
    """Four-connected foreground centroids, independent of CV/scipy dependencies."""
    unseen = set(map(tuple, np.argwhere(mask)))
    components = []
    while unseen:
        origin = min(unseen)
        unseen.remove(origin)
        todo = [origin]
        pixels = []
        while todo:
            y, x = todo.pop()
            pixels.append((y,x))
            for v in ((y-1,x),(y+1,x),(y,x-1),(y,x+1)):
                if v in unseen:
                    unseen.remove(v)
                    todo.append(v)
        arr = np.array(pixels)
        components.append((len(arr), float(arr[:,1].mean()), float(arr[:,0].mean())))
    return sorted(components)


def _red(rgb):
    return (rgb[:,:,0]>180)&(rgb[:,:,1]<80)&(rgb[:,:,2]<80)


def _compile():
    source = verify_source({
        "schema":"oeal.paper-source/1", "citation": DOI+" Eq21/22 typed transcription",
        "source_kind":"transcription", "source_sha256":SOURCE_SHA256, "extractor":"utf8",
        "pages":[{"page":1,"text":SOURCE_TEXT,"sha256":SOURCE_SHA256}],
    })
    start=SOURCE_TEXT.index("Eq22:")
    end=SOURCE_TEXT.index("\n",start)
    anchor={"page":1,"start":start,"end":end,"sha256":_sha(SOURCE_TEXT[start:end].encode())}
    return compile_model({
        "schema":"oeal.algorithm-spec/1","id":"xiang-2026-outer-three-calibration",
        "source_sha256":SOURCE_SHA256,"period_s":1.,
        "assumptions":[
            "Algebraic invocation only; no physical sample period",
            "three digitized outer markers per sign, no raw 20-point reconstruction",
            "negative side mirrored independently, not silently pooled",
        ],
        "inputs":{"i0":"A","i1":"A","i2":"A","u0":"V","u1":"V","u2":"V"},
        "parameters":{},"states":{},
        "equations":[
            {"name":"r","unit":"V/A",
             "expr":"((u1-u0)/(i1-i0)+(u2-u1)/(i2-i1))/2","anchor":anchor},
            {"name":"dead","unit":"V",
             "expr":"(u0+u1+u2-r*(i0+i1+i2))/3","anchor":anchor},
        ],
        "outputs":{"r":"r","dead":"dead"},"updates":{},
    },source)


def _side(points, sign, model):
    # Source axes Fig13: [106,976] px for [-3,+3] A; [24,599] px for [+3,-3] V.
    # Dashed region boundary markers included as the two innermost outer points.
    points=sorted([(sign*(x-541)/145,sign*(311.5-y)/(575/6),x,y)
                   for _,x,y in points])
    if len(points)!=3:
        raise ValueError("expected exactly three outer markers per sign")
    current, voltage = np.array(points)[:,:2].T
    if not (np.all(np.diff(current)>0) and current[0]>.55):
        raise ValueError("invalid/overlapping outer marker domain")
    ref_slopes=np.diff(voltage)/np.diff(current)
    r=float(ref_slopes.mean())
    dead=float(np.mean(voltage-r*current))
    compiled=model.step({**{f"i{k}":float(v) for k,v in enumerate(current)},
                         **{f"u{k}":float(v) for k,v in enumerate(voltage)}})["outputs"]
    if max(abs(r-compiled["r"]),abs(dead-compiled["dead"]))>1e-12:
        raise ValueError("source compiler and independent slope arithmetic disagree")
    # Endpoint centroid ±2 pixels; axis full spans ±2 pixels. Conservative independent extrema.
    dx=np.diff(current)*145
    dy=np.diff(voltage)*(575/6)
    low=(dy-4)/(dx+4)*(870-2)/(575+2)
    high=(dy+4)/(dx-4)*(870+2)/(575-2)
    return {
        "sign":sign, "R_ohm":r, "U_dead_magnitude_V":dead,
        "R_pixel_bound_ohm":[float(low.mean()),float(high.mean())],
        "points":[{"i_A":sign*i,"u_ref_V":sign*u,"pixel_x":x,"pixel_y":y,
                   "eq21_voltage_error_V":sign*(u-r*i),
                   "nominal_2ohm_voltage_error_V":sign*(u-2*i)}
                  for i,u,x,y in points],
        "segment_slopes_ohm":ref_slopes.tolist(),
    }


def _blue_at(image, current):
    # Fig14(a) source visible blue curve, not raw verification samples.
    # Exclude frame and legend; compare four outer points strictly within rendered domain.
    if not .55<abs(current)<1.5:
        raise ValueError("comparison limited to four interior outer points")
    x=round(245.5+current*97.75)
    column=image[:,x]
    blue=(column[:,2]>180)&(column[:,1]<80)&(column[:,0]<80)
    blue[:17]=False
    blue[276:]=False
    if x<=121:
        blue[:85]=False
    ys=np.flatnonzero(blue)
    if not len(ys) or np.ptp(ys)>3:
        raise ValueError("blue trace ambiguous or occluded")
    return float((146.5-ys.mean())/64.75)


def _residual(image):
    # Whole right panel excluding the overlaid legend, not a near-zero crop.
    red=_red(image)
    red[:17,:]=False
    red[276:,:]=False
    red[:,:597]=False
    red[:,989:]=False
    red[24:51,597:670]=False
    y,x=np.where(red)
    if len(y)<100 or x.min()>600 or x.max()<986:
        raise ValueError("incomplete visible source residual curve")
    maxdist=float(np.max(np.abs(y-146.5)))
    nominal=maxdist/516
    # Combined ±3px center/edge uncertainty, full span ±2px => scale ±4 px/V.
    bounds=[max(0.,maxdist-3)/520,(maxdist+3)/512]
    return {
        "red_pixel_rows":[int(y.min()),int(y.max())],
        "red_pixel_count":len(y),
        "max_visible_abs_residual_V":nominal,
        "conservative_pixel_bound_V":bounds,
        "source_claim_less_than_V":.05,
        "visible_consistent_with_source_claim":nominal<.05,
        "strict_threshold_certified_from_plot":bounds[1]<.05,
    }


def replay_bytes(fig13, fig14):
    a,meta13=_read_figure(fig13,FIG13)
    b,meta14=_read_figure(fig14,FIG14)
    components=_components(_red(a))
    markers=[c for c in components if 100<c[0] and (c[1]<453 or 629<c[1]<840)]
    negative=[c for c in markers if c[1]<453]
    positive=[c for c in markers if 629<c[1]<840]
    model=_compile()
    sides=[_side(negative,-1,model),_side(positive,1,model)]
    comparison=[]
    for s in sides:
        for p in s["points"][:2]:
            held=_blue_at(b,p["i_A"])
            comparison.append({
                "calibration_i_A":p["i_A"], "fig14_blue_visible_trace_V":held,
                "fig13_eq21_voltage_error_V":p["eq21_voltage_error_V"],
                "fig13_nominal_2ohm_error_V":p["nominal_2ohm_voltage_error_V"],
                "eq21_minus_held_trace_V":p["eq21_voltage_error_V"]-held,
                "nominal_minus_held_trace_V":p["nominal_2ohm_voltage_error_V"]-held,
            })
    return {
        "doi":DOI,"source_url":URL,"source_kind":"transcription",
        "source_sha256":SOURCE_SHA256,"spec_sha256":model.description["spec_sha256"],
        "fig13":meta13,"fig14":meta14,"visible_outer_markers":len(markers),
        "reported_training_groups":20,
        "inner_training_points_not_individually_resolved":True,
        "outer_sign_separate":sides,"independent_fig14_curve_checks":comparison,
        "fig14_residual":_residual(b),
        "later_nominal_R_ohm":2.,
        "nominal_R_inside_either_outer_pixel_bound":any(
            s["R_pixel_bound_ohm"][0]<=2.<=s["R_pixel_bound_ohm"][1] for s in sides
        ),
        "interpretation":"figure-condition or scale mismatch unresolved; not a paper error ruling",
        "scope":"author-figure digitization; no raw training/validation samples, no FFNN weights",
        "scientific_validation":"not_independently_validated",
        "native_closed_loop":"not_evaluated",
        "original_paper_numerical_reproduction":"not_evaluated",
        "hardware_acceptance":"not_evaluated",
    }


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fig13",type=Path)
    parser.add_argument("fig14",type=Path)
    args=parser.parse_args(argv)
    try:
        if any(p.stat().st_size>2_000_000 for p in (args.fig13,args.fig14)):
            raise ValueError("unexpected figure file size")
        result=replay_bytes(args.fig13.read_bytes(),args.fig14.read_bytes())
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
