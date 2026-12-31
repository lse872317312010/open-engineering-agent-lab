"""Exact-source Fig10 scalar/DIMF necessary matrix relation, display-only."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

import numpy as np

DOI="10.1109/tro.2016.2640183"
ZIP_SHA="56155cd4e0d0ed669e8fa6f4d4cada09013f1ad2a4359ad95306298780effdae"
PDF_SHA="839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
MEMBER="papers/2017_Wensing_Cheetah_author-proof.pdf"
ROOT=Path(__file__).resolve().parents[1]
NOTE="benchmarks/classic_wensing_imf_fig10.md"
NOTE_SHA="cdd110431a52e774377da1c370e5b3e7972e5d5e4805e6261279708115d97af3"
ANGLES=(.25,.75,1.25,1.75,2.25,2.75,3.)
NAMES=("Cheetah","SEA Cheetah","StarlETH","Hubo","SEA Hubo")
PANELS=("overall","x","y","z")
AXIS_START=(169,187,205,230)
CURVE_START=(181,199,217,242)
COLORS=(
    (0.,.4470893442630768,.7411917448043823),
    (.850995659828186,.32549020648002625,.09799344092607498),
    (.9293965101242065,.6940871477127075,.125490203499794),
    (.4940871298313141,.18429847061634064,.5568932890892029),
    (.46669718623161316,.6744945645332336,.1881895214319229),
)
PAD_AXIS=.5
PAD_STROKE=.5


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_pdf(archive):
    p=Path(archive).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=10485782:
        raise ValueError("exact unlinked private source archive required")
    raw=p.read_bytes()
    if sha(raw)!=ZIP_SHA:
        raise ValueError("private source archive identity differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        i=z.getinfo(MEMBER)
        if i.file_size!=4871537 or z.namelist().count(MEMBER)!=1:
            raise ValueError("original member size or identity differs")
        pdf=z.read(i)
    if sha(pdf)!=PDF_SHA or not pdf.startswith(b"%PDF-"):
        raise ValueError("exact original PDF differs")
    return pdf


def interval_relation(a,b):
    if a[1]<=b[0]:
        return "resolved_order"
    if a[0]>b[1]:
        return "disjoint_violation"
    return "overlap_unresolved"


def matrix_metrics(lock, reduction, dirs):
    # H=L^(-1/2) S L^(-1/2), implemented by a Cholesky congruence.
    lock=np.asarray(lock,dtype=float)
    reduction=np.asarray(reduction,dtype=float)
    if not np.allclose(lock,lock.T,rtol=0,atol=1e-12) or not np.allclose(
        reduction,reduction.T,rtol=0,atol=1e-12
    ):
        raise ValueError("symmetric matrix required")
    c=np.linalg.cholesky(lock)
    h=np.linalg.solve(c,reduction)@np.linalg.inv(c.T)
    eig=np.linalg.eigvalsh(h)
    if eig.min() < -1e-12 or eig.max() > 1+1e-12:
        raise ValueError("outside positive-semidefinite mitigation order")
    imf=float(np.linalg.det(reduction)/np.linalg.det(lock))
    directional=[float(v@reduction@v/(v@lock@v)) for v in dirs]
    return {
        "imf":imf,"generalized_eigen_product":float(np.prod(eig)),
        "directional":directional,"directional_product":float(np.prod(directional)),
        "eigenvalues":eig.tolist(),
    }


def algebra():
    eye=np.eye(3)
    # Distinct positive matrix completions, no robot geometry or model fit.
    examples=(
        ("diagonal_locked_nondiagonal_reduction",eye,
         np.array([[.6,.2,0],[.2,.6,0],[0,0,.4]])),
        ("nondiagonal_locked_diagonal_reduction",np.array([[1,.5,0],[.5,1,0],[0,0,1]]),
         np.diag([.4,.4,.6])),
    )
    # Nonsingular coordinate map v=C v'; congruence, not rotating the
    # physical direction into an unrelated coordinate axis.
    c=np.array([[1.,.3,0],[0,1.2,.1],[.2,0,1.]])
    result=[]
    for name,locked,reduced in examples:
        a=matrix_metrics(locked,reduced,eye)
        transformed=matrix_metrics(
            c.T@locked@c,c.T@reduced@c,[np.linalg.solve(c,v) for v in eye]
        )
        result.append({
            "case":name,**a,
            "congruence_imf_error":abs(a["imf"]-transformed["imf"]),
            "congruence_directional_error":max(abs(x-y) for x,y in zip(
                a["directional"],transformed["directional"],strict=True)),
        })
    return result


def point2(p):
    return float(p.x),float(p.y)


def line(draw):
    items=draw["items"]
    if len(items)!=1 or items[0][0]!="l":
        raise ValueError("axis/legend line inventory differs")
    _,p,q=items[0]
    return point2(p),point2(q)


def axes(ds,start):
    (x0,y0),(xend,_)=line(ds[start])
    xt=[line(ds[start+i])[0][0] for i in range(1,5)]
    yt=[line(ds[start+i])[0][1] for i in range(6,12)]
    dx=(xt[-1]-xt[0])/3
    dy=yt[0]-yt[-1]
    if (abs(xt[0]-x0)>1e-3 or abs(yt[0]-y0)>1e-3 or
        not 27<dx<29 or not 97<dy<98 or not 3.13<(xend-x0)/dx<3.15):
        raise ValueError("source axis calibration differs")
    if max(abs(v-(x0+i*dx)) for i,v in enumerate(xt))>1e-3:
        raise ValueError("source angular ticks differ")
    if max(abs(v-(y0-i*dy/5)) for i,v in enumerate(yt))>1e-3:
        raise ValueError("source dimensionless ticks differ")
    return x0,dx,y0,dy


def curve_window(draw,angle,ax,legend=None):
    items=draw["items"]
    if (len(items)!=157 or any(x[0]!="l" for x in items)
            or abs(draw["width"]-.90198)>1e-4):
        raise ValueError("source curve vector inventory differs")
    x0,dx,y0,dy=ax
    # Independent tick endpoint uncertainty and half-stroke allowance.
    # Selected angles in [0,3] give affine x uncertainty ≤PAD_AXIS.
    xpos=x0+dx*angle
    lo,hi=xpos-PAD_AXIS-PAD_STROKE,xpos+PAD_AXIS+PAD_STROKE
    ys=[]
    end=None
    for _,a,b in items:
        x1,y1=point2(a)
        x2,y2=point2(b)
        if x2<=x1 or (end is not None and max(abs(x1-end[0]),abs(y1-end[1]))>1e-5):
            raise ValueError("nonmonotone or discontinuous source vector")
        end=(x2,y2)
        if x2<lo or x1>hi:
            continue
        for q in (max(lo,x1),min(hi,x2)):
            ys.append(y1+(q-x1)*(y2-y1)/(x2-x1))
    if not ys:
        raise ValueError("selected angle not in vector support")
    yl,yh=min(ys)-PAD_STROKE,max(ys)+PAD_STROKE
    if legend is not None:
        lx0,ly0,lx1,ly1=legend
        if not (hi<lx0 or lo>lx1 or yh<ly0 or yl>ly1):
            return None  # deliberately refuse uncertain visible source aperture
    values=[(zero-y)/(zero-top)
            for zero in (y0-PAD_AXIS,y0+PAD_AXIS)
            for top in (y0-dy-PAD_AXIS,y0-dy+PAD_AXIS)
            for y in (yl,yh)]
    return [min(values),max(values)]


def extract(pdf):
    import fitz

    with fitz.open(stream=pdf,filetype="pdf") as doc:
        if len(doc)!=14:
            raise ValueError("exact author-proof edition differs")
        page=doc[8]
        text=" ".join(page.get_text().split())
        if ("Impact mitigation factor and directional impact mitigation factors" not in text
                or "Cheetah SEA Cheetah StarlETH Hubo SEA Hubo" not in text
                or text.count("Knee Angle (rad)")!=4):
            raise ValueError("source panel/legend text differs")
        ds=page.get_drawings()
        if len(ds)!=247:
            raise ValueError("source page vector inventory differs")
        legend=tuple(ds[222]["rect"])
        if (ds[222]["type"]!="f" or ds[222]["fill"]!=(1.,1.,1.)
                or ds[222]["fill_opacity"]!=1. or len(ds[222]["items"])!=4
                or any(abs(a-b)>.1 for a,b in zip(
            legend,(352.04,420.95,419.23,472.36),strict=True
        ))):
            raise ValueError("source legend cover differs")
        rows=[]
        for g,name in enumerate(NAMES):
            for angle in ANGLES:
                boxes={}
                for panel,s,d in zip(PANELS,AXIS_START,CURVE_START,strict=True):
                    curve=ds[d+g]
                    label=ds[223+g]
                    if (not np.allclose(curve["color"],COLORS[g],atol=1e-8,rtol=0)
                            or curve["color"]!=label["color"] or len(label["items"])!=1):
                        raise ValueError("source curve/legend color differs")
                    boxes[panel]=curve_window(curve,angle,axes(ds,s),legend if panel=="y" else None)
                overall=boxes["overall"]
                outcomes={k:interval_relation(overall,boxes[k]) if boxes[k] is not None
                          else "legend_occluded" for k in ("x","y","z")}
                p=None
                if all(boxes[k] is not None for k in ("x","y","z")):
                    # Clip solely this mathematical diagonal hypothesis to its stated [0,1] domain.
                    # Preserve the untouched graphic intervals elsewhere.
                    bounds=[[max(0.,v[0]),min(1.,v[1])] for v in
                            (boxes[k] for k in ("x","y","z"))]
                    if all(a<=b for a,b in bounds):
                        product=[float(np.prod([v[j] for v in bounds])) for j in (0,1)]
                        p={"product_interval":product,
                           "diagonal_equality_compatible":
                           overall[0]<=product[1] and product[0]<=overall[1]}
                rows.append({"system":name,"knee_angle_rad":angle,"boxes":boxes,
                             "necessary_relations":outcomes,"diagonal_hypothesis":p})
    return rows


def run(archive):
    if sha((ROOT/NOTE).read_bytes())!=NOTE_SHA:
        raise ValueError("reviewed scope note differs")
    rows=extract(source_pdf(archive))
    outcomes=[v for r in rows for v in r["necessary_relations"].values()]
    product=[r["diagonal_hypothesis"] for r in rows if r["diagonal_hypothesis"] is not None]
    return {
        "doi":DOI,"source_archive_sha256":ZIP_SHA,"source_pdf_sha256":PDF_SHA,
        "source_pdf_bytes":4871537,"source_note_sha256":NOTE_SHA,
        "runner_sha256":sha(Path(__file__).read_bytes()),
        "scope":"source display and matrix necessity only; no reconstructed robot or hardware",
        "raw_graphical_box_outside_unit_count":sum(
            v is not None and (v[0]<0 or v[1]>1) for r in rows for v in r["boxes"].values()
        ),
        "rows":rows,"relation_counts":{k:outcomes.count(k) for k in sorted(set(outcomes))},
        "visible_diagonal_hypothesis_rows":len(product),
        "diagonal_equality_compatible_rows":sum(p["diagonal_equality_compatible"] for p in product),
        "algebra_witnesses":algebra(),
    }


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    print(json.dumps(run(p.parse_args().archive),indent=2,sort_keys=True,allow_nan=False))
