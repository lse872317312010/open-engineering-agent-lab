"""Exact-source geometric disturbance comparison, Haddadin Fig7–8; no robot replay."""
from __future__ import annotations

import argparse
import hashlib
import io
import itertools
import json
import zipfile
from pathlib import Path

DOI = "10.1109/tro.2017.2723903"
ARCHIVE = (10485782, "56155cd4e0d0ed669e8fa6f4d4cada09013f1ad2a4359ad95306298780effdae")
MEMBER = "papers/2017_Haddadin_robot-collisions.pdf"
PDF = (2124082, "9c77965309d17cb2e4c1a5ae9b6975af47e539fdd86141886f20ea551dcf7d7f")
ROOT = Path(__file__).resolve().parents[1]
NOTE = "benchmarks/classic_haddadin_perturbation.md"
NOTE_SHA = "00c1fbdd15ac61d705e7317dfa9dad7637a2e4502be127f8065b8f65dc4c8975"
# y anchors are physical PDF coordinates, read from exact axis grid strokes.
AXES = (
    (244, 250, -2, 2, 280, 281, (928, 952)),
    (286, 295, -2, 4, 324, 325, (996, 943)),
    (327, 336, -1, 2, 365, 366, (931, 934)),
    (368, 380, -3, 1, 409, 410, (973, 925)),
    (412, 418, -1, 1, 447, 448, (910, 925)),
    (450, 456, -1, 1, 485, 486, (896, 928)),
    (488, 494, -1, 1, 532, 533, (898, 875)),
)
WINDOWS = {"pre": (.1, .9), "perturbed": (1.1, 3.9), "post": (4.1, 4.9),
           "full_perturbed_display": (1., 4.)}
PAD = .5


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path, identity):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != identity[0]:
        raise ValueError("exact unlinked source required")
    with p.open("rb") as f:
        raw = f.read(identity[0] + 1)
    if (len(raw), sha(raw)) != identity:
        raise ValueError("reviewed source digest differs")
    return raw


def axis_coord(draw, dimension):
    r = draw["rect"]
    if dimension == "x":
        if abs(r.x1-r.x0) > 1e-4 or r.height < 20:
            raise ValueError("vertical grid anchor differs")
        return r.x0
    if abs(r.y1-r.y0) > 1e-4 or r.width < 200:
        raise ValueError("horizontal grid anchor differs")
    return r.y0


def affine_interval(x, a, b, va, vb, pad=PAD):
    vals = []
    for aa, bb in itertools.product((a-pad, a+pad), (b-pad, b+pad)):
        if (bb-aa)*(b-a) <= 0:
            raise ValueError("axis anchor order not resolved")
        vals.append(va + (x-aa)*(vb-va)/(bb-aa))
    return min(vals), max(vals)


def absv(interval):
    lo, hi = interval
    return 0. if lo <= 0 <= hi else min(abs(lo), abs(hi)), max(abs(lo), abs(hi))


def ordinate(ylo, yhi, a, b, va, vb):
    return [min(affine_interval(ylo, a,b,va,vb)[0],
                affine_interval(yhi, a,b,va,vb)[0]),
            max(affine_interval(ylo, a,b,va,vb)[1],
                affine_interval(yhi, a,b,va,vb)[1])]


def lines(draw, n, color):
    if (len(draw["items"]) != n or abs(draw["width"]-.75)>1e-6
            or max(abs(a-b) for a,b in zip(draw["color"],color,strict=True))>1e-5):
        raise ValueError("reviewed display trace differs")
    out = draw["items"]
    if any(v[0] != "l" or v[1].x > v[2].x for v in out):
        raise ValueError("unsupported display topology")
    return out


def extrema(items, lo, hi):
    out = []
    for _, p, q in items:
        x0, x1 = max(p.x,lo), min(q.x,hi)
        if x0 > x1:
            continue
        if q.x == p.x:
            out.extend((p.y,q.y))
        else:
            out.extend(p.y+(q.y-p.y)*(x-p.x)/(q.x-p.x) for x in (x0,x1))
    if not out:
        raise ValueError("no displayed path in aperture")
    return min(out),max(out)


def peak_interval(items, t0, t1, x0, x5, ya, yb, va, vb):
    # All independent endpoint placement corners; inner time window lower witness,
    # outer window upper enclosure. Stroke inflation is separate from axis uncertainty.
    if not 0 <= t0 < t1 <= 5:
        raise ValueError("invalid time aperture")
    p0 = affine_interval(t0, 0,5,x0,x5,0.)
    p1 = affine_interval(t1, 0,5,x0,x5,0.)
    dx = PAD + .375
    xi0,xi1 = p0[0]+dx,p1[0]-dx
    xo0,xo1 = p0[0]-dx,p1[0]+dx
    if xi0 >= xi1:
        raise ValueError("unresolved interior aperture")
    inner,outer = extrema(items,xi0,xi1),extrema(items,xo0,xo1)
    candidates = [absv(ordinate(y-.375,y+.375,ya,yb,va,vb))[0] for y in inner]
    upper = absv(ordinate(outer[0]-.375,outer[1]+.375,ya,yb,va,vb))[1]
    return [max(candidates),upper]


def compare(a,b):
    if a[1]<b[0]:
        return "velocity_lower"
    if b[1]<a[0]:
        return "momentum_lower"
    return "overlap_unresolved"


def marker_y(draw, target_x, expected):
    pts = [v[1] for v in draw["items"]] + [draw["items"][-1][2]]
    if len(draw["items"]) != expected or any(v[0]!="l" for v in draw["items"]):
        raise ValueError("single-effect displayed line differs")
    selected = [p.y for p in pts if abs(p.x-target_x)<.15]
    if not selected:
        raise ValueError("no source vertex at requested condition")
    return selected[0]


def effect_interval(draws, k, x, n, ai, bi, va, vb, log=False):
    y = marker_y(draws[k],x,n)
    a,b = axis_coord(draws[ai],"y"),axis_coord(draws[bi],"y")
    bounds=ordinate(y-.375,y+.375,a,b,va,vb)
    return [10**v for v in bounds] if log else bounds


def run(archive):
    import fitz
    if fitz.VersionBind != "1.26.6":
        raise ValueError("reviewed vector decoder version required")
    if sha((ROOT/NOTE).read_bytes()) != NOTE_SHA:
        raise ValueError("reviewed source note differs")
    with zipfile.ZipFile(io.BytesIO(exact(archive,ARCHIVE))) as z:
        if z.namelist().count(MEMBER)!=1 or z.getinfo(MEMBER).file_size!=PDF[0]:
            raise ValueError("source member differs")
        raw=z.read(MEMBER)
    if (len(raw),sha(raw)) != PDF:
        raise ValueError("source PDF differs")
    with fitz.open(stream=raw,filetype="pdf") as doc:
        if len(doc)!=21:
            raise ValueError("source page count differs")
        page=doc[12]
        if "Fig. 7." not in page.get_text() or "Fig. 8." not in page.get_text():
            raise ValueError("source captions differ")
        text=doc[14].get_text()
        if not all(s in text for s in ("25 s","0.6 rad","300 Hz","1 s < t < 4 s",
                                        "without any measurement noise")):
            raise ValueError("source condition text differs")
        draws=page.get_drawings()
        if len(draws)!=1232 or page.get_images():
            raise ValueError("reviewed vector inventory differs")
        # Review ticks: x 0 through 5s; Fig7 uses common x axis.
        x0,x5=draws[244]["rect"].x0,draws[244]["rect"].x1
        if abs(axis_coord(draws[253],"x")-(x0+(x5-x0)/10))>.1:
            raise ValueError("time scale differs")
        rows=[]
        for j,(ai,bi,va,vb,kv,km,ns) in enumerate(AXES,1):
            ya,yb=axis_coord(draws[ai],"y"),axis_coord(draws[bi],"y")
            v=lines(draws[kv],ns[0],(.27058825,.27058825,.67058825))
            m=lines(draws[km],ns[1],(.92939651,.52939653,.27058825))
            out={}
            for key,(t0,t1) in WINDOWS.items():
                a=peak_interval(v,t0,t1,x0,x5,ya,yb,va,vb)
                b=peak_interval(m,t0,t1,x0,x5,ya,yb,va,vb)
                out[key]={"velocity_Nm":a,"momentum_Nm":b,"ordering":compare(a,b)}
            rows.append({"axis":j,"windows":out,
                         "path_split_count":sum(a[2]!=b[1] for a,b in
                                                zip(m[:-1],m[1:],strict=True))})
        effects={}
        # Source labelled single-effect conditions; log vertical axes in frequency panels.
        for name,k,x,n,ai,bi,va,vb,log in (
            ("torque_delay_1ms",819,364.61,12,775,781,0,4,False),
            ("torque_filter_300Hz",872,430.86,7,847,856,-2,1,True),
            ("velocity_filter_300Hz",921,430.86,10,896,905,-2,1,True),
            ("hysteresis_0.2Nm",977,425.81,9,945,954,0,.3,False),
            ("friction_0.4Nm",1119,385.01,10,1072,1081,0,.9,False),
            ("friction_0.6Nm",1119,405.41,10,1072,1081,0,.9,False),
        ):
            effects[name]=effect_interval(draws,k,x,n,ai,bi,va,vb,log)
        # Harmonic-drive ripple display horizontal across range, original .2 marker
        # interior on flat segment, not an independently recovered vertex.
        a,b=axis_coord(draws[1001],"y"),axis_coord(draws[1010],"y")
        ylo,yhi=extrema(draws[1048]["items"],385.01-.875,385.01+.875)
        effects["harmonic_drive_0.2Nm_flat_segment"]=ordinate(ylo-.375,yhi+.375,a,b,0,.09)
    return {"doi":DOI,"source_archive_sha256":ARCHIVE[1],"source_pdf_sha256":PDF[1],
            "source_note_sha256":NOTE_SHA,"runner_sha256":sha(Path(__file__).read_bytes()),
            "scope":"source display geometric peak intervals and single-effect marker labels only",
            "fig7":rows,"fig8_display_ordinate_Nm":effects,
            "fig8_metric_unspecified":True,"fig8_friction_0.5_not_marker":True}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True)
    print(json.dumps(run(p.parse_args().archive),sort_keys=True,indent=2,allow_nan=False))
